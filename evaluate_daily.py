"""Etiketli görüntülerde sınıf başına adet değerlendirmesi."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

import cv2
import numpy as np

if __package__:
    from .daily_vision.config import add_options, configured
    from .daily_vision.detector import Detector
    from .daily_vision.labels import GENERAL
else:
    from daily_vision.config import add_options, configured
    from daily_vision.detector import Detector
    from daily_vision.labels import GENERAL


def evaluate(entries, base, detector):
    if not isinstance(entries, list) or not entries:
        raise ValueError("En az bir etiketli görüntü gerekli")
    totals = {name: Counter() for name in GENERAL.values()}
    seen = set()
    for entry in entries:
        path = (base / entry["image"]).resolve()
        truth = entry["counts"]
        if path in seen or not isinstance(truth, dict):
            raise ValueError(f"Yinelenen görüntü veya geçersiz adet tablosu: {path}")
        seen.add(path)
        for name, count in truth.items():
            if name not in totals or type(count) is not int or count < 0:
                raise ValueError(f"Geçersiz etiket veya adet: {name} / {count}")
        data = np.frombuffer(path.read_bytes(), dtype=np.uint8)
        image = cv2.imdecode(data, cv2.IMREAD_COLOR) if data.size else None
        if image is None:
            raise ValueError(f"Görüntü okunamadı: {path}")
        predicted = {name: n for name, n, _ in detector.detect(image)}
        for name in truth.keys() | predicted.keys():
            expected, found = truth.get(name, 0), predicted.get(name, 0)
            totals[name].update(tp=min(expected, found), fp=max(0, found-expected),
                                fn=max(0, expected-found), error=abs(expected-found))
    for name, values in sorted(totals.items()):
        tp, fp, fn = (values[key] for key in ("tp", "fp", "fn"))
        yield (name, tp, fp, fn, tp/(tp+fp) if tp+fp else None,
               tp/(tp+fn) if tp+fn else None, values["error"]/len(entries))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    add_options(parser)
    args = parser.parse_args()
    try:
        config = configured(args)
        detector = Detector(config)
        entries = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
        rows = list(evaluate(entries, args.manifest.parent, detector))
        with args.output.open("x", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(("category", "matched_count", "extra", "missed", "count_precision",
                             "count_recall", "count_mae", "images", "device", "profile", "confidence"))
            for row in rows:
                writer.writerow((*row, len(entries), detector.device_name, config.profile, config.confidence))
    except (KeyError, OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
