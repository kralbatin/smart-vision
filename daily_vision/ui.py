import os
import time
import tkinter as tk
from collections import deque
from tkinter import ttk

from PIL import Image, ImageTk

from . import charts, history
from .charts import BG, PANEL, FG, MUTED, ACCENT
from .controller import Controller
from .preferences import DEVICES, QUALITY, options, save, startup_issues


def format_stats(stats):
    if stats is None:
        return "Performans ölçümü bekleniyor"
    fps, cpu, ram, gpu = stats
    graphics = "GPU ölçümü yok" if gpu is None else f"GPU %{gpu[0]}   VRAM {gpu[1]}/{gpu[2]} MiB"
    return f"Kamera {fps:.1f} FPS   Sistem CPU %{cpu:.0f}   İşlem RAM {ram:.0f} MiB   {graphics}"


def theme(root):
    root.configure(bg=BG)
    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure(".", background=BG, foreground=FG, font=("Segoe UI", 10),
                fieldbackground=PANEL, bordercolor="#34485a", lightcolor=PANEL, darkcolor=PANEL)
    s.configure("Title.TLabel", font=("Segoe UI", 19, "bold"))
    s.configure("TButton", background=PANEL, padding=(9, 5))
    s.configure("Start.TButton", background=ACCENT, foreground=BG)
    s.map("TButton", background=[("active", "#33556c")], foreground=[("disabled", MUTED)])
    s.configure("TNotebook.Tab", padding=(10, 7))
    s.map("TNotebook.Tab", background=[("selected", PANEL)], foreground=[("selected", ACCENT)])
    s.configure("Treeview", background=PANEL, fieldbackground=PANEL, rowheight=23)
    s.map("Treeview", background=[("selected", "#285568")])
    s.map("TCombobox", fieldbackground=[("readonly", PANEL)], foreground=[("readonly", FG)])
    root.option_add("*TCombobox*Listbox.background", PANEL)
    root.option_add("*TCombobox*Listbox.foreground", FG)


def page(book, title, min_height):
    tab = ttk.Frame(book)
    book.add(tab, text=title)
    tab.columnconfigure(0, weight=1)
    tab.rowconfigure(0, weight=1)
    canvas = tk.Canvas(tab, bg=BG, highlightthickness=0, width=1, height=1)
    canvas.grid(row=0, column=0, sticky="nsew")
    vertical = ttk.Scrollbar(tab, command=canvas.yview)
    horizontal = ttk.Scrollbar(tab, orient="horizontal", command=canvas.xview)
    canvas.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
    body = ttk.Frame(canvas, padding=10)
    item = canvas.create_window(0, 0, anchor="nw", window=body)

    def resize(event):
        width = max(420, body.winfo_reqwidth(), event.width)
        height = max(min_height, body.winfo_reqheight(), event.height)
        canvas.itemconfigure(item, width=width, height=height)
        canvas.configure(scrollregion=(0, 0, width, height))
        if event.height < height:
            vertical.grid(row=0, column=1, sticky="ns")
        else:
            vertical.grid_remove()
        if event.width < width:
            horizontal.grid(row=1, column=0, sticky="ew")
        else:
            horizontal.grid_remove()
    canvas.bind("<Configure>", resize)
    return body


