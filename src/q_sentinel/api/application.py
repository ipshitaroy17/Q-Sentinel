"""Same-origin notebook pages and FastAPI routes."""

from os import environ
from pathlib import Path
import re

# Initialize the Aer adapter before web dependencies on Windows.
from .services import APIError, Sessions, circuit, simulate

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import research, schemas as s

ROOT = Path(__file__).resolve().parents[3]
WEB = ROOT / "web"
PAGES = {"/": "home", "/simulator": "simulator", "/circuit-lab": "circuit-lab",
         "/encryption-lab": "encryption-lab", "/research": "research", "/learn": "learn"}
COOKIE = "qs_candidate_session"
RENDER_ORIGIN = re.compile(r"https://([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.onrender\.com)/?")
DESCRIPTIONS = {
    "home": "Explore quantum communication in the Q-Sentinel BB84 research notebook.",
    "simulator": "Run and compare BB84 transmissions with interception and simulated noise.",
    "circuit-lab": "Explore the BB84 states and measure real Qiskit circuits with Aer.",
    "encryption-lab": "Follow an audited BB84 candidate session through a classical XOR round trip.",
    "research": "Read the saved Q-Sentinel benchmark findings and download the research figures.",
    "learn": "Practice preparation, measurement, basis sifting, and public verification.",
    "not-found": "Return to the Q-Sentinel notebook from an unavailable page.",
}


