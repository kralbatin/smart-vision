"""Pencere boyutuna uyarlanan Tk çizimleri."""
BG, PANEL, FG, MUTED, ACCENT = "#101821", "#192635", "#e8eff6", "#adbfce", "#5ae0c0"
SERIES = ("Kamera (FPS)", "Ekran (FPS)", "Analiz (ms)", "Sistem CPU (%)",
          "Bellek (MiB)", "GPU (%)", "VRAM (MiB)")


def line(canvas, samples, index):
    canvas.delete("all")
    w, h = canvas.winfo_width(), canvas.winfo_height()
    left, right, top, bottom = 52, max(60, w-18), 20, max(35, h-28)
    points = [(t, values[index]) for t, values in samples]
    values = [v for _, v in points if v is not None]
    if not values:
        canvas.create_text(w/2, h/2, text="Ölçüm bekleniyor", fill=MUTED)
        return
    ceiling = max(1, max(values))
    for fraction in (0, .5, 1):
        y = bottom-(bottom-top)*fraction
        canvas.create_line(left, y, right, y, fill="#35495c")
        canvas.create_text(left-5, y, anchor="e", text=f"{fraction*ceiling:.1f}", fill=MUTED)
    start, end = points[0][0], points[-1][0]
    previous = None
    for t, value in points:
        if value is None:
            previous = None
            continue
        x = left + (right-left)*(t-start)/max(1, end-start)
        y = bottom - (bottom-top)*value/ceiling
        if previous:
            canvas.create_line(*previous, x, y, width=2, fill=ACCENT)
        else:
            canvas.create_oval(x-2, y-2, x+2, y+2, fill=ACCENT)
        previous = x, y
    for x, t, anchor in ((left, start, "w"), (right, end, "e")):
        canvas.create_text(x, bottom+14, text=f"{t:.0f} sn", anchor=anchor, fill=MUTED)


def bars(canvas, frequencies):
    canvas.delete("all")
    w, h = canvas.winfo_width(), canvas.winfo_height()
    if not frequencies:
        canvas.create_text(w/2, h/2, text="Gözlem kaydedilmedi", fill=MUTED)
        return
    rows = sorted(frequencies.items(), key=lambda item: (-item[1], item[0]))[:8]
    height = min(30, max(12, (h-8)/len(rows)))
    for i, (name, value) in enumerate(rows):
        y = 4 + height*(i+.5)
        canvas.create_text(8, y, anchor="w", text=name, fill=FG)
        canvas.create_rectangle(130, y-4, 130+max(1,w-198)*value/100, y+4,
                                fill=ACCENT, outline="")
        canvas.create_text(w-8, y, anchor="e", text=f"%{value:.1f}", fill=FG)
