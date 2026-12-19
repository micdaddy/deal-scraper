import asyncio
import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode
from playwright.async_api import async_playwright
from deal_parsers import build_record

NE = "https://" + "/".join(["www.newegg.com", "p", "pl"]) + "?"
BB = "https://" + "/".join(["www.bestbuy.com", "site", "searchpage.jsp"]) + "?"
AZ = "https://" + "/".join(["www.amazon.com", "s"]) + "?"
WM = "https://" + "/".join(["www.walmart.com", "search"]) + "?"
TG = "https://" + "/".join(["www.target.com", "s"]) + "?"

TARGETS = [
    ("RAM", "Newegg", "Desktop UDIMM", NE + urlencode({"N": "100007611 8000 4016", "Order": "3"})),
    ("RAM", "Newegg", "Laptop SO-DIMM", NE + urlencode({"N": "100007609 8000 4016", "Order": "3"})),
    ("NVMe SSDs", "Newegg", "M.2 2280", NE + urlencode({"N": "100011693 8000 4016", "Order": "3"})),
    ("GPUs", "Newegg", "GPU", NE + urlencode({"N": "100007709 8000 4016", "Order": "3"})),
    ("Mini-PCs", "Newegg", "Mini-PC", NE + urlencode({"N": "100008345 8000 4016", "Order": "3"})),
    ("RAM", "Amazon", "Desktop UDIMM", AZ + urlencode({"k": "DDR5 DDR4 desktop UDIMM RAM 16GB 32GB"})),
    ("RAM", "Amazon", "Laptop SO-DIMM", AZ + urlencode({"k": "DDR5 DDR4 laptop SODIMM RAM 16GB 32GB"})),
    ("NVMe SSDs", "Amazon", "M.2 2280", AZ + urlencode({"k": "1TB 2TB PCIe NVMe M.2 2280 SSD"})),
    ("GPUs", "Amazon", "GPU", AZ + urlencode({"k": "GeForce RTX Radeon RX graphics card GPU"})),
    ("Mini-PCs", "Amazon", "Mini-PC", AZ + urlencode({"k": "Mini PC Ryzen Intel 16GB 32GB"})),
    ("RAM", "Best Buy", "Desktop UDIMM", BB + urlencode({"st": "DDR5 RAM", "qp": "category_facet=Memory (RAM)~abcat0506000", "intl": "nosplash"})),
    ("RAM", "Best Buy", "Desktop UDIMM", BB + urlencode({"st": "DDR4 RAM", "qp": "category_facet=Memory (RAM)~abcat0506000", "intl": "nosplash"})),
    ("NVMe SSDs", "Best Buy", "M.2 2280", BB + urlencode({"st": "NVMe M.2 internal SSD", "qp": "soldby_facet=Sold By~Best Buy", "intl": "nosplash"})),
    ("GPUs", "Best Buy", "GPU", BB + urlencode({"st": "RTX RX graphics card", "qp": "soldby_facet=Sold By~Best Buy", "intl": "nosplash"})),
    ("Mini-PCs", "Best Buy", "Mini-PC", BB + urlencode({"st": "mini PC desktop", "qp": "soldby_facet=Sold By~Best Buy", "intl": "nosplash"})),
]
STORE_DELAY = {"Newegg": 3.2, "Amazon": 2.4, "Best Buy": 2.4, "Walmart": 2.0, "Target": 2.0}

SELECTORS = {
    "Newegg": (".goods-container, .item-cell, .item-container", "a.goods-title, a.item-title, .item-info > a[href*='/p/']", ".goods-price-current, .price-current", ".goods-price-was, .price-was"),
    "Best Buy": ("li.sku-item, .product-list-item, [data-testid='product-card'], .list-item", "a:has(h3), h3 a, a.sku-title, .sku-title a, h4 a", "[data-testid='customer-price'] span, .priceView-customer-price span", ".pricing-price__regular-price"),
    "Amazon": ("[data-component-type='s-search-result']", "h2 span", ".a-price .a-offscreen", ".a-text-price .a-offscreen"),
    "Walmart": ("[data-item-id], div[data-testid='list-view'] > div", "[data-automation-id='product-title'], a[link-identifier] span, span[data-automation-id='product-title']", "[data-automation-id='product-price'] span, [itemprop='price']", ".strike, [data-testid='was-price']"),
    "Target": ("[data-test='@web/site-top-of-funnel/ProductCardWrapper'], [data-test='product-card']", "[data-test='product-title'], a[data-test='product-title']", "[data-test='current-price'] span", "[data-test='comparison-price'] span"),
}


def parse_price(txt):
    m = re.search(r"\$\s*([\d,]+(?:\.\d{2})?)", txt or "")
    return float(m.group(1).replace(",", "")) if m else 0.0


def extract_walmart_next_data(html, cat, hint, base_url):
    items = []
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        return items
    try:
        data = json.loads(m.group(1))
        stacks = data.get("props", {}).get("pageProps", {}).get("initialData", {}).get("searchResult", {}).get("itemStacks", [])
        seen = set()
        for stack in stacks:
            for it in stack.get("items", []):
                title = (it.get("name") or "").strip()
                p_info = it.get("priceInfo") or {}
                cur = float((p_info.get("currentPrice") or {}).get("price") or 0)
                was = float((p_info.get("wasPrice") or {}).get("price") or 0)
                href = it.get("canonicalUrl") or ""
                if href.startswith("/"):
                    href = "https://walmart.com" + href
                if title and cur > 0 and href not in seen:
                    seen.add(href)
                    badge = "Rollback" if was > cur else ""
                    rec = build_record(cat, "Walmart", title, href or base_url, cur, was, badge, True, {"form": hint})
                    if rec:
                        items.append(rec)
    except Exception:
        pass
    return items



