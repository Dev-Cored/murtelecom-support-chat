import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
LOG_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"


def setup_logging() -> None:
    LOG_DIR.mkdir(exist_ok=True)
    formatter = logging.Formatter(LOG_FORMAT, datefmt="%Y-%m-%d %H:%M:%S")

    console = logging.StreamHandler()
    console.setFormatter(formatter)

    # файл до 1 МБ, хранится 3 старых копии
    file = RotatingFileHandler(LOG_DIR / "app.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8", delay=True)
    file.setFormatter(formatter)

    logger = logging.getLogger("murtelecom")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        logger.addHandler(console)
        logger.addHandler(file)
