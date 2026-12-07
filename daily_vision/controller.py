"""Ana pencere ile tek bir kamera süreci arasındaki yaşam döngüsü."""
import multiprocessing as mp
from queue import Queue
from threading import Thread

from .reporting import Recorder, finalize
from .runtime import serve, stop_backend


class Controller:
    def __init__(self):
        self.state = "idle"
        self.context = mp.get_context("spawn")
        self.completed = Queue()
        self.pending = False
        self.folder = None

    def start(self, config):
        if self.state != "idle":
            return
        recorder = Recorder.create(config)
        self.folder = recorder.folder
        self.config = config
        self.stop_event = self.context.Event()
        self.channel, child = self.context.Pipe()
        self.process = self.context.Process(target=serve, args=(config, child, self.stop_event, recorder))
        try:
            self.process.start()
        except Exception:
            self.channel.close()
            stop_backend(self.process, config.shutdown_seconds)
            raise
        finally:
            child.close()
        self.pending = False
        self.state = "running"

    def poll(self, request):
        if self.state != "running":
            return None
        if not self.process.is_alive():
            raise EOFError
        reply = None
        if self.pending and self.channel.poll():
            reply = self.channel.recv()
            self.pending = False
        if not self.pending:
            if reply:
                request["last_seen"] = reply[0][0]
            self.channel.send(request)
            self.pending = True
        return reply

    def stop(self):
        if self.state != "running":
            return
        self.state = "stopping"
        self.channel.close()
        Thread(target=self._finish, name="Oturum kapanışı").start()

    def _finish(self):
        problem = ""
        try:
            self.stop_event.set()
            stop_backend(self.process, self.config.shutdown_seconds)
            finalize(self.folder)
        except Exception as exc:
            problem = f"Oturum kapatma veya rapor hatası: {exc}"
        finally:
            self.completed.put(problem)

    def finish_if_ready(self):
        if self.state != "stopping" or self.completed.empty():
            return None
        message = self.completed.get_nowait()
        self.state = "idle"
        return message
