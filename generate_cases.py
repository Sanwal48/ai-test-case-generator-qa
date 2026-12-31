#!/usr/bin/env python3
"""Generate structured QA test-case matrices from feature specs.

Offline, deterministic, standard library only. Optionally exports an LLM prompt
for AI-assisted generation without requiring an API key.

Author: Sanwal Farooq.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

CATEGORIES = ("Positive", "Negative", "Boundary", "Security")

BOUNDARY_HINTS = re.compile(
    r"\b(length|characters?|chars?|limit|max(imum)?|min(imum)?|between|range|at least|at most|"
    r"up to|exceed|quantity|amount|size|\d+)\b",
    re.I,
)
INPUT_HINTS = re.compile(
    r"\b(input|field|form|enter|email|password|name|search|upload|comment|message|address|code|promo|submit)\b",
    re.I,
)
AUTH_HINTS = re.compile(r"\b(log ?in|sign ?in|password|auth\w*|account|session|permission|role|admin)\b", re.I)


@dataclass
class Requirement:
    text: str
    feature: str = "Feature"
    priority: str = "Medium"


@dataclass
class TestCase:
    id: str
    feature: str
    requirement: str
    category: str
    priority: str
    title: str
    preconditions: str
    steps: list[str] = field(default_factory=list)
    expected: str = ""


# --------------------------------------------------------------------------- parsing
def parse_markdown(text: str) -> list[Requirement]:
    feature = "Feature"
    reqs: list[Requirement] = []
    for raw in text.splitlines():
        line = raw.strip()
        heading = re.match(r"^#{1,3}\s+(.*)", line)
        if heading and not line.startswith("# "):
            continue  # sub-headings (## Acceptance criteria) are sections, not features
        if heading:
            feature = re.sub(r"^feature\s*:\s*", "", heading.group(1).strip(), flags=re.I)
            continue
        bullet = re.match(r"^(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s*)?(.*)", line)
        if bullet and bullet.group(1).strip():
            reqs.append(Requirement(text=bullet.group(1).strip(), feature=feature))
    return reqs


def parse_csv(text: str) -> list[Requirement]:
    reader = csv.DictReader(io.StringIO(text))
    headers = [f.strip().lower() for f in (reader.fieldnames or [])]
    if "requirement" not in headers:
        raise ValueError("CSV spec must contain a 'requirement' column")
    reqs = []
    for row in reader:
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
        if not row.get("requirement"):
            continue
        reqs.append(
            Requirement(
                text=row["requirement"],
                feature=row.get("feature") or "Feature",
                priority=(row.get("priority") or "Medium").capitalize(),
            )
        )
    return reqs


def load_spec(path: Path) -> list[Requirement]:
    text = path.read_text(encoding="utf-8")
    suffix = path.suffix.lower()
    if suffix == ".csv":
        reqs = parse_csv(text)
    elif suffix in {".md", ".markdown", ".txt"}:
        reqs = parse_markdown(text)
    else:
        raise ValueError(f"Unsupported spec format: {path.suffix} (use .md or .csv)")
    if not reqs:
        raise ValueError(f"No requirements found in {path}")
    return reqs


# --------------------------------------------------------------------------- generation
def _priority(req: Requirement, category: str) -> str:
    if category == "Security" or AUTH_HINTS.search(req.text):
        return "High"
    return req.priority if req.priority in {"High", "Medium", "Low"} else "Medium"


def cases_for_requirement(req: Requirement) -> list[dict]:
    text = req.text.rstrip(".")
    cases = [
        {
            "category": "Positive",
            "title": f"Verify: {text}",
            "preconditions": "Application is available and test data is prepared.",
            "steps": ["Open the feature under test.", f"Perform the valid flow: {text}.", "Observe the result."],
            "expected": f"The requirement is satisfied: {text}.",
        },
        {
            "category": "Negative",
            "title": f"Reject invalid input for: {text}",
            "preconditions": "Application is available.",
            "steps": ["Open the feature under test.", "Submit invalid, missing, or malformed data.", "Observe the result."],
            "expected": "A clear validation error is shown and no invalid data is saved.",
        },
    ]
    if BOUNDARY_HINTS.search(req.text):
        cases.append(
            {
                "category": "Boundary",
                "title": f"Check boundary values for: {text}",
                "preconditions": "Boundary values (minimum, minimum-1, maximum, maximum+1) are identified.",
                "steps": [
                    "Enter the minimum allowed value.",
                    "Enter the maximum allowed value.",
                    "Enter values just outside both limits.",
                ],
                "expected": "Values on the limits are accepted; values outside the limits are rejected with a clear message.",
            }
        )
    if INPUT_HINTS.search(req.text) or AUTH_HINTS.search(req.text):
        cases.append(
            {
                "category": "Security",
                "title": f"Resist injection and unsafe input for: {text}",
                "preconditions": "Application is available in a test environment.",
                "steps": [
                    "Submit input containing script tags, SQL meta-characters, and oversized strings.",
                    "Observe rendering, errors, and stored data.",
                ],
                "expected": "Input is sanitised or rejected, nothing is executed, and no sensitive details leak in errors.",
            }
        )
    for c in cases:
        c["priority"] = _priority(req, c["category"])
    return cases


def generate(reqs: list[Requirement], categories: tuple[str, ...] = CATEGORIES) -> list[TestCase]:
    out: list[TestCase] = []
    for req in reqs:
        for c in cases_for_requirement(req):
            if c["category"] not in categories:
                continue
            out.append(
                TestCase(
                    id=f"TC-{len(out) + 1:03d}",
                    feature=req.feature,
                    requirement=req.text,
                    category=c["category"],
                    priority=c["priority"],
                    title=c["title"],
                    preconditions=c["preconditions"],
                    steps=c["steps"],
                    expected=c["expected"],
                )
            )
    return out


# --------------------------------------------------------------------------- rendering
def _md(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")


def to_markdown(cases: list[TestCase]) -> str:
    lines = [
        "# Test Case Matrix",
        "",
        f"Total test cases: **{len(cases)}**",
        "",
        "| ID | Feature | Category | Priority | Test case | Expected result |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for c in cases:
        lines.append(
            f"| {c.id} | {_md(c.feature)} | {c.category} | {c.priority} | {_md(c.title)} | {_md(c.expected)} |"
        )
    lines += ["", "## Coverage by category", ""]
    for cat in CATEGORIES:
        lines.append(f"- {cat}: {sum(1 for c in cases if c.category == cat)}")
    return "\n".join(lines) + "\n"


def to_csv(cases: list[TestCase]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        ["id", "feature", "requirement", "category", "priority", "title", "preconditions", "steps", "expected"]
    )
    for c in cases:
        writer.writerow(
            [c.id, c.feature, c.requirement, c.category, c.priority, c.title, c.preconditions, " | ".join(c.steps), c.expected]
        )
    return buf.getvalue()


def to_playwright(cases: list[TestCase]) -> str:
    lines = [
        "// Auto-generated Playwright skeleton. Replace test.fixme with real steps and assertions.",
        "// Generated by ai-test-case-generator-qa (Sanwal Farooq).",
        'import { test, expect } from "@playwright/test";',
        "",
    ]
    features: dict[str, list[TestCase]] = {}
    for c in cases:
        features.setdefault(c.feature, []).append(c)
    for feature, group in features.items():
        lines.append(f"test.describe({json.dumps(feature)}, () => {{")
        for c in group:
            lines.append(f"  test.fixme({json.dumps(f'{c.id} [{c.category}] {c.title}')}, async ({{ page }}) => {{")
            lines.append(f"    // Preconditions: {c.preconditions}")
            for step in c.steps:
                lines.append(f"    // Step: {step}")
            lines.append(f"    // Expected: {c.expected}")
            lines.append("    await page.goto('/');")
            lines.append("    expect(page).toBeTruthy();")
            lines.append("  });")
        lines.append("});")
        lines.append("")
    return "\n".join(lines)


LLM_SYSTEM_PROMPT = (
    "You are a senior SQA engineer. Generate a thorough test-case matrix from the feature "
    "requirements. Cover positive, negative, boundary, and security scenarios. "
    "Return ONLY a JSON array of objects with keys: id, feature, requirement, category, "
    "priority, title, preconditions, steps (array of strings), expected."
)


def to_llm_prompt(reqs: list[Requirement]) -> str:
    payload = [asdict(r) for r in reqs]
    fence = chr(96) * 3
    return (
        "# LLM prompt for AI-assisted test case generation\n\n"
        "## System\n\n"
        f"{LLM_SYSTEM_PROMPT}\n\n"
        "## User\n\n"
        "Feature requirements (JSON):\n\n"
        f"{fence}json\n"
        f"{json.dumps(payload, indent=2)}\n"
        f"{fence}\n\n"
        "Generate the test-case matrix now. Allowed categories: " + ", ".join(CATEGORIES) + ".\n"
    )


# --------------------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate QA test-case matrices from Markdown or CSV feature specs.")
    parser.add_argument("spec", type=Path, help="Path to a .md or .csv feature spec")
    parser.add_argument("--out", type=Path, help="Output directory (default: print Markdown to stdout)")
    parser.add_argument("--format", choices=["md", "csv", "playwright", "all"], default="md")
    parser.add_argument("--categories", nargs="+", choices=list(CATEGORIES), default=list(CATEGORIES))
    parser.add_argument("--llm-prompt", type=Path, help="Also write an LLM prompt file for AI-assisted generation")
    args = parser.parse_args(argv)

    try:
        reqs = load_spec(args.spec)
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    cases = generate(reqs, tuple(args.categories))
    stem = args.spec.stem

    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        written = []
        if args.format in {"md", "all"}:
            p = args.out / f"{stem}-test-cases.md"
            p.write_text(to_markdown(cases), encoding="utf-8")
            written.append(p)
        if args.format in {"csv", "all"}:
            p = args.out / f"{stem}-test-cases.csv"
            p.write_text(to_csv(cases), encoding="utf-8")
            written.append(p)
        if args.format in {"playwright", "all"}:
            p = args.out / f"{stem}.spec.ts"
            p.write_text(to_playwright(cases), encoding="utf-8")
            written.append(p)
        for p in written:
            print(f"Wrote {p}")
    else:
        sys.stdout.write(to_markdown(cases))

    if args.llm_prompt:
        args.llm_prompt.parent.mkdir(parents=True, exist_ok=True)
        args.llm_prompt.write_text(to_llm_prompt(reqs), encoding="utf-8")
        print(f"Wrote {args.llm_prompt}")

    print(f"Generated {len(cases)} test cases from {len(reqs)} requirements.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
