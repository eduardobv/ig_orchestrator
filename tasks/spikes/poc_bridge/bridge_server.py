"""POC desechable del puente GUI<->Tampermonkey. Aislado: no importa ig_orchestrator.
Uso: python bridge_server.py [puerto]   (loopback, token fijo de prueba)
GET /job -> job de ejemplo; POST /result -> imprime y guarda el JSON recibido."""
import json, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
TOKEN = "poc-token"
JOB = {"schema": "ig-scan-job/1", "job_id": "poc", "accounts": [
    {"username": "murbovision", "owner_id": "11205704550", "cutoff_media_id": "4043975787280418812"}]}
class H(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.end_headers(); self.wfile.write(b)
    def do_OPTIONS(self): self._send(204, {})
    def do_GET(self):
        print("GET", self.path, "origin=", self.headers.get("Origin"), flush=True)
        if self.headers.get("X-Token") != TOKEN and "t=" + TOKEN not in self.path:
            return self._send(401, {"error": "token"})
        self._send(200, JOB)
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0)); body = self.rfile.read(n)
        print("POST", self.path, n, "bytes origin=", self.headers.get("Origin"), flush=True)
        print(body[:500], flush=True); self._send(200, {"ok": True})
    def log_message(self, *a): pass
ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1]) if len(sys.argv) > 1 else 8765), H).serve_forever()
