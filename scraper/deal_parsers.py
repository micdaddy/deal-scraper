import re

BRANDS = {
    "RAM": ["Crucial", "G.SKILL", "Corsair", "Kingston", "SK Hynix", "Timetec",
            "TEAMGROUP", "Silicon Power", "Samsung", "Patriot", "Mushkin", "ADATA", "Lexar"],
    "NVMe SSDs": ["Samsung", "WD", "Western Digital", "Crucial", "SK Hynix", "Solidigm",
                  "Kingston", "Sabrent", "TEAMGROUP", "Corsair", "MSI", "ADATA",
                  "Silicon Power", "Nextorage", "Lexar"],
    "GPUs": ["ASUS", "MSI", "Gigabyte", "PNY", "Zotac", "ASRock", "Sapphire",
             "XFX", "PowerColor", "NVIDIA", "AMD", "Intel", "Acer"],
    "Mini-PCs": ["Beelink", "Minisforum", "GMKtec", "ASUS", "Geekom", "Intel",
                 "Apple", "Lenovo", "HP", "Dell", "Bosgame", "Trigkey", "Acemagic"],
}


def detect_brand(cat, title):
    t = title.upper()
    for b in BRANDS.get(cat, []):
        if b.upper() in t or (b == "SK Hynix" and "HYNIX" in t) or (b == "WD" and "WD_BLACK" in t):
            return "Western Digital" if b == "WD" else b
    return "Other"


def parse_ram(title, default_form="Desktop UDIMM"):
    t = title.upper()
    if any(k in t for k in ("SODIMM", "SO-DIMM", "LAPTOP", "262-PIN", "260-PIN")):
        form = "Laptop SO-DIMM"
    elif any(k in t for k in ("UDIMM", "DESKTOP", "288-PIN")):
        form = "Desktop UDIMM"
    else:
        form = default_form
    ddr = next((m for m in ["DDR5", "DDR4", "DDR3"] if m in t), "Other")
    kit_m = re.search(r"\b([124])\s*X\s*(\d+)\s*GB\b", t)
    cap_m = re.search(r"(\d+)\s*GB", t)
    cap = int(cap_m.group(1)) if cap_m else (int(kit_m.group(1)) * int(kit_m.group(2)) if kit_m else 0)
    kit = f"{kit_m.group(1)}x{kit_m.group(2)}GB" if kit_m else (f"1x{cap}GB" if cap else "Other")
    spd_m = re.search(r"(?:DDR[345][-\s]?|PC[45][-\s]?)(\d{4,5})", t)
    spd = int(spd_m.group(1)) if spd_m else (int(m.group(1)) if (m := re.search(r"\b(\d{4})\s*(?:MT/S|MHZ)\b", t)) else 0)
    if spd > 12000:
        spd = round(spd / 8)
    cl_m = re.search(r"\bC[L]?\s?(\d{2})\b", t)
    cl = f"CL{cl_m.group(1)}" if cl_m else "Unknown"
    return {"form": form, "ddr": ddr, "cap": cap, "kit": kit, "spd": spd, "cl": cl}


def parse_nvme(title):
    t = title.upper()
    tb_m = re.search(r"\b(\d+(?:\.\d+)?)\s*TB\b", t)
    gb_m = re.search(r"\b(500|512|256)\s*GB\b", t)
    cap_gb = round(float(tb_m.group(1)) * 1000) if tb_m else (int(gb_m.group(1)) if gb_m else 0)
    cap_tb = f"{tb_m.group(1)}TB" if tb_m else (f"{gb_m.group(1)}GB" if gb_m else "Other")
    pcie = "Gen5" if re.search(r"GEN\s*5|PCIE\s*5", t) else (
        "Gen3" if re.search(r"GEN\s*3|PCIE\s*3", t) else "Gen4"
    )
    form = "M.2 2230" if "2230" in t else ("M.2 2242" if "2242" in t else "M.2 2280")
    no_dram = ("NV2", "NV3", "P3", "SN580", "SN770", "SN5000", "990 EVO", "MP600 CORE", "DRAMLESS")
    has_dram = ("990 PRO", "980 PRO", "SN850X", "P41", "P44 PRO", "T500", "T700", "T705", "KC3000")
    dram = "DRAM Cache" if any(k in t for k in has_dram) else (
        "DRAM-less" if any(k in t for k in no_dram) else "Standard"
    )
    return {"cap_tb": cap_tb, "cap_gb": cap_gb, "pcie": pcie, "form": form, "dram": dram}


