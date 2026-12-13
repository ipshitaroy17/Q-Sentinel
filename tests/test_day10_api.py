"""Exercise the notebook API using small Aer runs and deterministic checks."""

import asyncio
import csv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean
from uuid import uuid4

from q_sentinel.api.application import create_app
from q_sentinel.api.services import Sessions

import httpx
import pytest

ACTION = {"X-QSentinel-Action": "1"}
PATH = "/api/encryption/"


class TestClient:
    """Use HTTPX's in-process ASGI transport without a blocking portal."""

    __test__ = False

    def __init__(self, app, base_url="http://testserver"):
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url=base_url, timeout=15,
        )

    def __enter__(self):
        return self

    def __exit__(self, *args):
        asyncio.run(self.client.aclose())

    def get(self, path, **kwargs):
        return asyncio.run(self.client.get(path, **kwargs))

    def post(self, path, **kwargs):
        return asyncio.run(self.client.post(path, **kwargs))

    def delete(self, path, **kwargs):
        return asyncio.run(self.client.delete(path, **kwargs))


@pytest.fixture
def client():
    with TestClient(create_app(allowed_hosts=["testserver"])) as instance:
        yield instance


def test_render_public_origin_and_cookie_ignore_forwarding_headers(monkeypatch):
    hostname = "q-sentinel-example.onrender.com"
    monkeypatch.setenv("RENDER_EXTERNAL_URL", f"https://{hostname}")
    # ASGI receives internal HTTP after the Render edge terminates TLS.
    with TestClient(create_app(), f"http://{hostname}") as instance:
        headers = {**ACTION, "Origin": f"https://{hostname}", "X-Forwarded-Proto": "http",
                   "X-Forwarded-Host": "other.example"}
        created = instance.post(PATH + "session", json={"signals": 32}, headers=headers)
        assert created.status_code == 200
        attributes = {item.strip().lower() for item in created.headers["set-cookie"].split(";")[1:]}
        assert {"secure", "httponly", "samesite=strict", "max-age=1800", "path=/api/encryption"} <= attributes
        for origin in (f"http://{hostname}", "https://other.example"):
            denied = instance.post(PATH + "session", json={"signals": 32}, headers={**headers, "Origin": origin})
            assert denied.status_code == 403
        cleared = instance.delete(PATH + "session", headers=headers)
        assert cleared.status_code == 204 and "; Secure" in cleared.headers["set-cookie"]
    with TestClient(create_app(), "http://127.0.0.1") as instance:
        assert instance.get("/api/health").status_code == 200
        assert instance.post(PATH + "session", json={"signals": 32}, headers=ACTION).status_code == 403
    with TestClient(create_app(), "http://other.example") as instance:
        assert instance.get("/").status_code == 400


@pytest.mark.parametrize("url", ["http://lab.onrender.com", "https://lab.onrender.com.evil.example"])
def test_render_rejects_noncanonical_external_url(monkeypatch, url):
    monkeypatch.setenv("RENDER_EXTERNAL_URL", url)
    with pytest.raises(RuntimeError, match="service URL"):
        create_app()


@pytest.mark.parametrize("path", ["/", "/simulator", "/circuit-lab", "/encryption-lab", "/research", "/learn"])
def test_route_has_real_navigation_and_module(client, path):
    response = client.get(path)
    assert response.status_code == 200
    assert f'href="{path}" aria-current="page"' in response.text
    assert 'type="module"' in response.text
    assert "MockEngine" not in response.text


def test_health_static_and_evidence(client):
    assert client.get("/api/health").json()["status"] == "ok"
    assert "--paper:#F4EFE6" in client.get("/static/css/common.css").text
    summary = client.get("/api/research/summary").json()
    assert summary["transmissions"] == {"completed": 305, "failed": 0, "pending": 0}
    assert summary["paired_audits"]["completed"] == 100
    data = client.get("/api/research/interception").json()
    assert len(data["rows"]) == 5 and float(data["rows"][-1]["mean_qber_ci95_high"]) > 0
    response = client.get("/api/research/download/raw_trials.csv")
    assert response.status_code == 200 and len(response.text.splitlines()) == 306
    assert "attachment" in response.headers["content-disposition"]
    assert client.get("/api/research/download/interception_mean_qber.svg").status_code == 200
    assert client.get("/api/research/download/day9_results.json").status_code == 404
    assert client.get("/api/research/download/%2e%2e%2fday9_results.json").status_code == 404


def test_missing_benchmark_files_are_structured(tmp_path):
    with TestClient(create_app(research_dir=tmp_path, allowed_hosts=["testserver"])) as client:
        assert client.get("/research").status_code == 200
        for path in ("summary", "interception", "download/raw_trials.csv"):
            response = client.get("/api/research/" + path)
            assert response.status_code == 404
            assert response.json()["error"]["code"] == "ARTIFACT_MISSING"


