"""A local stand-in for GitHub Pages, for the browser test and for a look at the built site.

    python3 app/tools/serve_site.py [--root dist] [--port 8765]

It behaves like GitHub Pages for a project site: the folder is served under the site's base
address (read from ``version.json``), a missing path gets ``404.html`` with status 404, and no
address is rewritten to ``index.html``. Standard library only.
"""

from __future__ import annotations

import argparse
import http.server
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TYPES = {
    ".html": "text/html; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".zip": "application/zip",
}


def handler(root: Path, base: str, verbose: bool):
    root = root.resolve()

    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):  # noqa: A002
            if verbose:
                sys.stderr.write(f"{self.command} {fmt % args}\n")

        def _find(self):
            """(status, file or None, redirect or None) for the requested path."""
            path = self.path.split("?", 1)[0].split("#", 1)[0]
            if path == base.rstrip("/") and base != "/":
                return 301, None, base
            if not path.startswith(base):
                return 404, None, None
            target = (root / path[len(base) :]).resolve()
            if target.is_dir():
                target = target / "index.html"
            inside = target == root or root in target.parents
            if inside and target.is_file():
                return 200, target, None
            fallback = root / "404.html"
            return 404, fallback if fallback.is_file() else None, None

        def _answer(self, with_body: bool) -> None:
            status, file, redirect = self._find()
            body = file.read_bytes() if file else b"Not found\n"
            self.send_response(status)
            if redirect:
                self.send_header("Location", redirect)
                body = b""
            content_type = (
                TYPES.get(file.suffix, "application/octet-stream") if file else "text/plain; charset=utf-8"
            )
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "max-age=600")
            self.end_headers()
            if with_body:
                self.wfile.write(body)

        def do_GET(self):  # noqa: N802
            self._answer(True)

        def do_HEAD(self):  # noqa: N802
            self._answer(False)

    return Handler


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=REPO / "dist", help="the built site (default: dist)")
    parser.add_argument("--port", type=int, default=8765, help="0 lets the system choose a free port")
    parser.add_argument("--base", default=None, help="base address (default: the one in version.json)")
    parser.add_argument("--verbose", action="store_true", help="print each request")
    args = parser.parse_args(argv)

    version = args.root / "version.json"
    if not (args.root / "index.html").is_file():
        print(f"{args.root} holds no site: run app/tools/build_site.py first", file=sys.stderr)
        return 1
    base = args.base or (
        json.loads(version.read_text(encoding="utf-8"))["base"] if version.is_file() else "/"
    )
    server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler(args.root, base, args.verbose))
    url = f"http://127.0.0.1:{server.server_address[1]}{base}"
    print(json.dumps({"url": url}), flush=True)  # read by app/tools/e2e.mjs
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
