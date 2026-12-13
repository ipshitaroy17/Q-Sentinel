# Day 13A verification report

**December 12, 2026 · Q-Sentinel v1.0.0 release candidate**

**Local status:** Ready with limitations. **Publication and deployment:** Pending approval and staging.

## Release deliverables

| File | Purpose |
| --- | --- |
| [README](../README.md) | Six-page landing document with the actual Day 12 homepage screenshot, setup, tests, methodology, and verified findings |
| [Architecture](architecture.md) | Four Mermaid diagrams and a guide to the web, simulation, encryption, and research code |
| [Publication audit](publication-audit.md), [Git ignore rules](../.gitignore) | Proposed public file list, release exclusions, and exact commands for later authorized publication |
| [Dockerfile](../Dockerfile), [Docker exclusions](../.dockerignore) | Candidate Linux image using CPython 3.13, runtime packages only, non-root UID 10001, one worker, configurable port, and a health probe |
| [Release checklist](release-checklist.md), [AGENTS](../AGENTS.md) | Staging commands, HTTPS requirements, and project release guidance |
| [v1.0.0 release notes](release-v1.0.0.md) | Draft GitHub release, repository description, topics, and two license options for the author |
| [Presentation plan](presentation-plan.md), [demo script](demo-script.md) | Guide-based 12-slide sequence and a 6½-minute rehearsal with saved-evidence fallback |

The approved site and Python simulator were preserved. The Day 12 manifest matched all 104 recorded evidence hashes. Browser evidence generated on Day 13A lives locally in `outputs/day13a/`. The Day 8 benchmark was not rerun.

## Publication audit

The local repository has an unborn `master` branch, zero tracked files, zero commits across refs, and no configured remote. Initial publication is ready for selective file review after authorization. The proposed release allows source, tests, reviewed documentation, 30 Day 8 files, and one curated homepage image. The project-wide license remains undecided. The original PDFs and design references, private demonstration data, seed/key combinations, browser telemetry, benchmark checkpoint, environments, logs, and caches stay local. The live URL remains pending.

## Deployment compatibility

| Dependency | Installed | Declared minimum Python |
| --- | --- | --- |
| CPython on Windows AMD64 | 3.13.5 | Release target is 3.13 |
| Qiskit | 2.6.3 | 3.10 |
| Qiskit Aer | 0.18.4 | 3.11 |
| NumPy | 2.5.5 | 3.12 |
| FastAPI | 0.168.0 | 3.11 |
| Pydantic | 2.14.4 | 3.10 |
| Uvicorn | 0.56.0 | 3.11 |

The pinned web manifest covers the imported direct packages. FastAPI supplies Starlette (1.10.0 in the checked environment), and the numerical stack resolved SciPy 1.18.1. For the runtime image, offline benchmark/charting and test dependencies are excluded. Official metadata lists Aer CPython 3.13 manylinux wheels on x86-64 and AArch64 with glibc platform tags 2.27/2.28. CPython 3.13 on Debian slim x86-64 is the proposed staging target. These checks establish version and wheel compatibility on paper. Linux installation and execution need an actual staging run. [Aer wheels](https://pypi.org/project/qiskit-aer/0.18.4/#files) · [Qiskit metadata](https://pypi.org/project/qiskit/2.6.3/) · [NumPy metadata](https://pypi.org/project/numpy/2.5.5/) · [FastAPI metadata](https://pypi.org/project/fastapi/0.168.0/) · [Pydantic metadata](https://pypi.org/project/pydantic/2.14.4/) · [Uvicorn metadata](https://pypi.org/project/uvicorn/0.56.0/)

Checked existing `serve.py` on port 8013, asset routes under `/static/`, and `/api/health`. The API, Git, and Docker research allowlists matched, and all 30 downloads matched their local files byte-for-byte. A static import check confirmed the application imports fit the Docker source allowlist. Uvicorn runs one worker with access logging disabled, and the deployment checklist covers app limits, trusted proxy, secure cookie handling, session ownership, and telemetry restrictions. [Uvicorn settings](https://uvicorn.dev/settings/)

## Actual local results

| Check | Outcome |
| --- | --- |
| Python suite | **265 passed** in 13.18 seconds with plugin autoload disabled and `-p no:anyio` |
| JavaScript suite | **8 passed**, zero failures |
| `pip check` | No broken requirements |
| Git whitespace | `git diff --check` passed. New and untracked release text was checked separately because the index has no files. |
| Chrome | **24** responsive layout checks across six routes, five comparisons to approved designs, zero browser errors or unexpected network errors, and live experiment journeys |
| Research | **30** byte-identical downloads. **305** saved transmissions and **100** paired audits with zero failed benchmark trials. |
| Evidence preservation | **104** expected SHA-256 hashes matched |
| Linux / container | No usable Linux runtime. `wsl.exe` reported that WSL was not installed. Docker and Podman were not available. The candidate image was not built or run. |
| HTTPS | Pending Day 13B. Certificate, proxy forwarding, secure cookie flags through the proxy, expiry, and capacity require staging checks. |

The Windows browser smoke observed 122 sifted and 30 disclosed bits per run at 256 signals, seed 123, and an 11% threshold.

| Preset | Sample mismatches | QBER | Decision |
| --- | ---: | ---: | --- |
| Ideal | 0/30 | 0% | Below threshold |
| Eve at 50%, 119 intercepted | 3/30 | 10.00% | Below threshold |
| Noise only, 2% gate and 2% readout | 4/30 | 13.33% | Abort |

Circuit Lab observed 65 zeros and 63 ones in its 128-shot interrupted teaching run. The unseeded counts can vary. Encryption recovered the complete seven-byte demo message and marked it verified. There was no Aer DLL failure or regression failure in these runs.

## Staging resource estimate and next steps

Start evaluation with one x86-64 Linux instance, one worker, 2 vCPUs, 2 GiB RAM, and at least 2 GiB free disk for the runtime image and install cache. This is an unmeasured starting allocation. Measure startup, peak memory, request latency and capacity at the maximum teaching signal size before choosing a plan. The saved Research page reads files and does not need resources for running the full benchmark. Use a platform with HTTPS termination, trusted forwarding, adjustable request timeouts, and a single long-lived process.

After hosting approval, do the clean Linux and/or container verification in the [release checklist](release-checklist.md). Then configure the chosen staging proxy and complete its 12 checks. Update verification status and the live link once there is evidence. GitHub publication also needs authorization, asset/attribution review, and the author's license decision. Use the [presentation plan](presentation-plan.md) for Day 13C.
