# BUG FIXES - IMPLEMENTATION GUIDE

## CRITICAL FIXES

### 1. Fix Race Condition in Rental Approval

**File:** `app/routes_admin.py`

**Problem:** Duplicate approval possible jika 2 admin approve simultaneously

**Solution:**
```python
# BEFORE (Line 50-78) - VULNERABLE:
rental_request = RentalRequest.query.get(request_id)

# AFTER - FIXED:
rental_request = RentalRequest.query.filter_by(id=request_id).with_for_update().first()
```

**Status:** ✅ Sudah diimplementasikan di line 224 & 264, tapi belum konsisten di semua endpoints.

**Action:** Ensure all approval/reject endpoints use locking.

---

### 2. Remove MySQL Compatibility Layer

**File:** `app/routes.py` line 11-75

**Problem:** Mixing raw SQL dengan SQLAlchemy ORM - security & maintainability risk

**Solution:** Migrate all to SQLAlchemy ORM

**Example Migration:**

```python
# BEFORE:
cur = db.session.execute(text("SELECT id, name FROM users WHERE email = :email"), {'email': email})
user = cur.fetchone()

# AFTER:
from app.models import User
user = User.query.filter_by(email=email).first()
```

**Required Changes:**
1. Create User model in models_sqlalchemy.py
2. Replace all text() queries with ORM
3. Remove MySQLCompatibility class
4. Update all affected routes

---

### 3. Add CSRF Protection

**File:** All HTML forms & API endpoints

**Solution:**

1. **Enable CSRF in config.py:**
```python
class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'telkom-dashboard-secret'
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = None  # Token tidak expire
```

2. **Add to forms:**
```html
<form method="POST">
    {{ csrf_token() }}
    <!-- form fields -->
</form>
```

3. **For AJAX requests:**
```javascript
fetch('/api/endpoint', {
    method: 'POST',
    headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': document.querySelector('meta[name="csrf-token"]').content
    },
    body: JSON.stringify(data)
})
```

4. **Add meta tag in layout.html:**
```html
<meta name="csrf-token" content="{{ csrf_token() }}">
```

---

### 4. Implement Persistent Job Storage for Scraper

**File:** `app/routes_scraper.py`

**Problem:** In-memory dict hilang saat restart

**Solution:** Use database model

```python
# NEW MODEL in models_sqlalchemy.py:
class ScraperJob(db.Model):
    __tablename__ = 'scraper_jobs'
    
    id = db.Column(db.String(36), primary_key=True)  # UUID
    status = db.Column(db.String(20), default='queued')
    source = db.Column(db.String(50))
    tipe = db.Column(db.String(20))
    kecamatan = db.Column(db.JSON)
    max_pages = db.Column(db.Integer)
    progress = db.Column(db.Integer, default=0)
    progress_message = db.Column(db.Text)
    total_scraped = db.Column(db.Integer, default=0)
    result_filename = db.Column(db.String(255))
    result_path = db.Column(db.Text)
    error = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    started_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)

# UPDATE routes_scraper.py:
def _update_job(job_id: str, **kwargs):
    job = ScraperJob.query.get(job_id)
    if job:
        for key, value in kwargs.items():
            setattr(job, key, value)
        db.session.commit()
```

---

## HIGH PRIORITY FIXES

### 5. Add Scraper Timeout Mechanism

**File:** `app/routes_scraper.py`

**Solution:**

```python
import signal
from contextlib import contextmanager

@contextmanager
def timeout(seconds):
    def timeout_handler(signum, frame):
        raise TimeoutError(f"Operation timed out after {seconds} seconds")
    
    signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)

def _run_scrape_job(...):
    try:
        with timeout(1800):  # 30 minutes max
            # existing scraping logic
            pass
    except TimeoutError as e:
        _update_job(job_id, status="timeout", error=str(e))
```

**Note:** signal.alarm only works on Unix. For Windows, use threading.Timer alternative.

---

### 6. Add Dataset Validation Enhancement

**File:** `app/routes_prediction.py`

**Missing validations:**

