# Internship presentation plan

**Q-Sentinel · Ipshita Roy · Intermediate · Handbook Project 14**

The supplied *Quantum Computing Virtual Internship – Project Submission Guidelines*, pp. 1–3, require an individual submission, one project, complete documentation, supporting evidence, and a source link that the evaluators can open. The PDF lists **December 25, 2026** and prints a placeholder for the official Google Form. Confirm the working form with the internship program. Credit external sources and AI assistance, and prepare to explain your own code.

The *Quantum Computing Projects Handbook*, Project 14, begins on PDF page 46. It calls for circuit-based BB84, sifting, public sample QBER, an interception sweep, simulated hardware noise, and a message demonstration. Q-Sentinel implements these as teaching experiments. Reconciliation and privacy amplification are documented limitations, and QBER alone cannot attribute disturbance to Eve. Handbook benchmarks are expectations for comparison. The figures below come from Q-Sentinel's saved trials.

| Slide | On the slide | Speaker cue and evidence |
| --- | --- | --- |
| 1. Title and project level | Full project title, Ipshita Roy, Intermediate, internship and Project 14 | Open with the local homepage screenshot, `outputs/day12/screenshots/01-home-desktop.png`. |
| 2. Problem statement | How can measurement disturbance reveal that a channel should be investigated? | Frame the question around an observed error rate and explain why noise is also relevant. |
| 3. Project overview | BB84 Simulator, Circuit Lab, Encryption Lab, Research, Learn BB84, and Home | Show the six-page structure and separate teaching circuits from the full transmission flow. |
| 4. Quantum concepts | Z and X bases, the four states, Hadamard and X, measurement, and intercept-resend | Draw the four states and show `outputs/day12/screenshots/12-circuit-teaching-result.png`. Explain the ideal 25% result as one-half wrong basis times one-half wrong bit after sifting. |
| 5. Tools and technologies | Python, Qiskit 2.x, Aer, NumPy, Matplotlib, FastAPI, browser JavaScript | Aer executes Qiskit circuits on a classical computer. Pydantic validates API inputs. |
| 6. Methodology and implementation | Alice → Eve optional → Bob → sift → sample → compare QBER | Show the protocol diagram from `docs/architecture.md`. Each transmitted signal has one shot. Repeated teaching shots illustrate probability. |
| 7. Annotated code | State preparation, basis matching, and the audit decision | Use short excerpts from `src/q_sentinel/circuits.py`, `sifting.py`, and `auditor.py`. Point at the line that removes publicly disclosed positions and explain the insufficient-sample case. |
| 8. Results and outputs | 305 transmissions, 100 paired audits, zero failures. Full interception mean full sifted error: **25.03% observed**, **25% predicted**. | Show `outputs/day8/interception_mean_qber.svg`; explain that plotted public sample estimates and simulator-only full errors can differ. |
| 9. Observations and learnings | When Eve was disabled, **19/20** trials at 15% gate and readout noise aborted. Disclosing 8 → 128 bits reduced mean absolute estimation error from **10.43 → 2.35 percentage points** and mean undisclosed bits from **249.55 → 129.55**. | Use `outputs/day8/noise_abort_frequency.svg` and `outputs/day8/sample_size_estimation_error.svg`. Explain that the same transmissions were re-audited. |
| 10. Message demonstration and QA | Bob recovered the complete harmless demo message `Hi 🚀` after 56 candidate bits were consumed. 265 Python and 8 JavaScript tests passed in the final local regression. | Use the local-only `outputs/day12/screenshots/11-encryption-round-trip.png` for authorized review, or show only the recovery confirmation live. Keep ciphertext, candidate bits, cookie values, and seed combinations out of the slides. |
| 11. Challenges and limitations | Finite samples, overlapping sources of disturbance, modeled noise, provisional bits, and remaining platform checks | Explain why a sampled pass can miss errors. Show how isolated sequential Windows verification avoided interference from third-party pytest plugins. |
| 12. Conclusion and future scope | BB84 makes disturbance measurable. Future demonstrations could cover authenticated classical exchanges, reconciliation, privacy amplification, and hardware comparison. | End with one takeaway and credit the project sources and assistance. |

## Code excerpts to prepare

- In `circuits.py`, show the preparation gate calls: X flips the starting bit and H changes the basis. Add the corresponding X-basis measurement H from `bob.py`.
- In `sifting.py`, show the comparison of Alice's and Bob's basis arrays and how the resulting mask retains positions.
- In `auditor.py`, show the branch at `qber >= threshold`, plus the sampling/removal code. In `encryption.py`, show where the cursor advances and the separate Bob recovery operation. Explain that XOR is classical.

## Sources and acknowledgement

Credit Ipshita Roy as the author. Disclose that OpenAI Codex assisted with implementation, testing, verification, and documentation. Cite the locally supplied handbook and guidelines by title and section. Add primary and tool references as appropriate. [Bennett and Brassard](https://arxiv.org/abs/2003.06557) · [Shor and Preskill](https://arxiv.org/abs/quant-ph/0003004) · [Qiskit Aer noise models](https://qiskit.github.io/qiskit-aer/tutorials/3_building_noise_models.html)

The supporting material refers to local workspace paths. Review what goes to the authorized evaluator separately from what goes in the public repository.
