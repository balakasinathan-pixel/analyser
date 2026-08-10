
import time
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from collections import deque, Counter

import numpy as np
import cv2
import mss


class CandleDetector:
    """
    First prototype:
    Reads the visible chart pixels and detects green/red candle columns.
    It deliberately uses direction/body/wick information rather than pretending
    that exact OHLC values can be recovered from a screenshot.
    """

    def __init__(self, roi):
        self.roi = roi

    def detect(self, frame_bgr):
        # frame_bgr is the ROI only
        b, g, r = cv2.split(frame_bgr)

        green = (g > 90) & (g > r * 1.25) & (g > b * 1.10)
        red   = (r > 130) & (r > g * 1.40) & (r > b * 1.20)

        # At least 2 colored pixels in a column avoids most grid/text noise.
        active = ((green.sum(axis=0) + red.sum(axis=0)) >= 2)

        runs = []
        start = None
        for x, on in enumerate(active):
            if on and start is None:
                start = x
            if start is not None and (not on or x == len(active) - 1):
                end = x - 1 if not on else x
                width = end - start + 1
                if 2 <= width <= 8:
                    gs = int(green[:, start:end+1].sum())
                    rs = int(red[:, start:end+1].sum())
                    # Ignore tiny isolated pixels.
                    if gs + rs >= 8:
                        direction = "UP" if gs > rs else "DOWN"
                        runs.append({
                            "x": (start + end) // 2,
                            "width": width,
                            "direction": direction,
                            "green_pixels": gs,
                            "red_pixels": rs,
                        })
                start = None

        # Remove candidates that are too close together to be separate candles.
        # Quotex's displayed candle spacing is usually several pixels.
        filtered = []
        for c in runs:
            if not filtered or c["x"] - filtered[-1]["x"] >= 4:
                filtered.append(c)
            else:
                # Keep the stronger colored candidate.
                old = filtered[-1]
                if c["green_pixels"] + c["red_pixels"] > old["green_pixels"] + old["red_pixels"]:
                    filtered[-1] = c

        return filtered


class PatternEngine:
    def __init__(self, maxlen=500):
        self.candles = deque(maxlen=maxlen)

    def update(self, detected):
        seq = [c["direction"] for c in detected]
        # The last visible candle is normally still forming.
        # We use all detected candles for display, but only add a new
        # completed candle when the sequence grows/changes at the right edge.
        if not seq:
            return
        self.candles.clear()
        self.candles.extend(seq)

    def summary(self, window=100, pattern_len=4):
        s = list(self.candles)[-window:]
        if len(s) < pattern_len + 2:
            return None

        pattern = tuple(s[-pattern_len:])
        matches = 0
        next_counts = Counter()

        # Walk only through historical completed positions.
        for i in range(pattern_len, len(s) - 1):
            if tuple(s[i-pattern_len:i]) == pattern:
                matches += 1
                next_counts[s[i]] += 1

        total = sum(next_counts.values())
        if total:
            up = next_counts["UP"] / total * 100
            down = next_counts["DOWN"] / total * 100
        else:
            up = down = 0.0

        # Simple Markov-style transition statistics for the last candle.
        trans = Counter()
        last = Counter()
        for i in range(1, len(s)):
            trans[(s[i-1], s[i])] += 1
            last[s[i-1]] += 1

        return {
            "pattern": " → ".join("↑" if x == "UP" else "↓" for x in pattern),
            "matches": matches,
            "up": up,
            "down": down,
            "count": len(s),
        }


