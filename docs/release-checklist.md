# Q-Sentinel release checklist

## Local evidence

- [x] Day 13A passed 265 Python tests and 8 JavaScript tests. `pip check` reported no broken requirements.
- [x] Day 13A checked 24 Chrome layouts, six pages, live ideal/interception/noise runs, Circuit Lab, encryption, and all 30 byte-identical research downloads.
- [x] Day 12 checked 30 layouts and 30 research downloads. The 104 items in its preservation manifest matched again on Day 13A.
- [x] Prepared the proposed publication allowlist and single-worker container configuration.

## Clean Linux installation

Use an authorized glibc-based Linux x86-64 staging machine. The container option is below. Use a fresh copy of the proposed release files and a new isolated virtual environment, from the repository root.

```sh
python3.13 -m venv .venv-linux
. .venv-linux/bin/activate
python --version
python -m pip install --only-binary=:all: -r requirements-web.txt
python -m pip check
python -c 'import platform, numpy, qiskit, qiskit_aer; print(platform.machine(), platform.libc_ver(), numpy.__version__, qiskit.__version__, qiskit_aer.__version__)'
HOST=127.0.0.1 PORT=8000 python serve.py
```

In a second terminal, from the same repository root:

```sh
base=http://127.0.0.1:8000
curl --fail --silent --show-error "$base/api/health"
for route in / /simulator /circuit-lab /encryption-lab /research /learn /static/css/common.css; do
  curl --fail --silent --show-error "$base$route" >/dev/null || exit 1
done
BASE="$base" python3.13 - <<'PY'
import json
import os
from pathlib import Path
from urllib.request import urlopen

base = os.environ["BASE"]
with urlopen(f"{base}/api/research/summary", timeout=10) as reply:
    research = json.load(reply)
assert research["transmissions"]["completed"] == 305
assert research["paired_audits"]["completed"] == 100
assert len(research["artifacts"]) == len(set(research["artifacts"])) == 30
for name in research["artifacts"]:
    with urlopen(f"{base}/api/research/download/{name}", timeout=10) as reply:
        assert reply.read() == (Path("outputs/day8") / name).read_bytes(), name
print("Verified 30 research downloads against the release files.")
PY
```

Open the six pages through a local browser or an authorized port forward and follow the [demo script](demo-script.md) through the three simulations, Circuit Lab, and the encryption round trip. Record actual QBER numerator and denominator, decisions, circuit counts, and whether the harmless message was recovered. If there is a local Chrome executable and the authorized design references are present, the existing harness can run those workflows automatically:

```sh
QS_CHROME=/usr/bin/google-chrome QS_URL=http://127.0.0.1:8000 \
  QS_OUTPUT=outputs/linux-smoke QS_DAY11=1 node tests/browser_day10.mjs
```

For the full regression, use a separate Linux environment so it cannot supply accidental runtime dependencies. Run one command at a time.

```sh
python3.13 -m venv .venv-linux-tests
. .venv-linux-tests/bin/activate
python -m pip install -r requirements.txt -r requirements-web.txt
PYTHONPATH=src PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -p no:anyio -v
node --test tests/experiment_history.test.mjs
python -m pip check
```

## Container path

Use an authorized Docker host. Check the configured port and health probe by running with a nondefault port inside the image. Leave it running for the same page, download, and browser checks. Stop the container afterward.

```sh
docker build --platform linux/amd64 -t q-sentinel:1.0.0 .
docker run --rm -d --name q-sentinel-stage -p 127.0.0.1:8000:8013 -e PORT=8013 q-sentinel:1.0.0
docker inspect --format '{{.State.Health.Status}}' q-sentinel-stage
docker exec q-sentinel-stage id
curl --fail --silent --show-error http://127.0.0.1:8000/api/health
# Run the same checks above, then:
docker stop q-sentinel-stage
```

