"""Compatibility import for the local web application launcher."""

from .web_server import run_web_app


def main() -> int:
    run_web_app()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
