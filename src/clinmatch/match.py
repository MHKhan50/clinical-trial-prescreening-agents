"""Matching a clinic's patients to several trials at once, with every decision explained.

For each patient and trial, each criterion is "met", "not met" or "unknown" (the record cannot say); lab values are
converted to the units the criterion uses; conditions coded in ICD-10 or SNOMED CT are recognised; the distance to
the nearest site is shown; and every possible candidate goes to a person. Nothing here enrols anyone.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .ctgov import classify, split_criteria
from .deviation import ANALYTES, read_rules

BLUE, YELLOW, GREEN, RED = "#1F5AA6", "#F2B705", "#5BAE5B", "#D62828"

# --------------------------------------------------------------------------- codes and units

CODES = {  # code -> plain condition name used in criteria
    "E11": "type 2 diabetes", "E10": "type 1 diabetes", "I10": "hypertension", "I50": "heart failure",
    "N18": "chronic kidney disease", "J45": "asthma", "J44": "copd", "I21": "myocardial infarction",
    "I63": "stroke", "F32": "depression", "C50": "breast cancer", "E66": "obesity", "K74": "cirrhosis",
    "44054006": "type 2 diabetes", "46635009": "type 1 diabetes", "38341003": "hypertension",
    "59621000": "hypertension", "84114007": "heart failure", "709044004": "chronic kidney disease",
    "195967001": "asthma", "13645005": "copd", "22298006": "myocardial infarction", "230690007": "stroke",
    "35489007": "depression", "254837009": "breast cancer", "414916001": "obesity",
}
SYNONYMS = {"type 2 diabetes": ["t2dm", "type 2 diabetes", "type ii diabetes", "diabetes mellitus type 2"],
            "hypertension": ["hypertension", "high blood pressure"], "heart failure": ["heart failure", "hfref", "hfpef"],
            "chronic kidney disease": ["chronic kidney disease", "ckd"], "copd": ["copd", "chronic obstructive"],
            "myocardial infarction": ["myocardial infarction", "heart attack"], "stroke": ["stroke", "cerebrovascular"],
            "depression": ["depression", "major depressive"], "asthma": ["asthma"], "obesity": ["obesity", "obese"],
            "type 1 diabetes": ["type 1 diabetes", "t1dm"], "breast cancer": ["breast cancer"], "cirrhosis": ["cirrhosis"]}


def condition_names(values: list[str]) -> set[str]:
    out = set()
    for v in values:
        v = v.strip()
        if not v:
            continue
        key = v.split(".")[0].upper() if re.fullmatch(r"[A-Z]\d{2}(\.\d+)?", v, re.IGNORECASE) else v
        out.add(CODES.get(key, CODES.get(v, v.lower())))
    return out


def to_unit(analyte: str, value: float, unit: str, criterion: str) -> float:
    """The value in the unit the criterion seems to use: HbA1c % vs mmol/mol, creatinine µmol/L vs mg/dL."""
    unit, crit = unit.lower().strip(), criterion.lower()
    if analyte == "hba1c":
        wants_mmol = "mmol/mol" in crit
        if unit in ("mmol/mol",) and not wants_mmol:
            return round(value / 10.929 + 2.15, 2)
        if unit in ("%", "") and wants_mmol:
            return round(10.929 * (value - 2.15), 1)
    if analyte == "creatinine":
        if unit in ("umol/l", "µmol/l") and "mg/dl" in crit:
            return round(value / 88.4, 2)
        if unit == "mg/dl" and ("umol" in crit or "µmol" in crit):
            return round(value * 88.4, 1)
    return value


def km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


# --------------------------------------------------------------------------- data


@dataclass
class Patient:
    id: str
    age: float | None = None
    sex: str = ""
    conditions: set = field(default_factory=set)
    labs: dict = field(default_factory=dict)  # analyte -> (value, unit)
    medications: set = field(default_factory=set)
    lat: float | None = None
    lon: float | None = None
    group: dict = field(default_factory=dict)  # ethnicity, area... for equity checks only


@dataclass
class Trial:
    id: str
    title: str
    criteria: str
    min_age: float | None = None
    max_age: float | None = None
    sex: str = "ALL"
    sites: list = field(default_factory=list)  # [(name, lat, lon)]


def read_patients(path: Path) -> list[Patient]:
    """CSV: id, age, sex, conditions (codes or names, ';'), medications (';'), lat, lon, and lab columns such as
    hba1c, hba1c_unit, egfr, bmi, sbp, dbp, alt, potassium, lvef, hemoglobin; any other column (e.g. ethnicity, area)
    is kept for the equity check."""
    out = []
    labs = set(ANALYTES)
    with open(path, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            p = Patient(r["id"].strip(), float(r["age"]) if r.get("age") else None, (r.get("sex") or "").upper()[:1],
                        condition_names((r.get("conditions") or "").split(";")),
                        medications={m.strip().lower() for m in (r.get("medications") or "").split(";") if m.strip()},
                        lat=float(r["lat"]) if r.get("lat") else None, lon=float(r["lon"]) if r.get("lon") else None)
            for k, v in r.items():
                if k in labs and v not in (None, ""):
                    p.labs[k] = (float(v), r.get(f"{k}_unit", "") or "")
                elif k not in labs and not k.endswith("_unit") and k not in (
                        "id", "age", "sex", "conditions", "medications", "lat", "lon", "name"):
                    p.group[k] = v
            out.append(p)
    return out


def read_trials(path: Path) -> list[Trial]:
    """JSON list: {id, title, criteria, min_age, max_age, sex, sites: [[name, lat, lon]]}."""
    return [Trial(t["id"], t.get("title", ""), t["criteria"], t.get("min_age"), t.get("max_age"),
                  t.get("sex", "ALL"), [tuple(s) for s in t.get("sites", [])])
            for t in json.loads(Path(path).read_text(encoding="utf-8"))]


# --------------------------------------------------------------------------- matching

TRAIL = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|[a-zµ/²0-9.]+)?\s*(or above|or more|or higher|and above|or greater|"
                   r"or below|or less|or lower|and below)", re.IGNORECASE)


def _trailing_rule(text: str):
    """'BMI 25 kg/m2 or above' style thresholds, which put the comparison after the number."""
    low = text.lower()
    hit = [a for a, rx in ANALYTES.items() if re.search(rx, low)]
    m = TRAIL.search(text)
    if not hit or not m:
        return None
    v, word = float(m.group(1)), m.group(2).lower()
    return hit[0], (v, None) if ("above" in word or "more" in word or "higher" in word or "greater" in word) \
        else (None, v)


NEG = re.compile(r"\b(no|without|absence of|not have|never)\b", re.IGNORECASE)


def judge(p: Patient, kind: str, text: str) -> tuple[str, str]:
    """One criterion for one patient: (met | not met | unknown, why)."""
    low = text.lower()
    rules, _ = read_rules(f"{'Exclusion' if kind.lower().startswith('ex') else 'Inclusion'} Criteria:\n- {text}")
    tr = None if rules else _trailing_rule(text)
    if tr:
        analyte, (lo, hi) = tr
        if analyte not in p.labs:
            return "unknown", f"no {analyte} in the record"
        v, unit = p.labs[analyte]
        v = to_unit(analyte, v, unit, text)
        inside = (lo is None or v >= lo) and (hi is None or v <= hi)
        ok = inside if kind.lower().startswith("in") else not inside
        return ("met" if ok else "not met"), f"{analyte} {v}"
    if rules:
        r = rules[0]
        if r.analyte not in p.labs:
            return "unknown", f"no {r.analyte} in the record"
        v, unit = p.labs[r.analyte]
        v = to_unit(r.analyte, v, unit, text)
        inside = r.inside(v)
        ok = inside if kind.lower().startswith("in") else not inside
        return ("met" if ok else "not met"), f"{r.analyte} {v}"
    # a named condition
    for name, words in SYNONYMS.items():
        if any(w in low for w in words):
            has = name in p.conditions
            negated = bool(NEG.search(low.split(words[0])[0][-40:])) if words[0] in low else False
            want = not negated
            if kind.lower().startswith("ex"):
                want = not want
            if not p.conditions:
                return "unknown", "no conditions recorded"
            return ("met" if has == want else "not met"), f"{name}: {'yes' if has else 'no'}"
    cat = classify(text)
    return "unknown", f"needs a person ({cat.replace('_', ' ')})"


def match(p: Patient, t: Trial) -> dict:
    rows = []
    if p.age is not None and t.min_age is not None and p.age < t.min_age:
        rows.append(("demographic", "not met", f"age {p.age} under {t.min_age}"))
    if p.age is not None and t.max_age is not None and p.age > t.max_age:
        rows.append(("demographic", "not met", f"age {p.age} over {t.max_age}"))
    if t.sex not in ("ALL", "", None) and p.sex and p.sex != t.sex[:1].upper():
        rows.append(("demographic", "not met", f"trial is for {t.sex}"))
    for kind, text in split_criteria(t.criteria):
        status, why = judge(p, kind, text)
        rows.append((text, status, why))
    c = Counter(s for _, s, _ in rows)
    dist = None
    if p.lat is not None and t.sites:
        dist = min(km(p.lat, p.lon, s[1], s[2]) for s in t.sites)
    verdict = "not eligible" if c["not met"] else ("possible: check with a person" if c["unknown"] else "possible")
    return {"patient": p.id, "trial": t.id, "met": c["met"], "not_met": c["not met"], "unknown": c["unknown"],
            "score": round(c["met"] / max(1, c["met"] + c["unknown"]), 2) if not c["not met"] else 0.0,
            "verdict": verdict, "nearest_site_km": round(dist, 1) if dist is not None else None,
            "details": [{"criterion": x, "status": s, "why": w} for x, s, w in rows]}


def match_all(patients: list[Patient], trials: list[Trial], max_km: float | None = None) -> list[dict]:
    out = [match(p, t) for p in patients for t in trials]
    if max_km is not None:
        for m in out:
            if m["nearest_site_km"] is not None and m["nearest_site_km"] > max_km and m["verdict"] != "not eligible":
                m["verdict"] += f" (site {m['nearest_site_km']} km away)"
    return sorted(out, key=lambda m: (m["verdict"] == "not eligible", -m["score"], m["unknown"]))


# --------------------------------------------------------------------------- reports


def funnel(results: list[dict], trial: str) -> dict:
    r = [m for m in results if m["trial"] == trial]
    return {"screened": len(r), "possible": sum(m["verdict"] != "not eligible" for m in r),
            "need_person": sum(m["verdict"].startswith("possible: check") for m in r),
            "not_eligible": sum(m["verdict"] == "not eligible" for m in r)}


def top_excluders(results: list[dict], trial: str, n: int = 5) -> list[tuple[str, int]]:
    c = Counter(d["criterion"] for m in results if m["trial"] == trial for d in m["details"] if d["status"] == "not met")
    return c.most_common(n)


def equity(results: list[dict], patients: list[Patient], trial: str, by: str, min_n: int = 5) -> list[dict]:
    """Share judged possible per group; small groups hidden. A big gap means the criteria or the data shut a group out."""
    grp = {p.id: p.group.get(by, "unknown") for p in patients}
    g = defaultdict(list)
    for m in results:
        if m["trial"] == trial:
            g[grp.get(m["patient"], "unknown")].append(m["verdict"] != "not eligible")
    return sorted([{"group": k, "patients": len(v), "possible_share": round(sum(v) / len(v), 3)}
                   for k, v in g.items() if len(v) >= min_n], key=lambda x: x["possible_share"])


def doctor_summary(m: dict, t: Trial) -> str:
    lines = [f"# {t.id}: {t.title}", "", f"Patient {m['patient']}: **{m['verdict']}** ({m['met']} met, {m['not_met']} "
             f"not met, {m['unknown']} unknown" + (f"; nearest site {m['nearest_site_km']} km" if
                                                   m["nearest_site_km"] is not None else "") + ").", ""]
    for status in ("not met", "unknown", "met"):
        items = [d for d in m["details"] if d["status"] == status]
        if items:
            lines += [f"## {status.capitalize()}", ""] + [f"- {d['criterion']} — {d['why']}" for d in items] + [""]
    lines.append("Prescreening only: the investigator confirms eligibility and consent is taken by the study team.")
    return "\n".join(lines) + "\n"


PATIENT_TEXT = {
    "en": "A research study called \"{title}\" may be suitable for you. Taking part is your choice, and saying no will "
          "not change your care. If you would like to hear more, the study team can explain what it involves.",
    "ur-roman": "\"{title}\" naam ki ek tehqeeqi study shayad aap ke liye munasib ho. Is mein hissa lena aap ki marzi "
                "hai, aur inkaar se aap ke ilaj par koi asar nahi parega. Agar aap tafseel sunna chahein to study team "
                "samjha sakti hai.",
}


def patient_text(t: Trial, lang: str = "en") -> str:
    return PATIENT_TEXT.get(lang, PATIENT_TEXT["en"]).format(title=t.title or t.id)


def mask_id(pid: str, salt: str) -> str:
    return hashlib.sha256((salt + pid).encode()).hexdigest()[:12]


def audit(path: Path, user: str, results: list[dict]) -> None:
    prev = "0" * 64
    p = Path(path)
    if p.exists() and p.read_text().strip():
        prev = json.loads(p.read_text().splitlines()[-1])["hash"]
    with open(p, "a", encoding="utf-8") as f:
        for m in results:
            body = {"at": datetime.now().isoformat(timespec="seconds"), "user": user, "patient": m["patient"],
                    "trial": m["trial"], "verdict": m["verdict"], "prev": prev}
            body["hash"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
            prev = body["hash"]
            f.write(json.dumps(body) + "\n")


def to_excel(results: list[dict], path: Path) -> None:
    import pandas as pd

    flat = [{k: v for k, v in m.items() if k != "details"} for m in results]
    detail = [{"patient": m["patient"], "trial": m["trial"], **d} for m in results for d in m["details"]]
    with pd.ExcelWriter(path) as w:
        pd.DataFrame(flat).to_excel(w, sheet_name="summary", index=False)
        pd.DataFrame(detail).to_excel(w, sheet_name="criteria", index=False)


def dashboard(results: list[dict], trials: list[Trial]) -> str:
    rows = []
    for t in trials:
        f = funnel(results, t.id)
        tot = max(f["screened"], 1)
        w1, w2 = 420 * (f["possible"] - f["need_person"]) / tot, 420 * f["need_person"] / tot
        rows.append(f"<tr><td>{t.id}</td><td><svg width='440' height='18'><rect width='{w1:.0f}' height='18' "
                    f"fill='{GREEN}'/><rect x='{w1:.0f}' width='{w2:.0f}' height='18' fill='{YELLOW}'/></svg></td>"
                    f"<td>{f['possible']} of {f['screened']}</td></tr>")
    return ("<!DOCTYPE html><html><head><meta charset='utf-8'><title>Trial prescreening</title></head><body style='"
            "font-family:system-ui,sans-serif;max-width:760px;margin:2rem auto'><h1>Trial prescreening</h1><p>Green: "
            "possible; yellow: possible, a person must check.</p><table>" + "".join(rows) + "</table></body></html>")
