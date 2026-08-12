"""
ops/scraper/base.py
===================
Base class dan dataclass untuk semua scraper properti.

Anti-detection strategy:
  1. User-Agent rotation — pool UA nyata dari Chrome/Firefox/Edge
  2. Realistic browser headers — sec-ch-ua, sec-fetch-*, dll
  3. Human-like timing — random delay dengan jitter + occasional long pause
  4. Session cookie persistence — mirip browser sungguhan
  5. Referer chaining — setiap request seolah datang dari halaman sebelumnya
  6. Random ordering kecamatan — tidak terlihat sistematis
  7. Backoff eksponensial saat di-rate-limit
"""

from __future__ import annotations

import time
import random
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional, Callable

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


# ─── Dataclass hasil scraping ────────────────────────────────────────────────

@dataclass
class ScraperResult:
    """Satu listing properti yang berhasil di-scrape."""

    kecamatan: str = ""
    alamat: str = ""
    luas_tanah: Optional[float] = None
    luas_bangunan: Optional[float] = None
    jumlah_lantai: Optional[int] = None
    kamar_tidur: Optional[int] = None
    kamar_mandi: Optional[int] = None
    harga_sewa: Optional[float] = None          # Sewa Per Bulan (Rp)
    sertifikat: str = "Lainnya"
    jenis_zona: str = "Perumahan"
    aksesibilitas: str = "Baik"
    tingkat_keamanan: str = "tinggi"
    njop: Optional[float] = None               # Diisi oleh NjopEnricher
    kepadatan_penduduk: Optional[float] = None
    tipe_properti: str = "bangunan"            # 'tanah' atau 'bangunan'
    sumber_url: str = ""
    raw_price_text: str = ""

    def is_valid(self) -> bool:
        """Minimal harus ada kecamatan + harga sewa + luas tanah."""
        return bool(self.kecamatan) and self.harga_sewa is not None and self.luas_tanah is not None


# ─── User-Agent pool ─────────────────────────────────────────────────────────

# Kumpulan UA dari browser nyata (Chrome, Firefox, Edge) di Windows & macOS
_UA_POOL = [
    # Chrome Windows
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    # Chrome macOS
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    # Firefox Windows
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:126.0) Gecko/20100101 Firefox/126.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    # Firefox macOS
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:126.0) Gecko/20100101 Firefox/126.0",
    # Edge Windows
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36 Edg/125.0.0.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 Edg/124.0.0.0",
]

# sec-ch-ua sesuai masing-masing Chrome version
_SEC_CH_UA_MAP = {
    "Chrome/125": '"Google Chrome";v="125", "Chromium";v="125", "Not.A/Brand";v="24"',
    "Chrome/124": '"Google Chrome";v="124", "Chromium";v="124", "Not.A/Brand";v="99"',
    "Chrome/123": '"Google Chrome";v="123", "Chromium";v="123", "Not.A/Brand";v="99"',
    "Edg/125":    '"Microsoft Edge";v="125", "Chromium";v="125", "Not.A/Brand";v="24"',
    "Edg/124":    '"Microsoft Edge";v="124", "Chromium";v="124", "Not.A/Brand";v="99"',
    "Firefox":    None,  # Firefox tidak kirim sec-ch-ua
}

# Accept-Language variants
_ACCEPT_LANGUAGE_POOL = [
    "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7",
    "id-ID,id;q=0.9,en;q=0.8",
    "id,en-US;q=0.9,en;q=0.8",
    "id-ID,id;q=0.8,en-US;q=0.6,en;q=0.4",
]


