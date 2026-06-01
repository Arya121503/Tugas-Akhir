import os
import sys
import pandas as pd
import numpy as np
import joblib
import json
from datetime import datetime
from flask import Blueprint, request, jsonify, current_app, render_template, flash, redirect, url_for, session
from werkzeug.utils import secure_filename
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.preprocessing import StandardScaler, LabelEncoder
import xgboost as xgb
from catboost import CatBoostRegressor

from ops.dataset_registry import ingest_dataset
from app.airflow_trigger import trigger_dag_run

# Import sistem prediksi yang sudah distandarisasi
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
from .prediction_system import prediction_system

prediction_bp = Blueprint('prediction', __name__)

# Konfigurasi upload
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'csv'}


def _require_admin():
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({'success': False, 'error': 'Unauthorized'}), 401
    return None

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@prediction_bp.route('/predict_land_price', methods=['POST'])
def predict_land_price():
    """Predict land rental price using standardized prediction system"""
    try:
        # Validasi dan dapatkan data form
        try:
            # Validasi field string yang diperlukan
            kecamatan = request.form.get('kecamatan', '').strip()
            sertifikat = request.form.get('sertifikat', '').strip()
            jenis_zona = request.form.get('jenis_zona', '').strip()
            aksesibilitas = request.form.get('aksesibilitas', '').strip()
            tingkat_keamanan = request.form.get('tingkat_keamanan', '').strip()
            
            if not all([kecamatan, sertifikat, jenis_zona, aksesibilitas, tingkat_keamanan]):
                return jsonify({'error': 'Semua field dropdown harus diisi'}), 400
            
            # Validasi dan konversi field numerik
            njop_str = request.form.get('njop', '').strip()
            luas_tanah_str = request.form.get('luas_tanah', '').strip()
            kepadatan_penduduk_str = request.form.get('kepadatan_penduduk', '').strip()
            
            if not all([njop_str, luas_tanah_str, kepadatan_penduduk_str]):
                return jsonify({'error': 'Semua field numerik harus diisi'}), 400
            
            # Konversi ke nilai numerik
            njop = float(njop_str)
            luas_tanah = float(luas_tanah_str)
            kepadatan_penduduk = float(kepadatan_penduduk_str)
            
            # Validasi range
            if njop <= 0:
                return jsonify({'error': 'NJOP harus lebih dari 0'}), 400
            if luas_tanah <= 0:
                return jsonify({'error': 'Luas tanah harus lebih dari 0'}), 400
            if kepadatan_penduduk <= 0:
                return jsonify({'error': 'Kepadatan penduduk harus lebih dari 0'}), 400
                
        except ValueError as ve:
            return jsonify({'error': f'Format input tidak valid: {str(ve)}'}), 400
        
        # Siapkan data untuk prediksi
        input_data = {
            'kecamatan': kecamatan,
            'njop': njop,
            'sertifikat': sertifikat,
            'luas_tanah': luas_tanah,
            'jenis_zona': jenis_zona,
            'aksesibilitas': aksesibilitas,
            'tingkat_keamanan': tingkat_keamanan,
            'kepadatan_penduduk': kepadatan_penduduk
        }
        
        # Lakukan prediksi menggunakan sistem prediksi terstandarisasi
        result = prediction_system.predict_land_price(input_data)
        
        if result['success']:
            return jsonify(result)
        else:
            return jsonify({'error': result['error']}), 500
        
    except Exception as e:
        current_app.logger.error(f"Error in land price prediction: {str(e)}")
        return jsonify({'error': f'Gagal melakukan prediksi: {str(e)}'}), 500

