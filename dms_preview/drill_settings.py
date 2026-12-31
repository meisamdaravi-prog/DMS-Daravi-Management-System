"""Isolated settings for the maintenance exercise only."""
from .settings import *
import os
from pathlib import Path

root = Path(os.environ["DMS_DRILL_ROOT"]).resolve()
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": root / "data.sqlite3"}}
MEDIA_ROOT = root / "media"
