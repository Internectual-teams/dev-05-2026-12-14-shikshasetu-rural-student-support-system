"""PY-0002-W4-04: Optimize Data Pipeline Performance and Write Test Suite."""

import sys

from shiksha_setu.cli import main as cli_main


def main() -> int:
    """Entry point delegating to the ShikshaSetu CLI."""
    return cli_main()


if __name__ == "__main__":
    sys.exit(main())
