# Node.js olmadan çalışan yerel sunucu + CORS proxy (yalnızca Python standart kütüphanesi)
# Çalıştırma:  python server.py   (veya BASLAT.bat dosyasına çift tıklayın)
import http.server
import os
import socket
import urllib.request
import urllib.error

PORT = int(os.environ.get("PORT", "8080"))
ROOT = os.path.dirname(os.path.abspath(__file__))
TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".webmanifest": "application/manifest+json",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".json": "application/json",
    ".md": "text/plain; charset=utf-8",
}


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path
        idx = path.find("/hk/")
        if idx >= 0:
            target = "https://www.hakikat.com/" + path[idx + 4:]
            req = urllib.request.Request(
                target,
                headers={"User-Agent": "Mozilla/5.0 (Linux; Android 13) HakikatOkuyucu", "Accept": "text/html"},
            )
            try:
                with urllib.request.urlopen(req, timeout=25) as r:
                    data = r.read()
                    ct = r.headers.get("Content-Type", "text/html; charset=utf-8")
                    self.send_response(r.status)
                    self.send_header("Content-Type", ct)
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
            except urllib.error.HTTPError as e:
                self.send_response(e.code)
                self.end_headers()
                self.wfile.write(e.read())
            except Exception as e:
                msg = f"Proxy hatasi: {e}".encode("utf-8")
                self.send_response(502)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.end_headers()
                self.wfile.write(msg)
            return

        rel = urllib.request.unquote(path.split("?", 1)[0]).lstrip("/") or "index.html"
        full = os.path.normpath(os.path.join(ROOT, rel))
        if not full.startswith(ROOT) or not os.path.isfile(full):
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"404")
            return
        with open(full, "rb") as f:
            data = f.read()
        ext = os.path.splitext(full)[1].lower()
        self.send_response(200)
        self.send_header("Content-Type", TYPES.get(ext, "application/octet-stream"))
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        pass


def local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


if __name__ == "__main__":
    srv = http.server.ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    ip = local_ip()
    print(f"Hakikat Okuyucu hazir!")
    print(f"  Bilgisayarda : http://localhost:{PORT}")
    print(f"  Telefonda    : http://{ip}:{PORT}  (ayni Wi-Fi)")
    print("Kapatmak icin Ctrl+C basin.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
