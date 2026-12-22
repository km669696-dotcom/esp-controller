# server.py - Transport layer: our own TCP server on top of the socket module.
#
# Design: ONE thread, NON-BLOCKING sockets, and select.poll().
#
#   listening socket (port 80) ---accept()---> one Conn per client
#   poll() tells us which sockets are ready:
#     listening socket readable -> accept new clients
#     client readable           -> recv() into that client's buffer;
#                                  when a full request is there, build the reply
#     client writable           -> send() the next piece of the reply;
#                                  when everything is sent, close
#
# Why this design:
# - Several phones and a laptop are served at the same time: a slow client
#   never blocks the others, because we never wait on one socket.
# - A client that disconnects mid-request (nc + Ctrl+C) only makes recv()
#   return b"" or raise an error; we close that one Conn and carry on.
# - A client that connects and stays silent is dropped after CONN_TIMEOUT_MS.
# - Every exception is caught per connection, so no client can stop the loop.
# - Between network events the loop calls tick() so the touch pad is still
#   read every 100 ms (MicroPython on ESP32 has no cheap real threads).

import errno
import select
import socket
import sys

import httpproto

try:
    from time import ticks_ms, ticks_diff
except ImportError:                  # CPython (laptop simulator)
    import time as _t

    def ticks_ms():
        return int(_t.monotonic() * 1000)

    def ticks_diff(a, b):
        return a - b

IS_MICROPYTHON = sys.implementation.name == "micropython"
RETRY = (errno.EAGAIN, getattr(errno, "EWOULDBLOCK", errno.EAGAIN))
POLL_ERR = select.POLLHUP | select.POLLERR


class Conn:
    def __init__(self, sock, ip, now):
        self.sock = sock
        self.ip = ip
        self.rbuf = b""
        self.wbuf = None             # full response, set once request is complete
        self.wpos = 0
        self.last = now


class Server:
    def __init__(self, port, handler, max_conns=8, timeout_ms=5000,
                 max_request=4096):
        # handler(request_or_None, client_ip) -> response bytes.
        # request is None when the bytes received are not valid HTTP.
        self.port = port
        self.handler = handler
        self.max_conns = max_conns
        self.timeout_ms = timeout_ms
        self.max_request = max_request
        self.conns = {}

    # poll() returns socket objects on MicroPython but file descriptors on
    # CPython, so we key our table by whatever poll will hand back.
    @staticmethod
    def _key(sock):
        return id(sock) if IS_MICROPYTHON else sock.fileno()

    @staticmethod
    def _event_key(obj):
        return obj if isinstance(obj, int) else id(obj)

    def start(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("0.0.0.0", self.port))
        s.listen(8)
        s.setblocking(False)
        self.lsock = s
        self.lkey = self._key(s)
        self.poller = select.poll()
        self.poller.register(s, select.POLLIN)

    # ---- main loop -------------------------------------------------------
    def run_forever(self, tick=None, poll_ms=20):
        while True:
            self.step(poll_ms)
            if tick:
                try:
                    tick()
                except Exception as e:
                    print("tick error:", e)

    def step(self, poll_ms=20):
        for ev in self.poller.poll(poll_ms):
            key = self._event_key(ev[0])
            flags = ev[1]
            if key == self.lkey:
                self._accept_all()
                continue
            c = self.conns.get(key)
            if c is None:
                continue
            try:
                if flags & select.POLLIN:
                    self._on_readable(c)
                if c.sock is not None and c.wbuf is not None \
                        and flags & select.POLLOUT:
                    self._on_writable(c)
                if c.sock is not None and flags & POLL_ERR:
                    self._close(c)   # peer reset / hung up
            except Exception as e:   # one bad client must never stop the server
                print("conn error %s: %r" % (c.ip, e))
                self._close(c)
        self._expire_idle()

    # ---- events ------------------------------------------------------------
    def _accept_all(self):
        while True:
            try:
                sock, addr = self.lsock.accept()
            except OSError as e:
                if e.args[0] in RETRY:
                    return           # no more pending connections
                print("accept error:", e)
                return
            if len(self.conns) >= self.max_conns:
                sock.close()         # full: refuse instead of queueing forever
                continue
            sock.setblocking(False)
            c = Conn(sock, addr[0], ticks_ms())
            self.conns[self._key(sock)] = c
            self.poller.register(sock, select.POLLIN)

    def _on_readable(self, c):
        if c.wbuf is not None:
            return                   # already answering; ignore extra bytes
        try:
            data = c.sock.recv(1024)
        except OSError as e:
            if e.args[0] in RETRY:
                return
            raise
        if not data:                 # client closed the connection early
            self._close(c)
            return
        c.last = ticks_ms()
        c.rbuf += data
        try:
            req = httpproto.parse(c.rbuf)
        except httpproto.BadRequest:
            self._reply(c, self.handler(None, c.ip))
            return
        if req is None:
            if len(c.rbuf) > self.max_request:
                self._reply(c, self.handler(None, c.ip))
            return                   # wait for the rest of the request
        try:
            out = self.handler(req, c.ip)
        except Exception as e:
            print("handler error:", repr(e))
            out = httpproto.response(500, '{"error": "internal error"}')
        self._reply(c, out)

    def _reply(self, c, data):
        c.wbuf = memoryview(data)
        c.wpos = 0
        self.poller.modify(c.sock, select.POLLOUT)
        self._on_writable(c)         # usually the whole reply fits right away

    def _on_writable(self, c):
        while c.wpos < len(c.wbuf):
            try:
                n = c.sock.send(c.wbuf[c.wpos:c.wpos + 1460])
            except OSError as e:
                if e.args[0] in RETRY:
                    return           # socket buffer full: wait for POLLOUT
                raise
            if not n:
                return
            c.wpos += n
            c.last = ticks_ms()
        self._close(c)               # reply complete

    def _expire_idle(self):
        now = ticks_ms()
        for c in list(self.conns.values()):
            if ticks_diff(now, c.last) > self.timeout_ms:
                self._close(c)

    def _close(self, c):
        if c.sock is None:
            return
        key = self._key(c.sock)
        try:
            self.poller.unregister(c.sock)
        except Exception:
            pass
        try:
            c.sock.close()
        except Exception:
            pass
        c.sock = None
        self.conns.pop(key, None)
