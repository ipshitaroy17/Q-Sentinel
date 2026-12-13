# Proposed public repository

Day 13A inspected the working tree, Git index, history, remotes, and release asset paths independently. The Git repository is local on an unborn `master` branch. The index listed zero files, `git rev-list --all --count` returned 0, and `git remote -v` returned no entries. No existing tracked files or commits required remediation. The release is prepared for selective review and still needs authorization before initial publication.

| Category | Scope |
| --- | --- |
| Approved public source candidates | `src/q_sentinel/`, `web/`, `tests/`, `app.py`, `serve.py`, both requirements manifests, the container files, and project guidance. Keep the bundled font notices. Review the approved site's credited author/affiliation before publication. |
| Approved scientific research candidates | The exact 30 Day 8 files allowlisted by `api/research.py`, including aggregate trial and re-audit records, summaries, configuration, and figures. The records intentionally include experimental seeds and scalar counts for reproducibility. Their columns contain no saved key bit arrays, ciphertext/plaintext pairs, or live session tokens. |
| Approved documentation candidates | README, architecture, project findings, release checklist, Day 13A report, release notes, audit, presentation plan, and demo script. The sole proposed public screenshot is the saved Day 12 homepage. Historical reports and every other screenshot stay local under this staging plan. The presentation and demo reference some local-only assets for the evaluator. |
| Local-only reference materials | The internship PDFs and original approved design references. Preserve the active site under `web/`. These materials have separate redistribution considerations. |
| Generated or unnecessary files | Virtual environments, caches, local settings, browser profiles, temporary files, logs, Day 1–7 and Day 9–13 teaching/browser output except for the curated homepage image, Day 8 smoke output, and the checkpoint journal. |

Scan scope included common API and access-token signatures, private-key headers, likely private paths and personal identifiers, browser and environment files, duplicate screenshot/design sets, and the largest evidence files. Text search is a screening step. Manual review covered dataset headers and deployment file boundaries. The largest reference PDF is about 3 MB and stays local. The other largest files in the evidence scan were browser screenshot copies under 0.4 MB each. Approved screenshot attribution is intentional. Source and generated demonstrations also include example plaintext, so use the explicit publication list below and review source fixtures as sample data.

Raw teaching outputs can expose private bits, sample arrays, or information that lets a reader reproduce a teaching key from a seed. Keep the Day 9 seeded encryption evidence, any combined plaintext/ciphertext disclosure, and the browser telemetry local. Preserve originals for evaluation. Git ignores limit future adds. The Docker context uses a narrower allowlist and omits documentation, tests, teaching output, and design references. A dry-run of the commands below against a temporary index listed 128 proposed files and left the repository index empty.

## Initial publication commands

Run only after the author approves publication and license/asset review is complete. Start from the repository root. The final two commands require separate approval to publish to the chosen origin. Replace the quoted URL with that approved remote.

```powershell
git status --short --ignored
git ls-files
git rev-list --all --count
git add -- .gitignore .dockerignore Dockerfile AGENTS.md README.md app.py serve.py requirements.txt requirements-web.txt src/q_sentinel web tests
git add -- outputs/day8 outputs/day12/screenshots/01-home-desktop.png
git add -- docs/architecture.md docs/project-findings.md docs/publication-audit.md docs/release-checklist.md docs/release-v1.0.0.md docs/presentation-plan.md docs/demo-script.md docs/day13a-report.md
git diff --cached --name-only
git diff --cached --stat
git diff --cached --check
git diff --cached
git commit -m "Prepare Q-Sentinel v1.0.0"
git branch -m main
git tag -a v1.0.0 -m "Q-Sentinel v1.0.0"
git remote add origin '<approved-repository-url>'
git push -u origin main
git push origin v1.0.0
```

If a project license is approved and added, stage that reviewed file before the commit. Verify the public listing, approved notices, and staged diff before tagging. If a secret is found in history, stop the publication process and seek approval for remediation. A future GitHub release can use the reviewed [v1.0.0 notes](release-v1.0.0.md).
