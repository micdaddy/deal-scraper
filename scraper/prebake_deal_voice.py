import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    import psutil

    psutil.Process(os.getpid()).nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
except Exception:
    pass

from local_sdk.voice import synthesize_speech  # noqa: E402  # noqa: E402

ONES = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def say_num(n):
    n = round(float(n or 0))
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + (f"-{ONES[n % 10]}" if n % 10 else "")
    if n < 1000:
        return f"{ONES[n // 100]} hundred" + (f" {say_num(n % 100)}" if n % 100 else "")
    hi, lo = n // 100, n % 100
    return (
        f"{say_num(hi)} hundred"
        if lo == 0
        else f"{say_num(n // 1000)} thousand {say_num(n % 1000)}"
    )


def say_kit(x):
    kit = x.get("kit") or ""
    m = re.match(r"^(\d+)x(\d+)GB$", kit, re.I)
    if m:
        return f"{say_num(m.group(1))} by {say_num(m.group(2))} gig"
    return f"{say_num(x.get('cap', 0))} gig"


def desc(x):
    b = f"{x['brand']} " if x.get("brand") and x["brand"] != "Other" else ""
    off = f", {say_num(x['disc'])} percent off!" if x.get("disc") else "."
    ddr = str(x.get("ddr", "")).replace("DDR", "D D R ")
    spd, price = say_num(x.get("spd", 0)), say_num(x.get("price", 0))
    return f"{b}{say_kit(x)} {ddr} {spd}, {price} dollars{off}"


data_path = ROOT / "tools/dashboards/deal_scraper.json"
cache_dir = ROOT / "tools/dashboards/voice_cache"
cache_dir.mkdir(parents=True, exist_ok=True)
if not data_path.is_file():
    raise SystemExit(0)

raw = json.loads(data_path.read_text(encoding="utf-8-sig"))
all_items = raw["items"] if isinstance(raw, dict) else raw
def say_cap(g): v = float(re.sub(r"[^0-9.]", "", str(g or 0)) or 0); return f"{say_num(v/1000)} terabyte" if v >= 1000 else f"{say_num(v)} gig"
def desc_cat(x, cat):
    b = f"{x['brand']} " if x.get("brand") and x["brand"] != "Other" else ""
    off = f", {say_num(x['disc'])} percent off!" if x.get("disc") else "."
    if cat == "RAM": return desc(x)
    if cat == "NVMe SSDs": return f"{b}{say_cap(x.get('cap',0))} {x.get('gen','')} N V M e S S D, {say_num(x.get('price',0))} dollars{off}"
    if cat == "GPUs": return f"{b}{x.get('chip','graphics card')} {say_cap(x.get('vram',0)) if x.get('vram') else ''}, {say_num(x.get('price',0))} dollars{off}"
    return f"{b}{x.get('cpu','Mini P C')} {say_cap(x.get('ram',0))+' RAM' if x.get('ram') else ''}, {say_num(x.get('price',0))} dollars{off}"

phrases = []
for cat in ("RAM", "NVMe SSDs", "GPUs", "Mini-PCs"):
    sub = [i for i in all_items if (i.get("cat") or "RAM") == cat]
    for key_fn in (lambda x: -x.get("disc", 0), lambda x: -(x.get("was", 0) - x.get("price", 0)), lambda x: x.get("price", 0)):
        top = sorted(sub, key=key_fn)[:1]
        if top:
            phrases.append(f"Top deal in {cat}: " + desc_cat(top[0], cat))

seen = set()
unique = [p for p in phrases if not (p in seen or seen.add(p))]
for text in unique:
    key = hashlib.sha1(f"pikachu:{text}".encode("utf-8")).hexdigest()[:16]
    if not (cache_dir / f"pikachu_{key}.wav").is_file():
        synthesize_speech(text, voice="pikachu", play=False)
