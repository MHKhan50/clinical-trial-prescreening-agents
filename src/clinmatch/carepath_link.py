"""ClinMatch reads patients with CarePath's readers, so the clinic's care-gap list and trial pre-screening see
exactly the same record: one reader, tested once, for Synthea/EHR CSV exports and HL7 FHIR R4 bundles.

    pip install -e ../carepath-clinic-coordination
    clinmatch match --carepath exports/csv --trials trials.csv
    clinmatch match --carepath exports/fhir --carepath-format fhir --trials trials.csv

Conditions active on the reference date and the latest value of each lab (within two years) are used. Labs are
mapped from LOINC: HbA1c 4548-4 (%), eGFR 33914-3/62238-1/98979-8, BMI 39156-5, blood pressure 8480-6/8462-4,
ALT 1742-6, potassium 2823-3/6298-4, haemoglobin 718-7, LVEF 10230-1.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from .match import Patient, condition_names

LOINC = {"4548-4": ("hba1c", "%"), "33914-3": ("egfr", "mL/min/1.73m2"), "62238-1": ("egfr", "mL/min/1.73m2"),
         "98979-8": ("egfr", "mL/min/1.73m2"), "39156-5": ("bmi", "kg/m2"), "8480-6": ("sbp", "mmHg"),
         "8462-4": ("dbp", "mmHg"), "1742-6": ("alt", "U/L"), "2823-3": ("potassium", "mmol/L"),
         "6298-4": ("potassium", "mmol/L"), "718-7": ("hemoglobin", "g/dL"), "10230-1": ("lvef", "%")}


def from_record(pid: str, rec, ref: date | None = None, lab_days: int = 730) -> Patient:
    ref = ref or datetime.now(timezone.utc).date()
    age = (ref - rec.birth).days / 365.25 if rec.birth else None
    active = [c for c, s, e in rec.conditions if s is not None and s <= ref and (e is None or e > ref)]
    p = Patient(pid, round(age, 1) if age is not None else None, conditions=condition_names(active))
    for code, rows in rec.observations.items():
        if code not in LOINC:
            continue
        name, unit = LOINC[code]
        recent = [(d, v) for d, v in rows if v is not None and d and ref - timedelta(days=lab_days) <= d <= ref]
        if recent:
            d, v = max(recent)
            if name not in p.labs or d > p.labs[name][2]:
                p.labs[name] = (float(v), unit, d)
    p.labs = {k: (v, u) for k, (v, u, _) in p.labs.items()}
    return p


def read(folder, fmt: str = "csv", ref: date | None = None) -> list[Patient]:
    try:
        from carepath import readers
    except ImportError as e:
        raise SystemExit("CarePath is not installed: pip install -e path/to/carepath-clinic-coordination") from e
    recs = readers.read_fhir(folder) if fmt == "fhir" else readers.read_csv(folder)
    return [from_record(pid, r, ref) for pid, r in sorted(recs.items()) if r.death is None]
