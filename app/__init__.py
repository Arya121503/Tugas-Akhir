from flask import Flask
from flask_mysqldb import MySQL
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Buat objek MySQL sekali di level global
mysql = MySQL()
db = SQLAlchemy()
migrate = Migrate()

def create_app():
    app = Flask(__name__)

    # Load configuration from environment variables
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY') or 'telkom-dashboard-secret'
    app.config['MYSQL_HOST'] = os.environ.get('MYSQL_HOST') or 'localhost'
    app.config['MYSQL_USER'] = os.environ.get('MYSQL_USER') or 'root'
    app.config['MYSQL_PASSWORD'] = os.environ.get('MYSQL_PASSWORD') or ''
    app.config['MYSQL_PORT'] = int(os.environ.get('MYSQL_PORT') or 3306)
    app.config['MYSQL_DB'] = os.environ.get('MYSQL_DB') or 'db_kp'
    
    # SQLAlchemy configuration
    app.config['SQLALCHEMY_DATABASE_URI'] = f"mysql+pymysql://{app.config['MYSQL_USER']}:{app.config['MYSQL_PASSWORD']}@{app.config['MYSQL_HOST']}:{app.config['MYSQL_PORT']}/{app.config['MYSQL_DB']}"
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    # Init MySQL ke app
    mysql.init_app(app)
    
    # Init SQLAlchemy and Migrate
    db.init_app(app)
    migrate.init_app(app, db)

    # Register blueprints
    from .routes import main
    from .routes_admin import admin_routes
    from .routes_prediction import prediction_bp
    from .routes_scraper import scraper_bp
    
    app.register_blueprint(main)
    app.register_blueprint(admin_routes)
    app.register_blueprint(prediction_bp, url_prefix='/prediction')
    app.register_blueprint(scraper_bp, url_prefix='/scraper')

    # Inisialisasi versi NJOP default jika belum ada
    with app.app_context():
        try:
            from ops.scraper.njop_version_manager import initialize_default_version
            initialize_default_version()
            print("[OK] NJOP version registry initialized")
        except Exception as e:
            print(f"[WARN] NJOP version init: {e}")

    # Initialize DB tables - with better error handling
    with app.app_context():
        try:
            from .models_sqlalchemy import RentalAsset, RentalRequest
            from .models_rental_transaction import RentalTransaction
            
            # Try to create SQLAlchemy tables
            try:
                db.create_all()
                print("[OK] SQLAlchemy tables created successfully")
            except Exception as e:
                if "doesn't exist in engine" in str(e) or "Table" in str(e) and "doesn't exist" in str(e):
                    print(f"[WARNING] Database table check failed: {e}")
                elif "Tablespace" in str(e):
                    print(f"[ERROR] Tablespace error: {e}")
                else:
                    print(f"[ERROR] Error creating tables: {e}")
                # Don't return here - let the app start anyway
                
        except Exception as e:
            print(f"[ERROR] Error during database setup: {e}")

    return app
