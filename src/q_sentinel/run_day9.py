"""Run and export the Day 9 BB84 message encryption teaching examples."""

import csv
from dataclasses import asdict
import json
from pathlib import Path

from q_sentinel.encryption import CandidateKeySession, EncryptionRejected, encrypt_bits, run_message_demo
from q_sentinel.noise import NoiseConfig
from q_sentinel.protocol import run_ideal_bb84_session
from q_sentinel.visualization import save_day9_figures

OUTPUT_DIR = Path(__file__).resolve().parents[2] / "outputs" / "day9"


def _write_csv(name: str, rows: list[dict]) -> None:
    with (OUTPUT_DIR / name).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _rejection(label, operation, code, audit, *, consumed_bits=0, unused_bits=None):
    row = {
        "case": label, "sample_qber": audit.sample_qber, "audit_decision": audit.decision.value,
        "consumed_bits_before_attempt": consumed_bits, "unused_bits_before_attempt": unused_bits,
        "expected_code": code, "actual_code": None, "rejected_as_expected": False, "reason": "",
    }
    try:
        operation()
    except EncryptionRejected as exc:
        row.update(actual_code=exc.code, rejected_as_expected=exc.code == code, reason=str(exc))
    return row


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    messages = ("HELLO", "Hello World", "Quantum Computing", "नमस्ते, café! 🚀")
    successes = []
    for seed, text in enumerate(messages, 90001):
        result = run_message_demo(text, seed=seed)
        successes.append({"seed": seed, **asdict(result)})
        print(f"{ascii(text)} | {result.transmitted_signals} signals | "
              f"{result.ciphertext_hex} | round trip {result.successful}", flush=True)

    eve = run_ideal_bb84_session(256, seed=90101, interception_probability=.01)
    noise = run_ideal_bb84_session(256, seed=90102, noise=NoiseConfig(.02, .02))
    abort = run_ideal_bb84_session(512, seed=90103, interception_probability=1)
    reuse_session = run_ideal_bb84_session(96, seed=90104)
    consumer = CandidateKeySession(reuse_session)
    first = consumer.encrypt_message("A")
    second = consumer.encrypt_message("B")
    too_long = "C" * (consumer.unused_bits // 8 + 1)
    rejections = [
        _rejection("Eve enabled", lambda: CandidateKeySession(eve), "EVE_ENABLED", eve.audit),
        _rejection("Noise enabled", lambda: CandidateKeySession(noise), "NON_IDEAL_BACKEND", noise.audit),
        _rejection("Aborted audit", lambda: CandidateKeySession(abort), "ABORT", abort.audit),
        _rejection("Insufficient remaining bits", lambda: consumer.encrypt_message(too_long),
                   "INSUFFICIENT_BITS", reuse_session.audit,
                   consumed_bits=consumer.consumed_bits, unused_bits=consumer.unused_bits),
        _rejection("Reopen claimed session", lambda: CandidateKeySession(reuse_session),
                   "ALREADY_CLAIMED", reuse_session.audit,
                   consumed_bits=consumer.consumed_bits, unused_bits=consumer.unused_bits),
    ]
    for row in rejections:
        print(f"{row['case']} | {row['audit_decision']} | {row['actual_code']}", flush=True)

    # The truth table uses abstract single bits, with no simulator key values.
    truth = [
        {"message_bit": a, "illustrative_key_bit": b, "ciphertext_bit": int(encrypt_bits([a], [b])[0])}
        for a in (0, 1) for b in (0, 1)
    ]
    _write_csv("day9_encryption_results.csv", successes)
    _write_csv("day9_rejection_tests.csv", rejections)
    _write_csv("day9_xor_truth_table.csv", truth)
    figures = save_day9_figures(successes, OUTPUT_DIR)
    reuse_check = (
        first.successful and second.successful and first.candidate_offset == 0
        and second.candidate_offset == first.consumed_bits
        and consumer.consumed_bits == second.consumed_bits
    )
    record = {
        "scope": "Educational simulator. The summary contains no raw candidate bits.",
        "message_demos": successes,
        "rejection_tests": rejections,
        "reuse_demo": {
            "seed": 90104,
            "messages": [asdict(first), asdict(second)],
            "distinct_offsets_verified": reuse_check,
            "initial_bits": consumer.original_bits,
            "consumed_bits": consumer.consumed_bits,
            "unused_bits": consumer.unused_bits,
        },
        "rejection_setup": {"eve_seed": 90101, "eve_probability": .01, "noise_seed": 90102,
                            "gate_and_readout_noise": .02, "abort_seed": 90103, "abort_eve_probability": 1},
        "figures": figures,
    }
    (OUTPUT_DIR / "day9_results.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8",
    )
    passed = reuse_check and all(row["successful"] for row in successes) and all(
        row["rejected_as_expected"] for row in rejections
    )
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