@pytest.mark.parametrize(("interception", "noise"), [(0, 0), (1, 0), (0, .02), (1, .02)])
def test_real_simulation_modes(client, interception, noise):
    payload = dict(signals=96, seed=450, interception=interception, gate_noise=noise, readout_noise=noise)
    response = client.post("/api/simulate", json=payload, headers=ACTION)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["configuration"]["seed"] == 450 and data["seconds"] > 0
    assert data["intercepted"] == 96*interception
    assert data["sifted"] + data["discarded"] == 96
    assert data["disclosed"] + data["undisclosed"] == data["sifted"]
    assert data["qber"] == data["mismatches"] / data["disclosed"]
    assert (data["decision"] == "ABORT") == (data["qber"] >= .11)
    assert "candidate_keys" not in data
    if not interception and not noise:
        assert data["decision"] == "BELOW_THRESHOLD" and data["qber"] == 0


@pytest.mark.parametrize("payload", [{"signals": 4097}, {"interception": 2}, {"readout_noise": -1},
                                    {"threshold": "NaN"}, {"seed": -1}, {"verification": 1.01},
                                    {"sample_size": -1}, {"signals": True}])
def test_config_validation_and_same_origin(client, payload):
    response = client.post("/api/simulate", json=payload, headers=ACTION)
    assert response.status_code == 422 and response.json()["error"]["code"] == "VALIDATION"
    assert client.post("/api/simulate", json={}, headers={**ACTION, "Origin": "https://example.org"}).status_code == 403


def test_inconclusive_actual_audit(client):
    result = client.post("/api/simulate", json={"signals": 32, "seed": 4, "sample_size": 0}, headers=ACTION).json()
    assert result["decision"] == "INCONCLUSIVE" and result["qber"] is None


def test_circuit_preparation_and_repeated_actual_eve_experiment(client):
    payload = {"bit":1, "alice":"X", "bob":"X", "eve":"Z"}
    prepared = client.post("/api/circuits/prepare", json=payload, headers=ACTION).json()
    assert prepared["bloch"] == [-1, 0, 0] and prepared["ket"] == "|−⟩"
    assert prepared["theory"] == [.5, .5] and "b" not in prepared["gates"]
    result = client.post("/api/circuits/measure", json={**payload,"shots":64,"seed":5}, headers=ACTION).json()
    assert sum(result["counts"]) == 64 and all(result["counts"])
    assert result["gates"]["a"] == ["x", "h"] and result["gates"]["b"][-1] == "measure"
    assert result["replacement"] in ("|0⟩", "|1⟩")
    assert client.post("/api/circuits/measure", json={"shots":5000}, headers=ACTION).status_code == 422


def test_utf8_private_cookie_duplicate_and_isolation():
    app = create_app(allowed_hosts=["testserver"])
    with TestClient(app) as alice, TestClient(app) as other:
        start = alice.post(PATH+"session", json={"signals":512}, headers=ACTION)
        assert start.status_code == 200, start.text
        cookie = start.headers["set-cookie"].lower()
        assert "httponly" in cookie and "samesite=strict" in cookie
        assert start.json()["eligible"] and "candidate_keys" not in start.text
        text = "café 🚀"
        request = {"message":text, "request_id":str(uuid4())}
        response = alice.post(PATH+"encrypt", json=request, headers=ACTION)
        assert response.status_code == 200, response.text
        result = response.json()
        assert text not in response.text and result["state"]["consumed"] == len(text.encode())*8
        assert alice.post(PATH+"encrypt", json=request, headers=ACTION).json() == result
        assert alice.post(PATH+"encrypt", json={**request,"message":"other"}, headers=ACTION).status_code == 409
        receipt = {"message_id":result["message_id"]}
        assert other.post(PATH+"decrypt", json=receipt, headers=ACTION).status_code == 404
        assert alice.post(PATH+"decrypt", json=receipt, headers=ACTION).json() == {"recovered":text,"verified":True}
        assert alice.get(PATH+"session").json()["consumed"] == result["state"]["consumed"]
        assert alice.delete(PATH+"session", headers=ACTION).status_code == 204
        assert alice.get(PATH+"session").status_code == 404


def test_candidate_shortage_expiry_and_utf8_byte_limit():
    time = [1.]
    store = Sessions(ttl=10, clock=lambda: time[0])
    with TestClient(create_app(sessions=store, allowed_hosts=["testserver"])) as client:
        assert client.post(PATH+"session", json={"signals":64}, headers=ACTION).status_code == 200
        request = {"message":"x"*32, "request_id":str(uuid4())}
        rejected = client.post(PATH+"encrypt", json=request, headers=ACTION)
        assert rejected.status_code == 409 and rejected.json()["error"]["code"] == "INSUFFICIENT_BITS"
        assert client.get(PATH+"session").json()["consumed"] == 0
        rejected = client.post(PATH+"encrypt", json={**request,"message":"🚀"*33}, headers=ACTION)
        assert rejected.status_code == 422 and "🚀" not in rejected.text
        time[0] += 11
        assert client.get(PATH+"session").status_code == 404 and not store.entries


