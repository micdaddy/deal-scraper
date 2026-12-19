# deal-scraper

Multi-retailer PC hardware deal scraper, interactive dashboard, and Chrome / Brave extension (`Alt+N`) covering **Newegg**, **Best Buy**, and **Amazon** across **RAM**, **NVMe SSDs**, **GPUs**, and **Mini-PCs**.

## Project Layout
- `extension/` â€” Manifest V3 Brave/Chrome extension (`Alt+N` opens `/deals` or triggers a live background refresh)
- `scraper/` â€” Parallel Playwright scraper (`deal_scraper.py`), hardware spec parsers (`deal_parsers.py`), and Sayaka TTS voice pre-baker (`prebake_deal_voice.py`)
- `dashboard/` â€” Filterable hardware deal dashboard (`deal_scraper.html` & `deal_scraper_live.html`) with Best Value Spotlight cards and Sayaka Top Deal audio
- `scripts/Get-DealScraper.ps1` â€” One-command refresh pipeline

## Load Extension in Chrome or Brave
1. Open `chrome://extensions` or `brave://extensions` and enable **Developer mode**.
2. Remove the old `newegg_ext` entry if present.
3. Click **Load unpacked** and select `E:\deal-scraper\extension`.

