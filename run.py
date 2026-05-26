#!/usr/bin/env python
"""
启动入口：python run.py
"""
import uvicorn
import yaml
from pathlib import Path


def load_config() -> dict:
    cfg_path = Path(__file__).parent / "config.yaml"
    with open(cfg_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


if __name__ == "__main__":
    cfg = load_config()
    server = cfg.get("server", {})

    uvicorn.run(
        "app.main:app",
        host=server.get("host", "0.0.0.0"),
        port=server.get("port", 8000),
        reload=server.get("reload", False),
        workers=server.get("workers", 1),
        log_level="info",
    )
