"""Publish downloaded files to Android's public Downloads folder."""

from __future__ import annotations

import logging
import mimetypes
import os

from watchcompanion.downloads import DOWNLOAD_FOLDER_NAME

logger = logging.getLogger(__name__)


def publish_to_public_downloads(app, local_path: str) -> str | None:
    """Copy a downloaded file into Downloads/WatchCompanion via MediaStore."""

    try:
        from android.content import ContentValues
        from android.os import Build, Environment
        from android.provider import MediaStore
        from java.lang import Integer

        filename = os.path.basename(local_path)
        mime_type, _ = mimetypes.guess_type(filename)
        if not mime_type:
            mime_type = "application/octet-stream"

        content_resolver = app._impl.native.getContentResolver()
        relative_path = f"{Environment.DIRECTORY_DOWNLOADS}/{DOWNLOAD_FOLDER_NAME}/"

        _delete_existing_download(content_resolver, filename, relative_path)

        values = ContentValues()
        values.put(MediaStore.MediaColumns.DISPLAY_NAME, filename)
        values.put(MediaStore.MediaColumns.MIME_TYPE, mime_type)

        if Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q:
            values.put(MediaStore.MediaColumns.RELATIVE_PATH, relative_path)
            values.put(MediaStore.MediaColumns.IS_PENDING, Integer(1))

        uri = content_resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)
        if uri is None:
            return None

        with open(local_path, "rb") as src:
            data = src.read()

        output = content_resolver.openOutputStream(uri)
        if output is None:
            content_resolver.delete(uri, None, None)
            return None

        try:
            output.write(bytearray(data))
            output.flush()
        finally:
            output.close()

        if Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q:
            pending = ContentValues()
            pending.put(MediaStore.MediaColumns.IS_PENDING, Integer(0))
            content_resolver.update(uri, pending, None, None)

        return f"Downloads/{DOWNLOAD_FOLDER_NAME}/{filename}"
    except Exception:
        logger.exception("Failed to publish download to public storage")
        return None


def _delete_existing_download(content_resolver, filename: str, relative_path: str) -> None:
    """Remove a previous download with the same name, if present."""

    from android.provider import MediaStore

    try:
        selection = (
            f"{MediaStore.MediaColumns.DISPLAY_NAME}=? AND "
            f"{MediaStore.MediaColumns.RELATIVE_PATH}=?"
        )
        selection_args = [filename, relative_path]
        content_resolver.delete(
            MediaStore.Downloads.EXTERNAL_CONTENT_URI,
            selection,
            selection_args,
        )
    except Exception:
        logger.debug("Could not delete existing download %s", filename, exc_info=True)
