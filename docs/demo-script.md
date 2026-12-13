# Live demonstration script

**Target duration: 6 minutes 30 seconds.**

Before presenting, start `python serve.py`, open the homepage locally, and keep the saved evidence and benchmark figures ready. Use the staged URL only after HTTPS verification. Leave the Simulator history clear if it contains earlier practice runs. Use harmless text in Encryption Lab.

| Time | Action and talking points |
| --- | --- |
| 0:00–0:35 | Introduce Q-Sentinel as an Intermediate Project 14 teaching simulator. Show Home and explain that Qiskit builds circuits while Aer simulates them. |
| 0:35–1:25 | Open Simulator. Select **Ideal**, 256 signals, 25% verification, 11% threshold, and seed 123. Run and save the aggregate result. Day 13A observed 122 sifted, 30 disclosed, and 0 mismatches. |
| 1:25–2:10 | Select **Eve**, 50% interception and zero noise, with the same signal count, verification, threshold, and seed. Run and save. Day 13A observed 119 intercepted, 3/30 sample mismatches, **10.00%**, below the example threshold. A finite sample can miss disturbance. |
| 2:10–2:55 | Select **Noise** with Eve off, 2% gate and 2% readout settings and the same other controls. Run and save. Day 13A observed 4/30 mismatches, **13.33%**, and an abort. Explain that this run had no Eve. |
| 2:55–3:25 | Open the history comparison. Select the three saved runs and point to QBER, disclosed count, and decision. Explain why a single outcome cannot establish the source of disturbance. |
| 3:25–4:20 | Open Circuit Lab. Prepare minus using bit 1 in X. Identify X then H. Measure in X with Eve disabled, then explore Eve measuring in Z and Bob measuring in Z over 128 shots. The mismatched measurement split varies between runs. The Day 13A smoke recorded 65 zeros and 63 ones in its interrupted teaching run. |
| 4:20–5:15 | In Encryption Lab create an ideal audited session at 512 signals. Check available bits before entering `Hi 🚀` (7 UTF-8 bytes, or 56 bits). Click Encrypt and then Recover. Show Bob's exact recovery and the bits consumed. Stop at the recovery status when screenshots will be shared. Below-threshold candidates are provisional and finite. |
| 5:15–6:05 | In Research show the full interception, noise-only, and sample-size plots. State 305 completed transmissions, 100 paired audits, 25.03% observed versus 25% theoretical full sifted error, and 19/20 noise-only aborts at the 15% settings. |
| 6:05–6:30 | Close with the limits: simulated circuits, finite samples, no error reconciliation or privacy amplification. Mention those two steps and hardware comparisons as future work. |

The three pinned-seed runs are known examples from the verified environment. Exact unseeded results can vary. If a fresh Encryption Lab run is ineligible or short of bits, clear the session, retry under ideal settings, or use the fallback.

## Fallback if the application is unavailable

Use `outputs/day12/screenshots/01-home-desktop.png` for the introduction, `13-experiment-comparison.png` for the three examples, and `12-circuit-teaching-result.png` for measurement. The local-only `11-encryption-round-trip.png` supports the recovery result. Show only a cropped recovery confirmation or describe the verified result when presenting material publicly. Open `outputs/day8/interception_mean_qber.svg`, `noise_abort_frequency.svg`, and `sample_size_estimation_error.svg` for the conclusion. Use [project findings](project-findings.md) to keep the theory and saved results distinct.
