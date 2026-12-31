"""Unit tests for the AI test case generator."""
import csv
import io
from pathlib import Path

import generate_cases as gc

HERE = Path(__file__).parent
MD_SPEC = HERE / "specs" / "login-feature.md"
CSV_SPEC = HERE / "specs" / "checkout-feature.csv"


def test_parse_markdown_extracts_feature_and_requirements():
    reqs = gc.load_spec(MD_SPEC)
    assert len(reqs) == 5
    assert {r.feature for r in reqs} == {"User Login"}
    assert reqs[0].text.startswith("User can log in")


def test_parse_csv_extracts_priority():
    reqs = gc.load_spec(CSV_SPEC)
    assert len(reqs) == 5
    assert reqs[0].feature == "Checkout"
    assert reqs[0].priority == "High"
    assert reqs[2].priority == "Medium"


def test_every_requirement_gets_positive_and_negative_cases():
    cases = gc.generate(gc.load_spec(MD_SPEC))
    for req in {c.requirement for c in cases}:
        cats = {c.category for c in cases if c.requirement == req}
        assert {"Positive", "Negative"} <= cats


def test_boundary_cases_for_limited_requirements():
    cases = gc.generate(gc.load_spec(MD_SPEC))
    boundary_reqs = {c.requirement for c in cases if c.category == "Boundary"}
    assert any("between 8 and 64 characters" in r for r in boundary_reqs)
    plain = [c for c in cases if c.requirement.startswith("An error message is shown")]
    assert "Boundary" not in {c.category for c in plain}


def test_security_cases_for_input_and_auth_requirements():
    cases = gc.generate(gc.load_spec(CSV_SPEC))
    security_reqs = {c.requirement for c in cases if c.category == "Security"}
    assert any("Promo code" in r for r in security_reqs)
    assert any("email" in r for r in security_reqs)


def test_ids_are_unique_and_sequential():
    cases = gc.generate(gc.load_spec(MD_SPEC))
    ids = [c.id for c in cases]
    assert len(ids) == len(set(ids))
    assert ids == [f"TC-{i:03d}" for i in range(1, len(ids) + 1)]


def test_category_filter():
    cases = gc.generate(gc.load_spec(MD_SPEC), ("Security",))
    assert cases
    assert {c.category for c in cases} == {"Security"}


def test_generation_is_deterministic():
    assert gc.generate(gc.load_spec(CSV_SPEC)) == gc.generate(gc.load_spec(CSV_SPEC))


def test_markdown_output_has_table_and_escapes_pipes():
    reqs = [gc.Requirement(text="Search supports a|b queries", feature="Search")]
    md = gc.to_markdown(gc.generate(reqs))
    assert "| ID | Feature | Category |" in md
    assert "a\\|b" in md


def test_csv_output_round_trips():
    cases = gc.generate(gc.load_spec(CSV_SPEC))
    rows = list(csv.DictReader(io.StringIO(gc.to_csv(cases))))
    assert len(rows) == len(cases)
    assert rows[0]["id"] == "TC-001"
    assert set(rows[0]) == {
        "id", "feature", "requirement", "category", "priority",
        "title", "preconditions", "steps", "expected",
    }


def test_playwright_skeleton_contains_each_case():
    cases = gc.generate(gc.load_spec(MD_SPEC))
    ts = gc.to_playwright(cases)
    assert 'import { test, expect } from "@playwright/test";' in ts
    assert ts.count("test.fixme(") == len(cases)
    assert 'test.describe("User Login"' in ts


def test_llm_prompt_contains_requirements_and_no_key():
    prompt = gc.to_llm_prompt(gc.load_spec(MD_SPEC))
    assert "senior SQA engineer" in prompt
    assert "Password must be between 8 and 64 characters." in prompt
    assert "api_key" not in prompt.lower()


def test_cli_writes_all_formats(tmp_path):
    out = tmp_path / "output"
    prompt = tmp_path / "prompt.md"
    rc = gc.main([str(CSV_SPEC), "--out", str(out), "--format", "all", "--llm-prompt", str(prompt)])
    assert rc == 0
    assert (out / "checkout-feature-test-cases.md").exists()
    assert (out / "checkout-feature-test-cases.csv").exists()
    assert (out / "checkout-feature.spec.ts").exists()
    assert prompt.exists()


def test_cli_reports_errors(tmp_path):
    assert gc.main([str(tmp_path / "missing.md")]) == 2
    bad = tmp_path / "bad.csv"
    bad.write_text("name,notes\nfoo,bar\n", encoding="utf-8")
    assert gc.main([str(bad)]) == 2
    unsupported = tmp_path / "spec.json"
    unsupported.write_text("{}", encoding="utf-8")
    assert gc.main([str(unsupported)]) == 2
    empty = tmp_path / "empty.md"
    empty.write_text("# Feature: Nothing\n", encoding="utf-8")
    assert gc.main([str(empty)]) == 2
