import json
import logging
from datetime import UTC, datetime

from backend.app.config import Settings


class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(
                record.created, UTC
            ).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, ensure_ascii=True, separators=(",", ":"))


def configure_logging(settings: Settings) -> None:
    logger = logging.getLogger("sentinelx")
    logger.setLevel(settings.log_level.upper())
    logger.propagate = False

    handler = next(
        (
            item
            for item in logger.handlers
            if getattr(item, "_sentinelx_handler", False)
        ),
        None,
    )
    if handler is None:
        handler = logging.StreamHandler()
        setattr(handler, "_sentinelx_handler", True)
        logger.addHandler(handler)

    if settings.log_format == "json":
        handler.setFormatter(JsonLogFormatter())
    else:
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
        )
