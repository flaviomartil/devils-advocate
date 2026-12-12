"""Thin CLI entrypoint for The Devil's Advocate."""

import sys
from devils_advocate.cli import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
