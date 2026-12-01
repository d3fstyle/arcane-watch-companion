from __future__ import annotations

import base64
import logging
import os
import threading

from ..ble.characteristics import file_char
from ..ble.constants import FILE_CTRL_CHAR_UUID, FILE_DATA_CHAR_UUID, FILE_CHUNK_SIZE
from ..ble.connection_manager import BleConnectionError

logger = logging.getLogger(__name__)


class FileController:
    def __init__(self, ble_manager, connection_controller):
        self._ble = ble_manager
        self._connection = connection_controller
        self._on_error_cb = None
        self._ctrl_char = None
        self._data_char = None
        self._notifications_enabled = False

    def set_callbacks(self, *, on_error=None) -> None:
        self._on_error_cb = on_error

    def _get_chars(self) -> bool:
        ctrl = self._connection.get_characteristic("file_control")
        data = self._connection.get_characteristic("file_data")
        if ctrl is None or data is None:
            return False
        self._ctrl_char = ctrl
        self._data_char = data
        return True

    def _enable_notifications(self) -> bool:
        if self._notifications_enabled or not self._ctrl_char:
            return self._notifications_enabled
        ctrl_ok = data_ok = False
        try:
            self._ble.enable_notifications(self._ctrl_char)
            ctrl_ok = True
        except BleConnectionError as exc:
            logger.warning("Failed to enable ctrl notifications: %s", exc)
        try:
            self._ble.enable_notifications(self._data_char)
            data_ok = True
        except BleConnectionError as exc:
            logger.warning("Failed to enable data notifications: %s", exc)
        self._notifications_enabled = ctrl_ok and data_ok
        return self._notifications_enabled

    def _restore_low_power(self) -> None:
        try:
            self._connection.request_low_power()
        except Exception:
            logger.debug("Unable to restore low-power BLE priority", exc_info=True)

    def _wait_for_ctrl(self, timeout_ms: int = 10000) -> tuple[bool, str]:
        import time
        deadline = time.monotonic() + timeout_ms / 1000
        while True:
            remaining = int((deadline - time.monotonic()) * 1000)
            if remaining <= 0:
                return False, "BLE timeout"

            try:
                uuid_str, raw = self._ble.wait_for_notification(
                    uuid_filter=FILE_CTRL_CHAR_UUID, timeout_ms=remaining
                )
            except BleConnectionError:
                continue
            except Exception:
                continue

            text = file_char.decode_response(raw)
            if text:
                return True, text

    def _wait_notifications_loop(self, timeout_ms: int, on_ctrl, on_data) -> str | None:
        import time
        deadline = time.monotonic() + timeout_ms / 1000
        file_uuids = (FILE_CTRL_CHAR_UUID, FILE_DATA_CHAR_UUID)
        while True:
            remaining = int((deadline - time.monotonic()) * 1000)
            if remaining <= 0:
                return "timeout"

            try:
                uuid_str, raw = self._ble.wait_for_notification(
                    uuid_filter=file_uuids, timeout_ms=remaining
                )
            except BleConnectionError:
                continue
            except Exception:
                continue

            uuid_lower = uuid_str.lower()
            if FILE_CTRL_CHAR_UUID.lower() in uuid_lower:
                text = file_char.decode_response(raw)
                if text:
                    result = on_ctrl(text)
                    if result is not None:
                        return result
            elif FILE_DATA_CHAR_UUID.lower() in uuid_lower:
                if on_data:
                    on_data(raw)

    def list_directory(self, path: str, on_result, on_error) -> None:
        thread = threading.Thread(
            target=self._do_list, args=(path, on_result, on_error), daemon=True
        )
        thread.start()

    def _do_list(self, path: str, on_result, on_error) -> None:
        try:
            if not self._get_chars():
                on_error("Watch not connected")
                return
            if not self._enable_notifications():
                on_error("Failed to enable file transfer notifications")
                return

            payload = file_char.encode_command("LIST", path)
            self._ble.write_characteristic(self._ctrl_char, payload)

            ok, resp = self._wait_for_ctrl()
            if not ok:
                on_error(resp)
                return

            success, data = file_char.parse_list_response(resp)
            if success:
                on_result(data)
            else:
                on_error(data)
        except BleConnectionError as exc:
            on_error(str(exc))
        except Exception as exc:
            logger.exception("List failed")
            on_error(str(exc))

    def check_exists(self, path: str, on_result, on_error) -> None:
        thread = threading.Thread(
            target=self._do_check_exists, args=(path, on_result, on_error), daemon=True
        )
        thread.start()

    def _do_check_exists(self, path: str, on_result, on_error) -> None:
        try:
            if not self._get_chars():
                on_error("Watch not connected")
                return
            if not self._enable_notifications():
                on_error("Failed to enable file transfer notifications")
                return

            payload = file_char.encode_command("EXISTS", path)
            self._ble.write_characteristic(self._ctrl_char, payload)

            ok, resp = self._wait_for_ctrl()
            if not ok:
                on_error(resp)
                return

            success, data = file_char.parse_exists_response(resp)
            if success:
                on_result(data)
            else:
                on_error(data)
        except BleConnectionError as exc:
            on_error(str(exc))
        except Exception as exc:
            logger.exception("check_exists failed")
            on_error(str(exc))

    def download_file(self, remote_path: str, local_dir: str, on_progress, on_result, on_error) -> None:
        thread = threading.Thread(
            target=self._do_download,
            args=(remote_path, local_dir, on_progress, on_result, on_error),
            daemon=True,
        )
        thread.start()

    def _do_download(self, remote_path: str, local_dir: str, on_progress, on_result, on_error) -> None:
        try:
            if not self._get_chars():
                on_error("Watch not connected")
                return
            if not self._enable_notifications():
                on_error("Failed to enable file transfer notifications")
                return
            self._connection.request_high_priority()

            filename = os.path.basename(remote_path.rstrip("/"))
            if not filename:
                on_error("Invalid path")
                return

            payload = file_char.encode_command("READ", remote_path)
            self._ble.write_characteristic(self._ctrl_char, payload)

            ok, resp = self._wait_for_ctrl()
            if not ok:
                on_error(resp)
                return

            if not resp.startswith("READ:OK:"):
                if resp.startswith("READ:ERR:"):
                    on_error(resp[9:])
                else:
                    on_error(f"Unexpected: {resp[:100]}")
                return

            size_str = resp[8:]
            try:
                total_size = int(size_str)
            except ValueError:
                on_error(f"Invalid size: {size_str}")
                return

            os.makedirs(local_dir, exist_ok=True)
            local_path = os.path.join(local_dir, filename)

            chunks = []
            received = 0
            download_ok = [True]
            error_msg = [""]

            def on_ctrl(text):
                if text == "READ:DONE":
                    return "done"
                elif text.startswith("READ:ERR:"):
                    error_msg[0] = text[9:]
                    download_ok[0] = False
                    return "error"
                return None

            def on_data(raw_data):
                nonlocal received
                chunks.append(raw_data)
                received += len(raw_data)
                if on_progress:
                    on_progress(received, total_size)

            result = self._wait_notifications_loop(60000, on_ctrl, on_data)

            if result == "timeout":
                on_error("Download timed out")
                return
            if result == "error":
                on_error(error_msg[0])
                return

            with open(local_path, "wb") as f:
                for chunk in chunks:
                    f.write(chunk)

            if on_result:
                on_result(local_path, total_size)
        except BleConnectionError as exc:
            on_error(str(exc))
        except Exception as exc:
            logger.exception("Download failed")
            on_error(str(exc))
        finally:
            self._restore_low_power()

    def upload_file(self, local_uri: str, remote_path: str, total_size: int, on_progress, on_result, on_error) -> None:
        thread = threading.Thread(
            target=self._do_upload,
            args=(local_uri, remote_path, total_size, on_progress, on_result, on_error),
            daemon=True,
        )
        thread.start()

    def _do_upload(self, local_uri: str, remote_path: str, total_size: int, on_progress, on_result, on_error) -> None:
        import time
        try:
            if not self._get_chars():
                on_error("Watch not connected")
                return
            if not self._enable_notifications():
                on_error("Failed to enable file transfer notifications")
                return
            self._connection.request_high_priority()

            payload = file_char.encode_command("WRITE", remote_path, str(total_size))
            self._ble.write_characteristic(self._ctrl_char, payload)

            ok, resp = self._wait_for_ctrl()
            if not ok:
                on_error(resp)
                return

            if resp != "WRITE:READY":
                if resp.startswith("WRITE:ERR:"):
                    on_error(resp[10:])
                else:
                    on_error(f"Unexpected: {resp[:100]}")
                return

            data = self._read_uri_content(local_uri, total_size)
            if data is None:
                on_error("Failed to read local file")
                return

            offset = 0
            while offset < len(data):
                chunk = data[offset : offset + FILE_CHUNK_SIZE]
                self._ble.write_characteristic(
                    self._data_char, chunk, write_type="default"
                )
                offset += len(chunk)
                if on_progress:
                    on_progress(offset, total_size)
                time.sleep(0.005)

            done_payload = file_char.encode_command("DONE", remote_path)
            self._ble.write_characteristic(self._ctrl_char, done_payload)

            ok, resp = self._wait_for_ctrl()
            if not ok:
                on_error(resp)
                return

            if resp == "WRITE:DONE":
                if on_result:
                    on_result()
            elif resp.startswith("WRITE:ERR:"):
                on_error(resp[10:])
            else:
                on_error(f"Unexpected: {resp[:100]}")
        except BleConnectionError as exc:
            on_error(str(exc))
        except Exception as exc:
            logger.exception("Upload failed")
            on_error(str(exc))
        finally:
            self._restore_low_power()

    def _read_uri_content(self, uri: str, expected_size: int) -> bytes | None:
        try:
            from ..android.permissions import running_on_android
            if running_on_android():
                from android.net import Uri
                from java.io import ByteArrayOutputStream
                import toga

                app = toga.App.app
                if app and hasattr(app, "_impl") and app._impl:
                    native = app._impl.native
                    content_resolver = native.getContentResolver()
                    instream = content_resolver.openInputStream(Uri.parse(uri))
                    if instream is None:
                        return None

                    baos = ByteArrayOutputStream()
                    buf = bytearray(4096)
                    count = instream.read(buf)
                    while count > 0:
                        baos.write(buf, 0, count)
                        count = instream.read(buf)
                    instream.close()
                    baos.close()
                    return bytes(baos.toByteArray())
        except Exception:
            logger.exception("Failed to read URI via content resolver")

        try:
            import urllib.request
            if uri.startswith("file://"):
                with urllib.request.urlopen(uri) as resp:
                    return resp.read()
        except Exception:
            logger.exception("Failed to read URI via urllib")

        if uri.startswith("file://"):
            local_path = uri[7:]
            if os.path.exists(local_path):
                with open(local_path, "rb") as f:
                    return f.read()

        return None

    def delete_file(self, path: str, on_result, on_error) -> None:
        thread = threading.Thread(
            target=self._do_delete, args=(path, on_result, on_error), daemon=True
        )
        thread.start()

    def _do_delete(self, path: str, on_result, on_error) -> None:
        try:
            if not self._get_chars():
                on_error("Watch not connected")
                return
            if not self._enable_notifications():
                on_error("Failed to enable file transfer notifications")
                return

            payload = file_char.encode_command("DELETE", path)
            self._ble.write_characteristic(self._ctrl_char, payload)

            ok, resp = self._wait_for_ctrl()
            if not ok:
                on_error(resp)
                return

            success, data = file_char.parse_simple_response(resp, "DELETE")
            if success:
                on_result()
            else:
                on_error(data)
        except BleConnectionError as exc:
            on_error(str(exc))
        except Exception as exc:
            logger.exception("Delete failed")
            on_error(str(exc))

    def mkdir(self, path: str, on_result, on_error) -> None:
        thread = threading.Thread(
            target=self._do_mkdir, args=(path, on_result, on_error), daemon=True
        )
        thread.start()

    def _do_mkdir(self, path: str, on_result, on_error) -> None:
        try:
            if not self._get_chars():
                on_error("Watch not connected")
                return
            if not self._enable_notifications():
                on_error("Failed to enable file transfer notifications")
                return

            payload = file_char.encode_command("MKDIR", path)
            self._ble.write_characteristic(self._ctrl_char, payload)

            ok, resp = self._wait_for_ctrl()
            if not ok:
                on_error(resp)
                return

            success, data = file_char.parse_simple_response(resp, "MKDIR")
            if success:
                on_result()
            else:
                on_error(data)
        except BleConnectionError as exc:
            on_error(str(exc))
        except Exception as exc:
            logger.exception("Mkdir failed")
            on_error(str(exc))

    def disable_notifications(self) -> None:
        self._notifications_enabled = False