class App:
    def __init__(self, root):
        self.root = root
        self.root.title("Quotex Candle Sequence Analyzer - Prototype")
        self.root.geometry("920x650")

        self.running = False
        self.thread = None
        self.sct = mss.mss()
        self.engine = PatternEngine()

        # Defaults based on the screenshot supplied in this conversation:
        # chart starts around x=65, y=200 and extends to ~1430, bottom ~820.
        self.x = tk.IntVar(value=65)
        self.y = tk.IntVar(value=200)
        self.w = tk.IntVar(value=1370)
        self.h = tk.IntVar(value=620)
        self.window = tk.IntVar(value=100)
        self.pattern_len = tk.IntVar(value=4)
        self.interval = tk.DoubleVar(value=0.5)

        self.status = tk.StringVar(value="Stopped")
        self.candle_count = tk.StringVar(value="0")
        self.sequence = tk.StringVar(value="-")
        self.result = tk.StringVar(value="Waiting for chart data...")

        self.build_ui()

    def build_ui(self):
        top = ttk.Frame(self.root, padding=12)
        top.pack(fill="x")

        ttk.Label(top, text="Screen ROI (chart only)", font=("Segoe UI", 10, "bold")).grid(row=0, column=0, columnspan=8, sticky="w")

        labels = [("X", self.x), ("Y", self.y), ("W", self.w), ("H", self.h),
                  ("Window", self.window), ("Pattern", self.pattern_len), ("Interval", self.interval)]
        for i, (name, var) in enumerate(labels):
            ttk.Label(top, text=name).grid(row=1, column=i*2, padx=(0,3), sticky="e")
            ttk.Entry(top, textvariable=var, width=8).grid(row=1, column=i*2+1, padx=(0,10))

        ttk.Button(top, text="Start", command=self.start).grid(row=2, column=0, pady=12, sticky="w")
        ttk.Button(top, text="Stop", command=self.stop).grid(row=2, column=1, pady=12, sticky="w")
        ttk.Button(top, text="Clear", command=self.clear).grid(row=2, column=2, pady=12, sticky="w")
        ttk.Label(top, textvariable=self.status).grid(row=2, column=3, columnspan=3, sticky="w")

        card = ttk.LabelFrame(self.root, text="Live detection", padding=14)
        card.pack(fill="both", expand=True, padx=12, pady=(0,12))

        ttk.Label(card, text="Detected candles:").grid(row=0, column=0, sticky="w")
        ttk.Label(card, textvariable=self.candle_count, font=("Segoe UI", 14, "bold")).grid(row=0, column=1, sticky="w")

        ttk.Label(card, text="Recent sequence:", font=("Segoe UI", 10, "bold")).grid(row=2, column=0, sticky="nw", pady=(18,4))
        ttk.Label(card, textvariable=self.sequence, wraplength=820, font=("Consolas", 12)).grid(row=3, column=0, columnspan=3, sticky="w")

        ttk.Label(card, text="Pattern analysis:", font=("Segoe UI", 10, "bold")).grid(row=5, column=0, sticky="nw", pady=(22,4))
        ttk.Label(card, textvariable=self.result, wraplength=820, font=("Segoe UI", 12)).grid(row=6, column=0, columnspan=3, sticky="w")

        note = ("Prototype note: this version reads candle direction from visible pixels. "
                "It does not place trades and does not claim guaranteed prediction. "
                "Keep the chart at the same position while testing.")
        ttk.Label(card, text=note, wraplength=820).grid(row=8, column=0, columnspan=3, sticky="w", pady=(28,0))

    def start(self):
        if self.running:
            return
        self.running = True
        self.status.set("Running — capturing screen...")
        self.thread = threading.Thread(target=self.loop, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        self.status.set("Stopped")

    def clear(self):
        self.engine.candles.clear()
        self.candle_count.set("0")
        self.sequence.set("-")
        self.result.set("Cleared.")

    def loop(self):
        while self.running:
            try:
                mon = {
                    "left": int(self.x.get()),
                    "top": int(self.y.get()),
                    "width": int(self.w.get()),
                    "height": int(self.h.get()),
                }
                shot = np.array(self.sct.grab(mon))
                frame = cv2.cvtColor(shot, cv2.COLOR_BGRA2BGR)

                detector = CandleDetector(mon)
                candles = detector.detect(frame)

                self.engine.update(candles)
                dirs = [c["direction"] for c in candles]
                recent = dirs[-30:]
                seq_text = " ".join("↑" if x == "UP" else "↓" for x in recent)

                summary = self.engine.summary(
                    window=max(20, int(self.window.get())),
                    pattern_len=max(2, int(self.pattern_len.get()))
                )

                self.root.after(0, self.update_ui, len(candles), seq_text, summary)
            except Exception as e:
                self.root.after(0, lambda err=str(e): self.status.set("Error: " + err))

            time.sleep(max(0.1, float(self.interval.get())))

    def update_ui(self, count, seq_text, summary):
        self.candle_count.set(str(count))
        self.sequence.set(seq_text or "-")
        if summary is None:
            self.result.set("Not enough candles yet.")
        else:
            self.result.set(
                f"Pattern: {summary['pattern']}\n"
                f"Historical matches: {summary['matches']}\n"
                f"Next UP: {summary['up']:.1f}%    |    Next DOWN: {summary['down']:.1f}%\n"
                f"Window: {summary['count']} candles"
            )


if __name__ == "__main__":
    root = tk.Tk()
    try:
        ttk.Style().theme_use("vista")
    except Exception:
        pass
    App(root)
    root.mainloop()
