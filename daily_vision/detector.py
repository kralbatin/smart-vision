from collections import defaultdict

from .labels import GENERAL


class Detector:
    def __init__(self, config):
        if not config.model_path.is_file():
            raise FileNotFoundError(f"Model dosyası bulunamadı: {config.model_path}")
        import torch
        from ultralytics import YOLO

        self.config = config
        cuda = config.device != "cpu" and torch.cuda.is_available()
        if config.device == "gpu" and not cuda:
            raise RuntimeError("GPU seçildi ancak CUDA kullanılamıyor")
        self.device = 0 if cuda else "cpu"
        self.device_name = torch.cuda.get_device_name(0) if cuda else "CPU"
        self.confidence = config.confidence
        self.model = YOLO(str(config.model_path))
        names = self.model.names
        pairs = names.items() if isinstance(names, dict) else enumerate(names)
        self.classes = [int(i) for i, name in pairs if name in GENERAL]
        if not self.classes:
            raise ValueError("Modelde günlük nesne sınıfları bulunamadı")

    def detect(self, frame):
        result = self.model.predict(frame, classes=self.classes, conf=self.confidence,
                                    imgsz=self.config.image_size, device=self.device,
                                    quantize=32 if self.device == "cpu" else 16,
                                    batch=1, verbose=False)[0]
        scores = defaultdict(list)
        if result.boxes is not None:
            classes = result.boxes.cls.detach().cpu().tolist()
            confidence = result.boxes.conf.detach().cpu().tolist()
            for idx, score in zip(classes, confidence):
                name = GENERAL.get(result.names[int(idx)])
                if name:
                    scores[name].append(score)
        return [(name, len(values), sum(values) / len(values))
                for name, values in sorted(scores.items())]
