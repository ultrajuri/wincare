"""Command-line entry point for the local WinCare application."""

import sys

from .web_server import run_web_app, self_test


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args[:1] == ["--self-test"]:
        return self_test()
    run_web_app()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
