#!/usr/bin/env python3
"""Lunance Financial AI v2 — Backend Server Runner."""

import os
import uvicorn

os.environ.setdefault("TORCHINDUCTOR_CACHE_DIR", "D:/tmp/torchinductor")
os.environ.setdefault("HF_HOME", "D:/tmp/hf-cache")

if __name__ == "__main__":
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    reload_mode = os.getenv("RELOAD", "false").lower() == "true"

    print(f"Starting Lunance Financial AI v2 on http://{host}:{port}")
    print(f"API Docs: http://localhost:{port}/docs")
    uvicorn.run(
        "app.main:app",
        host=host,
        port=port,
        reload=reload_mode,
        log_level="info",
    )
