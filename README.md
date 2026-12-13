# Q-Sentinel

**An Interactive BB84 Quantum Key Distribution and Eavesdropping Detection Simulator**

Intermediate · Quantum Computing Virtual Internship · Handbook Project 14

Q-Sentinel is a six-page teaching application by **Ipshita Roy**. It uses actual Qiskit circuits and the Aer simulator to show how Alice and Bob exchange bits, how measurement in an incompatible basis causes disturbance, and how a public sample estimates the error rate. You can repeat a run with the same seed, compare experiments, and inspect the underlying research data.

![Actual Q-Sentinel homepage captured in Chrome during Day 12](outputs/day12/screenshots/01-home-desktop.png)

**Release candidate:** v1.0.0 · **Local status:** ready with limitations · **Live website:** pending deployment and staging verification.

## Explore the website

| Page | What you can do |
| --- | --- |
| Home | Start a lab and discover the saved benchmark evidence. |
| Simulator | Run BB84 with optional intercept-resend and Aer noise. Inspect the quantum bit error rate (QBER), save aggregate results, and compare recent runs. |
| Circuit Lab | Prepare a BB84 state and repeat measurements in chosen bases. Explore basis mismatch and Eve's measurement using diagrams and counts. |
| Encryption Lab | Create an eligible audited session, use fresh candidate bits for a short XOR message, and verify Bob's recovered text. |
| Research | Compare saved experiments, view figures, and download allowlisted datasets. |
| Learn BB84 | Review the four qubit states, basis sifting, public verification, and protocol limitations. |

## How BB84 works here

Alice draws a random bit and basis for each signal. In Z, bit 0 is `|0⟩` and bit 1 is `|1⟩`. In X, they become `|+⟩` and `|−⟩`. An X gate flips the starting bit when needed, and a Hadamard gate switches to the X basis. Bob independently chooses a basis and measures each signal once. When Eve is enabled, she measures intercepted signals in her own randomly chosen basis and sends freshly prepared replacements. Alice and Bob keep only positions with matching bases and publicly compare a random subset. QBER is the sample's mismatch fraction. Disclosed positions are consumed, and the selected threshold determines whether the remaining bits are withheld or retained as provisional candidates.

The Circuit Lab deliberately repeats a teaching circuit to show measurement probabilities. The protocol uses one measurement per transmitted signal. FastAPI serves the HTML, CSS, and browser JavaScript, validates JSON requests with Pydantic, and calls Python services that run Qiskit Aer. NumPy supports random choices and numerical work. The offline research workflow uses scientific tooling, including Matplotlib for figures. Pytest and Node test the Python and JavaScript layers. See the [architecture guide](docs/architecture.md).

## Scientific evidence

The saved study varies interception, Aer gate depolarization and readout flips, transmission size, and verification sample size. It records independently seeded trials and re-audits identical transmissions in the paired sample-size study. The full sifted mismatch rate is available to the simulator as a reference for scoring the public sample estimate. The Research page reads existing CSV/JSON and figures from `outputs/day8/`.

| Finding | Observed result |
| --- | --- |
| Completed work | 305 transmissions, 100 paired audit evaluations, and zero failed benchmark trials |
| Full intercept-resend | 25.03% mean full sifted error over 20 trials. The ideal theoretical prediction is 25%. |
| Noise-only disturbance | At 15% gate depolarization and 15% readout flips, 19 of 20 audits aborted. |
| Sample size | Increasing disclosures from 8 to 128 reduced mean absolute estimation error from 10.43 to 2.35 percentage points and mean undisclosed bits from 249.55 to 129.55. |

See the [findings](docs/project-findings.md), [benchmark configuration](outputs/day8/benchmark_config.json), [trial records](outputs/day8/raw_trials.csv), and [paired audits](outputs/day8/sample_size_trials.csv). Figures are available in PNG and SVG.

## Install and start locally

Use CPython 3.13. Day 13A verified Python 3.13.5 on Windows. From the repository root, create and activate an environment.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

On Linux use `python3.13 -m venv .venv` and `. .venv/bin/activate`. Install the pinned web runtime and start the existing one-worker launcher.

```sh
python -m pip install -r requirements-web.txt
python -m pip check
python serve.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). The server accepts `HOST` and `PORT`. See the [release checklist](docs/release-checklist.md) for clean Linux and HTTPS steps.

## Run the tests

Install the development requirements in an activated development environment. From the project root, run the suite with Node.js 22+ for JavaScript.

```powershell
python -m pip install -r requirements.txt -r requirements-web.txt
$env:PYTHONPATH = "src"
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = "1"
python -m pytest -p no:anyio -v
node --test tests/experiment_history.test.mjs
python -m pip check
```

On Linux use `export PYTHONPATH=src` and `export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`. Day 13B passed 268 Python tests and 8 JavaScript tests on a Windows copy of the proposed release inputs. The prepared [Linux workflow](.github/workflows/release-linux.yml) installs the pinned runtime, adds `requirements-test.txt`, and checks the app and container after an approved private push. See the [Day 13B report](docs/day13b-report.md) for CI and HTTPS status and the [Day 13A report](docs/day13a-report.md) for desktop and mobile browser evidence.

## Project layout

| Path | Contents |
| --- | --- |
| `app.py`, `serve.py` | FastAPI entry point and one-worker launcher |
| `src/q_sentinel/` | Circuit, protocol, audit, encryption, benchmark, and API modules |
| `web/` | Six pages, shared templates, and static assets |
| `outputs/day8/` | Saved research files used by the website |
| `tests/` | Python, JavaScript, and optional Chrome browser checks |
| `docs/` | Findings, architecture, release plans, and evaluation materials |
| `Dockerfile`, `.dockerignore` | Proposed Linux container configuration |

The optional smoke benchmark uses `python -m q_sentinel.run_day8 --smoke --output outputs/day8/smoke` with the development dependencies and `PYTHONPATH=src`. Keep the published datasets separate when rerunning experiments.

## Limits and future work

The two noise controls model selected effects on a local simulator. A high QBER flags disturbance and can arise from noise, interception, or both. Small samples can miss errors. The 11% default is a teaching threshold inspired by results under a specific security model. The app has no authenticated classical channel, reconciliation, or privacy amplification, so the remaining bits and XOR demo are for learning. Use harmless sample messages. Future work includes demonstrating reconciliation and privacy amplification, additional channel models, and comparing the simulator with suitable hardware experiments.

## References and credits

Created by Ipshita Roy for the Quantum Computing Virtual Internship, based on the locally supplied Project 14 handbook. OpenAI Codex assisted with implementation, testing, verification, and documentation. The author should be able to explain the implementation and results during evaluation.

- Bennett and Brassard, *Quantum cryptography: Public key distribution and coin tossing*. [BB84 paper](https://doi.org/10.1016/j.tcs.2014.05.025)
- Shor and Preskill, *Simple Proof of Security of the BB84 Quantum Key Distribution Protocol*. [Security proof](https://arxiv.org/abs/quant-ph/0003004)
- Qiskit Aer, *Building Noise Models*. [Aer documentation](https://qiskit.github.io/qiskit-aer/tutorials/3_building_noise_models.html)