```python
def _validate_dataset_quality(df: pd.DataFrame, dataset_type: str) -> dict:
    # ... existing code ...
    
    # ADD: Check for duplicate rows
    duplicate_count = df.duplicated().sum()
    
    # ADD: Check for data type consistency
    numeric_cols = ['Luas Tanah (M²)', 'Njop (Rp/M²)', 'Sewa Per Bulan (Rp)']
    type_errors = []
    for col in numeric_cols:
        if col in df.columns:
            non_numeric = pd.to_numeric(df[col], errors='coerce').isna().sum()
            if non_numeric > 0:
                type_errors.append({
                    'column': col,
                    'invalid_count': int(non_numeric)
                })
    
    # ADD: Check for extreme outliers (beyond 3 std)
    if target_col in df.columns:
        prices = pd.to_numeric(df[target_col], errors='coerce').dropna()
        mean = prices.mean()
        std = prices.std()
        extreme_outliers = prices[(prices < mean - 3*std) | (prices > mean + 3*std)]
        
    return {
        # ... existing returns ...
        'duplicates': int(duplicate_count),
        'type_errors': type_errors,
        'extreme_outliers': {
            'count': int(len(extreme_outliers)),
            'examples': extreme_outliers.head(5).tolist()
        }
    }
```

---

### 7. Implement Model Rollback Mechanism

**File:** `app/routes_prediction.py`

**Solution:**

```python
import shutil
from pathlib import Path

def backup_current_models(model_type: str):
    """Backup current model before training new one"""
    model_dir = Path(current_app.root_path).parent / "model" / model_type
    backup_dir = model_dir / "backups"
    backup_dir.mkdir(exist_ok=True)
    
    # Find latest model files
    latest_files = list(model_dir.glob("*_*.pkl")) + list(model_dir.glob("*_*.json"))
    
    if latest_files:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_subdir = backup_dir / f"backup_{timestamp}"
        backup_subdir.mkdir(exist_ok=True)
        
        for file in latest_files:
            shutil.copy2(file, backup_subdir / file.name)
        
        return str(backup_subdir)
    return None

def rollback_models(model_type: str, backup_path: str):
    """Rollback to previous model version"""
    model_dir = Path(current_app.root_path).parent / "model" / model_type
    backup_dir = Path(backup_path)
    
    if not backup_dir.exists():
        raise FileNotFoundError(f"Backup not found: {backup_path}")
    
    # Remove current failed models
    for file in model_dir.glob("*_*.pkl"):
        file.unlink()
    for file in model_dir.glob("*_*.json"):
        file.unlink()
    
    # Restore from backup
    for file in backup_dir.glob("*"):
        shutil.copy2(file, model_dir / file.name)

@prediction_bp.route('/train_models_from_active', methods=['POST'])
def train_models_from_active():
    # ... existing code ...
    
    # ADD: Backup before training
    backups = {}
    for model_type in ['tanah', 'bangunan']:
        backup_path = backup_current_models(model_type)
        if backup_path:
            backups[model_type] = backup_path
    
    try:
        trainer = ModelTrainer(project_root=project_root)
        results = trainer.train_from_files(
            tanah_csv=tanah_path,
            bangunan_csv=bangunan_path,
        )
        
        if results['success']:
            try:
                prediction_system.reload_models()
            except Exception as e:
                # Reload failed - rollback to previous models
                for model_type, backup_path in backups.items():
                    rollback_models(model_type, backup_path)
                prediction_system.reload_models()  # Load rolled-back models
                raise Exception(f"Model reload failed, rolled back: {e}")
    except Exception as e:
        # Training failed - keep old models
        return jsonify({
            'success': False,
            'error': str(e),
            'message': 'Training gagal, model sebelumnya tetap digunakan'
        }), 500
```

---

### 8. Add Notification Cleanup Mechanism

**File:** `app/routes_admin.py`

**Solution:**

```python
@admin_routes.route('/api/admin/notifications/cleanup', methods=['POST'])
def cleanup_old_notifications():
    """Cleanup notifications older than 90 days"""
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({'success': False, 'error': 'Unauthorized'}), 401
    
    try:
        from datetime import timedelta
        cutoff_date = datetime.utcnow() - timedelta(days=90)
        
        # Delete old read notifications
        deleted = AdminNotification.query.filter(
            AdminNotification.is_read == True,
            AdminNotification.created_at < cutoff_date
        ).delete()
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'deleted_count': deleted,
            'message': f'{deleted} notifikasi lama berhasil dihapus'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

# Add scheduled cleanup (background job)
from apscheduler.schedulers.background import BackgroundScheduler

def auto_cleanup_notifications():
    """Run weekly cleanup"""
    with app.app_context():
        cutoff_date = datetime.utcnow() - timedelta(days=90)
        deleted = AdminNotification.query.filter(
            AdminNotification.is_read == True,
            AdminNotification.created_at < cutoff_date
        ).delete()
        db.session.commit()
        print(f"Auto-cleanup: {deleted} old notifications deleted")

# In __init__.py:
scheduler = BackgroundScheduler()
scheduler.add_job(auto_cleanup_notifications, 'cron', day_of_week='sun', hour=2)
scheduler.start()
```