@prediction_bp.route('/predict_building_price', methods=['POST'])
def predict_building_price():
    """Predict building rental price using standardized prediction system"""
    try:
        # Validasi dan dapatkan data form
        try:
            # Validasi field string yang diperlukan untuk bangunan
            # NOTE: Model bangunan tidak memerlukan tingkat_keamanan dan kepadatan_penduduk
            kecamatan = request.form.get('kecamatan', '').strip()
            sertifikat = request.form.get('sertifikat', '').strip()
            jenis_zona = request.form.get('jenis_zona', '').strip()
            aksesibilitas = request.form.get('aksesibilitas', '').strip()
            
            if not all([kecamatan, sertifikat, jenis_zona, aksesibilitas]):
                return jsonify({'error': 'Semua field dropdown harus diisi'}), 400
            
            # Validasi dan konversi field numerik
            njop_str = request.form.get('njop', '').strip()
            luas_tanah_str = request.form.get('luas_tanah', '').strip()
            luas_bangunan_str = request.form.get('luas_bangunan', '').strip()
            jumlah_lantai_str = request.form.get('jumlah_lantai', '').strip()
            
            if not all([njop_str, luas_tanah_str, luas_bangunan_str, jumlah_lantai_str]):
                return jsonify({'error': 'Semua field numerik harus diisi'}), 400
            
            # Konversi ke nilai numerik
            njop = float(njop_str)
            luas_tanah = float(luas_tanah_str)
            luas_bangunan = float(luas_bangunan_str)
            jumlah_lantai = int(jumlah_lantai_str)
            
            # Validasi range
            if njop <= 0:
                return jsonify({'error': 'NJOP harus lebih dari 0'}), 400
            if luas_tanah <= 0:
                return jsonify({'error': 'Luas tanah harus lebih dari 0'}), 400
            if luas_bangunan <= 0:
                return jsonify({'error': 'Luas bangunan harus lebih dari 0'}), 400
            if jumlah_lantai <= 0 or jumlah_lantai > 10:
                return jsonify({'error': 'Jumlah lantai harus antara 1-10'}), 400
                
        except ValueError as ve:
            return jsonify({'error': f'Format input tidak valid: {str(ve)}'}), 400
        
        # Siapkan data untuk prediksi (hanya field yang diperlukan untuk bangunan)
        input_data = {
            'kecamatan': kecamatan,
            'njop': njop,
            'sertifikat': sertifikat,
            'luas_tanah': luas_tanah,
            'luas_bangunan': luas_bangunan,
            'jumlah_lantai': jumlah_lantai,
            'jenis_zona': jenis_zona,
            'aksesibilitas': aksesibilitas
            # tingkat_keamanan dan kepadatan_penduduk tidak diperlukan untuk model bangunan
        }
        
        # Lakukan prediksi menggunakan sistem prediksi terstandarisasi
        result = prediction_system.predict_building_price(input_data)
        
        if result['success']:
            return jsonify(result)
        else:
            return jsonify({'error': result['error']}), 500
        
    except Exception as e:
        current_app.logger.error(f"Error in building price prediction: {str(e)}")
        return jsonify({'error': f'Gagal melakukan prediksi: {str(e)}'}), 500

@prediction_bp.route('/model_status', methods=['GET'])
def get_model_status():
    """Get status of available prediction models"""
    try:
        status = prediction_system.get_model_status()
        return jsonify(status)
    except Exception as e:
        current_app.logger.error(f"Error getting model status: {str(e)}")
        return jsonify({'error': f'Gagal mendapatkan status model: {str(e)}'}), 500

