"""Expose only the self-test page to this computer. No microphone or admin access."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class _Page(BaseHTTPRequestHandler):
    def do_GET(self):
        if (self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}"
                or self.path not in {"/", "/microphone-check.html"}):
            self.send_error(404)
            return

        page = self.server.page
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(page)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Permissions-Policy", "camera=(), microphone=(self), display-capture=()")
        self.end_headers()
        self.wfile.write(page)

    def log_message(self, *args):
        pass


def local_server():
    page = Path(__file__).with_name("microphone-check.html").read_bytes()
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Page)
    server.page = page
    return server


if __name__ == "__main__":
    with local_server() as listener:
        print(f"Open http://127.0.0.1:{listener.server_port}/ in Edge or Chrome.")
        print("After testing, close the page and press Ctrl+C here.")
        try:
            listener.serve_forever()
        except KeyboardInterrupt:
            pass