---

### 9. Setup Database Migrations Properly

**File:** Root directory

**Solution:**

```bash
# 1. Initialize migrations
flask db init

# 2. Create initial migration
flask db migrate -m "Initial migration"

# 3. Apply migration
flask db upgrade

# 4. For future changes:
# - Modify models
# - Run: flask db migrate -m "Description of changes"
# - Review generated migration in migrations/versions/
# - Run: flask db upgrade
```

**Add to .gitignore:**
```
instance/
migrations/versions/*.pyc
```

**Keep in git:**
```
migrations/
migrations/versions/*.py
```

---

### 10. Add Pagination to List Endpoints

**File:** Multiple route files

**Solution:**

```python
# Helper function (add to utils.py):
def paginate_query(query, page=1, per_page=50):
    """Paginate SQLAlchemy query"""
    page = max(1, page)
    per_page = min(100, max(1, per_page))  # Max 100 items per page
    
    pagination = query.paginate(
        page=page,
        per_page=per_page,
        error_out=False
    )
    
    return {
        'items': [item.to_dict() for item in pagination.items],
        'total': pagination.total,
        'pages': pagination.pages,
        'current_page': pagination.page,
        'per_page': per_page,
        'has_next': pagination.has_next,
        'has_prev': pagination.has_prev
    }

# Example usage in routes:
@admin_routes.route('/api/admin/rental-requests')
def get_admin_rental_requests():
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 50))
    status = request.args.get('status', '')
    
    query = RentalRequest.query
    if status:
        query = query.filter_by(status=status)
    query = query.order_by(RentalRequest.created_at.desc())
    
    result = paginate_query(query, page, per_page)
    
    return jsonify({
        'success': True,
        'data': result['items'],
        'pagination': {
            'total': result['total'],
            'pages': result['pages'],
            'current_page': result['current_page'],
            'per_page': result['per_page'],
            'has_next': result['has_next'],
            'has_prev': result['has_prev']
        }
    })
```

---

## MEDIUM PRIORITY FIXES

### 11. Improve Error Handling Specificity

**Pattern to follow:**

```python
# BEFORE:
try:
    # operation
except Exception as e:
    return jsonify({'error': str(e)}), 500

# AFTER:
try:
    # operation
except ValueError as e:
    logger.warning(f"Invalid input: {e}")
    return jsonify({'error': 'Input tidak valid', 'details': str(e)}), 400
except FileNotFoundError as e:
    logger.error(f"File not found: {e}")
    return jsonify({'error': 'File tidak ditemukan'}), 404
except SQLAlchemyError as e:
    logger.error(f"Database error: {e}")
    db.session.rollback()
    return jsonify({'error': 'Terjadi kesalahan database'}), 500
except Exception as e:
    logger.exception(f"Unexpected error: {e}")
    return jsonify({'error': 'Terjadi kesalahan sistem'}), 500
```

---

### 12. Extract Constants & Magic Values

**File:** `app/constants.py` (NEW FILE)

```python
"""
Application constants
"""

# Asset Status
ASSET_STATUS_AVAILABLE = 'available'
ASSET_STATUS_RENTED = 'rented'
ASSET_STATUS_MAINTENANCE = 'maintenance'
ASSET_STATUS_RESERVED = 'reserved'

ASSET_STATUS_CHOICES = [
    ASSET_STATUS_AVAILABLE,
    ASSET_STATUS_RENTED,
    ASSET_STATUS_MAINTENANCE,
    ASSET_STATUS_RESERVED
]

# Asset Types
ASSET_TYPE_TANAH = 'tanah'
ASSET_TYPE_BANGUNAN = 'bangunan'

# Request Status
REQUEST_STATUS_PENDING = 'pending'
REQUEST_STATUS_APPROVED = 'approved'
REQUEST_STATUS_REJECTED = 'rejected'
REQUEST_STATUS_ACTIVE = 'active'
REQUEST_STATUS_COMPLETED = 'completed'
REQUEST_STATUS_CANCELLED = 'cancelled'

# Kecamatan Surabaya
KECAMATAN_SURABAYA = [
    'Asemrowo', 'Benowo', 'Bubutan', 'Bulak', 'Dukuh Pakis',
    'Gayungan', 'Genteng', 'Gubeng', 'Gunung Anyar', 'Jambangan',
    'Karang Pilang', 'Kenjeran', 'Krembangan', 'Lakarsantri',
    'Mulyorejo', 'Pabean Cantikan', 'Pakal', 'Rungkut', 'Sambikerep',
    'Sawahan', 'Semampir', 'Simokerto', 'Sukolilo', 'Sukomanunggal',
    'Tambaksari', 'Tandes', 'Tegalsari', 'Tenggilis Mejoyo',
    'Wiyung', 'Wonocolo', 'Wonokromo'
]

# Pagination
DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 100

# File Upload
ALLOWED_EXTENSIONS = {'csv', 'json'}
MAX_FILE_SIZE_MB = 50

# Scraper
SCRAPER_MAX_PAGES = 5
SCRAPER_TIMEOUT_SECONDS = 1800  # 30 minutes
SCRAPER_RATE_LIMIT_MIN = 2.0
SCRAPER_RATE_LIMIT_MAX = 4.0

# Model Training
MODEL_BACKUP_RETENTION_DAYS = 30
DATASET_VALIDATION_OUTLIER_THRESHOLD = 3  # standard deviations

# Notifications
NOTIFICATION_CLEANUP_DAYS = 90
```

