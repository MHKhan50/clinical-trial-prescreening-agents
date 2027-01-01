from dataclasses import dataclass, field
from datetime import date

from clinmatch import carepath_link as L


@dataclass
class Rec:                       # the shape of carepath.rules.Record
    birth: date
    death: object = None
    conditions: list = field(default_factory=list)
    observations: dict = field(default_factory=dict)
    vaccines: list = field(default_factory=list)
    procedures: list = field(default_factory=list)


def test_record_to_patient():
    rec = Rec(date(1965, 3, 1), conditions=[("44054006", date(2015, 1, 1), None),
                                           ("195967001", date(2001, 1, 1), date(2010, 1, 1))],
              observations={"4548-4": [(date(2025, 1, 5), 7.1), (date(2026, 6, 1), 8.2)],
                            "8480-6": [(date(2020, 1, 1), 150.0)]})
    p = L.from_record("p1", rec, date(2027, 1, 1))
    assert 61 < p.age < 62
    assert p.conditions == {"type 2 diabetes"}                 # asthma ended in 2010
    assert p.labs == {"hba1c": (8.2, "%")}                      # latest HbA1c; blood pressure too old
