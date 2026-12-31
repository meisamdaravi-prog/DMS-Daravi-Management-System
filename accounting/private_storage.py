from pathlib import Path

from django.conf import settings
from django.core.files.storage import FileSystemStorage


def private_file_storage():
    """Return storage outside MEDIA_ROOT; financial attachments must not have public media URLs."""
    location = getattr(settings, "PRIVATE_MEDIA_ROOT", Path(settings.BASE_DIR) / "private_media")
    return FileSystemStorage(location=location, base_url=None)
