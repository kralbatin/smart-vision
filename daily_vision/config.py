from dataclasses import dataclass, replace
from pathlib import Path


PROFILES = {"dusuk": (320, 1.0), "dengeli": (480, 0.5), "yuksek": (640, 0.25)}


def add_options(parser):
    parser.add_argument("--device", choices=("auto", "cpu", "gpu"), default="auto")
    parser.add_argument("--profile", choices=PROFILES, default="dengeli")
    parser.add_argument("--confidence", type=float, default=0.45)


def configured(args):
    if not 0.01 <= args.confidence <= 0.99:
        raise ValueError("Güven eşiği 0.01 ile 0.99 arasında olmalı")
    size, interval = PROFILES[args.profile]
    return replace(Config(), profile=args.profile, device=args.device, image_size=size,
                   inference_interval=interval, confidence=args.confidence)


@dataclass(frozen=True)
class Config:
    model_path: Path = Path(__file__).resolve().parents[2] / "yolo11n.pt"
    camera_index: int = 0
    retries: int = 3
    retry_seconds: float = 1.0
    fresh_seconds: float = 3.0
    profile: str = "dengeli"
    device: str = "auto"
    inference_interval: float = 0.5
    confidence: float = 0.45
    image_size: int = 480
    metrics_interval: float = 2.0
    preview_width: int = 720
    refresh_ms: int = 40
    shutdown_seconds: float = 4.0
