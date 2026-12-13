# Q-Sentinel project guidance

## Project scope

- This is an incremental, beginner-friendly quantum-computing internship project.
- Follow the handbook's Project 14 and the submission guidelines in `references/`.
- Implement only the explicitly requested day. Preserve the six approved website designs, the original `design-references/`, and the historical outputs. Day 13B requires approval before staging, committing and pushing to a private remote. Render deployment requires separate approval.
- Use real Qiskit circuits and Aer simulation. Never replace simulator outputs with expected or fabricated values.
- Keep outputs and explanations reproducible and label ideal simulator demonstrations accurately.

## Code style and learning support

- Prefer small modules with clear names and type hints where useful.
- Add educational comments that explain why each quantum gate is used.
- Explain quantum and Python concepts in plain language in documentation.
- Avoid unexplained abbreviations; define them at first use.

## Project commands

- Create/activate the environment with `python -m venv .venv` and install with `python -m pip install -r requirements.txt`.
- Run the Day 1 demonstration with `python -m q_sentinel.run_day1` from `src` on `PYTHONPATH`, or use the documented root-level command.
- Run Alice's Day 2 demonstration with `python -m q_sentinel.run_day2` from the repository root with `PYTHONPATH=src`.
- Run Bob's Day 3 demonstration with `python -m q_sentinel.run_day3` from the repository root with `PYTHONPATH=src`.
- Run Day 4 basis-sifting demonstration with `python -m q_sentinel.run_day4` from the repository root with `PYTHONPATH=src`.
- Run the Day 5 interception demonstration with `python -m q_sentinel.run_day5` from the repository root with `PYTHONPATH=src`.
- Run the Day 6 audit demonstration with `python -m q_sentinel.run_day6` from the repository root with `PYTHONPATH=src`.
- Run the Day 7 noise demonstration with `python -m q_sentinel.run_day7` from the repository root with `PYTHONPATH=src`.
- Run the Day 8 smoke benchmark with `python -m q_sentinel.run_day8 --smoke`. Run or resume the full benchmark with `python -m q_sentinel.run_day8 --full` using the same environment and output directory.
- Run the Day 9 message demonstration with `python -m q_sentinel.run_day9` from the repository root with `PYTHONPATH=src`.
- Launch the website locally with `python -m uvicorn app:app --host 127.0.0.1 --port 8000` from the project root. Read the Day 10 report for API and session limits, and the Day 11 report for journal and browser verification. Use a new output directory when generating new screenshots to preserve earlier evidence.
- Run Python verification commands sequentially. For Windows tests, use `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` with `python -m pytest -p no:anyio -v` as documented in README.
- For release staging use `python serve.py` with one worker and the pinned `requirements-web.txt`. Follow `docs/release-checklist.md` for Linux, container, and HTTPS checks.
- Follow `docs/publication-audit.md` for selective staging. Keep supplied internship PDFs, original design references, raw teaching data, and key material local. Preserve the research download allowlist when updating release exclusions.
- Use `docs/day13b-report.md` and the local Day 13B manifest for the proposed release tree, Linux workflow, and Render settings.
- Do not commit `.venv`, caches, secrets, or temporary files.
