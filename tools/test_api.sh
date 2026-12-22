#!/usr/bin/env bash
# Runs the same commands the TA uses in the demo. Run from an ALLOWED laptop
# connected to CN-Team22. Expected status codes are printed next to each one.
H=${1:-192.168.4.1}
line() { echo; echo "=== $1   (expect $2)"; }
line "GET /api/status" 200;            curl -i http://$H/api/status
line "POST /api/led on" 200;           curl -i -X POST -H "Content-Type: application/json" -d '{"state":"on"}'  http://$H/api/led
line "POST /api/led off" 200;          curl -i -X POST -H "Content-Type: application/json" -d '{"state":"off"}' http://$H/api/led
line "POST /api/led not JSON" 400;     curl -i -X POST -H "Content-Type: application/json" -d 'hello' http://$H/api/led
line "POST /api/led unknown state" 400; curl -i -X POST -H "Content-Type: application/json" -d '{"state":"blue"}' http://$H/api/led
line "GET /nothing-here" 404;          curl -i http://$H/nothing-here
line "GET /api/clients" 200;           curl -i http://$H/api/clients
echo; echo "=== disconnect test: sends half a request, then drops the connection"
( printf 'GET / '; sleep 1 ) | nc -w 2 $H 80 >/dev/null 2>&1
curl -s -o /dev/null -w "server still answers after disconnect: HTTP %{http_code}\n" http://$H/api/status
