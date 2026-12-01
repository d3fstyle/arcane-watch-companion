from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def _get_uri_info(app, uri):
    try:
        content_resolver = app._impl.native.getContentResolver()
        from android.provider import OpenableColumns
        cursor = content_resolver.query(uri, None, None, None, None)
        if cursor is not None and cursor.moveToFirst():
            name_idx = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
            size_idx = cursor.getColumnIndex(OpenableColumns.SIZE)
            name = cursor.getString(name_idx) if name_idx >= 0 else None
            size = cursor.getLong(size_idx) if size_idx >= 0 else -1
            cursor.close()
            return name, size
    except Exception:
        logger.exception("Failed to query URI info")
    return None, -1


class AndroidMp3FilePicker:
    def __init__(self, app):
        self._app = app

    def pick_mp3(self, on_result) -> None:
        try:
            from android.app import Activity
            from android.content import Intent

            intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
            intent.addCategory(Intent.CATEGORY_OPENABLE)
            intent.setType("audio/mpeg")

            def complete(result_code, result_data):
                if result_code != Activity.RESULT_OK or result_data is None:
                    on_result(None)
                    return
                uri = result_data.getData()
                if uri is None:
                    on_result(None)
                    return
                flags = result_data.getFlags()
                persist_flag = Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION
                read_flag = Intent.FLAG_GRANT_READ_URI_PERMISSION
                write_flag = Intent.FLAG_GRANT_WRITE_URI_PERMISSION
                content_resolver = self._app._impl.native.getContentResolver()
                if flags & persist_flag:
                    content_resolver.takePersistableUriPermission(
                        uri, flags & (read_flag | write_flag)
                    )
                on_result(str(uri))

            self._app._impl.start_activity(intent, on_complete=complete)
        except Exception as exc:
            logger.exception("File picker failed: %s", exc)
            on_result(None)


class AndroidFilePicker:
    def __init__(self, app):
        self._app = app

    def pick_any_file(self, on_result) -> None:
        try:
            from android.app import Activity
            from android.content import Intent

            intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
            intent.addCategory(Intent.CATEGORY_OPENABLE)
            intent.setType("*/*")

            def complete(result_code, result_data):
                if result_code != Activity.RESULT_OK or result_data is None:
                    on_result(None)
                    return
                uri = result_data.getData()
                if uri is None:
                    on_result(None)
                    return
                flags = result_data.getFlags()
                persist_flag = Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION
                read_flag = Intent.FLAG_GRANT_READ_URI_PERMISSION
                write_flag = Intent.FLAG_GRANT_WRITE_URI_PERMISSION
                content_resolver = self._app._impl.native.getContentResolver()
                if flags & persist_flag:
                    content_resolver.takePersistableUriPermission(
                        uri, flags & (read_flag | write_flag)
                    )
                name, size = _get_uri_info(self._app, uri)
                on_result({
                    "uri": str(uri),
                    "name": name or "unknown",
                    "size": size if size > 0 else 0,
                })

            self._app._impl.start_activity(intent, on_complete=complete)
        except Exception as exc:
            logger.exception("File picker failed: %s", exc)
            on_result(None)
