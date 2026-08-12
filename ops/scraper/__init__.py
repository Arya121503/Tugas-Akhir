"""
ops/scraper
===========
Modul scraping properti untuk mendapatkan dataset dari situs listing.

DISCLAIMER
----------
Scraping situs web pihak ketiga mungkin melanggar Terms of Service (ToS)
situs tersebut. Admin bertanggung jawab penuh atas penggunaan fitur ini.
Gunakan dengan bijak: rate-limit sudah diaktifkan secara default,
User-Agent disetel sopan, dan tidak ada data sensitif yang dikumpulkan.

Arsitektur
----------
- base.py         : BaseScraper (abstract) + NJOP enricher
- rumah123.py     : Scraper untuk rumah123.com (listing tanah/bangunan)
- njop_enricher.py: Menambahkan kolom NJOP berdasarkan kecamatan
"""

from ops.scraper.base import BaseScraper, ScraperResult
from ops.scraper.njop_enricher import NjopEnricher
from ops.scraper.rumah123 import Rumah123Scraper

__all__ = ["BaseScraper", "ScraperResult", "NjopEnricher", "Rumah123Scraper"]
