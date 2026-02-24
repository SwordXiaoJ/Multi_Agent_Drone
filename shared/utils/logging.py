"""Logging configuration for drone search project."""
import logging
import sys


def setup_logging(level: str = "INFO"):
    """Configure logging for the project."""
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
    )
