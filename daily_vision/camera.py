import time

import cv2


def capture(config, stop, publish, invalidate, open_camera=cv2.VideoCapture):
    """Each opening has its own generation. Only a valid frame restores service."""
    generation = 0
    failures = 0
    while not stop.is_set():
        generation += 1
        camera = None
        try:
            camera = open_camera(config.camera_index)
            if not camera.isOpened():
                raise OSError("Kamera açılamadı")
            while not stop.is_set():
                ok, frame = camera.read()
                if not ok or frame is None:
                    raise OSError("Kameradan görüntü alınamadı")
                if not stop.is_set():
                    publish(generation, time.monotonic(), frame)
                    failures = 0
        except (cv2.error, OSError) as exc:
            failures += 1
            if failures > config.retries:
                invalidate(f"{exc} · Yeniden deneme sınırına ulaşıldı")
                return
            invalidate(f"{exc} · Yeniden bağlanılıyor ({failures}/{config.retries})")
        finally:
            if camera is not None:
                camera.release()
        stop.wait(config.retry_seconds)