def parse_gpu(title):
    t = title.upper()
    if "RTX" in t or "GEFORCE" in t:
        chipset = "RTX"
    elif "RADEON" in t or "RX " in t:
        chipset = "Radeon"
    else:
        chipset = "Arc" if "ARC " in t else "Other"
    vram_m = re.search(r"\b(32|24|20|16|12|10|8|6)\s*GB\b", t)
    vram = f"{vram_m.group(1)}GB" if vram_m else "Other"
    pat = r"\b(RTX\s*\d{4}(?:\s*(?:TI|SUPER))*|RX\s*\d{4}(?:\s*(?:XTX|XT|GRE))*|ARC\s*[AB]\d{3})\b"
    mod_m = re.search(pat, t)
    return {"chipset": chipset, "vram": vram, "model": mod_m.group(1) if mod_m else chipset}


def parse_minipc(title):
    t = title.upper()
    if "RYZEN" in t:
        cpu = "Ryzen"
    elif "CORE ULTRA" in t:
        cpu = "Core Ultra"
    elif re.search(r"\bI[3579]-\d", t) or "CORE I" in t:
        cpu = "Core i-Series"
    elif re.search(r"\bM[1234]\b", t):
        cpu = "Apple M"
    else:
        cpu = "Intel N-Series" if re.search(r"\bN(95|97|100|150|200|305)\b", t) else "Other"
    ram_m = re.search(r"\b(128|96|64|48|32|24|16|8)\s*GB\s*(?:DDR|LPDDR|RAM|MEMORY)", t)
    ram = f"{ram_m.group(1)}GB" if ram_m else "Other"
    sto_m = re.search(r"\b(\d+(?:\.\d+)?\s*TB|512\s*GB|256\s*GB)\s*(?:NVME|PCIE|SSD|M\.2)", t)
    storage = sto_m.group(1).replace(" ", "") if sto_m else "Other"
    return {"cpu": cpu, "ram": ram, "storage": storage}



def is_trusted_seller(store, seller_text, brand):
    s = (seller_text or "").lower()
    if store == "Newegg":
        if "sold by" in s and "newegg" not in s:
            return False
        return True
    if store == "Best Buy":
        return not any(k in s for k in ("marketplace", "third-party", "third party"))
    if store == "Amazon":
        if not s or "amazon.com" in s or "sold by amazon" in s:
            return True
        b = (brand or "").lower()
        if b and b != "other" and b in s:
            return any(k in s for k in ("official", "direct", "store")) or s.strip().startswith(b)
        return False
    return False


def build_record(cat, store, title, url, price, was, seller_text="", instock=True, extra=None):
    brand = detect_brand(cat, title)
    if not is_trusted_seller(store, seller_text, brand):
        return None
    disc = round((1 - price / was) * 100) if was > price else 0
    rec = {
        "cat": cat, "store": store, "title": title, "url": url,
        "price": price, "was": was, "disc": disc, "brand": brand,
        "newegg": store == "Newegg", "instock": instock,
    }
    if cat == "RAM":
        specs = parse_ram(title, (extra or {}).get("form", "Desktop UDIMM"))
        ppgb = round(price / specs["cap"], 2) if specs["cap"] else 999
        rec.update(specs, ppgb=ppgb)
    elif cat == "NVMe SSDs":
        specs = parse_nvme(title)
        pptb = round(price / (specs["cap_gb"] / 1000), 2) if specs["cap_gb"] else 999
        rec.update(specs, pptb=pptb, ppgb=pptb)
    elif cat == "GPUs":
        rec.update(parse_gpu(title), ppgb=round(price, 2))
    elif cat == "Mini-PCs":
        rec.update(parse_minipc(title), ppgb=round(price, 2))
    return rec