def create_app(research_dir=None, sessions=None, allowed_hosts=None):
    app = FastAPI(title="Q-Sentinel Notebook", docs_url=None, redoc_url=None, openapi_url=None)
    hosts = ["localhost", "127.0.0.1", "[::1]"]
    hosts.extend(host.strip() for host in environ.get("QS_ALLOWED_HOSTS", "").split(",") if host.strip())
    render_url = environ.get("RENDER_EXTERNAL_URL")
    render_host = None
    if render_url is not None:
        match = RENDER_ORIGIN.fullmatch(render_url)
        if match is None:
            raise RuntimeError("Expected Render's HTTPS onrender.com service URL.")
        render_host = match.group(1)
        hosts.append(render_host)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts or hosts)
    app.mount("/static", StaticFiles(directory=WEB / "static", check_dir=False), name="static")
    store = sessions if sessions is not None else Sessions()
    evidence = research_dir or ROOT / "outputs" / "day8"

    def public_origin(request):
        # Render redirects HTTP at its edge and forwards HTTPS over internal HTTP.
        # Use its configured public origin without reading client forwarding headers.
        if render_host:
            if request.url.netloc.lower() == render_host:
                return f"https://{render_host}"
            return None
        return f"{request.url.scheme}://{request.url.netloc}"

    def error(status, code, message):
        return JSONResponse({"error": {"code": code, "message": message}}, status_code=status,
                            headers={"Cache-Control": "no-store"})

    @app.exception_handler(APIError)
    async def api_error(_, exc):
        return error(exc.status, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def validation(_, exc):
        fields = ", ".join(".".join(map(str, item["loc"][1:])) or "request" for item in exc.errors())
        return error(422, "VALIDATION", f"Check the format and limits of: {fields}.")

    @app.exception_handler(Exception)
    async def unexpected(_, exc):
        # The framework re-raises handled server errors. Catch request errors in
        # middleware below so server logs never include message-dependent traces.
        return error(500, "REQUEST_FAILED", "The local application could not complete this request.")

    @app.middleware("http")
    async def protect(request: Request, call_next):
        is_api = request.url.path.startswith("/api/")
        if is_api and request.method not in {"GET", "HEAD"}:
            origin = request.headers.get("origin")
            expected = public_origin(request)
            if not expected or request.headers.get("x-qsentinel-action") != "1" or (origin and origin != expected):
                return error(403, "ORIGIN", "Send this action from the local Q-Sentinel page.")
            if request.method == "POST":
                length = request.headers.get("content-length", "")
                if not length.isdecimal() or len(length) > 6 or int(length) > 8192:
                    return error(413, "BODY_LIMIT", "The request body exceeds the local application limit.")
                if request.headers.get("content-type", "").split(";")[0] != "application/json":
                    return error(415, "CONTENT_TYPE", "Send a JSON request.")
        try:
            response = await call_next(request)
        except Exception:
            return error(500, "REQUEST_FAILED", "The local application could not complete this request.")
        if is_api:
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        return response

    def page(path, name, status=200):
        def render():
            body = (WEB / "pages" / f"{name}.html").read_text(encoding="utf-8")
            nav = (WEB / "partials" / "nav.html").read_text(encoding="utf-8")
            nav = nav.replace(f'href="{path}"', f'href="{path}" aria-current="page"')
            footer = (WEB / "partials" / "footer.html").read_text(encoding="utf-8")
            description = DESCRIPTIONS[name]
            metadata = (
                f'<meta name="description" content="{description}">'
                f'<meta property="og:description" content="{description}">'
                '<meta property="og:type" content="website"><meta property="og:site_name" content="Q-Sentinel">'
                f'<meta property="og:title" content="Q-Sentinel · {name.replace("-", " ").title()}">'
            )
            rendered = body.replace("<!-- notebook-nav -->", nav).replace("<!-- notebook-footer -->", footer)
            rendered = rendered.replace("</head>", metadata + "</head>", 1)
            rendered = rendered.replace("<main", '<a class="skip-link" href="#main-content">Skip to main content</a>'
                                        '<main id="main-content" tabindex="-1"', 1)
            return HTMLResponse(rendered, status_code=status)
        return render

    for path, name in PAGES.items():
        app.add_api_route(path, page(path, name), methods=["GET"], name=name, include_in_schema=False)

    @app.exception_handler(StarletteHTTPException)
    async def missing(request, exc):
        if exc.status_code == 404 and request.method == "GET" and not request.url.path.startswith(("/api/", "/static/")):
            return page(None, "not-found", 404)()
        return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers)

    @app.get("/api/health")
    def health():
        return {"status": "ok", "simulator": "Qiskit Aer"}

    @app.post("/api/simulate", response_model=s.SimulationResult)
    def run(config: s.SimulationInput):
        return simulate(config)

    @app.post("/api/circuits/prepare", response_model=s.CircuitResult)
    def prepare(config: s.CircuitInput):
        return circuit(config)

    @app.post("/api/circuits/measure", response_model=s.CircuitResult)
    def measure(config: s.TeachingInput):
        return circuit(config)

    @app.post("/api/encryption/session", response_model=s.SessionResult)
    def create(config: s.CandidateInput, request: Request, response: Response):
        token, state = store.create(request.cookies.get(COOKIE), config)
        response.set_cookie(COOKIE, token, httponly=True, secure=public_origin(request).startswith("https://"),
                            samesite="strict", max_age=store.ttl, path="/api/encryption")
        return state

    @app.get("/api/encryption/session", response_model=s.SessionResult)
    def current(request: Request):
        return store.current(request.cookies.get(COOKIE))

    @app.delete("/api/encryption/session", status_code=204)
    def clear(request: Request, response: Response):
        store.delete(request.cookies.get(COOKIE))
        response.delete_cookie(COOKIE, path="/api/encryption", httponly=True, samesite="strict",
                               secure=public_origin(request).startswith("https://"))

    @app.post("/api/encryption/encrypt", response_model=s.EncryptResult)
    def encrypt(body: s.EncryptInput, request: Request):
        return store.encrypt(request.cookies.get(COOKIE), body)

    @app.post("/api/encryption/decrypt", response_model=s.DecryptResult)
    def decrypt(body: s.DecryptInput, request: Request):
        return store.decrypt(request.cookies.get(COOKIE), body.message_id)

    @app.get("/api/research/summary")
    def summary():
        return research.summary(evidence, ROOT / "outputs" / "day9" / "day9_results.json")

    @app.get("/api/research/download/{name}")
    def download(name: str):
        path = research.artifact(evidence, name)
        return FileResponse(path, filename=name)

    @app.get("/api/research/{name}")
    def dataset(name: str):
        return research.dataset(evidence, name)

    return app


app = create_app()
