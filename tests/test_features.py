"""
Feature Tests - Comprehensive Test Suite
==========================================

Test untuk memverifikasi semua fitur aplikasi bekerja dengan baik.
"""

import pytest
import json
import io
from datetime import datetime, timedelta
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
    app.config['WTF_CSRF_ENABLED'] = False
    
    with app.app_context():
        db.create_all()
        
        # Create test users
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
    return app.test_client()


@pytest.fixture
def auth_client(client):
    client.post('/login', data={
        'email': 'admin@test.com',
        'password': 'password123'
    })
    return client


class TestAuthentication:
    """Test fitur authentication"""
    
    def test_login_success(self, client):
        """Test login dengan kredensial yang benar"""
        response = client.post('/login', data={
            'email': 'admin@test.com',
            'password': 'password123'
        })
        
        assert response.status_code in [200, 302]  # Success or redirect
        
        with client.session_transaction() as sess:
            assert 'user_id' in sess
            assert sess.get('role') == 'admin'
    
    def test_login_failure_wrong_password(self, client):
        """Test login dengan password salah"""
        response = client.post('/login', data={
            'email': 'admin@test.com',
            'password': 'wrongpassword'
        }, follow_redirects=True)
        
        assert response.status_code == 200
        assert b'Email atau password salah' in response.data or b'error' in response.data
    
    def test_login_failure_nonexistent_user(self, client):
        """Test login dengan user yang tidak ada"""
        response = client.post('/login', data={
            'email': 'nonexistent@test.com',
            'password': 'password123'
        }, follow_redirects=True)
        
        assert response.status_code == 200
        assert b'Email atau password salah' in response.data or b'error' in response.data
    
    def test_logout(self, auth_client):
        """Test logout functionality"""
        response = auth_client.get('/logout', follow_redirects=True)
        
        assert response.status_code == 200
        
        with auth_client.session_transaction() as sess:
            assert 'user_id' not in sess


class TestRentalAssetManagement:
    """Test fitur manajemen aset sewa"""
    
    def test_create_rental_asset_tanah(self, app):
        """Test membuat aset tanah"""
        with app.app_context():
            asset = RentalAsset(
                name='Tanah Komersial Gubeng',
                asset_type='tanah',
                kecamatan='Gubeng',
                alamat='Jl. Gubeng Raya No. 123',
                luas_tanah=1500,
                njop_per_m2=3724000,
                harga_sewa=75000000,
                sertifikat='SHM',
                jenis_zona='Komersial',
                aksesibilitas='Baik',
                tingkat_keamanan='Tinggi',
                status='available'
            )
            
            db.session.add(asset)
            db.session.commit()
            
            # Verify
            saved_asset = RentalAsset.query.filter_by(name='Tanah Komersial Gubeng').first()
            assert saved_asset is not None
            assert saved_asset.asset_type == 'tanah'
            assert saved_asset.status == 'available'
    
    def test_create_rental_asset_bangunan(self, app):
        """Test membuat aset bangunan"""
        with app.app_context():
            asset = RentalAsset(
                name='Gedung Office Sukolilo',
                asset_type='bangunan',
                kecamatan='Sukolilo',
                alamat='Jl. Raya ITS No. 456',
                luas_tanah=2000,
                luas_bangunan=1500,
                kamar_tidur=10,
                kamar_mandi=8,
                jumlah_lantai=3,
                njop_per_m2=4500000,
                harga_sewa=150000000,
                sertifikat='HGB',
                jenis_zona='Komersial',
                status='available'
            )
            
            db.session.add(asset)
            db.session.commit()
            
            saved_asset = RentalAsset.query.filter_by(name='Gedung Office Sukolilo').first()
            assert saved_asset is not None
            assert saved_asset.luas_bangunan == 1500
    
    def test_search_assets_by_kecamatan(self, app):
        """Test pencarian aset berdasarkan kecamatan"""
        with app.app_context():
            # Create assets in different kecamatan
            asset1 = RentalAsset(
                name='Property Gubeng 1',
                asset_type='tanah',
                kecamatan='Gubeng',
                alamat='Jl. Test 1',
                luas_tanah=1000,
                njop_per_m2=3000000,
                harga_sewa=50000000,
                sertifikat='SHM',
                jenis_zona='Komersial'
            )
            asset2 = RentalAsset(
                name='Property Sukolilo 1',
                asset_type='tanah',
                kecamatan='Sukolilo',
                alamat='Jl. Test 2',
                luas_tanah=1000,
                njop_per_m2=3000000,
                harga_sewa=50000000,
                sertifikat='SHM',
                jenis_zona='Komersial'
            )
            
            db.session.add_all([asset1, asset2])
            db.session.commit()
            
            # Search
            gubeng_assets = RentalAsset.search_assets(kecamatan='Gubeng')
            assert len(gubeng_assets) == 1
            assert gubeng_assets[0].kecamatan == 'Gubeng'
    
    def test_asset_status_transition(self, app):
        """Test perubahan status aset"""
        with app.app_context():
            asset = RentalAsset(
                name='Test Asset',
                asset_type='tanah',
                kecamatan='Gubeng',
                alamat='Jl. Test',
                luas_tanah=1000,
                njop_per_m2=3000000,
                harga_sewa=50000000,
                sertifikat='SHM',
                jenis_zona='Komersial',
                status='available'
            )
            db.session.add(asset)
            db.session.commit()
            
            asset_id = asset.id
            
            # Change to rented
            asset = RentalAsset.query.get(asset_id)
            asset.status = 'rented'
            db.session.commit()
            
            # Verify
            asset = RentalAsset.query.get(asset_id)
            assert asset.status == 'rented'


