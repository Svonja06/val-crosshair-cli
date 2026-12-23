"""Command-line interface for val-crosshair."""

from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="val-crosshair")
    parser.add_argument("--version", action="version", version="val-crosshair 0.1.0")
    parser.parse_args(argv)
    print("val-crosshair: implementation in progress", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
