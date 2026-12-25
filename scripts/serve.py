"""Serve only the published folder on this computer."""

import argparse
import functools
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen

DOCS = Path(__file__).resolve().parents[1] / "docs"
URL = "http://127.0.0.1:8765/"


class Handler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def list_directory(self, path):
        self.send_error(404)


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--open", action="store_true")
    show = args.parse_args().open
    handler = functools.partial(Handler, directory=str(DOCS))
    try:
        server = ThreadingHTTPServer(("127.0.0.1", 8765), handler)
    except OSError:
        with urlopen(URL + "index.html", timeout=2) as response:
            if response.read() != (DOCS / "index.html").read_bytes():
                raise RuntimeError("Порт 8765 уже занят другим приложением")
        if show:
            webbrowser.open(URL)
        print("Атлас уже работает", URL)
    else:
        with server:
            if show:
                webbrowser.open(URL)
            print("Открыть", URL, "Для остановки нажмите Ctrl+C", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
