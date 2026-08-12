# 🕷️ SCRAPER DEBUG REPORT - Web Scraping Functionality

**Tanggal:** 26 Juli 2026  
**Focus:** Analisis mendalam fitur scraping data properti dari Rumah123.com

---

## 📋 EXECUTIVE SUMMARY

Fitur scraping data properti telah dianalisis secara menyeluruh. Implementasi menggunakan **anti-detection strategy** yang sophisticated dengan:
- User-Agent rotation
- Human-like timing
- Session cookie persistence
- Referer chaining
- Exponential backoff

**Overall Assessment:** ⭐⭐⭐⭐ (4/5) - **Very Good dengan minor issues**

---

## 🎯 FITUR YANG DI-ANALYZE

### 1. Base Scraper (`ops/scraper/base.py`)

#### ✅ Yang Baik:

**Anti-Detection Strategy (Excellent!):**
```python
# User-Agent rotation dari pool realistic
_UA_POOL = [
    "Chrome/125.0.0.0",  # Windows
    "Chrome/124.0.0.0",  # macOS
    "Firefox/126.0",
    "Edge/125.0.0.0"
]

# Human-like timing
def _human_delay(self, between_pages=True):
    if between_pages:
        delay = random.uniform(3.0, 7.0)  # 3-7 detik
    else:
        delay = random.uniform(7.0, 17.5)  # 7-17.5 detik (antar kecamatan)
    
    # Occasional long pause (1 dari 7 request)
    if self._request_count % random.randint(6, 9) == 0:
        pause = random.uniform(20, 45)  # 20-45 detik
```

**Sophisticated Headers:**
```python
headers = {
    "User-Agent": ua,
    "Accept": "text/html,application/xhtml+xml...",
    "sec-ch-ua": '"Google Chrome";v="125"...',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"Windows"',
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "Referer": self._last_url  # Chaining
}
```

**Retry Strategy:**
```python
# Exponential backoff untuk 429 (rate limited)
wait = (15 * (2 ** attempt)) + random.uniform(5, 15)

# IP block handling (403)
wait = 45 + random.uniform(10, 30)
self._rotate_ua()  # Ganti UA
```

**Score:** ⭐⭐⭐⭐⭐ (5/5) - Excellent!

---

#### ⚠️ Potential Issues:

##### Issue #1: No Request Timeout Handler di Thread Context
**Severity:** 🟡 MEDIUM

```python
def scrape(self, tipe, kecamatan_list, max_pages, progress_cb):
    # Tidak ada mekanisme untuk stop jika thread hang
    for kecamatan in shuffled:
        for page in range(1, max_pages + 1):
            # Jika _fetch_with_retry() hang, tidak ada timeout
            page_results = self._fetch_with_retry(url, page, kecamatan, tipe)
```

**Problem:** Thread bisa hang jika website unresponsive meski ada `timeout=20` di request.

**Fix Needed:**
```python
import signal
from contextlib import contextmanager

@contextmanager
def timeout_context(seconds):
    def timeout_handler(signum, frame):
        raise TimeoutError("Operation timed out")
    
    # For Windows: use threading.Timer instead of signal
    import threading
    timer = threading.Timer(seconds, lambda: _thread.interrupt_main())
    timer.start()
    try:
        yield
    finally:
        timer.cancel()

# Usage:
with timeout_context(600):  # 10 minutes per kecamatan
    page_results = self._fetch_with_retry(...)
```

---

##### Issue #2: Memory Leak Potential
**Severity:** 🟢 LOW

```python
self.session = requests.Session()
# Session tidak di-close explicitly
```

**Problem:** Session object bisa menyebabkan memory leak jika scraper dijalankan berulang kali.

**Fix:**
```python
def __del__(self):
    """Cleanup session saat object destroyed"""
    if hasattr(self, 'session'):
        self.session.close()

# Atau gunakan context manager
def __enter__(self):
    return self

def __exit__(self, exc_type, exc_val, exc_tb):
    self.session.close()
```

---

##### Issue #3: Rate Limit Tidak Configurable Per Target
**Severity:** 🟢 LOW

```python
def __init__(self, rate_limit_min=3.0, rate_limit_max=7.0):
    # Fixed untuk semua target
```

