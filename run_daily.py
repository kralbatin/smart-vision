"""SMART VISION günlük nesne uygulamasının giriş noktası."""
import argparse
import multiprocessing as mp
import sys

from daily_vision.config import add_options
from daily_vision.preferences import load, options, startup_issues


def main():
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and not stream.isatty():
            stream.reconfigure(encoding="utf-8")
    saved, notice = load()
    parser = argparse.ArgumentParser(description="SMART VISION günlük nesne tanıma")
    parser.add_argument("--camera", type=int, help="Kamera numarası")
    add_options(parser)
    parser.set_defaults(camera=saved.camera_index, profile=saved.profile,
                        device=saved.device, confidence=saved.confidence)
    args = parser.parse_args()
    try:
        config = options(args.camera, args.device, args.profile, args.confidence)
    except ValueError as exc:
        parser.error(str(exc))
    issues = startup_issues(config)
    try:
        import tkinter as tk
        from tkinter import messagebox
    except ImportError:
        parser.exit(1, "Tkinter eksik. Tk desteği bulunan proje Python ortamını seçin.\n")
    try:
        root = tk.Tk()
    except tk.TclError:
        parser.exit(1, "Pencere sistemi başlatılamadı. Windows masaüstü oturumunu ve Python'un Tcl/Tk bileşenini kontrol edin.\n")
    try:
        try:
            from daily_vision.ui import Window
        except (ImportError, OSError) as exc:
            messagebox.showerror("Başlangıç denetimi", "\n".join(issues) or
                                 f"Bir uygulama bileşeni yüklenemedi. Projenin Python ortamını kontrol edin.\n{exc}", parent=root)
            return
        window = Window(root, config, "  ".join(filter(None, (notice, *issues))))
        try:
            root.mainloop()
        finally:
            window.control.stop()
            if window.control.state == "stopping":
                window.control.completed.get()
    finally:
        root.destroy()


if __name__ == "__main__":
    mp.freeze_support()
    main()
