from __future__ import annotations

from .app import create_application, main

__all__ = ["create_application", "main"]


if __name__ == "__main__":
    import sys

    sys.exit(main())
