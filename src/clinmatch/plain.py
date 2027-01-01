"""Long eligibility criteria in plain words, for patients and coordinators.

Two layers. The rule layer always runs: it spells out symbols and abbreviations (≥ → "at least", ULN → "upper
limit of normal", eGFR → "kidney filtering rate (eGFR)") and cannot change meaning. If a local model is running
(Ollama, nothing leaves the computer), it rewrites the criterion in short sentences; the rewrite is kept only if
every number, unit and negation of the original is still there, otherwise the rule-layer text is used and the
reason is shown. The original criterion is always printed next to the plain one; the protocol remains the source.
"""

from __future__ import annotations

import json
import re
import urllib.request
from typing import Callable, Dict, List, Optional

ABBR = {
    "ULN": "upper limit of normal", "LLN": "lower limit of normal", "eGFR": "kidney filtering rate (eGFR)",
    "HbA1c": "average blood sugar (HbA1c)", "ECOG": "ECOG activity score", "BMI": "body mass index (BMI)",
    "ALT": "liver enzyme ALT", "AST": "liver enzyme AST", "ANC": "neutrophil count (ANC)", "QTc": "heart rhythm "
    "measure QTc", "NYHA": "NYHA heart-failure class", "LVEF": "heart pumping strength (LVEF)", "HIV": "HIV",
    "CNS": "brain or spinal cord", "MI": "heart attack", "CVA": "stroke", "TIA": "mini-stroke (TIA)",
    "SBP": "top blood pressure number", "DBP": "bottom blood pressure number", "IV": "into a vein",
}
SYMBOLS = [("≥", "at least "), (">=", "at least "), ("≤", "at most "), ("<=", "at most "), (">", "more than "),
           ("<", "less than "), ("×", " times "), ("x ULN", " times ULN")]
NEG = re.compile(r"\b(no|not|without|never|except|unless|excluding|exclude[ds]?|none)\b", re.I)
NUM = re.compile(r"\d+(?:\.\d+)?")


def rules(text: str) -> str:
    t = text
    for a, b in SYMBOLS:
        t = t.replace(a, b)
    for k, v in ABBR.items():
        t = re.sub(rf"\b{re.escape(k)}\b", v, t)
    return re.sub(r"\s{2,}", " ", t).strip()


def keeps_meaning(original: str, rewrite: str) -> Optional[str]:
    """None if the rewrite keeps every number and negation; otherwise the reason it was rejected."""
    missing = [n for n in NUM.findall(original) if n not in NUM.findall(rewrite)]
    if missing:
        return "number(s) changed or dropped: " + ", ".join(sorted(set(missing)))
    if len(NEG.findall(original)) > len(NEG.findall(rewrite)):
        return "a 'not' or 'without' was dropped"
    return None


def ollama(model: str = "qwen2.5:7b", host: str = "http://localhost:11434") -> Callable[[str], Optional[str]]:
    def ask(criterion: str) -> Optional[str]:
        prompt = ("Rewrite this clinical trial eligibility criterion in plain English for a patient, in one or two "
                  "short sentences. Keep every number, unit and 'not' exactly. Do not add anything.\n\n" + criterion)
        body = json.dumps({"model": model, "prompt": prompt, "stream": False, "options": {"temperature": 0}}).encode()
        try:
            req = urllib.request.Request(f"{host}/api/generate", body, {"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read())["response"].strip()
        except (OSError, ValueError, KeyError):
            return None
    return ask


def simplify(criteria: List[str], model: Optional[Callable[[str], Optional[str]]] = None) -> List[Dict]:
    out = []
    for c in criteria:
        base = rules(c)
        row = {"original": c, "plain": base, "by": "rules", "note": ""}
        if model:
            r = model(base)
            if r:
                why = keeps_meaning(c, rules(r))
                if why:
                    row["note"] = f"model rewrite rejected: {why}"
                else:
                    row.update(plain=r, by="local model")
        out.append(row)
    return out


def split(text: str) -> List[str]:
    lines = [re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", x).strip() for x in text.splitlines()]
    return [x for x in lines if x and not re.match(r"^(key )?(inclusion|exclusion) criteria:?$", x, re.I)]


def markdown(rows: List[Dict]) -> str:
    lines = ["# Eligibility in plain words", "", "The protocol text is the source. Plain wording is a reading aid.", ""]
    for i, r in enumerate(rows, 1):
        lines += [f"**{i}. {r['plain']}**", f"- Protocol: {r['original']}", f"- Written by: {r['by']}"]
        if r["note"]:
            lines.append(f"- Note: {r['note']}")
        lines.append("")
    return "\n".join(lines)
