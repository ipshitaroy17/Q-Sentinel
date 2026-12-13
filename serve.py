"""Single-worker startup for local or future hosted use."""

import os

import uvicorn


if __name__ == "__main__":
    port_text = os.environ.get("PORT", "8000")
    if not port_text.isascii() or not port_text.isdecimal() or len(port_text) > 5 or not 1 <= int(port_text) <= 65535:
        raise SystemExit("PORT must be an integer from 1 to 65535.")
    uvicorn.run("app:app", host=os.environ.get("HOST", "127.0.0.1"), port=int(port_text),
                workers=1, access_log=False,
                proxy_headers="RENDER_EXTERNAL_URL" not in os.environ,
                forwarded_allow_ips=os.environ.get("QS_TRUSTED_PROXY_IPS", "127.0.0.1"))
