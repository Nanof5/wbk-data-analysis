"""Smoke test of the IO-Link Monitor on Windows with a simulated master (no hardware needed).

    python .github/windows_test.py script bat exe
"""
import http.client
import json
import os
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer

FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "IO-Link Monitor")
MASTER = "127.0.0.2"  # the monitor always uses port 80
COMMANDS = {
    "script": [sys.executable, "-u", "iolink_monitor.py"],
    "bat": ["cmd", "/c", "Start_Windows.bat"],
    "exe": [os.path.join(FOLDER, "IO-Link-Monitor.exe")],
}


class Master(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if req["adr"] == "/getdatamulti":
            data = {p: self.value(p) for p in req["data"]["datatosend"]}
        else:
            data = {"value": "Simulated sensor"}
        body = json.dumps({"code": 200, "cid": 1, "data": data}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    @staticmethod
    def value(path):
        if path.endswith("/pdin"):
            return {"code": 200, "data": "40000000"}  # raw value 16384 = about 3 mm
        if path.endswith("/mode"):
            return {"code": 200, "data": 3}
        if path.endswith("/status"):
            return {"code": 200, "data": 2}
        return {"code": 200, "data": "SIM"}


def get(port, path):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        c.request("GET", path)
        r = c.getresponse()
        return r.status, r.read()
    finally:
        c.close()


def post(port, path, obj):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        c.request("POST", path, json.dumps(obj), {"Content-Type": "application/json"})
        return json.loads(c.getresponse().read())
    finally:
        c.close()


def wait_ready(port, seconds=60):
    end = time.time() + seconds
    while time.time() < end:
        try:
            if json.loads(get(port, "/api/daten")[1])["master_ok"]:
                return
        except (OSError, ValueError, KeyError, http.client.HTTPException):
            pass
        time.sleep(0.3)
    raise AssertionError(f"monitor does not answer on port {port} with a connected master")


def is_free(port):
    with socket.socket() as s:
        s.settimeout(3)
        return s.connect_ex(("127.0.0.1", port)) != 0


def start(name, *extra):
    return subprocess.Popen(COMMANDS[name] + ["--master", MASTER, "--intervall", "0.06", "--kein-browser", *extra],
                            cwd=FOLDER, stdin=subprocess.DEVNULL)


def stop(port, proc):
    assert post(port, "/api/beenden", {})["ok"]
    assert proc.wait(20) == 0, f"exit code {proc.returncode}"


def test(name):
    print(f"=== {name}", flush=True)
    p = start(name)
    try:
        wait_ready(8080)
        assert b"IO-Link" in get(8080, "/")[1]
        time.sleep(4)
        d = json.loads(get(8080, "/api/daten")[1])
        rows = d["neu"]
        steps = [round((b[0] - a[0]) * 1000) for a, b in zip(rows, rows[1:])]
        print(f"rate {d['rate_ist']}/s, {len(rows)} values, time steps min/max {min(steps)}/{max(steps)} ms")
        assert len(rows) > 20 and rows[-1][1] == 16384 and min(steps) > 0
        assert abs(rows[-1][0] - time.time()) < 2, "time stamps differ from the system clock"
        csv = get(8080, "/export.csv")[1]
        assert csv.startswith(b"\xef\xbb\xbfzeitstempel;") and b"40000000" in csv
        v = json.loads(get(8080, "/api/verbindung")[1])
        assert v["os"] == "win32" and v["verbindung"]["verbunden"], v
        print("link-local addresses:", v["pc_linklocal"])
        print("search:", post(8080, "/api/verbindung/suchen", {}))
        # second start must not create a second monitor
        second = start(name)
        second.wait(40)
        assert is_free(8081), "a second monitor was started"
        assert json.loads(get(8080, "/api/daten")[1])["master_ok"]
        print(f"second start: exit code {second.returncode}")
        stop(8080, p)
    finally:
        if p.poll() is None:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)])
    # port 8080 used by another program -> next port
    other = HTTPServer(("127.0.0.1", 8080), BaseHTTPRequestHandler)
    threading.Thread(target=other.serve_forever, daemon=True).start()
    p = start(name)
    try:
        wait_ready(8081)
        stop(8081, p)
        print("port in use: switched to 8081")
    finally:
        other.shutdown()
        other.server_close()
        if p.poll() is None:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)])
    print(f"{name}: OK", flush=True)


if __name__ == "__main__":
    master = ThreadingHTTPServer((MASTER, 80), Master)
    master.daemon_threads = True
    threading.Thread(target=master.serve_forever, daemon=True).start()
    for n in sys.argv[1:]:
        test(n)