@prediction_bp.route('/update_prediction_models', methods=['POST'])
def update_prediction_models():
    """Update prediction models using uploaded CSV data with auto-training"""
    try:
        unauthorized = _require_admin()
        if unauthorized:
            return unauthorized

        airflow_enabled = (os.environ.get('AIRFLOW_TRIGGER_ENABLED') or '').lower() in {'1', 'true', 'yes'}
        airflow_trigger_only = (os.environ.get('AIRFLOW_TRIGGER_ONLY') or '').lower() in {'1', 'true', 'yes'}
        # Check if files were uploaded
        if 'tanah_file' not in request.files and 'bangunan_file' not in request.files:
            return jsonify({'error': 'Tidak ada file yang diunggah'}), 400
        
        results = {}
        uploaded_files = []
        
        # Process tanah file if uploaded
        if 'tanah_file' in request.files:
            tanah_file = request.files['tanah_file']
            if tanah_file and tanah_file.filename != '' and allowed_file(tanah_file.filename):
                try:
                    # Save file to data/raw directory
                    filename = secure_filename(tanah_file.filename)
                    tanah_file_path = os.path.join(current_app.root_path, '..', 'data', 'raw', f'tanah_data_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv')
                    os.makedirs(os.path.dirname(tanah_file_path), exist_ok=True)
                    tanah_file.save(tanah_file_path)

                    # Also ingest/version it for reuse (data/datasets/tanah/latest.csv + history)
                    try:
                        ingest_meta = ingest_dataset('tanah', tanah_file_path)
                    except Exception as e:
                        ingest_meta = {'error': str(e)}

                    results['tanah'] = {
                        'status': 'uploaded' if 'error' not in ingest_meta else 'failed',
                        'file_path': tanah_file_path,
                        'dataset_registry': ingest_meta,
                        'message': 'File tanah berhasil diunggah.' if 'error' not in ingest_meta else f"File tanah diunggah, tetapi ingest gagal: {ingest_meta['error']}"
                    }

                    if 'error' not in ingest_meta:
                        uploaded_files.append(('tanah', tanah_file_path))
                    
                except Exception as e:
                    results['tanah'] = {'error': f'Gagal memproses file tanah: {str(e)}'}
        
        # Process bangunan file if uploaded
        if 'bangunan_file' in request.files:
            bangunan_file = request.files['bangunan_file']
            if bangunan_file and bangunan_file.filename != '' and allowed_file(bangunan_file.filename):
                try:
                    # Save file to data/raw directory
                    filename = secure_filename(bangunan_file.filename)
                    bangunan_file_path = os.path.join(current_app.root_path, '..', 'data', 'raw', f'bangunan_data_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv')
                    os.makedirs(os.path.dirname(bangunan_file_path), exist_ok=True)
                    bangunan_file.save(bangunan_file_path)

                    # Also ingest/version it for reuse
                    try:
                        ingest_meta = ingest_dataset('bangunan', bangunan_file_path)
                    except Exception as e:
                        ingest_meta = {'error': str(e)}

                    results['bangunan'] = {
                        'status': 'uploaded' if 'error' not in ingest_meta else 'failed',
                        'file_path': bangunan_file_path,
                        'dataset_registry': ingest_meta,
                        'message': 'File bangunan berhasil diunggah.' if 'error' not in ingest_meta else f"File bangunan diunggah, tetapi ingest gagal: {ingest_meta['error']}"
                    }

                    if 'error' not in ingest_meta:
                        uploaded_files.append(('bangunan', bangunan_file_path))
                    
                except Exception as e:
                    results['bangunan'] = {'error': f'Gagal memproses file bangunan: {str(e)}'}
        
        # Auto-train models if files were uploaded successfully
        if uploaded_files:
            response_payload = {
                'success': True,
                'tanah': results.get('tanah'),
                'bangunan': results.get('bangunan'),
                'results': results,
                'message': 'File berhasil diunggah dan dataset registry telah diperbarui.'
            }

            # If configured, trigger Airflow so model training can proceed asynchronously.
            if airflow_enabled:
                airflow_base_url = os.environ.get('AIRFLOW_BASE_URL', 'http://localhost:8080')
                airflow_username = os.environ.get('AIRFLOW_USERNAME', 'admin')
                airflow_password = os.environ.get('AIRFLOW_PASSWORD', 'admin')
                airflow_dag_id = os.environ.get('AIRFLOW_DAG_ID', 'projectta_model_update')

                airflow_trigger_result = trigger_dag_run(
                    base_url=airflow_base_url,
                    dag_id=airflow_dag_id,
                    username=airflow_username,
                    password=airflow_password,
                    conf={
                        'source': 'web_upload',
                        'note': 'trigger_only' if airflow_trigger_only else 'web_upload',
                        'uploaded_files': [t for t, _ in uploaded_files],
                    },
                )
                response_payload['airflow'] = airflow_trigger_result
                response_payload['message'] = 'File berhasil diunggah. Training akan diproses oleh Airflow.'

            return jsonify(response_payload)

        if results:
            return jsonify({
                'success': False,
                'tanah': results.get('tanah'),
                'bangunan': results.get('bangunan'),
                'results': results,
                'message': 'Satu atau lebih file gagal diingest ke dataset registry.'
            }), 400

            # LEGACY: auto_train_from_uploads removed. All training now via Airflow DAG or ops.dataset_registry.
            # SECTION REMOVED: no further training is attempted here.


        # If no files were uploaded successfully
        return jsonify({
            'success': False,
            'results': results,
            'message': 'Tidak ada file yang berhasil diunggah'
        }), 400
    except Exception as e:
        current_app.logger.error(f"Error updating models: {str(e)}")
        return jsonify({'error': f'Gagal memperbarui model: {str(e)}'}), 500



