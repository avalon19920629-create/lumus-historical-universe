"""Command line interface for the L.U.M.U.S. historical universe engine."""

from __future__ import annotations

import argparse
import json

from .reconstruct import get_sp500_members, reconstruct_sp500_history, ensure_processed_data
from .sources import ingest_wikipedia
from .validate import validate_reconstruction, write_engine_report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="lumus-historical-universe")
    sub = parser.add_subparsers(dest="command", required=True)

    build = sub.add_parser("build", help="fetch sources and build processed artifacts")
    build.add_argument("--start", required=True)
    build.add_argument("--end", required=True)

    members = sub.add_parser("members", help="print reconstructed members for a date")
    members.add_argument("--date", required=True)

    sub.add_parser("validate", help="run validation reports")

    args = parser.parse_args(argv)
    if args.command == "build":
        ingest_result = ingest_wikipedia()
        exit_code = 0
        if int(ingest_result.get("change_count", 0)) == 0:
            print("warning: no S&P 500 selected-change events were extracted; build marked failed_quality")
            exit_code = 2
        try:
            reconstruct_sp500_history(args.start, args.end)
        except RuntimeError as exc:
            # Public source access may be unavailable in locked-down environments.
            # Validation/report commands will record the limitation rather than
            # fabricating a constituent universe.
            print(f"warning: {exc}")
            exit_code = max(exit_code, 2)
        validate_reconstruction()
        write_engine_report()
        return exit_code
    if args.command == "members":
        ensure_processed_data()
        print(json.dumps(get_sp500_members(args.date), indent=2))
        return 0
    if args.command == "validate":
        validate_reconstruction()
        write_engine_report()
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
