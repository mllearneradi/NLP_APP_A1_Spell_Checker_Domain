"""Optional offline demo UI. The original domain_spell module/API is unchanged."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import csv
import json
import os
import threading
import webbrowser
import argparse
from domain_spell import correct_text

ROOT = Path(__file__).resolve().parent
FILE_ROUTES = {
    "/": ("web/index.html", "text/html; charset=utf-8"),
    "/style.css": ("web/style.css", "text/css; charset=utf-8"),
    "/app.js": ("web/app.js", "application/javascript; charset=utf-8"),
    "/download/metrics.csv": ("results/metrics.csv", "text/csv; charset=utf-8"),
    "/download/predictions.csv": ("results/predictions.csv", "text/csv; charset=utf-8"),
    "/download/heldout.json": ("datasets/heldout.json", "application/json; charset=utf-8"),
    "/download/report.md": ("TASK_B_SPELLING_REPORT.md", "text/markdown; charset=utf-8"),
}
LOCK = threading.Lock()

class Handler(BaseHTTPRequestHandler):
    def send_data(self, status, mime, body, filename=None):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        if filename:
            self.send_header("Content-Disposition", 'attachment; filename="'+filename+'"')
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, data, status=200):
        self.send_data(status, "application/json; charset=utf-8", json.dumps(data, ensure_ascii=False).encode("utf-8"))

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/evaluation":
            with LOCK:
                with (ROOT/"results/predictions.csv").open(encoding="utf-8", newline="") as f:
                    predictions = list(csv.DictReader(f))
                metrics = json.loads((ROOT/"results/metrics.json").read_text(encoding="utf-8"))
                dataset = json.loads((ROOT/"datasets/heldout.json").read_text(encoding="utf-8"))
            self.send_json({"metrics": metrics, "predictions": predictions, "dataset": dataset})
            return
        route = FILE_ROUTES.get(path)
        if route:
            file = ROOT/route[0]
            with LOCK:
                body = file.read_bytes()
            self.send_data(200, route[1], body, file.name if path.startswith("/download/") else None)
        else:
            self.send_json({"error":"Not found"}, 404)

    def do_POST(self):
        if self.path != "/api/check":
            return self.send_json({"error":"Not found"}, 404)
        if self.headers.get("Content-Type","").split(";")[0].strip() != "application/json":
            return self.send_json({"error":"Expected JSON request"}, 415)
        try:
            length = int(self.headers.get("Content-Length","0"))
            if not 0 < length <= 100000:
                raise ValueError("Request is too large or empty")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data,dict):
                raise ValueError("Request must contain a JSON object")
            text = data.get("text","")
            if not isinstance(text,str) or not text.strip() or len(text)>10000:
                raise ValueError("Enter 1–10000 characters")
            result = correct_text(text, data.get("domain","auto"), data.get("strategy","adaptive"), float(data.get("threshold",0.7)))
            self.send_json(result)
        except (TypeError, ValueError, UnicodeError) as exc:
            self.send_json({"error":str(exc)}, 400)

def main():
    p=argparse.ArgumentParser(description="Run the Group 62 local browser demo.")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--no-browser", action="store_true")
    args=p.parse_args()
    os.chdir(ROOT)
    try:
        server=ThreadingHTTPServer(("127.0.0.1",args.port),Handler)
    except OSError:
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    url=f"http://127.0.0.1:{server.server_port}/"
    print(f"Local demo: {url}", flush=True)
    print("Keep this window open. Press Ctrl+C to stop.", flush=True)
    if not args.no_browser:
        threading.Timer(.6,lambda:webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

if __name__=="__main__":
    main()
