"""Aynı sentetik karelerle günlük nesne algılayıcısının analiz süresini ölçer."""
import argparse
import csv
from dataclasses import replace
from pathlib import Path
import time

import numpy as np
import torch

from daily_vision.config import Config, PROFILES
from daily_vision.detector import Detector
from daily_vision.reporting import latency_summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--devices", nargs="+", choices=("cpu", "gpu"), default=["cpu", "gpu"])
    parser.add_argument("--samples", type=int, default=20)
    args = parser.parse_args()
    if args.samples < 1:
        parser.error("En az bir örnek gerekli")
    rng = np.random.default_rng(3050)
    frames = rng.integers(0, 256, (4, 480, 640, 3), dtype=np.uint8)
    with args.output.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("device", "profile", "imgsz", "sample", "analysis_ms", "peak_torch_mib"))
        for device in args.devices:
            for profile, (size, interval) in PROFILES.items():
                detector = Detector(replace(Config(), device=device, image_size=size,
                                            inference_interval=interval, profile=profile))
                for frame in frames:
                    detector.detect(frame)
                gpu = detector.device != "cpu"
                if gpu:
                    torch.cuda.synchronize()
                    torch.cuda.reset_peak_memory_stats()
                times = []
                for index in range(args.samples):
                    start = time.perf_counter()
                    detector.detect(frames[index % len(frames)])
                    if gpu:
                        torch.cuda.synchronize()
                    times.append((time.perf_counter()-start)*1000)
                    peak = torch.cuda.max_memory_allocated()/1024**2 if gpu else None
                    writer.writerow((detector.device_name, profile, size, index+1, times[-1], peak))
                stream.flush()
                print(detector.device_name, profile, "mean/median/p95 ms:",
                      *(round(v, 2) for v in latency_summary(times)), flush=True)
                del detector


if __name__ == "__main__":
    main()