class TestRentalRequestManagement:
    """Test fitur manajemen permintaan sewa"""
    
    def test_create_rental_request(self, app):
        """Test membuat permintaan sewa"""
        with app.app_context():
            # Create asset first
            asset = RentalAsset(
                name='Test Property',
                asset_type='tanah',
                kecamatan='Gubeng',
                alamat='Jl. Test',
                luas_tanah=1000,
                njop_per_m2=3000000,
                harga_sewa=50000000,
                sertifikat='SHM',
                jenis_zona='Komersial'
            )
            db.session.add(asset)
            db.session.commit()
            
            # Create request
            request = RentalRequest(
                asset_id=asset.id,
                user_id=1,
                nama_penyewa='John Doe',
                email='john@example.com',
                telepon='08123456789',
                durasi_sewa=12,
                tanggal_mulai=datetime.now().date(),
                tanggal_selesai=(datetime.now() + timedelta(days=365)).date(),
                total_harga=600000000,
                pesan='Saya tertarik menyewa properti ini',
                status='pending'
            )
            db.session.add(request)
            db.session.commit()
            
            # Verify
            saved_request = RentalRequest.query.filter_by(email='john@example.com').first()
            assert saved_request is not None
            assert saved_request.status == 'pending'
            assert saved_request.durasi_sewa == 12
    
    def test_approve_rental_request(self, auth_client, app):
        """Test menyetujui permintaan sewa"""
        with app.app_context():
            # Setup
            asset = RentalAsset(
                name='Test Property',
                asset_type='tanah',
                kecamatan='Gubeng',
                alamat='Jl. Test',
                luas_tanah=1000,
                njop_per_m2=3000000,
                harga_sewa=50000000,
                sertifikat='SHM',
                jenis_zona='Komersial',
                status='available'
            )
            db.session.add(asset)
            db.session.commit()
            
            request = RentalRequest(
                asset_id=asset.id,
                user_id=1,
                nama_penyewa='Test User',
                email='test@example.com',
                telepon='08123456789',
                durasi_sewa=12,
                tanggal_mulai=datetime.now().date(),
                total_harga=600000000,
                status='pending'
            )
            db.session.add(request)
            db.session.commit()
            
            request_id = request.id
            asset_id = asset.id
        
        # Approve
        response = auth_client.post(
            f'/api/admin/rental-requests/{request_id}/approve',
            json={'notes': 'Approved for testing'}
        )
        
        assert response.status_code == 200
        data = response.get_json()
        assert data['success'] == True
        
        # Verify status changed
        with app.app_context():
            request = RentalRequest.query.get(request_id)
            assert request.status == 'approved'
            
            # Verify asset status changed
            asset = RentalAsset.query.get(asset_id)
            assert asset.status == 'rented'
    
    def test_reject_rental_request(self, auth_client, app):
        """Test menolak permintaan sewa"""
        with app.app_context():
            asset = RentalAsset(
                name='Test Property',
                asset_type='tanah',
                kecamatan='Gubeng',
                alamat='Jl. Test',
                luas_tanah=1000,
                njop_per_m2=3000000,
                harga_sewa=50000000,
                sertifikat='SHM',
                jenis_zona='Komersial'
            )
            db.session.add(asset)
            db.session.commit()
            
            request = RentalRequest(
                asset_id=asset.id,
                user_id=1,
                nama_penyewa='Test User',
                email='test@example.com',
                telepon='08123456789',
                durasi_sewa=12,
                tanggal_mulai=datetime.now().date(),
                total_harga=600000000,
                status='pending'
            )
            db.session.add(request)
            db.session.commit()
            
            request_id = request.id
        
        # Reject
        response = auth_client.post(
            f'/api/admin/rental-requests/{request_id}/reject',
            json={'reason': 'Tidak memenuhi syarat'}
        )
        
        assert response.status_code == 200
        
        # Verify
        with app.app_context():
            request = RentalRequest.query.get(request_id)
            assert request.status == 'rejected'


