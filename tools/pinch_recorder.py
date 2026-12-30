#!/usr/bin/env python3
"""Record real pinch distances from the webcam to tune gesture thresholds.

Run:  ./record-pinch.sh            (or .venv/bin/python tools/pinch_recorder.py)
Follow the terminal prompts. Every frame is written to
~/.gesture_control/pinch_record_<timestamp>.csv and a per-phase summary is printed.
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np

from config import get_config
from gestures import GestureRecognizer
from tracker import VisionTracker

PHASES = [
    ("point", "указывай указательным пальцем, води им как курсором"),
    ("left_click", "3 раза щёлкни: большой + указательный (коснись кончиками)"),
    ("right_click", "3 раза: большой + средний"),
    ("middle_click", "3 раза: большой + безымянный"),
    ("mode_switch", "3 раза: большой + мизинец"),
    ("open_hand", "открытая ладонь: помаши влево-вправо, вверх-вниз"),
    ("fist", "кулак: сожми и подержи ~1 сек"),
]

FIELDS = ["t", "phase", "hand", "quality", "pose", "left_click", "right_click",
          "middle_click", "mode_switch", "x", "y"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=6.0, help="seconds per phase")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    get_config()
    tracker = VisionTracker()
    tracker.start()
    rec = GestureRecognizer()

    out = Path(args.out) if args.out else (
        Path.home() / ".gesture_control" / f"pinch_record_{time.strftime('%Y%m%d_%H%M%S')}.csv"
    )
    out.parent.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    try:
        for phase, hint in PHASES:
            print(f"\n=== {phase}: {hint} ===")
            for i in (3, 2, 1):
                print(f"  старт через {i}...")
                time.sleep(0.7)
            t_end = time.time() + args.seconds
            while time.time() < t_end:
                ret, frame = tracker.read_frame()
                if not ret:
                    continue
                d = tracker.process(frame)
                pd = d["pinch_distances"] or {}
                pose = rec._classify_pose(d["landmarks"]).value if d["landmarks"] is not None else ""
                xy = d["index_tip_roi"]
                rows.append({
                    "t": round(time.time(), 3),
                    "phase": phase,
                    "hand": int(bool(d["hand_detected"])),
                    "quality": round(float(d["detection_quality"]), 3),
                    "pose": pose,
                    "left_click": round(float(pd["left_click"]), 4) if "left_click" in pd else "",
                    "right_click": round(float(pd["right_click"]), 4) if "right_click" in pd else "",
                    "middle_click": round(float(pd["middle_click"]), 4) if "middle_click" in pd else "",
                    "mode_switch": round(float(pd["mode_switch"]), 4) if "mode_switch" in pd else "",
                    "x": round(float(xy[0]), 4) if xy else "",
                    "y": round(float(xy[1]), 4) if xy else "",
                })
            n_hand = sum(r["hand"] for r in rows if r["phase"] == phase)
            n_all = sum(1 for r in rows if r["phase"] == phase)
            print(f"  записано кадров: {n_all}, с рукой: {n_hand}")
    finally:
        tracker.stop()

    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)

    print(f"\nCSV: {out}")

    print("\nСводка по фазам (только кадры с рукой):")
    print(f"{'phase':<13} {'metric':<13} {'min':>7} {'p10':>7} {'p50':>7} {'p90':>7} {'n':>5}")
    for phase, _ in PHASES:
        pr = [r for r in rows if r["phase"] == phase and r["hand"]]
        for m in ("left_click", "right_click", "middle_click", "mode_switch"):
            vals = np.array([r[m] for r in pr if r[m] != ""], dtype=float)
            if len(vals) == 0:
                continue
            print(f"{phase:<13} {m:<13} {vals.min():7.3f} {np.percentile(vals, 10):7.3f} "
                  f"{np.percentile(vals, 50):7.3f} {np.percentile(vals, 90):7.3f} {len(vals):5d}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
