import csv
import json

from .preferences import BASE

OUTPUTS = {"Performans grafiği": "performance.png", "Performans ölçümleri": "metrics.csv",
           "Nesne analizleri": "analysis.csv", "Kategori sıklıkları": "categories.csv",
           "Gecikme özeti": "latency.csv"}


def sessions(base=BASE):
    entries = []
    for directory in ("sessions", "synthetic_session"):
        for metadata in (base / directory).glob("*/session.json"):
            try:
                data = json.loads(metadata.read_text(encoding="utf-8"))
                source = str(data.get("source", "")).lower()
                if directory == "synthetic_session" or source.startswith(("sentetik", "synthetic")):
                    label = "Sentetik"
                elif source == "camera" or isinstance(data.get("camera"), int):
                    label = "Kamera"
                else:
                    label = "Kaynak belirtilmemiş"
                entries.append((metadata.parent, label, str(data["started"])[:19].replace("T", " ")))
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                continue
    return sorted(entries, key=lambda entry: entry[2], reverse=True)


def summary(folder):
    percent = {}
    path = folder / "categories.csv"
    if path.exists():
        with path.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                if row["frequency"] and float(row["frequency"]) > 0:
                    percent[row["category"]] = 100 * float(row["frequency"])
    path = folder / "latency.csv"
    if not path.exists():
        return "Oturum özeti henüz hazır değil.", percent
    with path.open(encoding="utf-8-sig", newline="") as stream:
        row = next(csv.DictReader(stream), {})
    if not row.get("mean_ms"):
        return "Tamamlanan analiz yok.", percent
    return (f'{int(row["samples"])} analiz   ·   Ortalama {float(row["mean_ms"]):.1f} ms   ·   '
            f'Medyan {float(row["median_ms"]):.1f} ms   ·   p95 {float(row["p95_ms"]):.1f} ms', percent)
