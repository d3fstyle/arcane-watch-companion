from __future__ import annotations

import logging
import os
import threading
import time
logger = logging.getLogger(__name__)

CAMERA_FACING_BACK = 0
CAMERA_FACING_FRONT = 1

# android.graphics.ImageFormat.NV21 — default preview format for the legacy
# android.hardware.Camera API. YuvImage only accepts NV21 or YUY2.
IMAGE_FORMAT_NV21 = 17

# Watch video viewport (matches watch UI canvas sizing)
WATCH_VIEW_WIDTH = 410
WATCH_VIEW_HEIGHT = 306

# Fix watch-side 90º CCW: rotate frames 90º clockwise on phone.
ROTATION_DEGREES = 90


class CameraCapture:
    """Android camera capture producing JPEG frames for MJPEG streaming.

    Uses the legacy android.hardware.Camera preview callback: each preview
    frame arrives as an NV21 byte buffer which we compress to JPEG with
    android.graphics.YuvImage. takePicture() is deliberately NOT used — it is
    asynchronous (returns void) and stops the preview, so it cannot drive a
    continuous stream.
    """

    def __init__(
        self,
        *,
        target_width: int = 320,
        target_height: int = 240,
        jpeg_quality: int = 65,
        target_fps: int = 10,
    ) -> None:
        self._target_width = target_width
        self._target_height = target_height
        self._jpeg_quality = jpeg_quality
        self._min_frame_interval = 1.0 / max(1, target_fps)
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._latest_jpeg: bytes | None = None
        self._mode = "back"
        self._active = False
        self._looper = None

    @property
    def active(self) -> bool:
        return self._active

    def start(self, mode: str) -> None:
        self._mode = mode
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._active = True
        if not _running_on_android():
            logger.warning("Camera capture only supported on Android")
            self._thread = threading.Thread(target=self._run_simulator, daemon=True)
            self._thread.start()
            return
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._active = False
        self._stop.set()
        self._quit_looper()
        if self._thread:
            self._thread.join(timeout=3.0)
            self._thread = None
        self._looper = None
        with self._lock:
            self._latest_jpeg = None

    def get_latest_jpeg(self) -> bytes | None:
        with self._lock:
            return self._latest_jpeg

    def _quit_looper(self) -> None:
        # The capture thread blocks in Looper.loop(); quitting it lets the
        # thread fall through to camera cleanup.
        for _ in range(50):
            looper = self._looper
            if looper is not None:
                try:
                    looper.quit()
                except Exception:
                    logger.debug("Looper quit failed", exc_info=True)
                return
            time.sleep(0.02)

    def _run_simulator(self) -> None:
        """Desktop dev fallback: solid-color JPEG placeholder."""
        try:
            from io import BytesIO

            from PIL import Image
        except ImportError:
            logger.warning("Pillow missing; simulator frames disabled")
            self._active = False
            return
        while not self._stop.is_set():
            # Match on-device behavior: portrait frame fitted into the watch viewport.
            placeholder_width = max(1, round(WATCH_VIEW_HEIGHT * 3 / 4))
            img = Image.new("RGB", (placeholder_width, WATCH_VIEW_HEIGHT), (30, 40, 60))
            buf = BytesIO()
            img.save(buf, format="JPEG", quality=self._jpeg_quality)
            with self._lock:
                self._latest_jpeg = buf.getvalue()
            time.sleep(self._min_frame_interval)
        self._active = False

    def _run(self) -> None:
        try:
            from java import jclass

            Camera = jclass("android.hardware.Camera")

            back_id = self._find_camera(Camera, CAMERA_FACING_BACK)
            front_id = self._find_camera(Camera, CAMERA_FACING_FRONT)

            if self._mode == "front" and front_id is not None:
                self._capture_loop(Camera, front_id)
            elif self._mode == "back" and back_id is not None:
                self._capture_loop(Camera, back_id)
            elif back_id is not None:
                self._capture_loop(Camera, back_id)
            elif front_id is not None:
                self._capture_loop(Camera, front_id)
            else:
                logger.error("No camera found")
        except Exception:
            logger.exception("Camera capture failed")
        finally:
            self._active = False

    def _find_camera(self, Camera, facing: int) -> int | None:
        from java import jclass

        CameraInfo = jclass("android.hardware.Camera$CameraInfo")
        info = CameraInfo()
        for i in range(Camera.getNumberOfCameras()):
            Camera.getCameraInfo(i, info)
            if info.facing == facing:
                return i
        return None

    def _pick_preview_size(self, params) -> tuple[int, int]:
        """Choose the supported preview size closest to the target area."""
        try:
            sizes = params.getSupportedPreviewSizes()
            if sizes is None or sizes.size() == 0:
                return (self._target_width, self._target_height)
            for i in range(sizes.size()):
                size = sizes.get(i)
                width = int(size.width)
                height = int(size.height)
                if width == self._target_width and height == self._target_height:
                    return (width, height)
            target_area = self._target_width * self._target_height
            best = None
            best_delta = None
            for i in range(sizes.size()):
                size = sizes.get(i)
                width = int(size.width)
                height = int(size.height)
                delta = abs(width * height - target_area)
                if best_delta is None or delta < best_delta:
                    best_delta = delta
                    best = (width, height)
            return best or (self._target_width, self._target_height)
        except Exception:
            logger.debug("Preview size selection failed; using target", exc_info=True)
            return (self._target_width, self._target_height)

    def _transform_jpeg(self, jpeg: bytes) -> bytes:
        if not _running_on_android():
            return jpeg
        try:
            from java import jclass

            Bitmap = jclass("android.graphics.Bitmap")
            BitmapFactory = jclass("android.graphics.BitmapFactory")
            CompressFormat = jclass("android.graphics.Bitmap$CompressFormat")
            Matrix = jclass("android.graphics.Matrix")
            ByteArrayOutputStream = jclass("java.io.ByteArrayOutputStream")

            src = BitmapFactory.decodeByteArray(jpeg, 0, len(jpeg))
            if src is None:
                return jpeg
            try:
                matrix = Matrix()
                matrix.postRotate(float(ROTATION_DEGREES))
                rotated = Bitmap.createBitmap(src, 0, 0, src.getWidth(), src.getHeight(), matrix, True)
                if rotated is None:
                    return jpeg
                try:
                    rw = int(rotated.getWidth())
                    rh = int(rotated.getHeight())
                    if rw <= 0 or rh <= 0:
                        return jpeg

                    scale_w = WATCH_VIEW_WIDTH / rw
                    scale_h = WATCH_VIEW_HEIGHT / rh
                    scale = min(scale_w, scale_h)
                    fit_w = max(1, int(round(rw * scale)))
                    fit_h = max(1, int(round(rh * scale)))

                    fitted = Bitmap.createScaledBitmap(rotated, fit_w, fit_h, True)
                    if fitted is None:
                        return jpeg
                    out = ByteArrayOutputStream()
                    fitted.compress(CompressFormat.JPEG, self._jpeg_quality, out)
                    return bytes(out.toByteArray())
                finally:
                    try:
                        fitted.recycle()
                    except Exception:
                        logger.debug("Fitted bitmap recycle failed", exc_info=True)
                    try:
                        rotated.recycle()
                    except Exception:
                        logger.debug("Rotated bitmap recycle failed", exc_info=True)
            finally:
                try:
                    src.recycle()
                except Exception:
                    logger.debug("Source bitmap recycle failed", exc_info=True)
        except Exception:
            logger.debug("JPEG transform failed; sending unmodified frame", exc_info=True)
            return jpeg

    def _capture_loop(self, Camera, camera_id: int) -> None:
        from java import dynamic_proxy, jclass

        Looper = jclass("android.os.Looper")
        SurfaceTexture = jclass("android.graphics.SurfaceTexture")
        YuvImage = jclass("android.graphics.YuvImage")
        Rect = jclass("android.graphics.Rect")
        ByteArrayOutputStream = jclass("java.io.ByteArrayOutputStream")
        PreviewCallback = jclass("android.hardware.Camera$PreviewCallback")

        Looper.prepare()
        self._looper = Looper.myLooper()

        camera = None
        texture = None
        try:
            camera = Camera.open(camera_id)
            params = camera.getParameters()
            width, height = self._pick_preview_size(params)
            params.setPreviewSize(width, height)
            try:
                params.setPreviewFormat(IMAGE_FORMAT_NV21)
            except Exception:
                logger.debug("setPreviewFormat(NV21) failed; using default", exc_info=True)
            camera.setParameters(params)

            outer = self
            rect = Rect(0, 0, width, height)
            state = {"last": 0.0}

            class FrameCallback(dynamic_proxy(PreviewCallback)):
                def onPreviewFrame(self, data, cam):
                    now = time.monotonic()
                    if now - state["last"] < outer._min_frame_interval:
                        return
                    state["last"] = now
                    if data is None:
                        return
                    try:
                        yuv = YuvImage(data, IMAGE_FORMAT_NV21, width, height, None)
                        stream = ByteArrayOutputStream()
                        yuv.compressToJpeg(rect, outer._jpeg_quality, stream)
                        jpeg = bytes(stream.toByteArray())
                        jpeg = outer._transform_jpeg(jpeg)
                        with outer._lock:
                            outer._latest_jpeg = jpeg
                    except Exception:
                        logger.debug("Preview frame conversion failed", exc_info=True)

            # A valid preview surface is required for frames to flow, even when
            # nothing is shown on screen.
            texture = SurfaceTexture(0)
            camera.setPreviewTexture(texture)
            camera.setPreviewCallback(FrameCallback())
            camera.startPreview()
            logger.info("Camera preview started (%dx%d)", width, height)

            # Blocks here delivering onPreviewFrame on this thread's looper
            # until stop() calls looper.quit().
            Looper.loop()
        finally:
            if camera is not None:
                try:
                    camera.setPreviewCallback(None)
                    camera.stopPreview()
                    camera.release()
                except Exception:
                    logger.debug("Camera cleanup failed", exc_info=True)
            if texture is not None:
                try:
                    texture.release()
                except Exception:
                    logger.debug("SurfaceTexture cleanup failed", exc_info=True)
            self._looper = None


def _running_on_android() -> bool:
    return os.environ.get("ANDROID_ROOT") is not None
