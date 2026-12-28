from clinmatch.worksheet import main, worksheet

CRIT = """Inclusion Criteria:
* Age 18 years or older
* Diagnosis of type 2 diabetes
* HbA1c between 7.0% and 10.0%
* Able to give written informed consent

Exclusion Criteria:
* Pregnant or breastfeeding
* Any condition that, in the opinion of the investigator, would interfere with the study
"""


def test_structured_first_and_person_last():
    rows, share = worksheet(CRIT)
    sources = [r["source"] for r in rows]
    assert sources == sorted(sources, key=["from the record", "partly", "a person must check"].index)
    assert rows[-1]["source"] == "a person must check"
    assert 0.4 <= share <= 0.6


def test_every_row_has_an_empty_answer_and_its_section():
    rows, _ = worksheet(CRIT)
    assert all(r["answer"] == "" for r in rows)
    assert {r["section"] for r in rows} == {"inclusion", "exclusion"}
    assert len(rows) == 6


def test_cli_from_file(tmp_path, capsys):
    f = tmp_path / "c.txt"
    f.write_text(CRIT)
    main([str(f), "--out", str(tmp_path / "w.csv")])
    out = capsys.readouterr().out
    assert "6 criteria" in out and "decides nothing" in out
    assert (tmp_path / "w.csv").read_text().splitlines()[0] == "no,section,criterion,category,source,answer"
