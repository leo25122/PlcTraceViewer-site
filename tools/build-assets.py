#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Builds the images of the website from the original pictures.

    python tools/build-assets.py                  everything
    python tools/build-assets.py --only a,b       only the named ones
    python tools/build-assets.py --list           what is made from what

Rules that must stay:

1. The LOG panel of the Live window is never published: the lines in it describe how the fast read works. The pictures
   are taken with the log cleared, or cut before it.
2. Nothing is retouched. Values, names and timings are the ones the application really showed; the only operations are a
   rectangular crop and a resize.
3. Only demonstration data: the block "Line_Data" of the simulated CPU, or the bench's own signals. Never a plant's names.

The sources are not in the repository: D:\\App\\PVR\\Screenshot. How they are taken: D:\\App\\PVR\\_tools\\pictures.
"""

import os, sys
from PIL import Image

SHOTS = r"D:\App\PVR\Screenshot"
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "assets", "img")
L = lambda n: os.path.join(SHOTS, "PVR", n + ".png")
A = lambda n: os.path.join(SHOTS, "PVRAnalysis", n + ".png")
C = lambda n: os.path.join(SHOTS, "PVRScada", n + ".png")

#  out name              source          crop (l, t, r, b) or None     max width
JOBS = [
    # -- the Live window, recording the simulated CPU (harness scenario SITE) --
    ("app-workspace",       L("live_list"),        (0, 0, 1424, 781),      1516),
    ("app-toolbar",         L("live_list"),        (0, 0, 1424, 112),      1516),
    ("app-io",              L("live_list"),        (300, 112, 1113, 740),  1022),
    ("tip-folder",          L("live_list"),        (452, 40, 768, 68),     316),
    ("app-charts",          L("live_chart"),       (211, 170, 752, 697),   1022),
    ("app-charts-wide",     L("live_chart_wide"),  (0, 0, 1182, 498),      1516),     # cut above the status bar: it named a folder of this PC
    # -- dialogs, drawn by the program itself (--uisnap) --
    ("dialog-fastcapture",  L("TraceDb"),     None,                   624),
    ("dialog-s7",           L("S7Settings"),  None,                   544),
    # -- Advanced analysis: the real window on the bench's signals --
    ("analysis-adv",        A("01_power_quality"),  (0, 0, 1464, 861),     1516),
    ("analysis-adv-step",   A("02_step_response"),  (0, 0, 1464, 861),     1184),
    ("analysis-adv-pulses", A("03_pulses_timing"),  (0, 0, 1464, 861),     1184),
    ("analysis-drawings",   A("04_drawings"),       (298, 2, 1470, 632),   1184),
    # -- PVR SCADA Server: its own pages, served by the shipped build on the simulated CPU (Edge headless) --
    # The Health shot is cut to its first two rows: the licence card shows the machine code of the PC and the log its paths.
    ("scada-pages",         C("pages-line1"),       None,                  1516),
    ("scada-pages-light",   C("pages-line1-light"), None,                  1516),
    ("scada-help",          C("pages-helpmode"),    None,                  1516),
    ("scada-editor",        C("editor-gauge"),      None,                  1516),
    ("scada-editor-button", C("editor-button"),     None,                  1516),
    ("scada-trends",        C("trends"),            None,                  1516),
    ("scada-alarms",        C("alarms"),            (0, 0, 1600, 460),     1516),
    ("scada-tags",          C("tags"),              (0, 0, 1600, 680),     1516),
    ("scada-health",        C("health"),            (0, 0, 1600, 255),     1516),
    ("scada-plant",         C("plant"),             (0, 0, 1600, 560),     1516),
    ("scada-access",        C("access"),            None,                  907),      # the window PVR SCADA access (no PC name in it)
    ("scada-manual",        C("manual"),            None,                  1516),
]

# Also a PNG next to the WebP: the one a very old browser would show as a broken box on the first screen.
NEED_PNG = {"app-workspace"}


def emit(img, name, maxw):
    if img.width > maxw:
        img = img.resize((maxw, round(img.height * maxw / img.width)), Image.LANCZOS)
    img = img.convert("RGB")
    w = os.path.join(OUT, name + ".webp")
    img.save(w, "WEBP", quality=88, method=6)
    extra = ""
    if name in NEED_PNG:
        p = os.path.join(OUT, name + ".png")
        img.save(p, "PNG", optimize=True)
        extra = " + png %.0f KB" % (os.path.getsize(p) / 1024)
    print("  %-22s %4d x %-4d  %6.0f KB%s" % (name, img.width, img.height, os.path.getsize(w) / 1024, extra))


def main():
    jobs = JOBS
    if "--only" in sys.argv:
        names = set(sys.argv[sys.argv.index("--only") + 1].split(","))
        unknown = names - {j[0] for j in JOBS}
        if unknown:
            print("unknown:", ", ".join(sorted(unknown))); return 2
        jobs = [j for j in JOBS if j[0] in names]
    if "--list" in sys.argv:
        for name, src, box, maxw in jobs:
            print("  %-22s %-60s %s" % (name, src, box or "")); 
        return 0
    os.makedirs(OUT, exist_ok=True)
    missing = 0
    for name, src, box, maxw in jobs:
        if not os.path.exists(src):
            print("  MISSING", src); missing += 1; continue
        im = Image.open(src)
        if box:
            im = im.crop((box[0], box[1], min(box[2], im.width), min(box[3], im.height)))
        emit(im, name, maxw)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