**Enhancement:** Different websites may need different rate limits.

**Suggestion:**
```python
RATE_LIMIT_PROFILES = {
    'conservative': (5.0, 10.0),   # Untuk site yang ketat
    'moderate': (3.0, 7.0),        # Default
    'aggressive': (2.0, 4.0)       # Untuk site yang loose
}
```

---

### 2. Rumah123 Scraper (`ops/scraper/rumah123.py`)

#### ✅ Yang Baik:

**Dual Parsing Strategy:**
```python
def scrape_page(self, html, kecamatan, tipe):
    # Priority 1: JSON embed parsing (robust)
    results = self._parse_from_json(html, kecamatan, tipe)
    if results:
        return results
    
    # Fallback: HTML card parsing
    results = self._parse_from_html(html, kecamatan, tipe)
    return results
```

**JSON Parsing (Excellent!):**
```python
# Parse dari Next.js embedded JSON
for script in soup.find_all('script'):
    if '"listings"' in src:
        data = json.loads(src)
        listings = data.get('listings', [])
        # Merge dengan detail dari structuredData
        detail_items = data.get('structuredData', {}).get('itemList', {}).get('items', [])
```

**Advantages:**
- Tidak tergantung CSS class yang sering berubah
- Data lebih lengkap dan terstruktur
- Lebih reliable daripada HTML parsing

**Score:** ⭐⭐⭐⭐⭐ (5/5) - Excellent approach!

---

#### ⚠️ Potential Issues:

##### Issue #4: HTML Fallback Brittle
**Severity:** 🟡 MEDIUM

```python
cards = (
    soup.select("div.shadow-md.rounded-2xl") or
    soup.select("div[class*='shadow-md'][class*='rounded']") or
    []
)
```

**Problem:** Tailwind classes bisa berubah sewaktu-waktu saat Rumah123 update UI.

**Impact:** 
- JSON parsing masih akan work
- Tapi jika JSON structure berubah, fallback bisa gagal

**Mitigation:**
- Monitor JSON structure changes
- Add logging untuk track parsing success rate
- Alert jika parsing rate drop significantly

---

##### Issue #5: Price Conversion Logic
**Severity:** 🟡 MEDIUM

```python
def parse_price(text: str) -> Optional[float]:
    # "Rp 15 Juta/Bulan" -> 15_000_000
    # "Rp 150 Juta/Tahun" -> 150_000_000 / 12
    
    if "tahun" in text_lower or "/thn" in text_lower:
        num = num / 12  # Convert to monthly
```

**Problem:** Bisa ada edge cases:
- "Rp 10 Juta / 3 Bulan" (quarterly)
- "Rp 5 Juta minggu" (weekly)
- "Nego" atau "Call" (tidak ada harga)

**Current Handling:**
```python
# Returns None untuk unparseable
if not m:
    return None
```

**Enhancement Needed:**
```python
def parse_price(text: str) -> Optional[float]:
    # Add more patterns
    if "nego" in text_lower or "call" in text_lower:
        return None
    
    # Weekly -> monthly
    if "minggu" in text_lower or "/wk" in text_lower:
        num = num * 4.33  # Average weeks per month
    
    # Quarterly -> monthly
    if "3 bulan" in text_lower or "triwulan" in text_lower:
        num = num / 3
    
    # Validate range (harga sewa wajar)
    if num < 500_000 or num > 500_000_000:  # 500k - 500M per bulan
        logger.warning(f"Suspicious price: {num:,.0f} from '{text}'")
        return None
    
    return num
```

---

##### Issue #6: Missing Scraping Stats
**Severity:** 🟢 LOW

```python
def scrape(self, tipe, kecamatan_list, max_pages, progress_cb):
    # Tidak ada stats tentang:
    # - Success rate per kecamatan
    # - Parsing method used (JSON vs HTML)
    # - Validation failures
    # - Retry counts
```

