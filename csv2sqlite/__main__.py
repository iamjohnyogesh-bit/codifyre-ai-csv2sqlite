"""Allow `python -m csv2sqlite`."""

from .cli import main

if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
