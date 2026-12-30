"""Refresh both flight views and publish only an explicit list of browser assets."""
import json
import math
import re
import shutil
import time
from pathlib import Path

import server

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "_site"
FILES = ("index.html", "airport.html", "schedule.html", "app.js", "airport.js",
         "earth.jpg", "snapshot.js", "surface.js")


def read_data(name):
    raw = (ROOT / (name + ".js")).read_text(encoding="utf-8")
    prefix = "window." + name + "="
    if not raw.startswith(prefix):
        raise ValueError("Invalid data format for " + name)
    return json.loads(raw[len(prefix):])


def validate(snapshot, surface):
    stamp = snapshot["now"] / 1000
    if abs(time.time() - stamp) > 300 or abs(stamp - surface["now"]) > 2:
        raise ValueError("Inconsistent or stale feed timestamps")
    for f in snapshot["flights"]:
        if not re.fullmatch("[A-Z0-9]+", f["call"]):
            raise ValueError("Invalid callsign")
        for x, maximum in [(f["lat"], 90), (f["lon"], 180)]:
            if not math.isfinite(x) or abs(x) > maximum:
                raise ValueError("Invalid coordinates")
    if any(e["site"] not in {"TPE", "TSA"} for e in surface["events"]):
        raise ValueError("Unexpected airport")


def build():
    server.update()
    snapshot, surface = read_data("snapshot"), read_data("surface")
    validate(snapshot, surface)
    OUT.mkdir(exist_ok=True)
    for name in FILES:
        if name == "app.js":
            # GitHub Pages serves earth.jpg directly. Keep offline fallback local.
            js = (ROOT / name).read_text(encoding="utf-8")
            js = re.sub(r"img\.src=location\.protocol==='file:'\?'data:image/jpeg;base64,[^']+':'earth.jpg';",
                        "img.src='earth.jpg';", js)
            (OUT / name).write_text(js, encoding="utf-8")
        else:
            shutil.copyfile(ROOT / name, OUT / name)
    if {p.name for p in OUT.iterdir()} != set(FILES):
        raise ValueError("Unexpected content in _site")
    print("Pages:", len(snapshot["flights"]), "flights,", len(surface["events"]),
          "airport events. Source warnings:", snapshot["warnings"])


if __name__ == "__main__":
    build()