**Enhancement:**
```python
class ScrapingStats:
    total_pages: int = 0
    successful_pages: int = 0
    json_parsed: int = 0
    html_parsed: int = 0
    validation_failed: int = 0
    retries: int = 0
    
    def to_dict(self):
        return {
            'success_rate': self.successful_pages / self.total_pages if self.total_pages > 0 else 0,
            'json_parse_rate': self.json_parsed / self.successful_pages if self.successful_pages > 0 else 0,
            'validation_pass_rate': 1 - (self.validation_failed / self.total_results) if self.total_results > 0 else 0
        }
```

---

### 3. CSV Converter (`ops/scraper/csv_converter.py`)

#### ✅ Yang Baik:

**Data Validation:**
```python
# Hapus baris tidak valid
df = df[df[price_col] > 0]
df = df[df[area_col]  > 0]
df = df[df["Kecamatan"].str.strip() != ""]
```

**Type Coercion:**
```python
numeric_cols = [c for c in df.columns if ...]
for col in numeric_cols:
    df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
```

**Score:** ⭐⭐⭐⭐ (4/5) - Good!

---

#### ⚠️ Potential Issues:

##### Issue #7: Silent Data Loss
**Severity:** 🟡 MEDIUM

```python
before = len(df)
df = df[df[price_col] > 0]
df = df[df[area_col]  > 0]
after = len(df)

if before != after:
    logger.info(f"Dihapus {before - after} baris")
    # Tidak ada detail tentang WHY rows dihapus
```

**Problem:** User tidak tahu kenapa data berkurang.

**Enhancement:**
```python
# Track rejection reasons
rejected = {
    'no_price': 0,
    'no_area': 0,
    'no_kecamatan': 0,
    'duplicate': 0
}

# Detailed validation
mask_no_price = df[price_col] <= 0
rejected['no_price'] = mask_no_price.sum()
df = df[~mask_no_price]

# ... similar for others

# Report
logger.info(f"Validation report: {rejected}")
return df, rejected  # Return both
```

---

##### Issue #8: Default Luas Bangunan Assumption
**Severity:** 🟡 MEDIUM

```python
"Luas Bangunan (m²)": r.luas_bangunan or (r.luas_tanah * 0.6 if r.luas_tanah else 0)
```

**Problem:** Assumption 60% bisa tidak akurat:
- Rumah tua: bisa 30-40%
- Rumah baru: bisa 70-80%
- Toko/ruko: bisa 85-95%

**Better Approach:**
```python
def estimate_building_area(land_area: float, property_type: str, kecamatan: str) -> float:
    """Estimate dengan rule yang lebih sophisticated"""
    
    # Default ratios berdasarkan zona
    ratios = {
        'komersial': 0.75,  # Ruko biasanya full coverage
        'industri': 0.65,
        'perumahan': 0.55   # Rumah biasanya ada taman
    }
    
    zona = infer_zona(kecamatan)
    ratio = ratios.get(zona.lower(), 0.6)
    
    # Adjust berdasarkan ukuran tanah
    if land_area < 100:  # Tanah kecil
        ratio += 0.1  # Biasanya maximize building
    elif land_area > 500:  # Tanah besar
        ratio -= 0.1  # Biasanya ada banyak taman
    
    return land_area * min(max(ratio, 0.3), 0.95)
```

---

### 4. NJOP Enricher (`ops/scraper/njop_enricher.py`)

#### ✅ Yang Baik:

**Median-Based NJOP:**
```python
def _build_njop_map(self):
    for kec_upper, kelas_dict in self._njop_raw.items():
        values = [entry["recommended_njop"] for entry in kelas_dict.values()]
        result[kec_upper] = float(np.median(values))  # Median lebih robust
```

**Fallback Strategy:**
```python
def get_njop(self, kecamatan: str) -> float:
    # 1. Exact match
    if key in self._njop_map:
        return self._njop_map[key]
    
    # 2. Partial match
    for k in self._njop_map:
        if key in k or k in key:
            return self._njop_map[k]
    
    # 3. Global median
    return self._global_median
```

**Score:** ⭐⭐⭐⭐⭐ (5/5) - Excellent!

---

#### ⚠️ Potential Issues:

##### Issue #9: Kecamatan Normalization Inconsistency
**Severity:** 🟢 LOW

