import argparse
import json
from datetime import date
from pathlib import Path

from .pipeline import run_pipeline


def main(argv=None):
    parser = argparse.ArgumentParser(description="ClinMatch: clinical-trial prescreening and protocol deviations")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo")
    b = sub.add_parser("benchmark")
    b.add_argument("--output", default="reports/benchmark.json")
    d = sub.add_parser("deviations", help="check participant records against the protocol")
    d.add_argument("--eligibility", type=Path, required=True, help="the protocol's eligibility text")
    d.add_argument("--schedule", type=Path, required=True, help='visit lines such as "Visit 2: Day 14 ± 3"')
    d.add_argument("--participants", type=Path, required=True)
    d.add_argument("--min-age", type=float)
    d.add_argument("--max-age", type=float)
    d.add_argument("--version", action="append", default=[], help="VERSION=YYYY-MM-DD effective date; repeat")
    d.add_argument("--today", default=None)
    d.add_argument("--output", type=Path, default=Path("reports/deviations.md"))
    args = parser.parse_args(argv)
    if args.command == "deviations":
        from . import deviation as dv
        rules, unread = dv.read_rules(args.eligibility.read_text(encoding="utf-8"))
        versions = sorted(((v, date.fromisoformat(d)) for v, d in (x.split("=", 1) for x in args.version)),
                          key=lambda t: t[1])
        proto = dv.Protocol(rules, unread, dv.read_visits(args.schedule.read_text(encoding="utf-8")), args.min_age,
                            args.max_age, versions)
        today = date.fromisoformat(args.today) if args.today else date.today()
        found = dv.check(proto, args.participants, today)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(dv.markdown(found, unread), encoding="utf-8")
        print(f"{len(found)} findings; written to {args.output}")
        return 0
    result = run_pipeline()
    if args.command == "demo":
        print(json.dumps(result, indent=2))
    else:
        path = Path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"Exported {result['candidate_evaluations']} evaluations to {path}")
    return 0


if __name__ == "__main__":
    main()
