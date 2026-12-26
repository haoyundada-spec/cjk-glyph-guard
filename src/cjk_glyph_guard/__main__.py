"""Allow ``python -m cjk_glyph_guard``."""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
