from __future__ import annotations

from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os
import posixpath
import urllib.parse


DIST_DIR = Path(__file__).resolve().parent / "dist"
HOST = "127.0.0.1"
PORT = 5173


class SpaHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DIST_DIR), **kwargs)

    def translate_path(self, path: str) -> str:
        path = path.split("?", 1)[0]
        path = path.split("#", 1)[0]
        trailing_slash = path.rstrip().endswith("/")
        path = posixpath.normpath(urllib.parse.unquote(path))
        words = [word for word in path.split("/") if word]

        candidate = DIST_DIR
        for word in words:
            _, word = os.path.splitdrive(word)
            _, word = os.path.split(word)
            if word in (os.curdir, os.pardir):
                continue
            candidate = candidate / word

        if candidate.exists():
            if candidate.is_dir():
                index = candidate / "index.html"
                if index.exists():
                    return str(index)
            return str(candidate)

        if trailing_slash:
            index = candidate / "index.html"
            if index.exists():
                return str(index)

        return str(DIST_DIR / "index.html")


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), SpaHandler)
    print(f"Serving SPA on http://{HOST}:{PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
