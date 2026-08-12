"""
ops/scraper/rumah123.py
=======================
Scraper untuk rumah123.com — listing sewa tanah dan bangunan di Surabaya.

DISCLAIMER
----------
Penggunaan scraper ini mungkin melanggar Terms of Service rumah123.com.
Admin bertanggung jawab penuh atas penggunaan fitur ini.
Rate limit 2–5 detik per request sudah diaktifkan secara default.

Strategi parsing
----------------
rumah123.com menggunakan Next.js dengan data embed di <script> tag sebagai JSON.
Kita parse JSON tersebut — jauh lebih andal dibanding CSS selector yang sering berubah.
Fallback: parsing HTML card dengan Tailwind class selector.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Optional

from ops.scraper.base import BaseScraper, ScraperResult

logger = logging.getLogger(__name__)


class Rumah123Scraper(BaseScraper):
    """Scraper untuk rumah123.com."""

    SOURCE_NAME = "rumah123.com"
    BASE_URL    = "https://www.rumah123.com"

    # Mapping tipe properti ke slug URL rumah123
    _TIPE_SLUG = {
        "tanah":    "tanah",
        "bangunan": "rumah",
    }

    def _get_home_url(self) -> str:
        """Halaman utama untuk warm-up session dan mendapatkan cookies awal."""
        return f"{self.BASE_URL}/sewa/surabaya/"

    def build_search_url(self, tipe: str, kecamatan: str, page: int) -> str:
        """
        Format URL rumah123 yang valid:
        https://www.rumah123.com/sewa/surabaya/gubeng/rumah/?page=2
        """
        slug     = self._TIPE_SLUG.get(tipe, "rumah")
        kec_slug = kecamatan.lower().replace(" ", "-")
        url = f"{self.BASE_URL}/sewa/surabaya/{kec_slug}/{slug}/?page={page}"
        return url

    def scrape_page(self, html: str, kecamatan: str, tipe: str) -> list[ScraperResult]:
        """
        Parse halaman SERP rumah123.
        Prioritas: JSON embed di <script> tag → fallback HTML card parsing.
        """
        # ── Coba ekstrak dari JSON embed terlebih dahulu ──────────────────
        results = self._parse_from_json(html, kecamatan, tipe)
        if results:
            logger.debug(f"JSON parsing: {len(results)} hasil untuk {kecamatan}")
            return results

        # ── Fallback: HTML card parsing ───────────────────────────────────
        results = self._parse_from_html(html, kecamatan, tipe)
        logger.debug(f"HTML parsing (fallback): {len(results)} hasil untuk {kecamatan}")
        return results

    # ── JSON parsing ──────────────────────────────────────────────────────────

    def _parse_from_json(self, html: str, kecamatan: str, tipe: str) -> list[ScraperResult]:
        """
        Ekstrak data listing dari JSON embed di <script> tag.
        rumah123 menyimpan data di:
          data.listings[]                        → harga, lokasi, url
          data.structuredData.itemList.items[]   → floorSize, bedrooms, bathrooms
        Kedua array dimerge by index.
        """
        soup = self._get_soup(html)
        results: list[ScraperResult] = []

        for script in soup.find_all('script'):
            src = script.string or ''
            if '"listings"' not in src or '"structuredData"' not in src:
                continue
            try:
                data = json.loads(src)
                listings   = data.get('listings', [])
                detail_items = (
                    data.get('structuredData', {})
                        .get('itemList', {})
                        .get('items', [])
                )
                if not listings:
                    continue

                logger.debug(f"JSON embed: {len(listings)} listings, {len(detail_items)} detail items")

                # Build detail map by URL untuk matching yang lebih andal
                detail_by_url: dict[str, dict] = {}
                for d in detail_items:
                    url_key = (d.get('url') or '').split('?')[0].rstrip('/')
                    detail_by_url[url_key] = d

                for item in listings:
                    item_url = (item.get('url') or '').split('?')[0].rstrip('/')
                    detail   = detail_by_url.get(item_url, {})
                    result   = self._parse_json_item(item, detail, kecamatan, tipe)
                    if result and result.is_valid():
                        results.append(result)

                if results:
                    return results
            except (json.JSONDecodeError, AttributeError, KeyError):
                continue

        return results

    def _parse_json_item(self, item: dict, detail: dict,
                         kecamatan: str, tipe: str) -> Optional[ScraperResult]:
        """
        Parse satu listing dari gabungan:
          item   → dari data.listings[]  (harga, lokasi)
          detail → dari data.structuredData.itemList.items[]  (luas, kamar)
        """
        result = ScraperResult(tipe_properti=tipe, sumber_url=self.SOURCE_NAME)

        # ── URL ────────────────────────────────────────────────────────────
        url_path = item.get('url') or detail.get('url') or ''
        if url_path:
            result.sumber_url = (
                f"{self.BASE_URL}{url_path}" if url_path.startswith('/') else url_path
            )

        # ── Harga ──────────────────────────────────────────────────────────
        # Format: "Rp 100 Juta /tahun"
        price_str = item.get('price') or ''
        if price_str:
            parsed = self.parse_price(str(price_str))
            if parsed:
                price_lower = str(price_str).lower()
                # Konversi /tahun → /bulan
                if 'tahun' in price_lower or '/thn' in price_lower or '/yr' in price_lower:
                    result.harga_sewa = parsed / 12
                else:
                    result.harga_sewa = parsed

        # ── Lokasi ─────────────────────────────────────────────────────────
        locality = item.get('location') or detail.get('addressLocality') or ''
        result.alamat = locality
        result.kecamatan = self._extract_kecamatan(locality, kecamatan)

        # ── Luas bangunan dari floorSize ────────────────────────────────────
        floor_size = detail.get('floorSize')
        if isinstance(floor_size, dict):
            floor_size = floor_size.get('value')
        if floor_size is not None:
            try:
                result.luas_bangunan = float(floor_size)
                result.luas_tanah    = float(floor_size)  # fallback jika tanah tidak ada
            except (ValueError, TypeError):
                pass

        # ── Kamar ──────────────────────────────────────────────────────────
        beds  = detail.get('numberOfBedrooms')
        baths = detail.get('numberOfBathroomsTotal')
        if beds is not None:
            try:
                result.kamar_tidur = int(beds)
            except (ValueError, TypeError):
                pass
        if baths is not None:
            try:
                result.kamar_mandi = int(baths)
            except (ValueError, TypeError):
                pass

        # ── Sertifikat ─────────────────────────────────────────────────────
        title = (item.get('title') or detail.get('name') or '').lower()
        if 'shm' in title or 'hak milik' in title:
            result.sertifikat = 'SHM'
        elif 'hgb' in title or 'hak guna bangunan' in title:
            result.sertifikat = 'HGB'
        else:
            result.sertifikat = 'Lainnya'

        # ── Jenis Zona ─────────────────────────────────────────────────────
        result.jenis_zona = self._infer_zona(result.kecamatan, tipe)
        
        # ── Aksesibilitas dan Keamanan ─────────────────────────────────────
        result.aksesibilitas = self._infer_aksesibilitas(result.kecamatan, result.jenis_zona)
        result.tingkat_keamanan = self._infer_keamanan(result.kecamatan, result.jenis_zona)

        return result

    # ── HTML fallback parsing ─────────────────────────────────────────────────

    def _parse_from_html(self, html: str, kecamatan: str, tipe: str) -> list[ScraperResult]:
        """
        Fallback parsing menggunakan HTML selector.
        Selector berdasarkan struktur Tailwind CSS rumah123 saat ini.
        """
        soup = self._get_soup(html)
        results: list[ScraperResult] = []

        # Card wrapper: div dengan shadow-md rounded-2xl (card listing)
        cards = (
            soup.select("div.shadow-md.rounded-2xl") or
            soup.select("div[class*='shadow-md'][class*='rounded']") or
            soup.select("div.cursor-pointer[class*='h-full']") or
            []
        )

        if not cards:
            logger.debug(f"HTML fallback: tidak ada card ditemukan untuk {kecamatan}")
            return []

        for card in cards:
            try:
                result = self._parse_html_card(card, kecamatan, tipe)
                if result and result.is_valid():
                    results.append(result)
            except Exception as e:
                logger.debug(f"Error parsing HTML card: {e}")
                continue

        return results

    def _parse_html_card(self, card, kecamatan: str, tipe: str) -> Optional[ScraperResult]:
        """Parse satu card dari HTML fallback."""
        result = ScraperResult(tipe_properti=tipe, sumber_url=self.SOURCE_NAME)

        # ── Harga: span.text-primary.font-bold ─────────────────────────────
        price_el = card.select_one("span.text-primary.font-bold") or \
                   card.select_one("[class*='text-primary'][class*='font-bold']")
        if price_el:
            result.raw_price_text = price_el.get_text(strip=True)
            result.harga_sewa = self.parse_price(result.raw_price_text)
            # Konversi /tahun → /bulan
            if result.harga_sewa and ('tahun' in result.raw_price_text.lower() or '/thn' in result.raw_price_text.lower()):
                result.harga_sewa = result.harga_sewa / 12

        # ── Lokasi ─────────────────────────────────────────────────────────
        loc_el = card.select_one("[class*='text-gray']") or \
                 card.select_one("[class*='address']") or \
                 card.select_one("p")
        if loc_el:
            raw_loc = loc_el.get_text(strip=True)
            result.alamat = raw_loc
            result.kecamatan = self._extract_kecamatan(raw_loc, kecamatan)
        else:
            result.kecamatan = kecamatan

        # ── Luas & spesifikasi dari teks span ──────────────────────────────
        for span in card.select("span, p"):
            text = span.get_text(strip=True).lower()
            if 'lt' in text or 'luas tanah' in text:
                val = self.parse_area(text)
                if val and result.luas_tanah is None:
                    result.luas_tanah = val
            elif 'lb' in text or 'luas bangunan' in text:
                val = self.parse_area(text)
                if val and result.luas_bangunan is None:
                    result.luas_bangunan = val
            elif 'kt' in text or 'kamar tidur' in text:
                m = re.search(r'(\d+)', text)
                if m:
                    result.kamar_tidur = int(m.group(1))
            elif 'km' in text or 'kamar mandi' in text:
                m = re.search(r'(\d+)', text)
                if m:
                    result.kamar_mandi = int(m.group(1))

        # ── URL ────────────────────────────────────────────────────────────
        link_el = card.select_one("a[href*='/properti/']")
        if link_el:
            href = link_el.get('href', '')
            result.sumber_url = (
                f"{self.BASE_URL}{href}" if href.startswith('/') else href
            )

        # ── Sertifikat & zona ──────────────────────────────────────────────
        full_text = card.get_text(separator=' ').lower()
        if 'shm' in full_text or 'hak milik' in full_text:
            result.sertifikat = 'SHM'
        elif 'hgb' in full_text or 'hak guna bangunan' in full_text:
            result.sertifikat = 'HGB'
        else:
            result.sertifikat = 'Lainnya'

        result.jenis_zona = self._infer_zona(result.kecamatan, tipe)
        
        # ── Aksesibilitas dan Keamanan ─────────────────────────────────────
        result.aksesibilitas = self._infer_aksesibilitas(result.kecamatan, result.jenis_zona)
        result.tingkat_keamanan = self._infer_keamanan(result.kecamatan, result.jenis_zona)

        # Fallback luas_tanah
        if result.luas_tanah is None and result.luas_bangunan is not None:
            result.luas_tanah = result.luas_bangunan * 1.5

        return result

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _extract_kecamatan(self, location_text: str, fallback: str) -> str:
        """Ekstrak nama kecamatan dari teks alamat."""
        known = {
            "asemrowo", "benowo", "bubutan", "bulak", "dukuh pakis",
            "gayungan", "genteng", "gubeng", "gunung anyar", "jambangan",
            "karang pilang", "kenjeran", "krembangan", "lakarsantri",
            "mulyorejo", "pabean cantikan", "pakal", "rungkut", "sambikerep",
            "sawahan", "semampir", "simokerto", "sukolilo", "sukomanunggal",
            "tambaksari", "tandes", "tegalsari", "tenggilis mejoyo",
            "wiyung", "wonocolo", "wonokromo",
        }
        text_lower = location_text.lower()
        for kec in sorted(known, key=len, reverse=True):
            if kec in text_lower:
                return kec.title()
        return self.normalize_kecamatan(fallback)

    def _infer_zona(self, kecamatan: str, tipe: str) -> str:
        """Inferensi jenis zona berdasarkan kecamatan."""
        komersial = {
            "gubeng", "genteng", "tegalsari", "wonokromo", "sawahan",
            "krembangan", "tambaksari", "rungkut", "sukolilo",
        }
        industri = {
            "asemrowo", "benowo", "pakal", "lakarsantri", "wiyung",
        }
        kec_lower = kecamatan.lower()
        if kec_lower in komersial:
            return "Komersial"
        if kec_lower in industri:
            return "Industri"
        return "Perumahan"
    
    def _infer_aksesibilitas(self, kecamatan: str, zona: str) -> str:
        """Inferensi aksesibilitas berdasarkan kecamatan dan zona."""
        # Area pusat kota memiliki aksesibilitas tinggi
        pusat_kota = {
            "gubeng", "genteng", "tegalsari", "wonokromo", "sawahan",
            "bubutan", "simokerto", "semampir", "krembangan"
        }
        kec_lower = kecamatan.lower()
        if kec_lower in pusat_kota or zona == "Komersial":
            return "Dekat Pusat Kota"
        # Area dengan akses jalan raya
        return "Dekat Jalan Raya"
    
    def _infer_keamanan(self, kecamatan: str, zona: str) -> str:
        """Inferensi tingkat keamanan berdasarkan kecamatan dan zona."""
        # Area perumahan cenderung lebih aman
        if zona == "Perumahan":
            return "tinggi"
        # Area industri cenderung keamanan sedang-rendah
        elif zona == "Industri":
            return "rendah"
        # Area komersial bervariasi
        return "tinggi"
