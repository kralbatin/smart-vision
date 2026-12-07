import shutil
import subprocess
import time

import psutil


def read_gpu(executable):
    if executable is None:
        return None
    try:
        report = subprocess.run(
            [executable, "-i", "0", "--query-gpu=utilization.gpu,memory.used,memory.total",
             "--format=csv,noheader,nounits"], capture_output=True, text=True,
            timeout=2, check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        usage, used, total = map(int, report.stdout.strip().split(","))
        return usage, used, total
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def measure(config, stop, count, publish):
    executable = shutil.which("nvidia-smi")
    process = psutil.Process()
    psutil.cpu_percent()
    previous_time, previous_count = time.monotonic(), count()
    while not stop.wait(config.metrics_interval):
        now, frames = time.monotonic(), count()
        fps = (frames - previous_count) / (now - previous_time)
        cpu = psutil.cpu_percent()
        ram = process.memory_info().rss / (1024 ** 2)
        publish((fps, cpu, ram, read_gpu(executable)))
        previous_time, previous_count = now, frames