@prediction_bp.route('/dataset_versions', methods=['GET'])
def dataset_versions():
    """List ingested dataset versions for selection in UI."""
    unauthorized = _require_admin()
    if unauthorized:
        return unauthorized

    dataset_type = (request.args.get('type') or '').strip().lower()
    if dataset_type not in {'tanah', 'bangunan'}:
        return jsonify({'success': False, 'error': 'Invalid dataset type'}), 400

    try:
        from ops.dataset_registry import list_versions_with_metadata
        project_root = os.path.abspath(os.path.join(current_app.root_path, '..'))
        versions = list_versions_with_metadata(dataset_type, project_root=project_root)
        from ops.dataset_registry import latest_dataset_path, get_active_version
        latest_path = latest_dataset_path(dataset_type, project_root=project_root)
        active = get_active_version(dataset_type, project_root=project_root)
        return jsonify(
            {
                'success': True,
                'type': dataset_type,
                'versions': versions,
                'latest': str(latest_path),
                'active': active,
            }
        )
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@prediction_bp.route('/set_active_dataset', methods=['POST'])
def set_active_dataset():
    """Set latest.csv to a chosen dataset version."""
    unauthorized = _require_admin()
    if unauthorized:
        return unauthorized

    data = request.get_json(silent=True) or {}
    dataset_type = (data.get('type') or '').strip().lower()
    version_filename = (data.get('version') or '').strip()

    if dataset_type not in {'tanah', 'bangunan'}:
        return jsonify({'success': False, 'error': 'Invalid dataset type'}), 400
    if not version_filename:
        return jsonify({'success': False, 'error': 'Missing version filename'}), 400

    try:
        from ops.dataset_registry import set_latest_dataset
        project_root = os.path.abspath(os.path.join(current_app.root_path, '..'))
        result = set_latest_dataset(dataset_type, version_filename, project_root=project_root)
        return jsonify({'success': True, 'result': result})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@prediction_bp.route('/train_models_from_active', methods=['POST'])
def train_models_from_active():
    """Train models using active datasets (latest.csv) and reload in-memory models."""
    unauthorized = _require_admin()
    if unauthorized:
        return unauthorized

    from ops.dataset_registry import latest_dataset_path
    from ops.model_trainer import ModelTrainer

    project_root = os.path.abspath(os.path.join(current_app.root_path, '..'))

    tanah_latest = latest_dataset_path('tanah', project_root=project_root)
    bangunan_latest = latest_dataset_path('bangunan', project_root=project_root)

    tanah_path = str(tanah_latest) if tanah_latest.exists() else None
    bangunan_path = str(bangunan_latest) if bangunan_latest.exists() else None

    if not tanah_path and not bangunan_path:
        return jsonify({
            'success': False,
            'error': 'Dataset aktif tidak ditemukan. Upload dataset terlebih dahulu.'
        }), 400

    try:
        trainer = ModelTrainer(project_root=project_root)
        results = trainer.train_from_files(
            tanah_csv=tanah_path,
            bangunan_csv=bangunan_path,
        )

        if results['success'] or results['models_trained']:
            # Reload model di memori agar prediksi langsung menggunakan model baru
            prediction_system.reload_models()
            status = prediction_system.get_model_status()

            return jsonify({
                'success': True,
                'message': f"Training selesai. {len(results['models_trained'])} model diperbarui.",
                'models_trained': results['models_trained'],
                'errors': results['errors'],
                'model_status': status,
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Training gagal untuk semua model.',
                'errors': results['errors'],
            }), 500

    except Exception as e:
        current_app.logger.error(f"Error training models: {str(e)}")
        return jsonify({'success': False, 'error': f'Gagal melatih model: {str(e)}'}), 500


@prediction_bp.route('/reload_models', methods=['POST'])
def reload_models():
    """Reload prediction models to get latest trained versions"""
    try:
        # Reload models dari sistem prediksi
        prediction_system.reload_models()
        
        # Get updated model status
        status = prediction_system.get_model_status()
        
        return jsonify({
            'success': True,
            'message': 'Model berhasil dimuat ulang',
            'model_status': status
        })
        
    except Exception as e:
        current_app.logger.error(f"Error reloading models: {str(e)}")
        return jsonify({'error': f'Gagal memuat ulang model: {str(e)}'}), 500

