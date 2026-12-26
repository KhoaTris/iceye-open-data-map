from __future__ import annotations

import argparse
import functools
import http.server
import json
from pathlib import Path


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="openmap", description="Searchable map of the ICEYE open radar archive")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("update", help="read the catalogue and refresh docs/data/scenes.json")
    p.add_argument("--target", type=Path, default=Path("docs/data/scenes.json"))
    p = sub.add_parser("serve", help="open the page on this computer")
    p.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    if args.command == "update":
        from . import build

        print(json.dumps(build.build(args.target), indent=1))
    else:
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory="docs")
        print(f"http://localhost:{args.port}  (Ctrl+C to stop)")
        with http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
