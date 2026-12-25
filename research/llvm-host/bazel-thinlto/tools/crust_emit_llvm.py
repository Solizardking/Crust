"""Bazel entry point for the research lowering (crust_llvm.py)."""
import sys

from crust_llvm import main

if __name__ == "__main__":
    sys.exit(main())