@prediction_bp.route('/get_prediction_stats', methods=['GET'])
def get_prediction_stats():
    """Get prediction model statistics with model availability check"""
    try:
        stats = prediction_system.get_model_status()
        
        return jsonify({
            'success': True,
            'stats': stats
        })
        
    except Exception as e:
        current_app.logger.error(f"Error getting prediction stats: {str(e)}")
        return jsonify({'error': f'Gagal mendapatkan statistik: {str(e)}'}), 500


@prediction_bp.route('/model_monitoring', methods=['GET'])
def model_monitoring():
    """Get detailed model monitoring data: metrics per model, training history, comparison."""
    try:
        unauthorized = _require_admin()
        if unauthorized:
            return unauthorized

        project_root = os.path.abspath(os.path.join(current_app.root_path, '..'))
        model_base = os.path.join(project_root, 'model')

        monitoring_data = {}

        for model_type in ['tanah', 'bangunan']:
            model_dir = os.path.join(model_base, model_type)
            if not os.path.isdir(model_dir):
                monitoring_data[model_type] = {'available': False, 'history': []}
                continue

            # Collect all metadata files (each training run)
            import glob
            meta_files = sorted(
                glob.glob(os.path.join(model_dir, 'metadata_*.json')),
                reverse=True  # newest first
            )

            history = []
            for meta_path in meta_files:
                try:
                    with open(meta_path, 'r') as f:
                        meta = json.load(f)

                    ts = meta.get('model_info', {}).get('timestamp', '')
                    perf = meta.get('performance', {})
                    comparison = meta.get('model_comparison', {})
                    data_info = meta.get('data_info', {})
                    feat_imp = meta.get('feature_importance', [])

                    history.append({
                        'timestamp': ts,
                        'model_name': meta.get('model_info', {}).get('name', ''),
                        'description': meta.get('model_info', {}).get('description', ''),
                        'performance': {
                            'r2':   round(perf.get('test_r2', 0), 4),
                            'mae':  round(perf.get('test_mae', 0), 2),
                            'rmse': round(perf.get('test_rmse', 0), 2),
                            'mape': round(perf.get('test_mape', 0) * 100, 2),  # convert to %
                        },
                        'feature_importance': feat_imp,
                        'model_comparison': {
                            name: {
                                'r2':   round(m.get('r2', 0), 4),
                                'mae':  round(m.get('mae', 0), 2),
                                'rmse': round(m.get('rmse', 0), 2),
                                'mape': round(m.get('mape', 0) * 100, 2),
                            }
                            for name, m in comparison.items()
                        },
                        'data_info': {
                            'total_samples':  data_info.get('total_samples', 0),
                            'features_count': data_info.get('features_count', 0),
                        },
                    })
                except Exception:
                    continue

            monitoring_data[model_type] = {
                'available': len(history) > 0,
                'latest': history[0] if history else None,
                'history': history,
                'total_runs': len(history),
            }

        return jsonify({'success': True, 'monitoring': monitoring_data})

    except Exception as e:
        current_app.logger.error(f"Error getting model monitoring: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500


@prediction_bp.route('/validate_dataset', methods=['POST'])
def validate_dataset():
    """Validate uploaded CSV dataset quality before ingestion."""
    try:
        unauthorized = _require_admin()
        if unauthorized:
            return unauthorized

        dataset_type = request.form.get('dataset_type', '').strip().lower()
        if dataset_type not in {'tanah', 'bangunan'}:
            return jsonify({'success': False, 'error': 'dataset_type harus tanah atau bangunan'}), 400

        file_key = f'{dataset_type}_file'
        if file_key not in request.files:
            return jsonify({'success': False, 'error': 'File tidak ditemukan'}), 400

        uploaded_file = request.files[file_key]
        if not uploaded_file or uploaded_file.filename == '':
            return jsonify({'success': False, 'error': 'File kosong'}), 400

        if not allowed_file(uploaded_file.filename):
            return jsonify({'success': False, 'error': 'Hanya file CSV yang diizinkan'}), 400

        # Read CSV into memory for validation
        import io
        content = uploaded_file.read()
        uploaded_file.seek(0)  # reset for potential re-use

        try:
            df = pd.read_csv(io.BytesIO(content))
        except Exception as e:
            return jsonify({'success': False, 'error': f'Gagal membaca CSV: {str(e)}'}), 400

        report = _validate_dataset_quality(df, dataset_type)
        return jsonify({'success': True, 'report': report})

    except Exception as e:
        current_app.logger.error(f"Error validating dataset: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500


def _validate_dataset_quality(df: pd.DataFrame, dataset_type: str) -> dict:
    """Run quality checks on a dataset DataFrame and return a structured report."""

    # --- Required columns per type ---
    if dataset_type == 'tanah':
        required_cols = [
            'Kecamatan', 'Njop (Rp/M²)', 'Sertifikat', 'Luas Tanah (M²)',
            'Jenis Zona', 'Aksesibilitas', 'Tingkat Keamanan', 'Kepadatan_Penduduk',
            'Sewa Per Bulan (Rp)',
        ]
        target_col = 'Sewa Per Bulan (Rp)'
        alt_target = 'Sewa per Bulan (Rp)'
        known_kecamatan = {
            'Asemrowo','Benowo','Bubutan','Bulak','Dukuh Pakis','Gayungan','Genteng',
            'Gubeng','Gunung Anyar','Jambangan','Karang Pilang','Kenjeran','Krembangan',
            'Lakarsantri','Mulyorejo','Pabean Cantikan','Pakal','Rungkut','Sambikerep',
            'Sawahan','Semampir','Simokerto','Sukolilo','Sukomanunggal','Tambaksari',
            'Tandes','Tegalsari','Tenggilis Mejoyo','Wiyung','Wonocolo','Wonokromo',
        }
    else:
        required_cols = [
            'Kecamatan', 'NJOP (Rp/m²)', 'Sertifikat', 'Luas Tanah (m²)',
            'Luas Bangunan (m²)', 'Jumlah Lantai', 'Jenis Zona', 'Aksesibilitas',
            'Sewa per Bulan (Rp)',
        ]
        target_col = 'Sewa per Bulan (Rp)'
        alt_target = 'Sewa Per Bulan (Rp)'
        known_kecamatan = {
            'Asemrowo','Benowo','Bubutan','Bulak','Dukuh Pakis','Gayungan','Genteng',
            'Gubeng','Gunung Anyar','Jambangan','Karang Pilang','Kenjeran','Krembangan',
            'Lakarsantri','Mulyorejo','Pabean Cantikan','Pakal','Rungkut','Sambikerep',
            'Sawahan','Semampir','Simokerto','Sukolilo','Sukomanunggal','Tambaksari',
            'Tandes','Tegalsari','Tenggilis Mejoyo','Wiyung','Wonocolo','Wonokromo',
        }

    # Normalize column names (case-insensitive check)
    actual_cols = set(df.columns.tolist())

    # Handle alternate target column name
    if target_col not in actual_cols and alt_target in actual_cols:
        df = df.rename(columns={alt_target: target_col})
        actual_cols = set(df.columns.tolist())

    # 1. Missing columns
    missing_cols = [c for c in required_cols if c not in actual_cols]

    # 2. Missing values per column
    null_report = {}
    for col in df.columns:
        null_count = int(df[col].isnull().sum())
        if null_count > 0:
            null_report[col] = {
                'null_count': null_count,
                'null_pct': round(null_count / len(df) * 100, 1),
            }

    # 3. Row validity
    total_rows = len(df)
    rows_with_any_null = int(df.isnull().any(axis=1).sum())
    valid_rows = total_rows - rows_with_any_null

    # 4. Price outliers (IQR method on target column)
    outlier_info = {}
    if target_col in df.columns:
        prices = pd.to_numeric(df[target_col], errors='coerce').dropna()
        if len(prices) > 4:
            q1 = float(prices.quantile(0.25))
            q3 = float(prices.quantile(0.75))
            iqr = q3 - q1
            lower = q1 - 1.5 * iqr
            upper = q3 + 1.5 * iqr
            outliers = prices[(prices < lower) | (prices > upper)]
            outlier_info = {
                'count': int(len(outliers)),
                'lower_bound': round(lower, 0),
                'upper_bound': round(upper, 0),
                'min_price': round(float(prices.min()), 0),
                'max_price': round(float(prices.max()), 0),
                'mean_price': round(float(prices.mean()), 0),
            }

    # 5. Unknown kecamatan
    unknown_kecamatan = []
    if 'Kecamatan' in df.columns:
        found = set(df['Kecamatan'].dropna().astype(str).str.strip().unique())
        unknown_kecamatan = sorted(found - known_kecamatan)

    # 6. Overall status
    has_critical = len(missing_cols) > 0
    warnings = []
    if rows_with_any_null > 0:
        warnings.append(f'{rows_with_any_null} baris memiliki nilai kosong (akan di-drop saat training)')
    if outlier_info.get('count', 0) > 0:
        warnings.append(f'{outlier_info["count"]} outlier harga terdeteksi')
    if unknown_kecamatan:
        warnings.append(f'{len(unknown_kecamatan)} kecamatan tidak dikenal: {", ".join(unknown_kecamatan[:5])}')

    return {
        'total_rows': total_rows,
        'valid_rows': valid_rows,
        'invalid_rows': rows_with_any_null,
        'total_columns': len(df.columns),
        'missing_columns': missing_cols,
        'null_report': null_report,
        'outlier_info': outlier_info,
        'unknown_kecamatan': unknown_kecamatan,
        'warnings': warnings,
        'status': 'error' if has_critical else ('warning' if warnings else 'ok'),
    }


@prediction_bp.route('/price_recommendation', methods=['POST'])
def price_recommendation():
    """Compare manual rental price with ML prediction for an asset."""
    try:
        unauthorized = _require_admin()
        if unauthorized:
            return unauthorized

        data = request.get_json(silent=True) or {}

        asset_type = data.get('asset_type', '').strip().lower()
        manual_price = data.get('harga_sewa')

        if asset_type not in {'tanah', 'bangunan'}:
            return jsonify({'success': False, 'error': 'asset_type harus tanah atau bangunan'}), 400
        if manual_price is None:
            return jsonify({'success': False, 'error': 'harga_sewa harus diisi'}), 400

        try:
            manual_price = float(manual_price)
        except (ValueError, TypeError):
            return jsonify({'success': False, 'error': 'harga_sewa harus berupa angka'}), 400

        # Build input for prediction system
        if asset_type == 'tanah':
            required = ['kecamatan', 'njop', 'sertifikat', 'luas_tanah',
                        'jenis_zona', 'aksesibilitas', 'tingkat_keamanan', 'kepadatan_penduduk']
            missing = [f for f in required if not data.get(f)]
            if missing:
                return jsonify({'success': False, 'error': f'Field wajib kurang: {", ".join(missing)}'}), 400

            input_data = {k: data[k] for k in required}
            result = prediction_system.predict_land_price(input_data)
        else:
            required = ['kecamatan', 'njop', 'sertifikat', 'luas_tanah',
                        'luas_bangunan', 'jumlah_lantai', 'jenis_zona', 'aksesibilitas']
            missing = [f for f in required if not data.get(f)]
            if missing:
                return jsonify({'success': False, 'error': f'Field wajib kurang: {", ".join(missing)}'}), 400

            input_data = {k: data[k] for k in required}
            result = prediction_system.predict_building_price(input_data)

        if not result.get('success'):
            return jsonify({'success': False, 'error': result.get('error', 'Prediksi gagal')}), 500

        predicted_price = result['prediction_value']
        diff_pct = ((manual_price - predicted_price) / predicted_price) * 100

        # Threshold: ±15%
        if diff_pct > 15:
            label = 'terlalu_tinggi'
            label_text = 'Harga Terlalu Tinggi'
            label_color = 'danger'
            suggestion = f'Harga manual {abs(diff_pct):.1f}% di atas estimasi pasar. Pertimbangkan menurunkan harga untuk meningkatkan daya tarik.'
        elif diff_pct < -15:
            label = 'di_bawah_estimasi'
            label_text = 'Di Bawah Estimasi'
            label_color = 'warning'
            suggestion = f'Harga manual {abs(diff_pct):.1f}% di bawah estimasi pasar. Anda mungkin bisa menaikkan harga.'
        else:
            label = 'sesuai_pasar'
            label_text = 'Sesuai Pasar'
            label_color = 'success'
            suggestion = f'Harga manual berada dalam rentang wajar (±{abs(diff_pct):.1f}% dari estimasi).'

        return jsonify({
            'success': True,
            'manual_price': manual_price,
            'predicted_price': predicted_price,
            'predicted_formatted': result['prediction'],
            'diff_pct': round(diff_pct, 1),
            'label': label,
            'label_text': label_text,
            'label_color': label_color,
            'suggestion': suggestion,
        })

    except Exception as e:
        current_app.logger.error(f"Error in price recommendation: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500
