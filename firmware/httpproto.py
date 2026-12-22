# httpproto.py - the small part of HTTP/1.1 we need: parse one request,
# build one response. Every connection carries exactly one request
# ("Connection: close"), which keeps the server simple and predictable.

REASONS = {
    200: "OK",
    400: "Bad Request",
    403: "Forbidden",
    404: "Not Found",
    413: "Payload Too Large",
    500: "Internal Server Error",
}


class Request:
    def __init__(self, method, path, headers, body):
        self.method = method
        self.path = path
        self.headers = headers
        self.body = body


class BadRequest(Exception):
    pass


def parse(buf):
    """Parse bytes received so far.

    Returns None while the request is still incomplete, a Request when it is
    complete, and raises BadRequest when it can never become valid.
    """
    end = buf.find(b"\r\n\r\n")
    sep = 4
    if end < 0:
        end = buf.find(b"\n\n")      # tolerate bare newlines (typed in nc)
        sep = 2
        if end < 0:
            return None
    try:
        head = buf[:end].decode("utf-8")
    except Exception:
        raise BadRequest("header is not text")
    lines = head.replace("\r", "").split("\n")
    parts = lines[0].split(" ")
    if len(parts) < 2 or not parts[1].startswith("/"):
        raise BadRequest("bad request line")
    method = parts[0].upper()
    path = parts[1].split("?")[0]

    headers = {}
    for line in lines[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            headers[k.strip().lower()] = v.strip()

    try:
        length = int(headers.get("content-length", "0") or "0")
    except ValueError:
        raise BadRequest("bad Content-Length")
    if length < 0:
        raise BadRequest("bad Content-Length")

    start = end + sep
    if len(buf) - start < length:
        return None                  # body not fully received yet
    return Request(method, path, headers, buf[start:start + length])


def response(status, body, content_type="application/json"):
    if isinstance(body, str):
        body = body.encode("utf-8")
    head = ("HTTP/1.1 %d %s\r\n"
            "Content-Type: %s\r\n"
            "Content-Length: %d\r\n"
            "Cache-Control: no-store\r\n"
            "Connection: close\r\n"
            "\r\n") % (status, REASONS.get(status, "Unknown"),
                       content_type, len(body))
    return head.encode("utf-8") + body
