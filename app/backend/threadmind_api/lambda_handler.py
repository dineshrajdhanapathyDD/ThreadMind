"""AWS Lambda entry point (API Gateway HTTP API, payload v2) for the public demo.

The Lambda environment sets THREADMIND_PUBLIC=1 and ALLOWED_ORIGINS before this module is imported,
so the FastAPI app starts in public demo mode. No inference backend is registered.
"""
from __future__ import annotations

import logging

from mangum import Mangum

from .main import app

logging.getLogger("threadmind_api").setLevel(logging.INFO)
handler = Mangum(app, lifespan="off")