def _pick_ua_headers(ua: str) -> dict:
    """Bangun headers yang konsisten dan realistis untuk UA tertentu."""
    is_firefox = "Firefox" in ua
    is_mobile  = False  # kita tidak scrape mobile UA

    headers: dict = {
        "User-Agent": ua,
        "Accept": (
            "text/html,application/xhtml+xml,application/xml;q=0.9,"
            "image/avif,image/webp,image/apng,*/*;q=0.8,"
            "application/signed-exchange;v=b3;q=0.7"
            if not is_firefox else
            "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8"
        ),
        "Accept-Language": random.choice(_ACCEPT_LANGUAGE_POOL),
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
    }

    if not is_firefox:
        # Tentukan sec-ch-ua berdasarkan versi browser
        sec_ch_ua = None
        for key, val in _SEC_CH_UA_MAP.items():
            if key in ua:
                sec_ch_ua = val
                break
        if sec_ch_ua:
            headers["sec-ch-ua"]          = sec_ch_ua
            headers["sec-ch-ua-mobile"]   = "?0"
            headers["sec-ch-ua-platform"] = '"Windows"' if "Windows" in ua else '"macOS"'

        # sec-fetch-* headers (Chromium-based)
        headers["Sec-Fetch-Dest"]  = "document"
        headers["Sec-Fetch-Mode"]  = "navigate"
        headers["Sec-Fetch-Site"]  = "none"
        headers["Sec-Fetch-User"]  = "?1"

    return headers


# ─── Base scraper ─────────────────────────────────────────────────────────────