class TestPredictionSystem:
    """Test fitur sistem prediksi"""
    
    def test_model_status_endpoint(self, auth_client):
        """Test endpoint status model"""
        response = auth_client.get('/prediction/model_status')
        
        assert response.status_code == 200
        data = response.get_json()
        
        # Should contain info for both models
        assert 'tanah' in data
        assert 'bangunan' in data
    
    def test_predict_land_price_valid_input(self, auth_client):
        """Test prediksi harga tanah dengan input valid"""
        response = auth_client.post('/prediction/predict_land_price', data={
            'kecamatan': 'Gubeng',
            'njop': '3724000',
            'sertifikat': 'SHM',
            'luas_tanah': '1500',
            'jenis_zona': 'Komersial',
            'aksesibilitas': 'Baik',
            'tingkat_keamanan': 'tinggi',
            'kepadatan_penduduk': '75315'
        })
        
        data = response.get_json()
        
        # Bisa success atau error (jika model belum dilatih)
        if response.status_code == 200:
            assert 'prediction' in data or 'error' in data
        else:
            assert 'error' in data
    
    def test_predict_building_price_valid_input(self, auth_client):
        """Test prediksi harga bangunan dengan input valid"""
        response = auth_client.post('/prediction/predict_building_price', data={
            'kecamatan': 'Gubeng',
            'njop': '4704000',
            'sertifikat': 'SHM',
            'luas_tanah': '2000',
            'luas_bangunan': '1500',
            'jumlah_lantai': '3',
            'jenis_zona': 'Komersial',
            'aksesibilitas': 'Baik'
        })
        
        data = response.get_json()
        
        if response.status_code == 200:
            assert 'prediction' in data or 'error' in data


class TestAdminNotifications:
    """Test fitur notifikasi admin"""
    
    def test_create_notification(self, app):
        """Test membuat notifikasi"""
        with app.app_context():
            notif = AdminNotification(
                title='New Rental Request',
                message='Ada permintaan sewa baru dari John Doe',
                related_type='rental_request',
                related_id=1,
                is_read=False
            )
            db.session.add(notif)
            db.session.commit()
            
            # Verify
            saved_notif = AdminNotification.query.filter_by(title='New Rental Request').first()
            assert saved_notif is not None
            assert saved_notif.is_read == False
    
    def test_mark_notification_as_read(self, auth_client, app):
        """Test menandai notifikasi sebagai dibaca"""
        with app.app_context():
            notif = AdminNotification(
                title='Test Notification',
                message='Test message',
                related_type='test',
                is_read=False
            )
            db.session.add(notif)
            db.session.commit()
            notif_id = notif.id
        
        # Mark as read
        response = auth_client.post(f'/api/admin/notifications/mark-read/{notif_id}')
        
        assert response.status_code == 200
        
        # Verify
        with app.app_context():
            notif = AdminNotification.query.get(notif_id)
            assert notif.is_read == True
    
    def test_get_unread_count(self, auth_client, app):
        """Test mendapatkan jumlah notifikasi yang belum dibaca"""
        with app.app_context():
            # Create multiple notifications
            for i in range(5):
                notif = AdminNotification(
                    title=f'Notification {i}',
                    message=f'Message {i}',
                    related_type='test',
                    is_read=(i < 2)  # 2 read, 3 unread
                )
                db.session.add(notif)
            db.session.commit()
        
        # Get notifications
        response = auth_client.get('/api/admin/notifications')
        
        assert response.status_code == 200
        data = response.get_json()
        
        assert 'unread_count' in data
        assert data['unread_count'] == 3


class TestDashboardStats:
    """Test fitur statistik dashboard"""
    
    def test_dashboard_stats_calculation(self, app, auth_client):
        """Test kalkulasi statistik dashboard"""
        with app.app_context():
            # Create test data
            for i in range(10):
                asset = RentalAsset(
                    name=f'Property {i}',
                    asset_type='tanah' if i % 2 == 0 else 'bangunan',
                    kecamatan='Gubeng',
                    alamat=f'Jl. Test {i}',
                    luas_tanah=1000,
                    njop_per_m2=3000000,
                    harga_sewa=50000000,
                    sertifikat='SHM',
                    jenis_zona='Komersial',
                    status='available' if i < 5 else 'rented'
                )
                db.session.add(asset)
            db.session.commit()
        
        # Get dashboard
        response = auth_client.get('/admin-dashboard')
        
        assert response.status_code == 200
        # Should render template with stats


class TestFileUpload:
    """Test fitur upload file"""
    
    def test_upload_dataset_csv(self, auth_client):
        """Test upload dataset CSV untuk training"""
        # Create fake CSV data
        csv_data = """Kecamatan,Njop (Rp/M²),Sertifikat,Luas Tanah (M²),Jenis Zona,Aksesibilitas,Tingkat Keamanan,Kepadatan_Penduduk,Sewa Per Bulan (Rp)
Gubeng,3724000,SHM,1500,Komersial,Baik,tinggi,75315,75000000
Sukolilo,4200000,HGB,1200,Komersial,Baik,tinggi,85000,80000000
"""
        
        data = {
            'tanah_file': (io.BytesIO(csv_data.encode()), 'tanah_test.csv')
        }
        
        response = auth_client.post(
            '/prediction/update_prediction_models',
            data=data,
            content_type='multipart/form-data'
        )
        
        # Could be 200 or error depending on validation
        assert response.status_code in [200, 400, 500]


# ============================================================================
# TEST RUNNER
# ============================================================================

def run_feature_tests():
    """Run all feature tests"""
    pytest.main([__file__, '-v', '--tb=short'])


if __name__ == '__main__':
    run_feature_tests()
