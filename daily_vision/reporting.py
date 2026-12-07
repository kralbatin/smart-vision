"""Oturum ölçümleri ve kapanış raporu. Tüm zamanlar oturum başlangıcına göredir."""
import csv
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
from statistics import mean, median
import time
from uuid import uuid4

import numpy as np

from .labels import GENERAL


def latency_summary(values):
    if not values:
        return (None, None, None)
    return mean(values), median(values), float(np.percentile(values, 95))


def write_row(path, row, mode="a"):
    with path.open(mode, encoding="utf-8", newline="") as stream:
        csv.writer(stream).writerow(row)


class Recorder:
    def __init__(self, folder):
        self.folder = folder
        self.started = time.monotonic()

    @classmethod
    def create(cls, config, root=None):
        root = root or Path(__file__).resolve().parents[1] / "sessions"
        folder = root / (datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid4().hex[:8])
        folder.mkdir(parents=True)
        (folder / "session.json").write_text(json.dumps({
            "started": datetime.now().astimezone().isoformat(), "source": "camera", "profile": config.profile,
            "requested_device": config.device, "camera": config.camera_index,
            "imgsz": config.image_size, "interval_s": config.inference_interval,
            "initial_confidence": config.confidence, "model": str(config.model_path)
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        write_row(folder / "metrics.csv", ("seconds", "camera_fps", "screen_fps", "cpu_pct",
                  "rss_mib", "gpu_pct", "vram_used_mib", "vram_total_mib"), "w")
        write_row(folder / "analysis.csv", ("seconds", "frame", "generation", "device",
                  "confidence", "analysis_ms", "accepted", "counts_json"), "w")
        return cls(folder)

    def metrics(self, stats, screen_fps):
        fps, cpu, ram, gpu = stats
        write_row(self.folder / "metrics.csv", (time.monotonic()-self.started, fps, screen_fps,
                  cpu, ram, *(gpu or (None, None, None))))

    def analysis(self, number, generation, device, confidence, ms, accepted, rows):
        counts = {name: count for name, count, _ in rows} if accepted else {}
        write_row(self.folder / "analysis.csv", (time.monotonic()-self.started, number, generation,
                  device, confidence, ms, int(accepted), json.dumps(counts, ensure_ascii=False)))


def finalize(folder):
    import matplotlib
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg

    with (folder / "analysis.csv").open(encoding="utf-8", newline="") as stream:
        analyses = list(csv.DictReader(stream))
    with (folder / "metrics.csv").open(encoding="utf-8", newline="") as stream:
        metrics = list(csv.DictReader(stream))
    present, totals = Counter(), Counter()
    accepted = 0
    for row in analyses:
        if row["accepted"] == "1":
            accepted += 1
            counts = json.loads(row["counts_json"])
            present.update(counts.keys())
            totals.update(counts)
    with (folder / "categories.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("category", "frames_present", "accepted_frames", "frequency", "total_count"))
        for name in sorted(GENERAL.values()):
            writer.writerow((name, present[name], accepted, present[name]/accepted if accepted else None,
                             totals[name]))
    latency = [float(row["analysis_ms"]) for row in analyses]
    write_row(folder / "latency.csv", ("samples", "mean_ms", "median_ms", "p95_ms"), "w")
    write_row(folder / "latency.csv", (len(latency), *latency_summary(latency)))
    series = [("camera_fps", "Kamera (FPS)"), ("screen_fps", "Ekran (FPS)"),
              ("analysis_ms", "Analiz (ms)"), ("cpu_pct", "Sistem CPU (%)"),
              ("rss_mib", "Arka plan RAM (MiB)"), ("gpu_pct", "GPU (%)"),
              ("vram_used_mib", "Kullanılan VRAM (MiB)")]
    with matplotlib.rc_context():
        fig = Figure(figsize=(10, 10), constrained_layout=True)
        FigureCanvasAgg(fig)
        axes = fig.subplots(4, 2, sharex=True)
        for ax, (key, label) in zip(axes.flat, series):
            rows = analyses if key == "analysis_ms" else metrics
            values = [float(r[key]) if r[key] else np.nan for r in rows]
            ax.plot([float(r["seconds"]) for r in rows], values, ".-", linewidth=1)
            if not np.isfinite(values).any():
                ax.text(.5, .5, "Ölçüm yok", ha="center", transform=ax.transAxes)
            ax.set_title(label)
            ax.grid(alpha=.25)
        axes.flat[-1].set_visible(False)
        fig.supxlabel("Oturum başlangıcından itibaren (s)")
        fig.savefig(folder / "performance.png", dpi=120)