@pytest.mark.parametrize("disturbance", [{"eve":True}, {"noise":True}])
def test_disturbance_withholds_all_usable_candidate_material(client, disturbance):
    response = client.post(PATH+"session", json={"signals":64,**disturbance}, headers=ACTION)
    assert response.status_code == 200
    assert not response.json()["eligible"] and response.json()["unused"] == 0
    rejected = client.post(PATH+"encrypt", json={"message":"x","request_id":str(uuid4())}, headers=ACTION)
    assert rejected.status_code == 409


def test_day12_invalid_request_bodies(client):
    headers = {**ACTION, "Content-Type": "application/json"}
    for body in ('{"signals":', '{"interception": NaN}', '{"threshold": Infinity}'):
        response = client.post("/api/simulate", content=body, headers=headers)
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION"
    response = client.post(PATH+"encrypt", json={"message":"","request_id":str(uuid4())}, headers=ACTION)
    assert response.status_code == 422
    assert client.delete("/api/simulate", headers=ACTION).status_code == 405


def test_day12_malformed_research_is_unavailable(tmp_path):
    (tmp_path/"noise_summary.csv").write_text("wrong,columns\nbad,NaN\n", encoding="utf-8")
    (tmp_path/"day8_results.json").write_text('{"conditions":null}', encoding="utf-8")
    with TestClient(create_app(research_dir=tmp_path, allowed_hosts=["testserver"])) as client:
        for endpoint in ("noise","summary"):
            response = client.get("/api/research/"+endpoint)
            assert response.status_code == 503
            assert response.json()["error"]["code"] == "EVIDENCE_INVALID"
            assert str(tmp_path) not in response.text


def test_day12_all_downloads_and_saved_means(client):
    summary = client.get("/api/research/summary").json()
    root = Path(__file__).resolve().parents[1] / "outputs" / "day8"
    assert len(summary["artifacts"]) == 30
    for name in summary["artifacts"]:
        response = client.get("/api/research/download/"+name)
        assert response.status_code == 200 and response.content == (root/name).read_bytes()
    for path in ("interception","noise","combined","performance","sample-size","statistics"):
        assert client.get("/api/research/"+path).status_code == 200
    with (root/"raw_trials.csv").open(encoding="utf-8", newline="") as stream:
        raw = list(csv.DictReader(stream))
    with (root/"sample_size_trials.csv").open(encoding="utf-8", newline="") as stream:
        pairs = list(csv.DictReader(stream))
    assert len(raw) == len({row["trial_id"] for row in raw}) == 305
    assert len(pairs) == 100 and all(row["status"]=="completed" for row in raw+pairs)
    for condition in summary["conditions"]:
        group=[row for row in raw if row["condition"] == condition["condition"]]
        assert len(group) == condition["completed"]
        for field in ("sample_qber", "seconds", "full_error_simulator_only"):
            target = "mean_qber" if field == "sample_qber" else "mean_"+field
            assert mean(float(row[field]) for row in group) == pytest.approx(condition[target])
    full = next(c for c in summary["conditions"] if c["condition"]=="A100")
    assert round(full["mean_full_error_simulator_only"]*100,2)==25.03
    for row in client.get("/api/research/sample-size").json()["rows"]:
        observed=[float(p["absolute_error"]) for p in pairs if p["requested_size"]==row["requested_size"]]
        assert len(observed)==20 and mean(observed)==pytest.approx(float(row["mean_absolute_error"]))


def test_day12_concurrent_duplicate_and_process_local_session():
    app = create_app(allowed_hosts=["testserver"])
    with TestClient(app) as client:
        response=client.post(PATH+"session", json={"signals":1024},headers=ACTION)
        assert response.json()["eligible"]
        token=response.cookies.get("qs_candidate_session")
    text="नमस्ते! 🚀"
    request={"message":text,"request_id":str(uuid4())}
    authorization={**ACTION,"Cookie":"qs_candidate_session="+token}

    def send():
        with TestClient(app) as client:
            response=client.post(PATH+"encrypt",json=request,headers=authorization)
            assert response.status_code==200 and text not in response.text
            return response.json()

    with ThreadPoolExecutor(max_workers=2) as workers:
        first,second=workers.map(lambda _:send(),range(2))
    assert first==second and first["state"]["consumed"]==len(text.encode("utf-8"))*8
    with TestClient(create_app(allowed_hosts=["testserver"])) as restarted:
        assert restarted.get(PATH+"session",headers=authorization).status_code==404
