# Day 13B verification report

**December 13, 2026 · Q-Sentinel v1.0.0 · Release approval checkpoint**

The local release copy passed the complete automated suites and the live HTTP smoke. The intended GitHub repository exists and its visible status is **Public**. The required first remote is private, so the local index remains empty and there is no release commit or tag. No service was created on Render.

## GitHub and proposed release tree

- Local branch is unborn `master`, with zero tracked files, no reachable commits, and no remote.
- The authenticated GitHub connection found `ipshitaroy17/Q-Sentinel`, with default branch name `main`, no matching branch returned by the branch lookup, and reported push access. Repository visibility is Public. [Intended repository](https://github.com/ipshitaroy17/Q-Sentinel)
- The Day 13A candidate list was repeated. The local Day 13B manifest at `outputs/day13b/publication-manifest.json` adds the Linux workflow, two-package test manifest, HTTP smoke tool, and this report. It records paths, byte counts, raw SHA-256 digests and the projected Git tree hash. No manifest is marked approved before the author reviews it.
- Reachable commit history is empty. A separate Git object inspection found unreachable local snapshots with filenames covered by the exclusions. Those objects remain untouched. The projected release tree draws only from the reviewed candidate paths.
- The proposed tree omits internship PDFs, original design references, private teaching and encryption evidence, candidate bit material, browser telemetry, benchmark checkpoints, and local logs, environments, caches and credentials. It retains the same 30 research files and the same Day 12 homepage image. The approved site footer still credits the author and institution. Review that attribution before approving the eventual public website.
- No license was applied. Benchmark data and site styling were preserved.

Open the repository’s **Settings → General → Danger Zone → Change repository visibility** and choose **Make private**, or provide the URL of a separate empty private repository named `Q-Sentinel` that you control. Then confirm the exact URL and authorize staging, committing, and pushing. A new repository should be Private, without an initial README, license or gitignore. Git Credential Manager is configured for local HTTPS Git authentication. If it requires sign-in, complete the GitHub browser prompt yourself. [Changing repository visibility](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/managing-repository-settings/setting-repository-visibility) · [Creating a repository](https://docs.github.com/en/repositories/creating-and-managing-repositories/creating-a-new-repository)

After approval and a private-visibility recheck, compare every file with the reviewed manifest before staging. These commands are for the approved empty remote only.

```powershell
$manifest = Get-Content -Raw 'outputs/day13b/publication-manifest.json' | ConvertFrom-Json
$paths = @($manifest.files | ForEach-Object { $_.path })
foreach ($entry in $manifest.files) {
    $actual = (Get-FileHash -LiteralPath $entry.path -Algorithm SHA256).Hash
    if ($actual -ne $entry.sha256) { throw "Review the updated file: $($entry.path)" }
}
git add -- @paths
git diff --cached --name-only
git diff --cached --stat
git diff --cached --check
git diff --cached
git write-tree
# Confirm the tree matches the reviewed manifest before creating the commit.
git commit -m "Release Q-Sentinel v1.0.0: BB84 quantum security simulator"
git branch -m main
git remote add origin https://github.com/ipshitaroy17/Q-Sentinel.git
git ls-remote --heads origin
# Confirm the private remote matches the approved URL before pushing.
git push -u origin main
```

Keep repository visibility private and leave the GitHub release/tag pending until Linux, Docker and HTTPS verification are complete and publication is approved.

## Windows release-copy verification

The scratch copy contained the proposed application, tests, and 30 approved Day 8 files. It ran against the existing CPython 3.13.5 Windows environment. No Day 9 evidence or original designs were copied. This checks that release content works without excluded inputs. The clean dependency install runs on Ubuntu in CI after the private push.

| Verification | Observed locally |
| --- | --- |
| Automated suites | 268 Python tests in 27.39 seconds, 8 JavaScript tests, and `pip check` reported no broken requirements |
| Page smoke | Healthy on the assigned loopback port, six routes, CSS, JavaScript, SVG, font responses, custom 404 |
| Ideal, 128 signals | 0/14 mismatches, 0.00% QBER, below threshold, 0.170 s HTTP |
| Full interception, 128 signals | 3/14 mismatches, 21.43% QBER, abort, 0.205 s HTTP |
| Noise only, 5% gate and readout, 128 signals | 3/14 mismatches, 21.43% QBER, abort, 0.327 s HTTP |
| Circuit Lab | 32 matching-basis shots produced 0 zeros and 32 ones for the minus state |
| Encryption | Verified seven UTF-8 bytes, 56 candidate bits consumed, same result on retry, cursor persisted on refresh, and independent session could not recover the message |
| Research | Loaded the six datasets, confirmed a saved confidence interval and the 305 transmissions, 100 paired audits and zero failed transmissions. All 30 download hashes matched. Excluded evidence paths returned 404. |

Three focused tests cover Render’s configured origin, Secure/HttpOnly/SameSite cookie flags, spoofed forwarding headers, and invalid Render origins. The release browser harness that compares to the local-only design references still needs those references. The complete Python and JavaScript suites run without those files. No tests were removed or skipped.

## Linux and Docker verification

[Linux release verification workflow](../.github/workflows/release-linux.yml) uses Ubuntu 24.04, CPython 3.13, read-only contents permission, and a pinned runtime install before adding only Pytest and HTTPX. It checks Qiskit and Aer imports, runs the smoke against `python serve.py`, and runs both suites. A second job builds the existing Dockerfile, checks a nondefault container `PORT`, verifies a non-root UID and health status, runs the same HTTP smoke, and records available cgroup peak memory and OOM status. Its 512 MiB/no-swap and 0.1 CPU limits approximate Render Free. Actual Render cold start or workload scheduling may differ.

GitHub Actions has not run. Windows still lacks a usable WSL, Docker or Podman runtime. There is no clean Linux install, Docker build or container execution result and no measured memory footprint to compare with Render Free. The approved dataset was never regenerated.

## Render deployment configuration

Use only after private publication, successful CI, and separate explicit Render approval. Use the dashboard instead of a Blueprint so the service settings and release commit can be reviewed before creation.

1. Sign in at the Render dashboard, select **New → Web Service**, and choose **Build and deploy from a Git repository** if prompted. Connect the GitHub provider and grant access to the approved private repository only.
2. Choose that repository and branch `main`. Use a service name of your choice. Keep **Root Directory** empty, choose **Docker** as the language/runtime and **Free** as the instance type. Select the desired free region. Use the root Dockerfile `./Dockerfile`, default build context `.`, and leave **Docker Command** empty so the image’s `python serve.py` starts the application.
3. Keep one instance and turn **Auto-Deploy** off. Set **Health Check Path** to `/api/health`. Use Render's assigned `PORT` and its automatically supplied `RENDER_EXTERNAL_URL`. The Dockerfile already sets `HOST=0.0.0.0`, and the launcher runs one worker. The initial service needs no custom domain, extra environment variables, secrets, disk, database or billing details.
4. Before creating the service, confirm the linked branch tip is the reviewed release commit. Record the actual commit in Render's event log. For a subsequent approved retry, use **Manual Deploy → Deploy a specific commit** and select its SHA. Review build/startup logs and complete the HTTPS verification checklist before recording any live URL.

Render Free advertises 512 MB RAM and 0.1 CPU. Idle spin-down clears in-memory sessions and may delay the next request. Application session lifetime remains 30 minutes while the process stays up. No cloud timing, cold start, capacity or memory result has been observed. If the free allocation fails, keep the local demo and use the measured failure to assess a larger authorized environment. [Docker on Render](https://render.com/docs/docker) · [Web services and TLS](https://render.com/docs/web-services) · [Free limits](https://render.com/docs/free) · [Free CPU and memory](https://render.com/articles/from-side-project-to-production-scaling-your-first-app) · [Health checks](https://render.com/docs/health-checks) · [Manual deploys](https://render.com/docs/deploys)

### HTTPS and session policy

Render terminates HTTPS and redirects HTTP at its edge. The application now uses the platform’s documented `RENDER_EXTERNAL_URL` as the canonical HTTPS origin for its assigned `onrender.com` hostname. It rejects an invalid provider URL. In Render mode Uvicorn disables all forwarded-header interpretation. Mutations must target the assigned host and pass the existing action-header and Origin checks. Cookies are Secure on the public origin, HttpOnly, SameSite=Strict, and scoped to `/api/encryption`. Localhost retains HTTP development and container health behavior. For a different proxy, trust only its explicitly documented peer addresses. The active session cap, cleanup on access, ownership checks and generic API failures are retained, and Uvicorn access logging stays disabled. [Render environment variables](https://render.com/docs/environment-variables) · [Render TLS and port binding](https://render.com/docs/web-services) · [Uvicorn settings](https://uvicorn.dev/settings/)

There is no hosted HTTPS URL or hosted test run yet. Hosted QBER, encryption and session expiry, research hashes, resource metrics, capacity handling and browser screenshots are all pending. After approval, follow the [staging checklist](release-checklist.md). Also record the combined-disturbance case, session rejection cases, warm and cold timings, and the hosted desktop/mobile flow. Save genuine hosted screenshots in `outputs/day13b/screenshots/`, keeping encryption screenshots local and free of visible session tokens and candidate bits.

OpenAI Codex assisted with release engineering, testing and documentation. The internship presentation remains outside Day 13B.
