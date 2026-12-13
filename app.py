"""Run locally with python -m uvicorn app:app --host 127.0.0.1 --port 8000."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from q_sentinel.api.application import app