**Usage:**
```python
from app.constants import ASSET_STATUS_AVAILABLE, KECAMATAN_SURABAYA

if asset.status == ASSET_STATUS_AVAILABLE:
    # ...
```

---

## TESTING REQUIREMENTS

### Required Test Files:

1. **tests/test_auth.py** - Authentication & authorization
2. **tests/test_rental_assets.py** - Asset CRUD operations
3. **tests/test_rental_requests.py** - Request lifecycle
4. **tests/test_race_conditions.py** - Concurrent operations
5. **tests/test_prediction_system.py** - ML predictions
6. **tests/test_scraper.py** - Web scraping
7. **tests/test_security.py** - Security checks

### Example Test Structure:

```python
# tests/test_race_conditions.py
import pytest
import threading
from app import create_app, db
from app.models_sqlalchemy import RentalRequest

@pytest.fixture
def app():
    app = create_app()
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()

def test_concurrent_approval_race_condition(app):
    """Test that concurrent approvals don't create duplicate approvals"""
    with app.app_context():
        # Create test request
        request = RentalRequest(...)
        db.session.add(request)
        db.session.commit()
        
        results = []
        
        def approve():
            with app.test_client() as client:
                # Login as admin
                client.post('/login', data={...})
                # Try to approve
                response = client.post(f'/api/admin/approve-rental-request/{request.id}')
                results.append(response.status_code)
        
        # Start 5 concurrent approval attempts
        threads = [threading.Thread(target=approve) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        
        # Only 1 should succeed (200), others should get 400 (already approved)
        success_count = sum(1 for code in results if code == 200)
        assert success_count == 1, f"Expected 1 success, got {success_count}"
```

---

## DEPLOYMENT CHECKLIST

Before deploying to production:

- [ ] All critical bugs fixed
- [ ] CSRF protection enabled
- [ ] Database migrations setup
- [ ] Error logging configured (Sentry/CloudWatch)
- [ ] Environment variables properly set
- [ ] Secret key changed from default
- [ ] Debug mode OFF
- [ ] SSL/TLS enabled
- [ ] Rate limiting configured
- [ ] Backup strategy in place
- [ ] Monitoring dashboard setup
- [ ] Load testing completed
- [ ] Security audit completed
- [ ] Documentation updated
- [ ] Rollback plan prepared

---

## MONITORING & ALERTING

### Required Metrics:

1. **Application Metrics:**
   - Request rate
   - Response time (p50, p95, p99)
   - Error rate
   - Database query time

2. **Business Metrics:**
   - Daily predictions count
   - Rental requests per day
   - Approval rate
   - Model accuracy (R2 score)

3. **Infrastructure Metrics:**
   - CPU usage
   - Memory usage
   - Disk space
   - Database connections

### Alert Conditions:

```python
# Example with Sentry
import sentry_sdk
from sentry_sdk.integrations.flask import FlaskIntegration

sentry_sdk.init(
    dsn=os.environ.get('SENTRY_DSN'),
    integrations=[FlaskIntegration()],
    traces_sample_rate=0.1,
    environment=os.environ.get('FLASK_ENV', 'production')
)

# Custom alerts
from app.monitoring import alert

if error_rate > 5:  # 5% error rate
    alert.critical("High error rate detected", error_rate=error_rate)

if prediction_r2_score < 0.7:  # Model degradation
    alert.warning("Model accuracy dropped", r2_score=prediction_r2_score)
```

---

**End of Bug Fixes Document**
