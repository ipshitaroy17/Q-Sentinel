"""Run a bounded smoke check against a real release server using the standard library."""

import argparse
from hashlib import sha256
from http.cookiejar import CookieJar
import json
from pathlib import Path
import re
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.request import HTTPCookieProcessor, Request, build_opener
from uuid import uuid4


PAGES = ("/", "/simulator", "/circuit-lab", "/encryption-lab", "/research", "/learn")
DATASETS = ("interception", "noise", "combined", "sample-size", "performance", "statistics")
ENCRYPTION = "/api/encryption/"


def request(client, base, path, *, payload=None, method=None, status=200, timeout=45):
    headers = {}
    if payload is not None or method == "DELETE":
        headers = {"X-QSentinel-Action": "1", "Origin": base, "Content-Type": "application/json"}
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    try:
        response = client.open(Request(base + path, data=body, headers=headers, method=method), timeout=timeout)
    except HTTPError as error:
        response = error
    with response:
        assert response.status == status, f"{path} returned HTTP {response.status}; expected {status}"
        return response.read()


def wait_for_health(client, base):
    deadline = monotonic() + 150
    while monotonic() < deadline:
        try:
            if json.loads(request(client, base, "/api/health", timeout=2)) == {"status": "ok", "simulator": "Qiskit Aer"}:
                return
        except (OSError, URLError, ValueError, AssertionError):
            sleep(1)
    raise SystemExit("Q-Sentinel did not become healthy within 150 seconds")


def check_simulator(client, base):
    modes = {
        "ideal": {},
        "intercepted": {"interception": 1.0},
        "noisy": {"gate_noise": 0.05, "readout_noise": 0.05},
    }
    for mode, settings in modes.items():
        started = monotonic()
        result = json.loads(request(client, base, "/api/simulate",
                                    payload={"signals": 128, "seed": 123, **settings}))
        assert 0 < result["disclosed"] <= result["sifted"] <= 128
        assert result["qber"] == result["mismatches"] / result["disclosed"]
        assert result["decision"] == ("ABORT" if result["qber"] >= 0.11 else "BELOW_THRESHOLD")
        assert result["intercepted"] == (128 if mode == "intercepted" else 0)
        if mode == "ideal":
            assert result["qber"] == 0
        print(f"{mode}: {result['mismatches']}/{result['disclosed']} mismatches, "
              f"QBER {result['qber']:.2%}, {result['decision']}, {monotonic() - started:.3f}s HTTP")

    circuit = json.loads(request(client, base, "/api/circuits/measure",
                                 payload={"bit": 1, "alice": "X", "bob": "X", "shots": 32, "seed": 123}))
    assert circuit["shots"] == 32 and circuit["gates"]["a"] == ["x", "h"]
    assert circuit["counts"] == [0, 32]
    print("Circuit Lab: X then H prepared the minus state; 0 zeros and 32 ones in the matching basis")


def check_encryption(client, base):
    session = json.loads(request(client, base, ENCRYPTION + "session", payload={"signals": 256}))
    assert session["eligible"] and session["unused"] >= 56
    try:
        message = "Hi 🚀"
        payload = {"message": message, "request_id": str(uuid4())}
        encrypted = json.loads(request(client, base, ENCRYPTION + "encrypt", payload=payload))
        assert encrypted["utf8_bytes"] == 7 and encrypted["state"]["consumed"] == 56
        repeated = json.loads(request(client, base, ENCRYPTION + "encrypt", payload=payload))
        assert repeated == encrypted, "Retry changed the encryption result"
        refreshed = json.loads(request(client, base, ENCRYPTION + "session"))
        assert refreshed["unused"] == session["unused"] - 56 and refreshed["consumed"] == 56
        reference = {"message_id": encrypted["message_id"]}
        recovered = json.loads(request(client, base, ENCRYPTION + "decrypt", payload=reference))
        assert recovered["verified"] and recovered["recovered"] == message, "Unicode round trip failed"
        stranger = build_opener(HTTPCookieProcessor(CookieJar()))
        request(stranger, base, ENCRYPTION + "decrypt", payload=reference, status=404)
    finally:
        request(client, base, ENCRYPTION + "session", method="DELETE", status=204)
    print("Encryption: verified seven UTF-8 bytes, 56 bits consumed, retry idempotency and session isolation")


def check_research(client, base, evidence):
    summary = json.loads(request(client, base, "/api/research/summary"))
    assert summary["transmissions"] == {"completed": 305, "failed": 0, "pending": 0}
    assert summary["paired_audits"]["completed"] == 100
    for dataset in DATASETS:
        rows = json.loads(request(client, base, "/api/research/" + dataset))["rows"]
        assert rows
        if dataset == "interception":
            assert float(rows[-1]["mean_qber_ci95_high"]) >= float(rows[-1]["mean_qber_ci95_low"])

    approved = {path.name for path in evidence.iterdir() if path.is_file()
                and path.suffix in {".csv", ".json", ".svg", ".png"}}
    names = summary["artifacts"]
    assert len(names) == len(approved) == 30 and set(names) == approved
    for name in names:
        downloaded = request(client, base, "/api/research/download/" + name)
        assert sha256(downloaded).digest() == sha256((evidence / name).read_bytes()).digest(), name
    request(client, base, "/api/research/download/day9_results.json", status=404)
    request(client, base, "/references/Quantum%20Computing%20Projects%20Handbook.pdf", status=404)
    print("Research: 305 transmissions, 100 paired audits, zero failed trials, all 30 download hashes match")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--evidence", type=Path, default=Path("outputs/day8"))
    args = parser.parse_args()
    base = args.url.rstrip("/")
    client = build_opener(HTTPCookieProcessor(CookieJar()))
    wait_for_health(client, base)
    for path in PAGES:
        page = request(client, base, path)
        assert f'href="{path}" aria-current="page"'.encode() in page
    request(client, base, "/missing-notebook-page", status=404)
    for path in ("/static/css/common.css", "/static/js/simulator.js", "/static/assets/q-sentinel.svg"):
        assert request(client, base, path)
    fonts = request(client, base, "/static/css/fonts.css")
    font_paths = re.findall(rb"/static/assets/[A-Za-z0-9_-]+\.woff2", fonts)
    assert font_paths
    for path in sorted(set(font_paths)):
        assert request(client, base, path.decode()).startswith(b"wOF2")
    print("Health, six pages, static assets and custom 404 checked")
    check_simulator(client, base)
    check_encryption(client, base)
    check_research(client, base, args.evidence)


if __name__ == "__main__":
    main()
