import threading
from collections import Counter
import time

import cv2

from .camera import capture
from .detector import Detector
from .metrics import measure


def stop_backend(process, grace_seconds):
    if process.pid is not None:
        process.join(grace_seconds)
        if process.is_alive():
            process.terminate()
            process.join()
    process.close()


class Session:
    def __init__(self, config, recorder=None):
        self.config = config
        self.recorder = recorder
        self.confidence = config.confidence
        self.revision = 0
        self.screen_fps = None
        self.last_ms = None
        self.log_error = ""
        self.lock = threading.Lock()
        self.frame = None
        self.count = 0
        self.camera_status = "Kamera açılıyor"
        self.model_status = "YOLO yükleniyor"
        self.result = None
        self.stats = None
        self.paused = False
        self.accepted_frames = 0
        self.occurrences = Counter()

    def publish_frame(self, generation, stamp, image):
        with self.lock:
            self.count += 1
            self.frame = (generation, self.count, stamp, image)
            self.camera_status = "Kamera aktif"

    def invalidate(self, status):
        with self.lock:
            self.camera_status = status
            self.frame = self.result = None

    def captured(self):
        with self.lock:
            return self.count

    def publish_stats(self, stats):
        with self.lock:
            self.stats = stats
            screen_fps = self.screen_fps
        if self.recorder:
            try:
                self.recorder.metrics(stats, screen_fps)
            except OSError as exc:
                self.log_error = f"Ölçüm kaydedilemedi: {exc}"

    def controls(self, confidence, screen_fps, paused=False):
        with self.lock:
            self.screen_fps = screen_fps
            if confidence != self.confidence or paused != self.paused:
                self.paused = paused
                self.confidence = confidence
                self.revision += 1
                self.result = None

    def infer(self, stop, factory=Detector):
        try:
            detector = factory(self.config)
            with self.lock:
                self.model_status = f"YOLO · {detector.device_name}"
            seen = 0
            while not stop.is_set():
                with self.lock:
                    frame = None if self.paused else self.frame
                    confidence, revision = self.confidence, self.revision
                if frame is None or frame[1] == seen:
                    stop.wait(0.05)
                    continue
                generation, seen, stamp, image = frame
                detector.confidence = confidence
                started = time.perf_counter()
                rows = detector.detect(image)
                ms = (time.perf_counter() - started) * 1000
                with self.lock:
                    self.last_ms = ms
                    accepted = (self.frame is not None and self.frame[0] == generation
                                and self.revision == revision
                                and time.monotonic() - stamp <= self.config.fresh_seconds)
                    if accepted:
                        self.result = (stamp, rows)
                        self.accepted_frames += 1
                        self.occurrences.update(name for name, _, _ in rows)
                if self.recorder:
                    try:
                        self.recorder.analysis(seen, generation, detector.device_name,
                                               confidence, ms, accepted, rows)
                    except OSError as exc:
                        self.log_error = f"Analiz kaydedilemedi: {exc}"
                stop.wait(self.config.inference_interval)
        except Exception as exc:
            with self.lock:
                self.model_status = f"YOLO hatası · {exc}"
                self.result = None

    def snapshot(self, last_seen, include_preview=True):
        with self.lock:
            frame, result = self.frame, self.result
            camera, model, stats = self.camera_status, self.model_status, self.stats
        now = time.monotonic()
        image = None
        number = None
        if frame is not None and now - frame[2] <= self.config.fresh_seconds:
            _, number, _, raw = frame
            if include_preview and number != last_seen:
                height, width = raw.shape[:2]
                if width > self.config.preview_width:
                    raw = cv2.resize(raw, (self.config.preview_width,
                                     max(1, height * self.config.preview_width // width)))
                image = cv2.cvtColor(raw, cv2.COLOR_BGR2RGB)
        elif frame is not None:
            camera = "Güncel kamera görüntüsü yok"
        rows = None
        if number is not None and result and now - result[0] <= self.config.fresh_seconds:
            rows = result[1]
        return number, image, camera, model, rows, stats


def serve(config, channel, stop, recorder=None):
    session = Session(config, recorder)
    workers = [
        threading.Thread(target=capture, args=(config, stop, session.publish_frame, session.invalidate)),
        threading.Thread(target=session.infer, args=(stop,)),
        threading.Thread(target=measure, args=(config, stop, session.captured, session.publish_stats)),
    ]
    try:
        for worker in workers:
            worker.start()
        while not stop.is_set():
            if channel.poll(0.05):
                request = channel.recv()
                if isinstance(request, dict):
                    session.controls(request["confidence"], request["screen_fps"], request["paused"])
                    view = session.snapshot(request["last_seen"], request.get("preview", True))
                    with session.lock:
                        frequency = {k: 100*v/session.accepted_frames for k, v in session.occurrences.items()}
                    channel.send((view, session.last_ms, session.log_error, frequency))
                elif isinstance(request, tuple):
                    last_seen, confidence, screen_fps = request
                    session.controls(confidence, screen_fps)
                    channel.send((session.snapshot(last_seen), session.last_ms, session.log_error))
                else:
                    channel.send(session.snapshot(request))
    except (EOFError, OSError):
        pass
    finally:
        stop.set()
        channel.close()
        for worker in workers:
            if worker.ident is not None:
                worker.join()
