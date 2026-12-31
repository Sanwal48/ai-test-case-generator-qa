# AI Test Case Generator for QA

![CI](https://github.com/Sanwal48/ai-test-case-generator-qa/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![AI](https://img.shields.io/badge/QA%20with%20AI-Prompt%20Engineering-8A2BE2)
![License](https://img.shields.io/badge/License-MIT-green)

A Python CLI that turns **feature specifications** (Markdown or CSV) into a structured **test-case matrix** covering **positive, negative, boundary, and security** scenarios, and scaffolds matching **Playwright** test skeletons.

It works in two modes:

1. **Offline rule-based generation (default)** — deterministic heuristics expand each requirement into categorised test cases. No API key, no network, fully reproducible, and safe for CI.
2. **LLM-assisted prompt export (`--llm-prompt`)** — writes a ready-to-paste prompt (system + user message) that asks an LLM to produce the same matrix as JSON, so AI-generated cases can be reviewed against the same schema.

## What is covered

| Input | Behaviour |
| --- | --- |
| Markdown spec | Reads the feature title (`#`) and requirements from bullet lists or numbered acceptance criteria |
| CSV spec | Reads `requirement` (required) plus optional `feature` and `priority` columns |
| Output | Markdown matrix, CSV matrix, and a Playwright `.spec.ts` skeleton |
| Categories | Positive, Negative, Boundary, Security — each case gets an ID, priority, preconditions, steps, and expected result |

## Architecture

```
ai-test-case-generator-qa/
├── generate_cases.py          # CLI + parser + rule engine + renderers
├── specs/login-feature.md     # sample Markdown feature spec
├── specs/checkout-feature.csv # sample CSV feature spec
├── test_generator.py          # Pytest unit tests
└── .github/workflows/ci.yml
```

## Getting started

```bash
# Markdown matrix to stdout
python generate_cases.py specs/login-feature.md

# Write Markdown, CSV, and Playwright skeleton files
python generate_cases.py specs/checkout-feature.csv --out output --format all

# Export an LLM prompt for AI-assisted generation (no API key needed)
python generate_cases.py specs/login-feature.md --llm-prompt output/login-prompt.md

# Unit tests
pip install pytest
pytest -v
```

## CI

GitHub Actions runs the unit tests, then generates matrices from both sample specs and uploads the generated artifacts.

## Author

**Sanwal Farooq** — Lead SQA Engineer (Manual & Automation, AI-Powered QA)

- Portfolio: [sanwal48.github.io/qa-portfolio](https://sanwal48.github.io/qa-portfolio/)
- LinkedIn: [linkedin.com/in/sanwalfarooq](https://www.linkedin.com/in/sanwalfarooq/)
- GitHub: [github.com/Sanwal48](https://github.com/Sanwal48)

> Portfolio demo project built with public demo targets only. No company or client data is included.
