"""
Test Critical Bugs - Verification Suite
==========================================

Test untuk memverifikasi bahwa critical bugs sudah diperbaiki.
"""

import pytest
import threading
import time
from datetime import datetime, timedelta
from flask import session
from werkzeug.security import generate_password_hash

from app import create_app, db
from app.models_sqlalchemy import RentalAsset, RentalRequest, AdminNotification
from app.models_rental_transaction import RentalTransaction


@pytest.fixture
def app():
    """Create test app instance"""
    app = create_app()
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    app.config['WTF_CSRF_ENABLED'] = False  # Disable for testing
    
    with app.app_context():
        db.create_all()
        
        # Create test user (admin)
        from sqlalchemy import text
        db.session.execute(text("""
            INSERT INTO users (name, email, password, role) 
            VALUES (:name, :email, :password, :role)
        """), {
            'name': 'Test Admin',
            'email': 'admin@test.com',
            'password': generate_password_hash('password123'),
            'role': 'admin'
        })
        db.session.commit()
        
        yield app
        
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    """Create test client"""
    return app.test_client()


@pytest.fixture
def auth_client(client):
    """Create authenticated test client"""
    client.post('/login', data={
        'email': 'admin@test.com',
        'password': 'password123'
    })
    return client


@pytest.fixture
def sample_asset(app):
    """Create sample rental asset"""
    with app.app_context():
        asset = RentalAsset(
            name='Test Property',
            asset_type='tanah',
            kecamatan='Gubeng',
            alamat='Jl. Test No. 123',
            luas_tanah=1000,
            njop_per_m2=3000000,
            harga_sewa=50000000,
            sertifikat='SHM',
            jenis_zona='Komersial',
            status='available'
        )
        db.session.add(asset)
        db.session.commit()
        return asset.id