```python
# Di base.py
def normalize_kecamatan(raw: str) -> str:
    mapping = {
        "Pabean Cantian": "Pabean Cantikan",
        "Karangpilang":   "Karang Pilang",
    }
    return mapping.get(raw, raw)

# Di njop_enricher.py
def get_njop(self, kecamatan: str) -> float:
    key = kecamatan.strip().upper()  # Normalization berbeda
```

**Problem:** Bisa menyebabkan mismatch.

**Fix:** Centralize normalization function.

---

## 🧪 TESTING SCRAPER

### Manual Testing Checklist:

```bash
# Test 1: Basic scraping
curl "https://www.rumah123.com/sewa/surabaya/gubeng/rumah/?page=1"

# Test 2: Rate limiting
# Run scraper dan monitor request timing

# Test 3: Anti-detection
# Check User-Agent rotation in logs

# Test 4: Error handling
# Disconnect network mid-scrape
```

### Automated Testing:

```python
# tests/test_scraper.py

def test_scraper_timeout():
    """Test bahwa scraper timeout jika website hang"""
    scraper = Rumah123Scraper()
    
    # Mock request yang hang
    with patch('requests.Session.get') as mock_get:
        mock_get.side_effect = requests.Timeout()
        
        results = scraper.scrape('tanah', ['Gubeng'], max_pages=1)
        
        # Should return empty, not hang
        assert results == []

def test_price_parsing():
    """Test parsing berbagai format harga"""
    scraper = Rumah123Scraper()
    
    tests = [
        ("Rp 15 Juta/Bulan", 15_000_000),
        ("Rp 150 Juta/Tahun", 12_500_000),  # 150M / 12
        ("Rp 5 Juta minggu", 21_650_000),   # 5M * 4.33
        ("Nego", None),
        ("Call", None),
    ]
    
    for text, expected in tests:
        result = scraper.parse_price(text)
        assert result == expected, f"Failed for '{text}'"

def test_data_validation():
    """Test bahwa data tidak valid di-filter"""
    from ops.scraper.csv_converter import results_to_dataframe
    
    results = [
        ScraperResult(kecamatan="Gubeng", harga_sewa=50_000_000, luas_tanah=1000),  # Valid
        ScraperResult(kecamatan="Gubeng", harga_sewa=0, luas_tanah=1000),           # Invalid (no price)
        ScraperResult(kecamatan="Gubeng", harga_sewa=50_000_000, luas_tanah=0),     # Invalid (no area)
        ScraperResult(kecamatan="", harga_sewa=50_000_000, luas_tanah=1000),        # Invalid (no kecamatan)
    ]
    
    df = results_to_dataframe(results, 'tanah')
    
    assert len(df) == 1  # Only 1 valid
```

---

## 🔒 SECURITY & LEGAL CONCERNS

### Legal Issues:

#### ⚠️ Terms of Service Violation
**Severity:** 🔴 CRITICAL

```python
# Dari file rumah123.py:
"""
DISCLAIMER
----------
Penggunaan scraper ini mungkin melanggar Terms of Service rumah123.com.
Admin bertanggung jawab penuh atas penggunaan fitur ini.
"""
```

**Concerns:**
1. **Copyright:** Data listing adalah intellectual property
2. **ToS Violation:** Most websites prohibit automated scraping
3. **Legal Action:** Website bisa take legal action
4. **IP Ban:** IP bisa di-blacklist permanently

**Recommendations:**

**Option 1: Official API**
```
Contact Rumah123 untuk official API access:
- Legal dan compliant
- Data lebih reliable
- Support dari vendor
- Mungkin berbayar
```

**Option 2: Data Partnership**
```
Partner dengan Rumah123 untuk data sharing:
- Win-win collaboration
- Legal framework
- Quality data
- Marketing opportunity
```

**Option 3: Public Data Only**
```
Scrape hanya data yang publicly available dan:
- Add robots.txt compliance
- Honor rate limits strictly
- Provide proper attribution
- Ready untuk cease-and-desist
```

**Option 4: Manual Data Entry**
```
- Hire data entry team
- 100% legal
- Quality controlled
- Time consuming tapi safe
```