async def scrape_target(ctx, cat, store, hint, url):
    page = await ctx.new_page()
    items = []
    redsky_items = []

    async def on_response(resp):
        if store == "Target" and "redsky-aggregations" in resp.url and resp.status == 200:
            try:
                data = await resp.json()
                products = data.get("data", {}).get("search", {}).get("products", [])
                for p in products:
                    item_d = p.get("item", {})
                    title = item_d.get("product_description", {}).get("title", "")
                    title = re.sub(r"<[^>]+>", "", title).strip()
                    p_info = p.get("price", {})
                    cur = float(p_info.get("current_retail") or p_info.get("current_retail_min") or 0)
                    reg = float(p_info.get("reg_retail") or p_info.get("reg_retail_max") or 0)
                    buy_url = item_d.get("enrichment", {}).get("buy_url", "")
                    if buy_url and buy_url.startswith("/"):
                        buy_url = "https://www.target.com" + buy_url
                    if title and cur > 0:
                        rec = build_record(cat, "Target", title, buy_url or url, cur, reg, title, True, {"form": hint})
                        if rec:
                            redsky_items.append(rec)
            except Exception:
                pass

    page.on("response", on_response)
    try:
        if store == "Walmart":
            url = url.replace("?query=", "?q=")
        wait_mode = "domcontentloaded"
        await page.goto(url, wait_until=wait_mode, timeout=28000)
        card_s, title_s, cur_s, was_s = SELECTORS[store]
        try:
            await page.wait_for_selector(card_s, timeout=9000 if store in ("Walmart", "Target") else 6000)
        except Exception:
            await page.wait_for_timeout(3000)

        prev_cnt = 0
        for _ in range(2):
            await page.evaluate("window.scrollBy(0, 1800)")
            await page.wait_for_timeout(750)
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
            clean_txt = re.sub(r"\$\s*[\d,]+(?:\.\d{2})?\s*/\s*mo\b", "", card_txt, flags=re.I)
            no_save_txt = re.sub(r"Save\s*\$\s*[\d,]+(?:\.\d{2})?", "", clean_txt, flags=re.I)
            price = parse_price(await p_el.inner_text()) if p_el else parse_price(no_save_txt)
            w_el = await card.query_selector(was_s)
            was = parse_price(await w_el.inner_text()) if w_el else 0.0
            if was <= price:
                m_was = re.search(r"(?:Was|Comp\.?\s*Value:?|List:?|Reg\.?:?)\s*\$\s*([\d,]+(?:\.\d{2})?)", clean_txt, re.I)
                if m_was:
                    was = float(m_was.group(1).replace(",", ""))
            if was <= price and price > 0:
                m_sav = re.search(r"Save\s*\$\s*([\d,]+(?:\.\d{2})?)", clean_txt, re.I)
                if m_sav:
                    sav = float(m_sav.group(1).replace(",", ""))
                    if sav < price * 2.5:
                        was = round(price + sav, 2)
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

        if not items and store == "Walmart":
            items = extract_walmart_next_data(await page.content(), cat, hint, url)
        if not items and store == "Target" and redsky_items:
            items = redsky_items
    except Exception as e:
        print(f"[warn] {store} {cat}: {e}")
    finally:
        await page.close()
    return items

async def run_store_queue(ctx, store, targets):
    out = []
    delay = STORE_DELAY.get(store, 2.0)
    for idx, (cat, _, hint, url) in enumerate(targets):
        if idx > 0:
            await asyncio.sleep(delay)
        found = await scrape_target(ctx, cat, store, hint, url)
        if not found:
            await asyncio.sleep(delay + 1.5)
            found = await scrape_target(ctx, cat, store, hint, url)
        print(f"{cat:10s} | {store:8s} -> {len(found)} deals")
        out.extend(found)
    return out


async def main():
    t0 = asyncio.get_event_loop().time()
    brave = r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"
    grouped = defaultdict(list)
    for t in TARGETS:
        grouped[t[1]].append(t)

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            executable_path=brave,
            headless=False,
            args=["--window-position=-32000,-32000", "--window-size=1440,900", "--disable-blink-features=AutomationControlled"]
        )
        ctx = await browser.new_context(
            viewport={"width": 1440, "height": 900},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        )
        results = await asyncio.gather(*(run_store_queue(ctx, store, items) for store, items in grouped.items()))
        raw_items = [item for sub in results for item in sub]
        seen_keys, all_items = set(), []
        for it in raw_items:
            k = (it.get("cat"), it.get("store"), re.sub(r"\s+", " ", it.get("title", "").lower())[:70])
            if k not in seen_keys:
                seen_keys.add(k)
                all_items.append(it)
        await browser.close()

    out = Path(__file__).resolve().parents[1] / "dashboard" / "deal_scraper.json"
    out.write_text(json.dumps({"updated": datetime.now().isoformat(), "items": all_items}, indent=2), encoding="utf-8")
    dt = asyncio.get_event_loop().time() - t0
    print(f"Saved {len(all_items)} total deals in {dt:.1f}s to {out}")


if __name__ == "__main__":
    asyncio.run(main())



