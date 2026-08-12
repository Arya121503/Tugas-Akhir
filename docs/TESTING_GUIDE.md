# TESTING GUIDE - Telkom Property Rental System

Panduan lengkap untuk menjalankan testing pada aplikasi.

---

## 📋 Prerequisites

### 1. Install Dependencies

```bash
# Install main dependencies
pip install -r requirements.txt

# Install testing dependencies
pip install -r requirements-test.txt
```

### 2. Setup Environment

```bash
# Copy .env.example ke .env
copy .env.example .env

# Edit .env dan sesuaikan konfigurasi database
# Untuk testing, bisa gunakan SQLite in-memory
```

---

## 🚀 Quick Start

### Run All Tests

```bash
python run_tests.py
```

**Expected Output:**
```
================================================================================
# TELKOM PROPERTY RENTAL - TEST SUITE
# Started at: 2026-07-26 10:00:00
================================================================================

Running: pytest tests/ -v --tb=short --maxfail=5 --color=yes

tests/test_critical_bugs.py::TestRaceConditionFix::test_concurrent_approval_prevented FAILED
tests/test_critical_bugs.py::TestCSRFProtection::test_csrf_token_required SKIPPED
tests/test_features.py::TestAuthentication::test_login_success PASSED
tests/test_features.py::TestAuthentication::test_login_failure PASSED
...

================================================================================
# ❌ SOME TESTS FAILED! (Expected - bugs exist)
# Finished at: 2026-07-26 10:05:00
================================================================================
```

---

## 🎯 Testing Modes

### 1. Critical Bugs Only

Test hanya bug-bug kritis:

```bash
python run_tests.py --critical-only
```

Test yang dijalankan:
- ❌ Race condition in rental approval
- ⚠️ CSRF protection
- ⚠️ Scraper job persistence
- ✅ Input validation

### 2. Features Only

Test hanya fitur-fitur aplikasi:

```bash
python run_tests.py --features-only
```

Test yang dijalankan:
- ✅ Authentication (login/logout)
- ✅ Asset management (CRUD)
- ✅ Rental requests (create/approve/reject)
- ✅ Predictions (ML models)
- ✅ Admin notifications
- ✅ Dashboard statistics

### 3. With Coverage Report

Generate code coverage report:

```bash
python run_tests.py --with-coverage
```

Output akan generate HTML report di `htmlcov/index.html`.

**Cara membuka:**
```bash
# Windows
start htmlcov/index.html

# Linux/Mac
xdg-open htmlcov/index.html
```

### 4. Quick Tests

Skip slow tests (integration, load tests):

```bash
python run_tests.py --quick
```

---

## 🔍 Understanding Test Results

### Test Status Symbols

- ✅ **PASSED** - Test berhasil, fitur bekerja dengan baik
- ❌ **FAILED** - Test gagal, ada bug yang perlu diperbaiki
- ⚠️ **SKIPPED** - Test di-skip karena fitur belum diimplementasikan
- 🔄 **XFAIL** - Expected to fail (bug known, belum diperbaiki)

### Example Output:

```
tests/test_critical_bugs.py::TestRaceConditionFix::test_concurrent_approval_prevented FAILED

========================================== FAILURES ==========================================
_________________________ TestRaceConditionFix.test_concurrent_approval_prevented _________________________

    def test_concurrent_approval_prevented(self, app, sample_asset):
        """Test bahwa 2 admin tidak bisa approve request yang sama secara bersamaan."""
        
>       assert success_count == 1, f"Race condition detected! {success_count} approvals succeeded."
E       AssertionError: Race condition detected! 5 approvals succeeded.

tests/test_critical_bugs.py:120: AssertionError
========================================== short test summary ==========================================
FAILED tests/test_critical_bugs.py::TestRaceConditionFix::test_concurrent_approval_prevented
```

**Interpretation:**
- Test `test_concurrent_approval_prevented` GAGAL
- Reason: Race condition exists - 5 approvals berhasil (expected: hanya 1)
- Location: `tests/test_critical_bugs.py:120`
- **Action:** Fix race condition dengan database locking

---

## 📊 Coverage Report Guide

### Interpreting Coverage

After running with `--with-coverage`, buka `htmlcov/index.html`.

**Coverage Metrics:**
- **Stmts:** Total statements (lines of code)
- **Miss:** Statements not executed by tests
- **Cover:** Percentage covered

**Color Coding:**
- 🟢 **Green** (>80%): Good coverage
- 🟡 **Yellow** (50-80%): Needs more tests
- 🔴 **Red** (<50%): Poor coverage

**Target Coverage:**
- Overall: 80%+
- Critical modules (auth, payment): 90%+
- Utility functions: 70%+

---

## 🐛 Debugging Failed Tests

### Step 1: Run Single Test

```bash
# Run specific test yang gagal
pytest tests/test_critical_bugs.py::TestRaceConditionFix::test_concurrent_approval_prevented -v
```