class BaseScraper(ABC):
    """
    Abstract base class untuk semua scraper properti.

    Subclass harus mengimplementasikan:
    - scrape_page(html, kecamatan, tipe) -> list[ScraperResult]
    - build_search_url(tipe, kecamatan, page) -> str
    - SOURCE_NAME: str
    """

    SOURCE_NAME: str = "unknown"

    def __init__(
        self,
        rate_limit_min: float = 3.0,
        rate_limit_max: float = 7.0,
        timeout: int = 20,
        max_retries: int = 3,
    ):
        self.rate_limit_min = rate_limit_min
        self.rate_limit_max = rate_limit_max
        self.timeout = timeout
        self.max_retries = max_retries

        # Mulai dengan UA acak
        self._current_ua: str = random.choice(_UA_POOL)
        self.session = requests.Session()
        self._apply_ua(self._current_ua)

        # Referer terakhir — untuk chaining
        self._last_url: Optional[str] = None

        # Counter request untuk occasional long pause
        self._request_count: int = 0

    # ── Setup session ─────────────────────────────────────────────────────────

    def _apply_ua(self, ua: str) -> None:
        """Terapkan UA dan header yang sesuai ke session."""
        self.session.headers.clear()
        self.session.headers.update(_pick_ua_headers(ua))

    def _rotate_ua(self) -> None:
        """Ganti UA secara acak (dipakai setiap berpindah kecamatan)."""
        candidates = [u for u in _UA_POOL if u != self._current_ua]
        self._current_ua = random.choice(candidates)
        self._apply_ua(self._current_ua)
        logger.debug(f"UA rotated: {self._current_ua[:60]}...")

    # ── Public API ────────────────────────────────────────────────────────────

    def scrape(
        self,
        tipe: str,
        kecamatan_list: list[str],
        max_pages: int = 3,
        progress_cb: Optional[Callable] = None,
    ) -> list[ScraperResult]:
        """
        Scrape listing untuk tipe properti dan list kecamatan.

        Anti-detection measures:
        - Shuffle urutan kecamatan agar tidak sistematis
        - Rotate UA setiap ganti kecamatan
        - Human-like delay antar request
        - Occasional long pause (simulasi istirahat pengguna)
        """
        results: list[ScraperResult] = []

        # Shuffle kecamatan — tidak terlihat seperti crawl sistematis
        shuffled = kecamatan_list[:]
        random.shuffle(shuffled)

        total_tasks = len(shuffled) * max_pages
        current = 0

        # Simulasi: kunjungi halaman utama dulu agar punya session cookie
        self._warm_up_session()

        for kecamatan in shuffled:
            # Rotate UA setiap berpindah kecamatan
            self._rotate_ua()

            for page in range(1, max_pages + 1):
                current += 1
                msg = f"Scraping {self.SOURCE_NAME}: {kecamatan} hal.{page}"
                logger.info(msg)
                if progress_cb:
                    progress_cb(current, total_tasks, msg)

                url = self.build_search_url(tipe, kecamatan, page)
                page_results = self._fetch_with_retry(url, page, kecamatan, tipe)
                results.extend(page_results)

                # Human-like delay antar halaman
                self._human_delay(between_pages=True)

            # Lebih lama saat ganti kecamatan (simulasi pengguna membaca hasil)
            self._human_delay(between_pages=False)

        logger.info(f"[{self.SOURCE_NAME}] Total hasil: {len(results)} listing")
        return results

    # ── Wajib diimplementasikan subclass ─────────────────────────────────────

    @abstractmethod
    def build_search_url(self, tipe: str, kecamatan: str, page: int) -> str:
        """Bangun URL pencarian untuk halaman tertentu."""
        ...

    @abstractmethod
    def scrape_page(self, html: str, kecamatan: str, tipe: str) -> list[ScraperResult]:
        """Parse HTML satu halaman dan kembalikan list ScraperResult."""
        ...

    # ── Internal ─────────────────────────────────────────────────────────────

    def _warm_up_session(self) -> None:
        """
        Kunjungi halaman utama situs untuk mendapatkan cookies awal,
        seperti yang dilakukan browser nyata sebelum search.
        """
        try:
            warm_url = self._get_home_url()
            if not warm_url:
                return
            logger.debug(f"Warming up session: {warm_url}")
            self.session.headers["Sec-Fetch-Site"] = "none"
            resp = self.session.get(warm_url, timeout=self.timeout)
            self._last_url = warm_url
            # Pendek saja — bukan mesin baca kilat
            time.sleep(random.uniform(1.5, 3.5))
        except Exception:
            pass  # Warm-up gagal tidak kritis

    def _get_home_url(self) -> Optional[str]:
        """Override di subclass untuk URL halaman utama situs."""
        return None

    def _build_referer_headers(self, url: str) -> dict:
        """
        Bangun headers Referer dan Sec-Fetch-Site yang realistis.
        Jika request sebelumnya adalah dari domain yang sama → same-origin.
        """
        extra: dict = {}
        if self._last_url:
            extra["Referer"] = self._last_url
            # Tentukan Sec-Fetch-Site
            try:
                from urllib.parse import urlparse
                prev_domain = urlparse(self._last_url).netloc
                curr_domain = urlparse(url).netloc
                if prev_domain == curr_domain:
                    extra["Sec-Fetch-Site"] = "same-origin"
                else:
                    extra["Sec-Fetch-Site"] = "cross-site"
            except Exception:
                pass
        return extra

    def _fetch_with_retry(self, url: str, page: int,
                          kecamatan: str = "", tipe: str = "") -> list[ScraperResult]:
        """Fetch URL dengan retry, referer chaining, dan backoff eksponensial."""
        referer_headers = self._build_referer_headers(url)

        for attempt in range(self.max_retries + 1):
            try:
                resp = self.session.get(
                    url,
                    timeout=self.timeout,
                    headers=referer_headers,
                )
                self._request_count += 1
                self._last_url = url  # Update referer untuk request berikutnya

                if resp.status_code == 200:
                    return self.scrape_page(resp.text, kecamatan, tipe)

                elif resp.status_code == 429:
                    # Rate limited — backoff eksponensial + jitter
                    wait = (15 * (2 ** attempt)) + random.uniform(5, 15)
                    logger.warning(f"Rate limited (429), tunggu {wait:.0f}s sebelum retry")
                    time.sleep(wait)
                    # Rotate UA setelah di-rate-limit
                    self._rotate_ua()

                elif resp.status_code == 403:
                    # Kemungkinan IP block atau bot detection
                    wait = 45 + random.uniform(10, 30)
                    logger.warning(f"HTTP 403 untuk {url}, tunggu {wait:.0f}s dan ganti UA")
                    self._rotate_ua()
                    time.sleep(wait)

                elif resp.status_code == 404:
                    logger.warning(f"HTTP 404 untuk {url} — skip")
                    return []

                else:
                    logger.warning(f"HTTP {resp.status_code} untuk {url}")

            except requests.exceptions.Timeout:
                logger.warning(f"Timeout untuk {url} (attempt {attempt+1})")
            except requests.exceptions.RequestException as e:
                logger.warning(f"Request error untuk {url}: {e}")

            if attempt < self.max_retries:
                backoff = (3 * (2 ** attempt)) + random.uniform(1, 4)
                time.sleep(backoff)

        return []

    def _human_delay(self, between_pages: bool = True) -> None:
        """
        Delay yang menyerupai perilaku manusia:
        - Antar halaman: 3–8 detik
        - Antar kecamatan: 5–15 detik
        - Occasional long pause (1 dari 7 request): 20–45 detik
          (simulasi pengguna membaca hasil, membuka tab baru, dll)
        """
        # Occasional long pause
        if self._request_count > 0 and self._request_count % random.randint(6, 9) == 0:
            pause = random.uniform(20, 45)
            logger.debug(f"Long pause {pause:.0f}s (simulating user reading)")
            time.sleep(pause)
            return

        if between_pages:
            delay = random.uniform(self.rate_limit_min, self.rate_limit_max)
        else:
            # Lebih lama saat ganti kecamatan
            delay = random.uniform(self.rate_limit_max, self.rate_limit_max * 2.5)

        # Tambahkan micro-jitter (0.1–0.9 detik) — tidak terlihat periodik
        jitter = random.uniform(0.1, 0.9)
        time.sleep(delay + jitter)

    def _get_soup(self, html: str) -> BeautifulSoup:
        return BeautifulSoup(html, "lxml")

    # ── Helper parsers ────────────────────────────────────────────────────────

    @staticmethod
    def parse_price(text: str) -> Optional[float]:
        """
        Parse harga dari teks seperti 'Rp 15 Juta/Bulan', 'Rp 150.000.000'.
        Returns nilai per bulan dalam Rupiah, atau None jika tidak bisa diparse.
        """
        if not text:
            return None
        text = text.replace("\xa0", " ").strip()

        import re
        text_lower = text.lower()

        m = re.search(r"([\d.,]+)\s*(juta|miliar|m\b|jt\b)?", text_lower)
        if not m:
            return None

        num_str = m.group(1).replace(".", "").replace(",", ".")
        try:
            num = float(num_str)
        except ValueError:
            return None

        multiplier_str = (m.group(2) or "").strip()
        if multiplier_str in ("juta", "jt", "m"):
            num *= 1_000_000
        elif multiplier_str == "miliar":
            num *= 1_000_000_000

        if "tahun" in text_lower or "/thn" in text_lower or "/yr" in text_lower:
            num = num / 12
        elif "hari" in text_lower or "/day" in text_lower:
            num = num * 30

        return num if num > 0 else None

    @staticmethod
    def parse_area(text: str) -> Optional[float]:
        """Parse luas dari teks seperti '120 m²', '500m2'."""
        if not text:
            return None
        import re
        m = re.search(r"([\d.,]+)", text.replace(".", "").replace(",", "."))
        if m:
            try:
                return float(m.group(1))
            except ValueError:
                return None
        return None

    @staticmethod
    def normalize_kecamatan(raw: str) -> str:
        """Normalisasi nama kecamatan ke format title-case."""
        import re
        raw = re.sub(r",.*", "", raw)
        raw = re.sub(r"\b(surabaya|sby|kec\.?|kecamatan)\b", "", raw, flags=re.IGNORECASE)
        raw = raw.strip().title()

        mapping = {
            "Pabean Cantian": "Pabean Cantikan",
            "Karang Pilang":  "Karang Pilang",
            "Karangpilang":   "Karang Pilang",
            "Gununganyar":    "Gunung Anyar",
            "Tenggilis":      "Tenggilis Mejoyo",
            "Dukuhpakis":     "Dukuh Pakis",
        }
        return mapping.get(raw, raw)
