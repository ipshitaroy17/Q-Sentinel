# Q-Sentinel architecture

The browser presents the experiments. The server builds and runs the circuits, then returns measurements and aggregates.

```mermaid
flowchart LR
    B["Browser · HTML, CSS and JavaScript"] <-->|"Same-origin JSON and assets"| F["FastAPI"]
    F --> P["Q-Sentinel Python services"]
    P --> A["Qiskit Aer"]
    F --> R["Saved Day 8 research files"]
    P --> S["In-memory encryption sessions"]
```

| Source | Responsibility |
| --- | --- |
| `app.py`, `serve.py` | Find the Python package and start one Uvicorn worker on the configured host and port. |
| `api/application.py`, `api/schemas.py` | Serve pages and JSON, validate inputs, enforce request protections, and translate errors into response codes. |
| `api/services.py`, `api/research.py` | Connect actions to the simulator and session store. Load/validate saved research and allowlist downloads. |
| `alice.py`, `circuits.py` | Draw Alice's bits and bases and prepare real one-qubit states with X and Hadamard gates. |
| `eve.py`, `bob.py`, `simulation.py`, `noise.py` | Intercept and prepare replacements, measure each signal, batch Aer calls, and model gate/readout noise. |
| `protocol.py`, `sifting.py`, `auditor.py` | Orchestrate a transmission, retain matching bases, and estimate error using disclosed samples. |
| `encryption.py` | Consume disjoint provisional bit slices, apply classical XOR, and check Bob's recovery. |
| `benchmark.py`, `run_day8.py`, `visualization.py` | Run controlled offline experiments and save trial records, statistics, and figures. |

| Page | Role |
| --- | --- |
| `/` | Homepage with navigation and research highlights |
| `/simulator` | Transmit once per signal and compare aggregate results |
| `/circuit-lab` | Gates, basis choice, and repeated-shot teaching measurements |
| `/encryption-lab` | Session creation, encryption, and Bob's recovered message |
| `/research` | Saved trial summaries, charts, and raw-record downloads |
| `/learn` | Guided explanation of the BB84 steps |

## BB84 transmission

```mermaid
flowchart LR
    A["Alice prepares a qubit per bit"] --> E{"Eve enabled?"}
    E -->|Yes| I["Optional Eve measures and resends intercepted signals"]
    I --> B["Bob measures once per signal"]
    E -->|No| B
    B --> S["Basis sifting"]
    S --> V["Public verification · disclose and remove sample"]
    V --> Q["QBER audit"]
    Q --> D{"Decision"}
    D -->|"Below threshold with an undisclosed remainder"| C["Provisional candidate bits"]
    D -->|"Threshold reached or insufficient data"| X["Withhold candidates"]
```

Preparing, changing the basis, and measuring are quantum operations described by circuits and simulated by Aer on a classical computer. Selecting bits and bases, matching positions, dividing mismatches by the disclosed sample count, and comparing to the threshold are classical operations in Python. The simulator also knows the full sifted mismatch rate. Only the disclosed sample is used for the QBER decision.

## Encryption demonstration

```mermaid
flowchart LR
    S["Eligible audited session"] --> K["Consume a fresh candidate slice"]
    K --> X["Classical XOR with UTF-8 bits"]
    X --> B["Bob decrypts with his corresponding slice"]
    B --> V["Server verifies the round trip"]
```

A random opaque cookie maps a browser to its in-memory candidate session. Bob's message record belongs to that session. API responses expose the intended teaching result and ciphertext, while candidate bit arrays stay server-side. Sessions expire after 30 minutes and capacity is 32. The application runs as one worker on one instance so the session store and the one-slot Aer lock apply consistently. Restarting the process clears sessions. Keep demonstrator text harmless.

The browser's experiment journal is separate from encryption. It uses browser storage for up to ten aggregate runs. Comparisons, export, and shared parameters use allowlisted fields. Share links may include an explicitly selected public experiment seed. Opening a shared setup fills controls without starting Aer.

## Research workflow

```mermaid
flowchart LR
    A["Actual Aer simulations"] --> T["Raw trial records"]
    T --> S["Statistical analysis and paired re-audits"]
    S --> D["Saved CSV, JSON and figures"]
    D --> R["Research page"]
```

The browser fetches same-origin JSON under `/api/`. The Simulator sends controls to `/api/simulate`, Circuit Lab calls `/api/circuits/`, and Encryption Lab calls `/api/encryption/`. The Research page fetches validated Day 8 summaries and approved files under `/api/research/`. Loading a research page does not schedule a benchmark. Static assets live under `web/static/` and are served under `/static/`.
