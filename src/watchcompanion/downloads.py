"""User-visible download locations for files transferred from the watch."""

from __future__ import annotations

import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)

DOWNLOAD_FOLDER_NAME = "WatchCompanion"


def get_download_write_dir(app) -> Path:
    """Return the directory where an in-progress download should be written."""

    from watchcompanion.android.permissions import running_on_android

    if running_on_android():
        # Stage privately on Android; publish to public Downloads when complete.
        path = app.paths.data / "Watch"
    else:
        path = Path.home() / "Downloads" / DOWNLOAD_FOLDER_NAME

    path.mkdir(parents=True, exist_ok=True)
    return path


def get_saved_location_message(app, local_path: str) -> str:
    """Finalize the download and return a user-facing location string."""

    from watchcompanion.android.permissions import running_on_android

    filename = os.path.basename(local_path)

    if running_on_android():
        from watchcompanion.android.downloads import publish_to_public_downloads

        published = publish_to_public_downloads(app, local_path)
        if published:
            try:
                os.remove(local_path)
            except OSError:
                logger.debug("Could not remove staged download %s", local_path)
            return published

        logger.warning("Falling back to private app storage for %s", filename)
        return f"Private storage: {filename}"

    return str(local_path)
