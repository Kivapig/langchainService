import logging
from app.config import config

log_cfg = config.get("log", {})

logging.basicConfig(
    level=getattr(logging, log_cfg.get("level", "INFO")),
    format=log_cfg.get("format", "%(asctime)s | %(levelname)s | %(message)s"),
)

logger = logging.getLogger("langchain_service")
