import asyncio
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode
from playwright.async_api import async_playwright
from deal_parsers import build_record

NE = "https://" + "/".join(["www.newegg.com", "p", "pl"]) + "?"
BB = "https://" + "/".join(["www.bestbuy.com", "site", "searchpage.jsp"]) + "?"
AZ = "https://" + "/".join(["www.amazon.com", "s"]) + "?"

TARGETS = [
    ("RAM", "Newegg", "Laptop SO-DIMM", NE + urlencode({"N": "100007609 8000", "Order": "3"})),
    ("RAM", "Newegg", "Desktop UDIMM", NE + urlencode({"N": "100007611 8000", "Order": "3"})),
    ("RAM", "Best Buy", "Laptop SO-DIMM", BB + urlencode({"st": "CORSAIR Crucial DDR5 DDR4 RAM", "intl": "nosplash"})),
    ("RAM", "Best Buy", "Desktop UDIMM", BB + urlencode({"st": "DDR5 desktop RAM memory", "intl": "nosplash"})),
    ("RAM", "Amazon", "Laptop SO-DIMM", AZ + urlencode({"k": "DDR5 SODIMM laptop RAM"})),
    ("RAM", "Amazon", "Desktop UDIMM", AZ + urlencode({"k": "DDR5 desktop UDIMM RAM"})),
    ("NVMe SSDs", "Newegg", "M.2 2280", NE + urlencode({"N": "100011693 8000", "Order": "3"})),
    ("NVMe SSDs", "Best Buy", "M.2 2280", BB + urlencode({"st": "NVMe M.2 SSD", "intl": "nosplash"})),
    ("NVMe SSDs", "Amazon", "M.2 2280", AZ + urlencode({"k": "PCIe Gen4 NVMe M.2 SSD"})),
    ("GPUs", "Newegg", "GPU", NE + urlencode({"N": "100007709 8000", "Order": "3"})),
    ("GPUs", "Best Buy", "GPU", BB + urlencode({"st": "graphics card GPU", "intl": "nosplash"})),
    ("GPUs", "Amazon", "GPU", AZ + urlencode({"k": "RTX RX graphics card GPU"})),
    ("Mini-PCs", "Newegg", "Mini-PC", NE + urlencode({"N": "100008345 8000", "Order": "3"})),
    ("Mini-PCs", "Best Buy", "Mini-PC", BB + urlencode({"st": "mini desktop PC", "intl": "nosplash"})),
    ("Mini-PCs", "Amazon", "Mini-PC", AZ + urlencode({"k": "Mini PC Ryzen Intel"})),
]


def parse_price(txt):
    m = re.search(r"\$\s*([\d,]+(?:\.\d{2})?)", txt or "")
    return float(m.group(1).replace(",", "")) if m else 0.0



FALLBACK_URLS = {}

SELECTORS = {
    "Newegg": (".goods-container, .item-cell, .item-container", "a.goods-title, a.item-title, .item-info > a[href*='/p/']", ".goods-price-current, .price-current", ".goods-price-was, .price-was"),
    "Best Buy": ("li.sku-item, .product-list-item, [data-testid='product-card'], .list-item", "a:has(h3), h3 a, a.sku-title, .sku-title a, h4 a", "[data-testid='customer-price'] span, .priceView-customer-price span", ".pricing-price__regular-price"),
    "Amazon": ("[data-component-type='s-search-result']", "h2 span", ".a-price .a-offscreen", ".a-text-price .a-offscreen"),
}


async def scrape_target(ctx, cat, store, hint, url):
    page = await ctx.new_page()
    items = []
    try:
        await page.goto(url, wait_until="commit", timeout=20000)
        card_s, title_s, cur_s, was_s = SELECTORS[store]
        try:
            await page.wait_for_selector(card_s, timeout=5000)
        except Exception:
            await page.wait_for_timeout(1000)
        prev_cnt = 0
        for _ in range(4):
            await page.evaluate("window.scrollBy(0, 1800)")
            await page.wait_for_timeout(650)
            cur_cnt = len(await page.query_selector_all(card_s))
            if cur_cnt == prev_cnt and cur_cnt > 0:
                break
            prev_cnt = cur_cnt
        seen_urls = set()
        for card in (await page.query_selector_all(card_s))[:40]:
            t_el = await card.query_selector(title_s)
            p_el = await card.query_selector(cur_s)
            if not t_el:
                continue
            title = (await t_el.inner_text()).strip()
            card_txt = await card.inner_text()
            price = parse_price(await p_el.inner_text()) if p_el else parse_price(card_txt)
            w_el = await card.query_selector(was_s)
            was = parse_price(await w_el.inner_text()) if w_el else 0.0
            a_el = await card.query_selector("a[href]")
            href = (await a_el.get_attribute("href")) if a_el else ""
            if href and href.startswith("/"):
                href = url.split("/")[0] + "//" + url.split("/")[2] + href
            if href in seen_urls:
                continue
            if title and title.lower() != "quick view" and price > 0:
                seen_urls.add(href)
                rec = build_record(cat, store, title, href or url, price, was, card_txt, True, {"form": hint})
                if rec:
                    items.append(rec)
    except Exception as e:
        print(f"[warn] {store} {cat}: {e}")
    finally:
        await page.close()
    return items


async def run_store_queue(ctx, store, targets):
    out = []
    for idx, (cat, _, hint, url) in enumerate(targets):
        if store == "Amazon" and idx > 0:
            await asyncio.sleep(2.2)
        found = await scrape_target(ctx, cat, store, hint, url)
        if not found and (cat, store) in FALLBACK_URLS:
            print(f"[fallback] {cat} | {store} primary returned 0 deals -> running keyword fallback")
            for fb_url in FALLBACK_URLS[(cat, store)]:
                found.extend(await scrape_target(ctx, cat, store, hint, fb_url))
        elif not found and store == "Amazon":
            await asyncio.sleep(1.5)
            found = await scrape_target(ctx, cat, store, hint, url)
        print(f"{cat:10s} | {store:8s} -> {len(found)} deals")
        out.extend(found)
    return out


async def main():
    t0 = asyncio.get_event_loop().time()
    brave = r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=brave, headless=False, args=["--window-position=-32000,-32000", "--window-size=1440,900", "--disable-blink-features=AutomationControlled"])
        ctx = await browser.new_context(viewport={"width": 1440, "height": 900}, user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
        sem, az_lock = asyncio.Semaphore(6), asyncio.Lock()
        async def run_one(idx, cat, store, hint, url):
            async with sem:
                if store == "Amazon":
                    async with az_lock:
                        await asyncio.sleep(2.2)
                        found = await scrape_target(ctx, cat, store, hint, url)
                else:
                    found = await scrape_target(ctx, cat, store, hint, url)
                print(f"{cat:10s} | {store:8s} -> {len(found)} deals")
                return found
        results = await asyncio.gather(*(run_one(i, *t) for i, t in enumerate(TARGETS)))
        all_items = [item for sub in results for item in sub]
        await browser.close()
    out = Path(__file__).resolve().parents[1] / "dashboard" / "deal_scraper.json"
    out.write_text(json.dumps({"updated": datetime.now().isoformat(), "items": all_items}, indent=2), encoding="utf-8")
    dt = asyncio.get_event_loop().time() - t0
    print(f"Saved {len(all_items)} total deals in {dt:.1f}s to {out}")


if __name__ == "__main__":
    asyncio.run(main())
