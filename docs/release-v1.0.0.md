# Q-Sentinel v1.0.0

Draft release description for the first stable version.

Q-Sentinel is Ipshita Roy's interactive, six-page BB84 teaching simulator for the Quantum Computing Virtual Internship. It runs real Qiskit circuits on Aer and shows how basis choices, intercept-resend, and simulated noise change measurement results.

- Run and compare ideal, intercepted, and noisy BB84 experiments.
- Explore quantum state preparation, basis changes, and repeated measurements in the Circuit Lab.
- Follow a short educational classical XOR round trip in the Encryption Lab.
- Inspect the preserved Day 8 CSV/JSON records and download the figures.
- Learn where public verification fits and why remaining bits are provisional.

The research completed **305 transmissions and 100 paired audits**, with zero failed benchmark trials. Full interception averaged **25.03% full sifted error**, compared with the theoretical **25%**. In the 15% noise-only condition **19 of 20** audits aborted. Increasing sample size improved estimation and consumed more of the sifted bits.

Day 13A passed 265 Python tests, 8 JavaScript tests, and a local Chrome smoke pass covering 24 layouts and live workflows. Day 12 verified 30 responsive layouts and 30 research downloads. Clean Linux, container execution, and public HTTPS remain open. The application has neither reconciliation nor privacy amplification, and the QBER alarm represents disturbance. The demonstration is for education.

Install CPython 3.13, create and activate a virtual environment, run `python -m pip install -r requirements-web.txt`, and start with `python serve.py`. See the [README](../README.md) for Windows commands and the [release checklist](release-checklist.md) for staging.

**Suggested description**

Interactive BB84 quantum key distribution and disturbance detection simulator with Qiskit Aer, reproducible experiments, and six teaching pages.

**Suggested topics**

`bb84`, `quantum-key-distribution`, `quantum-computing`, `quantum-cryptography`, `qiskit`, `qiskit-aer`, `fastapi`, `education`, `python`.

## License decision pending

No project-wide license was found. The bundled fonts have their own SIL Open Font License notices. MIT is a short permissive option with attribution and notice retention. Apache 2.0 is permissive and includes an express patent grant with conditions. The author must choose a license and confirm redistribution rights for included assets before release. [MIT text](https://opensource.org/license/mit) · [Apache 2.0 text](https://www.apache.org/licenses/LICENSE-2.0)
