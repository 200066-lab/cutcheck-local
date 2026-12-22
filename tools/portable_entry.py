"""PyInstaller entry point: double-click opens GUI; arguments run CLI."""
from __future__ import annotations
import sys
from cutcheck.cli import main as cli
from cutcheck.gui import main as gui

if __name__ == "__main__":
    args=sys.argv[1:]
    if args and args[0]=="--worker":
        raise SystemExit(cli(args[1:]))
    raise SystemExit(cli(args) if args else gui())