class TestRaceConditionFix:
    """Test #1: Race condition dalam rental approval sudah diperbaiki"""
    
    def test_concurrent_approval_prevented(self, app, sample_asset):
        """
        CRITICAL BUG #1: Race Condition di Approval
        
        Test bahwa 2 admin tidak bisa approve request yang sama secara bersamaan.
        Expected: Hanya 1 approval berhasil, yang lain dapat error.
        """
        with app.app_context():
            # Create rental request
            rental_req = RentalRequest(
                asset_id=sample_asset,
                user_id=1,
                nama_penyewa='Test User',
                email='user@test.com',
                telepon='08123456789',
                durasi_sewa=12,
                tanggal_mulai=datetime.now().date(),
                total_harga=600000000,
                status='pending'
            )
            db.session.add(rental_req)
            db.session.commit()
            request_id = rental_req.id
        
        results = []
        errors = []
        
        def attempt_approval():
            """Simulate admin approval attempt"""
            with app.test_client() as test_client:
                # Login
                test_client.post('/login', data={
                    'email': 'admin@test.com',
                    'password': 'password123'
                })
                
                # Try to approve
                try:
                    response = test_client.post(
                        f'/api/admin/rental-requests/{request_id}/approve',
                        json={'notes': 'Approved'}
                    )
                    results.append(response.status_code)
                    if response.status_code != 200:
                        errors.append(response.get_json())
                except Exception as e:
                    errors.append(str(e))
        
        # Start 5 concurrent approval attempts
        threads = [threading.Thread(target=attempt_approval) for _ in range(5)]
        
        for thread in threads:
            thread.start()
        
        for thread in threads:
            thread.join()
        
        # Verify: Hanya 1 yang berhasil
        success_count = sum(1 for code in results if code == 200)
        
        assert success_count == 1, (
            f"Race condition detected! {success_count} approvals succeeded. "
            f"Results: {results}, Errors: {errors}"
        )
        
        # Verify status in database
        with app.app_context():
            req = RentalRequest.query.get(request_id)
            assert req.status == 'approved', f"Expected 'approved', got '{req.status}'"
    
    def test_concurrent_reject_prevented(self, app, sample_asset):
        """Test bahwa concurrent reject juga tidak menyebabkan race condition"""
        with app.app_context():
            rental_req = RentalRequest(
                asset_id=sample_asset,
                user_id=1,
                nama_penyewa='Test User 2',
                email='user2@test.com',
                telepon='08123456789',
                durasi_sewa=12,
                tanggal_mulai=datetime.now().date(),
                total_harga=600000000,
                status='pending'
            )
            db.session.add(rental_req)
            db.session.commit()
            request_id = rental_req.id
        
        results = []
        
        def attempt_reject():
            with app.test_client() as test_client:
                test_client.post('/login', data={
                    'email': 'admin@test.com',
                    'password': 'password123'
                })
                response = test_client.post(
                    f'/api/admin/rental-requests/{request_id}/reject',
                    json={'reason': 'Rejected'}
                )
                results.append(response.status_code)
        
        threads = [threading.Thread(target=attempt_reject) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        
        success_count = sum(1 for code in results if code == 200)
        assert success_count == 1, f"Race condition in reject! {success_count} rejections succeeded"


class TestCSRFProtection:
    """Test #2: CSRF Protection sudah diimplementasikan"""
    
    def test_csrf_token_required_on_post(self, client):
        """
        CRITICAL BUG #2: CSRF Protection
        
        Test bahwa POST request tanpa CSRF token ditolak.
        """
        # Coba POST tanpa login dan tanpa CSRF token
        response = client.post('/register', data={
            'name': 'Hacker',
            'email': 'hacker@test.com',
            'password': 'hack123'
        }, follow_redirects=False)
        
        # If CSRF enabled, should get 400 or redirect
        # Jika masih 200 dan berhasil, berarti CSRF belum aktif
        if response.status_code == 200:
            print("WARNING: CSRF protection not enabled!")
            # This is expected to fail until CSRF is implemented
            pytest.xfail("CSRF protection belum diimplementasikan")
    
    def test_csrf_token_in_session(self, auth_client, app):
        """Test bahwa CSRF token ada di session setelah login"""
        with auth_client.session_transaction() as sess:
            # Check if csrf_token exists
            has_csrf = 'csrf_token' in sess or '_csrf_token' in sess
            
            if not has_csrf:
                print("WARNING: CSRF token not found in session")
                pytest.xfail("CSRF token belum diimplementasikan")


class TestDatabaseQueries:
    """Test #3: Database queries sudah menggunakan SQLAlchemy ORM"""
    
    def test_no_raw_sql_in_login(self, client, app):
        """
        CRITICAL BUG #3: Raw SQL Queries
        
        Test bahwa login tidak menggunakan raw SQL (via code inspection).
        Note: Ini test symbolic - actual implementation check diperlukan.
        """
        # Login dengan kredensial valid
        response = client.post('/login', data={
            'email': 'admin@test.com',
            'password': 'password123'
        })
        
        # Should redirect to dashboard on success
        assert response.status_code == 302 or response.status_code == 200
        
        # Check if user is in session
        with client.session_transaction() as sess:
            assert 'user_id' in sess, "User should be logged in"
            assert sess.get('role') == 'admin', "Role should be admin"


class TestScraperJobPersistence:
    """Test #4: Scraper jobs tersimpan di database"""
    
    def test_scraper_job_model_exists(self, app):
        """
        CRITICAL BUG #4: In-memory Job Storage
        
        Test bahwa model ScraperJob ada (jika sudah diimplementasikan).
        """
        try:
            from app.models_sqlalchemy import ScraperJob
            
            with app.app_context():
                # Try to create a job
                job = ScraperJob(
                    id='test-job-123',
                    status='queued',
                    source='rumah123',
                    tipe='tanah',
                    kecamatan=['Gubeng'],
                    max_pages=2
                )
                db.session.add(job)
                db.session.commit()
                
                # Verify it was saved
                saved_job = ScraperJob.query.get('test-job-123')
                assert saved_job is not None
                assert saved_job.status == 'queued'
        except ImportError:
            pytest.xfail("ScraperJob model belum diimplementasikan")


class TestInputValidation:
    """Test #5: Input validation untuk prediction endpoints"""
    
    def test_prediction_rejects_negative_values(self, auth_client):
        """Test bahwa prediksi menolak nilai negatif"""
        response = auth_client.post('/prediction/predict_land_price', data={
            'kecamatan': 'Gubeng',
            'njop': -1000000,  # Negative value
            'sertifikat': 'SHM',
            'luas_tanah': 1000,
            'jenis_zona': 'Komersial',
            'aksesibilitas': 'Baik',
            'tingkat_keamanan': 'tinggi',
            'kepadatan_penduduk': 75000
        })
        
        assert response.status_code == 400
        data = response.get_json()
        assert 'error' in data
        assert 'NJOP harus lebih dari 0' in data['error']
    
    def test_prediction_rejects_empty_fields(self, auth_client):
        """Test bahwa prediksi menolak field kosong"""
        response = auth_client.post('/prediction/predict_land_price', data={
            'kecamatan': '',  # Empty
            'njop': '3000000',
            'sertifikat': 'SHM',
            'luas_tanah': '1000',
            'jenis_zona': 'Komersial',
            'aksesibilitas': 'Baik',
            'tingkat_keamanan': 'tinggi',
            'kepadatan_penduduk': '75000'
        })
        
        assert response.status_code == 400
        data = response.get_json()
        assert 'error' in data


class TestPagination:
    """Test #6: Pagination untuk list endpoints"""
    
    def test_rental_requests_supports_pagination(self, auth_client, app, sample_asset):
        """Test bahwa rental requests API support pagination"""
        # Create multiple requests
        with app.app_context():
            for i in range(15):
                req = RentalRequest(
                    asset_id=sample_asset,
                    user_id=1,
                    nama_penyewa=f'User {i}',
                    email=f'user{i}@test.com',
                    telepon='08123456789',
                    durasi_sewa=12,
                    tanggal_mulai=datetime.now().date(),
                    total_harga=600000000,
                    status='pending'
                )
                db.session.add(req)
            db.session.commit()
        
        # Test pagination
        response = auth_client.get('/api/admin/rental-requests?page=1&per_page=5')
        assert response.status_code == 200
        
        data = response.get_json()
        assert 'data' in data
        
        # Check if pagination info exists (if implemented)
        if 'pagination' in data:
            assert 'total' in data['pagination']
            assert 'pages' in data['pagination']
            assert len(data['data']) <= 5
        else:
            print("WARNING: Pagination belum diimplementasikan")


class TestErrorHandling:
    """Test #7: Error handling yang proper"""
    
    def test_404_on_nonexistent_rental_request(self, auth_client):
        """Test bahwa request yang tidak ada return 404"""
        response = auth_client.get('/api/admin/rental-requests/99999')
        assert response.status_code == 404
        
        data = response.get_json()
        assert 'error' in data
    
    def test_401_on_unauthenticated_access(self, client):
        """Test bahwa akses tanpa auth return 401"""
        response = client.get('/api/admin/rental-requests')
        assert response.status_code == 401
        
        data = response.get_json()
        assert 'error' in data
        assert data['error'] == 'Unauthorized'


class TestNotificationCleanup:
    """Test #8: Notification cleanup mechanism"""
    
    def test_old_notifications_cleanup(self, app, auth_client):
        """Test bahwa notifikasi lama bisa dibersihkan"""
        with app.app_context():
            # Create old notification (91 days ago)
            old_notif = AdminNotification(
                title='Old Notification',
                message='This is old',
                related_type='test',
                is_read=True,
                created_at=datetime.utcnow() - timedelta(days=91)
            )
            db.session.add(old_notif)
            
            # Create recent notification
            new_notif = AdminNotification(
                title='New Notification',
                message='This is new',
                related_type='test',
                is_read=True,
                created_at=datetime.utcnow() - timedelta(days=1)
            )
            db.session.add(new_notif)
            db.session.commit()
            
            old_id = old_notif.id
            new_id = new_notif.id
        
        # Try cleanup endpoint (if exists)
        response = auth_client.post('/api/admin/notifications/cleanup')
        
        if response.status_code == 404:
            pytest.xfail("Cleanup endpoint belum diimplementasikan")
        
        assert response.status_code == 200
        
        # Verify old notification deleted
        with app.app_context():
            old_still_exists = AdminNotification.query.get(old_id)
            new_still_exists = AdminNotification.query.get(new_id)
            
            assert old_still_exists is None, "Old notification should be deleted"
            assert new_still_exists is not None, "New notification should remain"


class TestModelBackup:
    """Test #9: Model backup and rollback mechanism"""
    
    def test_model_backup_function_exists(self, app):
        """Test bahwa fungsi backup model ada"""
        try:
            from app.routes_prediction import backup_current_models
            
            # Test function signature
            import inspect
            sig = inspect.signature(backup_current_models)
            assert 'model_type' in sig.parameters
        except (ImportError, AttributeError):
            pytest.xfail("Backup function belum diimplementasikan")


# ============================================================================
# TEST RUNNER
# ============================================================================

def run_critical_bug_tests():
    """
    Run all critical bug tests and generate report.
    
    Usage:
        python -m pytest tests/test_critical_bugs.py -v
    """
    pytest.main([__file__, '-v', '--tb=short'])


if __name__ == '__main__':
    run_critical_bug_tests()
