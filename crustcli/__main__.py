import sys

from .main import main

if __name__ == "__main__":
    # Windows would write CRLF, and the bytes would not match committed files.
    sys.stdout.reconfigure(newline="\n")
    raise SystemExit(main())
