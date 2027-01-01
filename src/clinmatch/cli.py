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
    pl = sub.add_parser("plain", help="eligibility criteria in plain words (rules, plus a local model if running)")
    pl.add_argument("eligibility", type=Path)
    pl.add_argument("--model", help="Ollama model, e.g. qwen2.5:7b (kept only if numbers and 'not's survive)")
    pl.add_argument("--output", type=Path, default=Path("reports/plain_eligibility.md"))
    m = sub.add_parser("match", help="match a clinic's patients to several trials, every decision explained")
    m.add_argument("--patients", type=Path, help="patients CSV (or use --carepath)")
    m.add_argument("--carepath", type=Path, help="an EHR/Synthea CSV export or FHIR folder, read by CarePath")
    m.add_argument("--carepath-format", choices=("csv", "fhir"), default="csv")
    m.add_argument("--trials", type=Path, required=True)
    m.add_argument("--max-km", type=float, help="flag candidates whose nearest site is further than this")
    m.add_argument("--lang", default="en", choices=("en", "ur-roman"))
    m.add_argument("--user", default="coordinator")
    m.add_argument("--salt", help="write a masked summary for sharing")
    m.add_argument("--out", type=Path, default=Path("reports/match"))
    args = parser.parse_args(argv)
    if args.command == "match":
        return _match(args)
    if args.command == "plain":
        from . import plain as P
        rows = P.simplify(P.split(args.eligibility.read_text(encoding="utf-8")),
                          P.ollama(args.model) if args.model else None)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(P.markdown(rows), encoding="utf-8")
        print(f"{len(rows)} criteria, {sum(r['by'] == 'local model' for r in rows)} by the local model; {args.output}")
        return 0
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


def _match(a) -> int:
    from . import match as M

    if a.carepath:
        from . import carepath_link
        patients = carepath_link.read(a.carepath, a.carepath_format)
    elif a.patients:
        patients = M.read_patients(a.patients)
    else:
        raise SystemExit("give --patients CSV or --carepath folder")
    trials = M.read_trials(a.trials)
    res = M.match_all(patients, trials, a.max_km)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "matches.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    M.to_excel(res, a.out / "matches.xlsx")
    (a.out / "dashboard.html").write_text(M.dashboard(res, trials), encoding="utf-8")
    by_id = {t.id: t for t in trials}
    lines = ["# Prescreening summary", ""]
    for t in trials:
        f = M.funnel(res, t.id)
        lines += [f"## {t.id}: {t.title}", "", f"{f['screened']} screened, {f['possible']} possible "
                  f"({f['need_person']} need a person to check), {f['not_eligible']} not eligible.", ""]
        ex = M.top_excluders(res, t.id)
        if ex:
            lines += ["Criteria that ruled most people out:", ""] + [f"- {c} ({n})" for c, n in ex] + [""]
        eq = M.equity(res, patients, t.id, "area")
        if eq:
            lines += ["Possible share by area:", ""] + [f"- {e['group']}: {e['possible_share']}" for e in eq] + [""]
        (a.out / f"invite_{t.id}.txt").write_text(M.patient_text(t, a.lang), encoding="utf-8")
    (a.out / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    sheets = a.out / "doctor"
    sheets.mkdir(exist_ok=True)
    for m in res:
        if m["verdict"] != "not eligible":
            (sheets / f"{m['patient']}_{m['trial']}.md").write_text(M.doctor_summary(m, by_id[m["trial"]]),
                                                                     encoding="utf-8")
    if a.salt:
        masked = [{**{k: v for k, v in m.items() if k != "details"}, "patient": M.mask_id(m["patient"], a.salt)}
                  for m in res]
        (a.out / "matches_masked.json").write_text(json.dumps(masked, indent=1), encoding="utf-8")
    M.audit(a.out / "audit.jsonl", a.user, res)
    n = sum(m["verdict"] != "not eligible" for m in res)
    print(f"{len(res)} patient-trial pairs, {n} possible; written to {a.out} (every candidate goes to a person)")
    return 0


if __name__ == "__main__":
    main()