### Step 2: Add Print Statements

Edit test file dan tambahkan debug prints:

```python
def test_concurrent_approval_prevented(self, app, sample_asset):
    print(f"DEBUG: Testing race condition...")
    
    # ... test code ...
    
    print(f"DEBUG: Success count: {success_count}")
    print(f"DEBUG: Results: {results}")
    
    assert success_count == 1
```

### Step 3: Use pytest debugger

```bash
# Run dengan debugger
pytest tests/test_critical_bugs.py::TestRaceConditionFix -v --pdb

# Akan drop ke debugger saat test fails
```

Commands dalam debugger:
- `p variable_name` - Print variable
- `l` - List code around current line
- `n` - Next line
- `c` - Continue
- `q` - Quit

---

## 🔧 Writing New Tests

### Test Structure

```python
import pytest
from app import create_app, db

class TestNewFeature:
    """Test untuk fitur baru"""
    
    def test_feature_works(self, app, auth_client):
        """Test bahwa fitur bekerja dengan normal input"""
        # Arrange
        data = {'key': 'value'}
        
        # Act
        response = auth_client.post('/api/endpoint', json=data)
        
        # Assert
        assert response.status_code == 200
        assert response.get_json()['success'] == True
    
    def test_feature_fails_invalid_input(self, app, auth_client):
        """Test bahwa fitur reject invalid input"""
        # Arrange
        invalid_data = {'key': -999}  # Invalid value
        
        # Act
        response = auth_client.post('/api/endpoint', json=invalid_data)
        
        # Assert
        assert response.status_code == 400
        assert 'error' in response.get_json()
```

### Using Fixtures

Fixtures yang tersedia:

```python
@pytest.fixture
def app():
    """Flask app instance dengan in-memory database"""
    # Creates fresh database untuk setiap test
    
@pytest.fixture
def client(app):
    """Test client (unauthenticated)"""
    # Untuk test endpoints yang tidak perlu auth
    
@pytest.fixture
def auth_client(client):
    """Authenticated test client (logged in as admin)"""
    # Untuk test endpoints yang perlu admin access
    
@pytest.fixture
def sample_asset(app):
    """Sample rental asset in database"""
    # Returns asset_id untuk digunakan dalam test
```

**Usage Example:**

```python
def test_get_asset_detail(self, auth_client, sample_asset):
    """Test get detail aset"""
    response = auth_client.get(f'/api/assets/{sample_asset}')
    assert response.status_code == 200
```

---

## 📝 Test Best Practices

### 1. Test Naming

**Pattern:** `test_<feature>_<scenario>`

Good examples:
```python
def test_login_success_with_valid_credentials()
def test_login_fails_with_invalid_password()
def test_rental_request_approved_by_admin()
def test_prediction_rejects_negative_values()
```

Bad examples:
```python
def test_1()  # Tidak deskriptif
def test_stuff()  # Terlalu vague
def test_the_thing_works()  # Tidak clear
```

### 2. AAA Pattern

Always follow Arrange-Act-Assert:

```python
def test_feature(self):
    # Arrange - Setup test data
    user = create_user(name='Test User')
    
    # Act - Execute the feature
    result = feature_function(user)
    
    # Assert - Verify results
    assert result == expected_value
```

### 3. One Assertion Per Test

**Good:**
```python
def test_user_name():
    user = User(name='John')
    assert user.name == 'John'

def test_user_email():
    user = User(email='john@test.com')
    assert user.email == 'john@test.com'
```

**Bad:**
```python
def test_user():
    user = User(name='John', email='john@test.com')
    assert user.name == 'John'  # Jika ini fail, assert kedua tidak jalan
    assert user.email == 'john@test.com'
```

### 4. Test Independence

Setiap test harus independent:

```python
# Good - Each test is independent
def test_create_user(self):
    user = User.create(name='Test')
    assert user.id is not None

def test_update_user(self):
    user = User.create(name='Test')  # Create own test data
    user.update(name='Updated')
    assert user.name == 'Updated'

# Bad - Tests depend on each other
def test_create_user(self):
    self.user = User.create(name='Test')  # Stored in instance variable

def test_update_user(self):
    self.user.update(name='Updated')  # Depends on previous test
```

### 5. Use Descriptive Error Messages

```python
# Good
assert len(results) == 5, f"Expected 5 results, got {len(results)}"

# Bad
assert len(results) == 5  # No context when fails
```

---

## 🎯 Test Categories

### Unit Tests

Test individual functions/methods:

```python
def test_calculate_rental_price():
    """Unit test untuk price calculation"""
    price = calculate_price(
        njop=3000000,
        luas=1000,
        zone='Komersial'
    )
    assert price > 0
```

### Integration Tests

Test interactions between components:

```python
def test_rental_request_approval_flow(app, auth_client):
    """Integration test untuk approval flow"""
    # 1. Create asset
    asset_id = create_test_asset()
    
    # 2. Create rental request
    request_id = create_rental_request(asset_id)
    
    # 3. Approve request
    response = auth_client.post(f'/api/admin/approve/{request_id}')
    assert response.status_code == 200
    
    # 4. Verify asset status changed
    asset = RentalAsset.query.get(asset_id)
    assert asset.status == 'rented'
```

### End-to-End Tests

Test complete user journeys:

```python
def test_complete_rental_journey(client):
    """E2E test untuk complete rental flow"""
    # 1. Admin login
    client.post('/login', data={'email': 'admin@test.com', 'password': 'pass'})
    
    # 2. Create asset
    response = client.post('/api/assets', json={...})
    asset_id = response.get_json()['id']
    
    # 3. User creates rental request
    response = client.post('/api/rental-requests', json={
        'asset_id': asset_id,
        ...
    })
    request_id = response.get_json()['id']
    
    # 4. Admin approves
    response = client.post(f'/api/admin/approve/{request_id}')
    assert response.status_code == 200
    
    # 5. Verify transaction created
    transactions = RentalTransaction.query.all()
    assert len(transactions) == 1
```

---

## 🔒 Security Testing

### Test CSRF Protection

```python
def test_csrf_required_on_post(client):
    """Test bahwa POST tanpa CSRF token ditolak"""
    response = client.post('/api/endpoint', json={})
    assert response.status_code == 403  # Forbidden
```

### Test Authorization

```python
def test_admin_only_endpoint_rejects_unauthenticated(client):
    """Test bahwa endpoint admin reject request tanpa auth"""
    response = client.get('/api/admin/dashboard')
    assert response.status_code == 401  # Unauthorized
```

### Test Input Validation

```python
def test_sql_injection_prevented(auth_client):
    """Test bahwa SQL injection di-prevent"""
    malicious_input = "'; DROP TABLE users; --"
    response = auth_client.post('/api/search', json={
        'query': malicious_input
    })
    # Should not cause database error
    assert response.status_code in [200, 400]
```

---

## 📈 Continuous Testing

### Git Hook (Pre-commit)

Create `.git/hooks/pre-commit`:

```bash
#!/bin/sh
# Run tests before commit

echo "Running tests..."
python run_tests.py --quick

if [ $? -ne 0 ]; then
    echo "Tests failed! Commit aborted."
    exit 1
fi

echo "Tests passed! Proceeding with commit."
```

Make executable:
```bash
chmod +x .git/hooks/pre-commit
```

### CI/CD Pipeline

Example GitHub Actions (`.github/workflows/test.yml`):

```yaml
name: Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: windows-latest
    
    steps:
    - uses: actions/checkout@v2
    
    - name: Set up Python
      uses: actions/setup-python@v2
      with:
        python-version: '3.10'
    
    - name: Install dependencies
      run: |
        pip install -r requirements.txt
        pip install -r requirements-test.txt
    
    - name: Run tests
      run: python run_tests.py --with-coverage
    
    - name: Upload coverage
      uses: codecov/codecov-action@v2
      with:
        files: ./coverage.xml
```

---

## 🐞 Common Issues

### Issue 1: Tests Hang

**Symptom:** Tests don't finish running

**Cause:** Database connection not closed

**Fix:**
```python
@pytest.fixture
def app():
    app = create_app()
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()  # ✅ Add this
        db.drop_all()
```

### Issue 2: Import Errors

**Symptom:** `ModuleNotFoundError: No module named 'app'`

**Fix:** Run pytest from project root:
```bash
cd c:\Users\bobok\projectTA
python run_tests.py
```

### Issue 3: Database Already Exists

**Symptom:** `Table 'users' already exists`

**Fix:** Use in-memory SQLite untuk tests:
```python
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
```

---

## 📚 Resources

### Documentation
- [pytest documentation](https://docs.pytest.org/)
- [Flask testing](https://flask.palletsprojects.com/en/2.3.x/testing/)
- [SQLAlchemy testing](https://docs.sqlalchemy.org/en/14/orm/session_transaction.html)

### Tools
- **pytest:** Test framework
- **pytest-cov:** Coverage reporting
- **pytest-flask:** Flask-specific fixtures
- **faker:** Generate fake test data
- **factory-boy:** Test data factories

---

## ✅ Checklist Sebelum Deploy

- [ ] All critical tests pass
- [ ] Coverage > 80%
- [ ] No security vulnerabilities (run `bandit -r app/`)
- [ ] No SQL injection risks
- [ ] CSRF protection enabled
- [ ] All endpoints have authorization checks
- [ ] Input validation on all forms
- [ ] Error handling comprehensive
- [ ] Logging configured
- [ ] Monitoring setup

---

**Happy Testing! 🚀**

For questions or issues, refer to DEBUG_REPORT.md or create an issue in the repository.
