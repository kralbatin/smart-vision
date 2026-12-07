import importlib.util
import json
from dataclasses import replace
from pathlib import Path
from tempfile import NamedTemporaryFile

from .config import Config, PROFILES

BASE = Path(__file__).resolve().parents[1]
SETTINGS = BASE / "settings.json"
DEVICES = {"Otomatik": "auto", "İşlemci (CPU)": "cpu", "Ekran kartı (GPU)": "gpu"}
QUALITY = {"Düşük": "dusuk", "Dengeli": "dengeli", "Yüksek": "yuksek"}


def options(camera, device, profile, confidence):
    if type(camera) is not int or camera < 0:
        raise ValueError("Kamera numarası sıfır veya daha büyük bir tam sayı olmalı.")
    if device not in DEVICES.values() or profile not in PROFILES:
        raise ValueError("Geçerli bir aygıt ve kalite profili seçin.")
    if type(confidence) not in (float, int) or not .01 <= confidence <= .99:
        raise ValueError("Güven eşiği 0,01 ile 0,99 arasında olmalı.")
    size, interval = PROFILES[profile]
    return replace(Config(), camera_index=camera, device=device, profile=profile,
                   confidence=confidence, image_size=size, inference_interval=interval)


def load(path=SETTINGS):
    try:
        return options(**json.loads(path.read_text(encoding="utf-8"))), ""
    except FileNotFoundError:
        return Config(), ""
    except (ValueError, OSError, TypeError):
        return Config(), "Ayarlar okunamadı. Varsayılan değerler kullanılıyor."


def save(config, path=SETTINGS):
    values = dict(camera=config.camera_index, device=config.device, profile=config.profile,
                  confidence=config.confidence)
    options(**values)
    with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        name = Path(temp.name)
    try:
        name.write_text(json.dumps(values, ensure_ascii=False, indent=2), encoding="utf-8")
        name.replace(path)
    finally:
        name.unlink(missing_ok=True)


def startup_issues(config):
    modules = ("tkinter", "cv2", "PIL", "numpy", "psutil", "matplotlib", "ultralytics", "torch")
    issues = [f"{module} eksik. Projenin mevcut Python ortamını seçin."
              for module in modules if importlib.util.find_spec(module) is None]
    if not config.model_path.is_file():
        issues.append(f"YOLO modelini bu konuma geri koyun: {config.model_path}")
    return issues