class Window:
    def __init__(self, root, config, notice="", controller=None):
        self.root, self.config = root, config
        self.control = controller or Controller()
        self.restart = self.closing = self.paused = False
        self.photo = self.previous_rows = self.last_seen = None
        self.samples = deque(maxlen=120)
        self.frequency = {}
        self.history_frequency = {}
        self.entries = []
        self.screen_fps = None
        self.drawn = 0
        self.full = False
        theme(root)
        root.title("SMART VISION · Günlük nesne tanıma")
        root.geometry(f"{min(1120,root.winfo_screenwidth()-24)}x{min(780,root.winfo_screenheight()-80)}")
        head = ttk.Frame(root, padding=(12, 6))
        head.pack(fill="x")
        ttk.Label(head, text="SMART VISION", style="Title.TLabel").pack(side="left")
        ttk.Button(head, text="Tam ekran · F11", command=self.fullscreen).pack(side="right")
        self.book = ttk.Notebook(root)
        self.book.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.home = page(self.book, "Ana ekran", 495)
        stats = page(self.book, "İstatistikler", 410)
        records = page(self.book, "Kayıtlar", 420)
        settings = page(self.book, "Ayarlar", 360)
        self.camera = tk.StringVar(value=str(config.camera_index))
        self.device = tk.StringVar(value=next(k for k,v in DEVICES.items() if v == config.device))
        self.quality = tk.StringVar(value=next(k for k,v in QUALITY.items() if v == config.profile))
        self.confidence = tk.DoubleVar(value=config.confidence)
        self.make_home()
        self.make_stats(stats)
        self.make_history(records)
        self.make_settings(settings)
        self.notice = tk.StringVar(value=notice or "Hazır")
        footer = ttk.Label(root, textvariable=self.notice, foreground=MUTED, padding=(10, 2))
        footer.pack(fill="x", side="bottom")
        footer.bind("<Configure>", lambda e: footer.configure(wraplength=max(160, e.width-24)))
        self.refresh_history()
        self.buttons()
        root.bind("<F11>", lambda _: self.fullscreen())
        root.bind("<Escape>", lambda _: self.fullscreen(False))
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(40, self.tick)

    def make_home(self):
        body = self.home
        controls = ttk.Frame(body)
        controls.pack(fill="x")
        self.actions = {}
        for i, (name, command) in enumerate((("Başlat", self.start), ("Duraklat", self.pause),
                ("Durdur", self.stop), ("Yeniden bağlan", self.reconnect))):
            button = ttk.Button(controls, text=name, command=command,
                                style="Start.TButton" if i == 0 else "TButton")
            button.grid(row=0, column=i, padx=(0, 3), sticky="ew")
            controls.columnconfigure(i, weight=1)
            self.actions[name] = button
        self.status = ttk.Label(body, text="Kamera kapalı", foreground=ACCENT)
        self.status.pack(fill="x", pady=4)
        self.status.bind("<Configure>", lambda e: self.status.config(wraplength=max(200, e.width-8)))
        viewport = ttk.Frame(body)
        viewport.pack(fill="both", expand=True)
        viewport.pack_propagate(False)
        self.preview = tk.Label(viewport, text="Canlı görüntü için Başlat'a basın",
                                anchor="center", bg="#0b1119", fg=MUTED)
        self.preview.pack(fill="both", expand=True)
        self.metrics = ttk.Label(body, text=format_stats(None))
        self.metrics.pack(fill="x", pady=3)
        self.metrics.bind("<Configure>", lambda e: self.metrics.config(wraplength=max(200, e.width-8)))
        self.timing = ttk.Label(body, text="Ekran — FPS    Analiz — ms")
        self.timing.pack(anchor="w")
        self.summary = ttk.Label(body, text="Günlük nesneler")
        self.summary.pack(anchor="w", pady=(4, 0))
        panel = ttk.Frame(body)
        panel.pack(fill="x")
        self.table = ttk.Treeview(panel, columns=("name","count","score"), show="headings", height=4)
        for key, title, width in zip(self.table["columns"], ("Nesne","Adet","Ortalama tahmin skoru"), (155,55,160)):
            self.table.heading(key, text=title)
            self.table.column(key, width=width, minwidth=48)
        scroll = ttk.Scrollbar(panel, command=self.table.yview)
        self.table.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.table.pack(fill="x", expand=True)

    def make_stats(self, body):
        self.metric = tk.StringVar(value=charts.SERIES[0])
        ttk.Label(body, text="Canlı performans · Kamera oturumu", style="Title.TLabel").pack(anchor="w")
        select = ttk.Combobox(body, textvariable=self.metric, values=charts.SERIES, state="readonly")
        select.pack(anchor="w", pady=4)
        self.plot = tk.Canvas(body, bg=PANEL, highlightthickness=0, height=110)
        self.plot.pack(fill="both", expand=True)
        self.plot.bind("<Configure>", lambda _: self.draw_stats())
        select.bind("<<ComboboxSelected>>", lambda _: self.draw_stats())
        ttk.Label(body, text="En sık görülen nesneler · Geçerli analizlerin yüzdesi").pack(anchor="w", pady=5)
        self.bars = tk.Canvas(body, bg=PANEL, highlightthickness=0, height=120)
        self.bars.pack(fill="both", expand=True)
        self.bars.bind("<Configure>", lambda _: charts.bars(self.bars, self.frequency))

    def draw_stats(self):
        charts.line(self.plot, self.samples, charts.SERIES.index(self.metric.get()))

    def make_history(self, body):
        top = ttk.Frame(body)
        top.pack(fill="x")
        ttk.Label(top, text="Geçmiş oturumlar", style="Title.TLabel").pack(side="left")
        ttk.Button(top, text="Yenile", command=self.refresh_history).pack(side="right")
        self.records = ttk.Combobox(body, state="readonly")
        self.records.pack(fill="x", pady=7)
        self.records.bind("<<ComboboxSelected>>", lambda _: self.show_history())
        self.record_info = ttk.Label(body, wraplength=390)
        self.record_info.pack(anchor="w")
        ttk.Label(body, text="En sık görülen nesneler · İlk sekiz kategori").pack(anchor="w", pady=(8,3))
        self.history_chart = tk.Canvas(body, bg=PANEL, highlightthickness=0, height=100)
        self.history_chart.pack(fill="both", expand=True)
        self.history_chart.bind("<Configure>", lambda _: charts.bars(self.history_chart, self.history_frequency))
        bar = ttk.Frame(body)
        bar.pack(fill="x", pady=5)
        self.output = ttk.Combobox(bar, values=tuple(history.OUTPUTS), state="readonly")
        self.output.current(0)
        self.output.pack(side="left")
        ttk.Button(bar, text="Dosyayı aç", command=self.open_output).pack(side="left", padx=5)

    def refresh_history(self):
        old = self.records.get()
        self.entries = history.sessions()
        labels = [f"{source} · {stamp} · {path.name[-8:]}" for path,source,stamp in self.entries]
        self.records.configure(values=labels)
        if labels:
            self.records.current(labels.index(old) if old in labels else 0)
        else:
            self.records.set("")
        self.show_history()

    def show_history(self):
        index = self.records.current()
        text, values = "Henüz kayıtlı oturum yok.", {}
        if index >= 0:
            path, source, _ = self.entries[index]
            try:
                text, values = history.summary(path)
                text = f"{source} · {text}"
            except (OSError, ValueError, KeyError, TypeError):
                text = "Oturum özeti okunamadı. Ham CSV dosyalarını inceleyin."
        self.record_info.config(text=text)
        self.history_frequency = values
        charts.bars(self.history_chart, values)

    def open_output(self):
        index = self.records.current()
        if index < 0:
            self.notice.set("Önce bir oturum seçin.")
            return
        path = self.entries[index][0] / history.OUTPUTS[self.output.get()]
        if not path.is_file():
            self.notice.set("Bu çıktı hazır değil. Oturumu durdurup kayıtları yenileyin.")
            return
        try:
            os.startfile(str(path))
        except OSError:
            self.notice.set(f"Dosya açılamadı. Dosya konumu: {path}")

    def make_settings(self, body):
        ttk.Label(body, text="Oturum ayarları", style="Title.TLabel").pack(anchor="w")
        for name, var, choices in (("Kamera numarası", self.camera, None),
                                   ("Hesaplama aygıtı", self.device, tuple(DEVICES)),
                                   ("Kalite profili", self.quality, tuple(QUALITY))):
            row = ttk.Frame(body)
            row.pack(fill="x", pady=3)
            ttk.Label(row, text=name, width=20).pack(side="left")
            if choices:
                ttk.Combobox(row, textvariable=var, values=choices, state="readonly").pack(side="left")
            else:
                ttk.Spinbox(row, textvariable=var, from_=0, to=99, width=9).pack(side="left")
        ttk.Label(body, text="Model güven eşiği").pack(anchor="w", pady=(8,0))
        tk.Scale(body, variable=self.confidence, from_=.01, to=.99, resolution=.01, orient="horizontal",
                 bg=BG, fg=FG, troughcolor=PANEL, highlightthickness=0, length=280).pack(anchor="w")
        ttk.Label(body, wraplength=385, text="Güven eşiği canlı uygulanır. Kamera, aygıt ve profil yeni oturumda kullanılır.").pack(anchor="w", pady=6)
        ttk.Button(body, text="Ayarları kaydet", command=self.save_settings).pack(anchor="w")

    def selected(self):
        try:
            camera = int(self.camera.get())
        except ValueError:
            raise ValueError("Kamera numarası sıfır veya daha büyük bir tam sayı olmalı.") from None
        return options(camera, DEVICES[self.device.get()], QUALITY[self.quality.get()], self.confidence.get())

    def save_settings(self):
        try:
            save(self.selected())
            self.notice.set("Ayarlar kaydedildi.")
        except (ValueError, OSError, tk.TclError) as exc:
            self.notice.set(f"Ayarlar kaydedilemedi. {exc}")

    def fullscreen(self, enabled=None):
        self.full = not self.full if enabled is None else enabled
        self.root.attributes("-fullscreen", self.full)

    def buttons(self):
        running = self.control.state == "running"
        for key, button in self.actions.items():
            enabled = self.control.state == "idle" if key == "Başlat" else running
            button.configure(state="normal" if enabled and not self.closing else "disabled")
        self.actions["Duraklat"].config(text="Devam et" if self.paused else "Duraklat")

    def start(self):
        try:
            config = self.selected()
            issues = startup_issues(config)
            if issues:
                self.notice.set("  ".join(issues))
                return
            self.control.start(config)
        except (ValueError, RuntimeError, OSError, tk.TclError) as exc:
            self.notice.set(f"Oturum başlatılamadı. Ayarları ve klasör yazma iznini kontrol edin. {exc}")
            return
        self.config = config
        self.last_seen = self.screen_fps = None
        self.paused = False
        self.drawn = 0
        self.started = self.sample_start = self.last_reply = time.monotonic()
        self.frequency = {}
        self.samples.clear()
        self.draw_stats()
        charts.bars(self.bars, {})
        self.notice.set("Kamera oturumu başlatıldı.")
        self.status.config(text="Kamera açılıyor · YOLO modeli hazırlanıyor…")
        self.buttons()

    def pause(self):
        self.paused = not self.paused
        self.buttons()
        self.notice.set("Analiz duraklatıldı. Kamera önizlemesi devam ediyor." if self.paused else "Analiz devam ediyor.")

    def stop(self):
        self.control.stop()
        self.paused = False
        self.render(None, None, "Oturum kapatılıyor", "", None, None)
        self.timing.config(text="Ekran — FPS    Analiz — ms")
        self.notice.set("Kaynaklar bırakılıyor ve oturum raporu hazırlanıyor…")
        self.buttons()

    def reconnect(self):
        try:
            self.selected()
        except (ValueError, tk.TclError) as exc:
            self.notice.set(str(exc))
            return
        self.restart = True
        self.stop()

    def close(self):
        self.closing, self.restart = True, False
        if self.control.state == "running":
            self.stop()
        elif self.control.state == "idle":
            self.root.quit()

    def tick(self):
        message = self.control.finish_if_ready()
        if message is not None:
            self.refresh_history()
            self.status.config(text="Kamera kapalı")
            self.notice.set(message or "Oturum kapatıldı. Çıktılar Kayıtlar bölümünde.")
            self.buttons()
            if self.closing:
                self.root.quit()
                return
            if self.restart:
                self.restart = False
                if not message:
                    self.start()
        if self.control.state == "running":
            try:
                request = dict(last_seen=self.last_seen, confidence=self.confidence.get(),
                               screen_fps=self.screen_fps, paused=self.paused,
                               preview=self.book.index("current") == 0)
                reply = self.control.poll(request)
                now = time.monotonic()
                if reply:
                    self.last_reply = now
                    self.show_live(reply, now)
                elif now-self.last_reply > max(8, self.config.fresh_seconds):
                    self.render(None, None, "İşlem yanıt vermiyor. Yeniden bağlan düğmesini kullanın.", "", None, None)
            except (OSError, EOFError):
                self.stop()
                self.notice.set("Kamera işlemi kapandı. Rapor hazırlandığında Başlat ile tekrar deneyin.")
        self.root.after(self.config.refresh_ms, self.tick)

    def show_live(self, reply, now):
        (number, image, camera, model, rows, stats), ms, error, self.frequency = reply
        if self.book.index("current") != 0:
            image = None
        if "hatası" in model.lower():
            if "cuda" in model.lower() or "memory" in model.lower():
                model = "GPU analizi çalışmadı. Düşük profil veya İşlemci seçip yeniden bağlanın."
            else:
                model = "Model çalışmadı. Projenin Python ortamını ve yolo11n.pt dosyasını kontrol edip yeniden bağlanın."
        if number is None and (camera != "Kamera açılıyor" or now-self.started > 6):
            camera = "Kameradan görüntü yok. Bağlantıyı, kamera numarasını ve Windows kamera iznini kontrol edip yeniden bağlanın."
        self.render(number, image, camera, model, None if self.paused else rows, stats)
        self.drawn += int(image is not None)
        if now-self.sample_start >= 1:
            self.screen_fps = self.drawn/(now-self.sample_start)
            self.drawn = 0
            self.sample_start = now
            fps, cpu, ram, gpu = stats or (None, None, None, None)
            active_ms = ms if number is not None and not self.paused else None
            self.samples.append((now-self.started, (fps, self.screen_fps, active_ms, cpu, ram,
                                 gpu[0] if gpu else None, gpu[1] if gpu else None)))
            self.draw_stats()
            charts.bars(self.bars, self.frequency)
        fps_text = "—" if self.screen_fps is None else f"{self.screen_fps:.1f}"
        ms_text = "—" if ms is None else f"{ms:.1f}"
        self.timing.config(text=f"Ekran {fps_text} FPS    Son analiz {ms_text} ms")
        if self.paused:
            self.summary.config(text="Analiz duraklatıldı")
        if error:
            self.notice.set("Kayıt yazılamadı. Oturum klasörünün yazma iznini ve boş disk alanını kontrol edin.")

    def render(self, number, image, camera, model, rows, stats):
        self.last_seen = number
        self.status.config(text="   ".join(filter(None, (camera, model))))
        if number is None:
            self.preview.config(image="", text="Görüntü yok")
            self.photo = None
        elif image is not None:
            picture = Image.fromarray(image)
            picture.thumbnail((max(1,self.preview.winfo_width()), max(1,self.preview.winfo_height())))
            self.photo = ImageTk.PhotoImage(picture)
            self.preview.config(image=self.photo, text="")
        if rows != self.previous_rows:
            for item in self.table.get_children():
                self.table.delete(item)
            for name, count, score in rows or ():
                self.table.insert("", "end", values=(name, count, f"%{100 * score:.0f}"))
            self.previous_rows = rows
        if rows is None:
            summary = "Güncel sonuç bekleniyor"
        elif not rows:
            summary = "Günlük nesne bulunamadı"
        else:
            summary = f"Toplam {sum(row[1] for row in rows)} nesne"
        self.summary.config(text=summary)
        self.metrics.config(text=format_stats(stats))