Wait for status `healthy`. Verify the expected UID 10001 and record actual build, architecture, resolved package versions, asset checks, live results, and health response. Retain installation logs without secrets. CPython 3.13 direct requirements are pinned. Record the resolved transitive versions and base image digest from the successful build for repeatability. [Docker build context](https://docs.docker.com/build/concepts/context/) · [Dockerfile reference](https://docs.docker.com/reference/dockerfile/)

## HTTPS and reverse proxy

Use one backend instance and one Uvicorn worker with `python serve.py`. Give the process the platform-provided `PORT`, set `HOST` to the required bind address, and restrict direct upstream access to the proxy. Set `QS_ALLOWED_HOSTS` to the explicit external hostnames and `QS_TRUSTED_PROXY_IPS` to the actual proxy IPs or trusted CIDRs. At the proxy, terminate TLS, preserve the public Host, replace incoming forwarded headers and set `X-Forwarded-Proto: https` from the TLS connection. Configure HTTPS redirects and use `/api/health` for a lightweight health probe. Health confirms the server can answer. A separate live simulation checks Aer execution. [Uvicorn settings](https://uvicorn.dev/settings/) · [Uvicorn deployment](https://uvicorn.dev/deployment/)

The session cookie is `HttpOnly`, `SameSite=Strict`, scoped to `/api/encryption`, with a fixed 1,800-second lifetime. FastAPI sets `Secure` when the request scheme resolves to HTTPS. Session and message ownership are bound to the opaque cookie. Mutating API requests require `X-QSentinel-Action: 1` and a matching origin when the browser sends Origin. POST bodies require JSON with a length capped at 8,192 bytes. Forward the original public Host and scheme so this comparison works. Session responses are marked `Cache-Control: no-store`.

Bound the proxy's request sizes, concurrent requests, request rates, and upstream timeout. Choose a timeout using measured staging latency. The app allows 2,048 simulation signals, 1,024 Circuit Lab shots, 4,096 encryption-session signals, 128 message bytes, 32 active sessions, and one Aer workload at a time. Expect a controlled 503 for saturation. The launcher disables application access logs and the API uses controlled error messages. Disable request and response body capture and cookie logging in proxy logs, traces, and error reporting. Retain only the diagnostics needed to verify the release.

### Staging verification

1. [ ] Open the public HTTPS URL, verify the certificate and HTTP redirect, and check the health response.
2. [ ] Open all six routes via navigation and direct reloads.
3. [ ] Verify static CSS, JavaScript, fonts, and SVGs load on the same origin.
4. [ ] Run seeded ideal, Eve, and noise simulations, plus an independent Circuit Lab measurement. Record real outputs.
5. [ ] Create an eligible encryption session and inspect the cookie flags, scope, and 1,800-second lifetime without recording its value.
6. [ ] Encrypt and recover a harmless UTF-8 message. Confirm a refresh preserves the session and malformed/origin-mismatched input returns a controlled error.
7. [ ] Use a second clean browser context. Verify it cannot use the first context's session or recover its message.
8. [ ] Open Research, confirm the benchmark counts, and fetch all 30 allowlisted downloads. Check unknown artifact names return 404.
9. [ ] Check mobile layout and navigation at 390 px and 320 px, including Simulator and Encryption Lab result panels.
10. [ ] Check browser console, failed network requests, and proxy/application logs. Verify telemetry omits bodies and cookie values.
11. [ ] Wait through the fixed lifetime of one test session, then confirm access is gone and a fresh session can be started.
12. [ ] On isolated staging, overlap two Aer calls to check busy handling. Fill 32 independent sessions with small batches, check controlled capacity rejection on the next create, then clear test sessions and verify service recovery.

## Before GitHub publication

- [ ] Approve the proposed file list, affiliation, and redistribution rights in the [publication audit](publication-audit.md). Decide the project license and retain bundled asset notices.
- [ ] Review a complete staged diff. Use the audited commands for an initial commit and tag only after approval. Omit copyright-restricted PDFs, original design references, private teaching output, and local environment material.
- [ ] Verify installation from a clean release copy and review package advisories at the staging date.

## Internship submission

- [ ] Confirm the official Google Form and deadline. The supplied PDF lists December 25, 2026 and contains a placeholder form link.
- [ ] Prepare one individual submission with accessible source, reviewed evidence, and the required presentation. Confirm evaluation permissions on every shared link.
- [ ] Rehearse the [demo](demo-script.md) and cover the [presentation plan](presentation-plan.md), including AI attribution and limits.