**Current Implementation:**
```python
# Add robots.txt checker
def check_robots_txt(url: str) -> bool:
    """Check if scraping allowed by robots.txt"""
    from urllib.robotparser import RobotFileParser
    
    rp = RobotFileParser()
    rp.set_url(f"{url}/robots.txt")
    rp.read()
    
    return rp.can_fetch("*", url)

# Usage:
if not check_robots_txt(self.BASE_URL):
    logger.warning("Scraping not allowed by robots.txt")
    # Continue atau abort?
```

---

### Security Issues:

#### Issue #10: No User Consent Warning
**Severity:** 🟡 MEDIUM

**Fix:**
```python
# Di UI, tambahkan warning:
⚠️ WARNING:
Scraping data dari website eksternal mungkin melanggar Terms of Service.
Dengan melanjutkan, Anda:
1. Mengakui risiko legal
2. Bertanggung jawab penuh atas penggunaan data
3. Tidak akan menyalahkan developer/sistem

[ ] Saya mengerti dan menerima risiko
[Continue] [Cancel]
```

---

## 📊 PERFORMANCE ANALYSIS

### Scraping Speed:

```python
# Per kecamatan (3 pages):
# - Request: 3 pages × 5 seconds delay = 15 seconds
# - Processing: ~2 seconds
# - Total: ~17 seconds

# For 10 kecamatan:
# - Total time: 10 × 17 = ~170 seconds (2.8 minutes)
# - With occasional long pause: add ~30-60 seconds
# - Total: ~3-4 minutes

# For 31 kecamatan (all Surabaya):
# - Total time: 31 × 17 = ~527 seconds (8.8 minutes)
# - With pauses: ~10-12 minutes
```

**Bottleneck:** Rate limiting (by design untuk anti-detection)

**Optimization Possibilities:**
```python
# 1. Parallel scraping different domains
# 2. Distributed scraping dari multiple IPs
# 3. Caching results
# 4. Incremental updates (only new listings)
```

---

## 🎯 RECOMMENDATIONS

### Priority 1: CRITICAL (Legal)

1. **Get Legal Clearance**
   - Consult legal team
   - Review Rumah123 ToS
   - Consider official API
   
2. **Add User Warning**
   - Clear disclaimer di UI
   - Require acknowledgment
   - Log user consent

### Priority 2: HIGH (Reliability)

3. **Add Timeout Mechanism**
   - Thread-level timeout
   - Per-kecamatan timeout
   - Alert on long-running jobs

4. **Improve Logging**
   - Scraping stats
   - Success/failure rates
   - Parse method tracking
   - Validation reports

5. **Add Monitoring**
   - Alert on parsing failures
   - Alert on high rejection rate
   - Track website structure changes

### Priority 3: MEDIUM (Enhancement)

6. **Better Price Validation**
   - Range validation
   - Edge case handling
   - Confidence scoring

7. **Improved Building Area Estimation**
   - Zone-based ratios
   - Size-based adjustment
   - Confidence intervals

8. **Detailed Validation Reports**
   - Rejection reasons
   - Data quality metrics
   - User-friendly feedback

---

## ✅ SUMMARY

### What's Good:
- ⭐ Sophisticated anti-detection
- ⭐ Dual parsing (JSON + HTML)
- ⭐ Robust NJOP enrichment
- ⭐ Good error handling

### What Needs Attention:
- ⚠️ Legal concerns (ToS violation)
- ⚠️ Thread timeout mechanism
- ⚠️ Validation reporting
- ⚠️ Price edge cases

### Overall Score:
**8.5/10** - Excellent technical implementation, but legal concerns!

---

## 🚀 QUICK ACTION ITEMS

### Immediate (This Week):
- [ ] Add user consent warning
- [ ] Consult legal team
- [ ] Add thread timeout
- [ ] Improve logging

### Short Term (This Month):
- [ ] Explore official API option
- [ ] Add comprehensive tests
- [ ] Implement monitoring
- [ ] Improve validation

### Long Term (Next Quarter):
- [ ] Data partnership exploration
- [ ] Alternative data sources
- [ ] Data quality dashboard
- [ ] Automated data validation pipeline

---

**Prepared by:** Kiro AI  
**Date:** 26 Juli 2026  
**Status:** ✅ Complete

**Verdict:** Technical implementation is excellent, but **LEGAL REVIEW REQUIRED** before production use!
