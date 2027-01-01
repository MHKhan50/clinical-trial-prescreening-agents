from clinmatch import plain as P


def test_rules_spell_out_symbols_and_abbreviations():
    assert P.rules("ALT ≤ 3 x ULN") == "liver enzyme ALT at most 3 times upper limit of normal"


def test_model_rewrite_kept_only_if_numbers_and_negations_survive():
    good = lambda c: "Your liver enzyme ALT must be at most 3 times the upper limit of normal."  # noqa: E731
    drop_num = lambda c: "Your liver enzyme must be a bit high at most."  # noqa: E731
    drop_not = lambda c: "You have had a heart attack in the last 6 months."  # noqa: E731
    assert P.simplify(["ALT ≤ 3 x ULN"], good)[0]["by"] == "local model"
    r = P.simplify(["ALT ≤ 3 x ULN"], drop_num)[0]
    assert r["by"] == "rules" and "number" in r["note"]
    r = P.simplify(["No MI within 6 months"], drop_not)[0]
    assert r["by"] == "rules" and "not" in r["note"]


def test_split_drops_headers_and_bullets():
    assert P.split("Inclusion Criteria:\n- Age 18 or over\n2. eGFR ≥ 45") == ["Age 18 or over", "eGFR ≥ 45"]
