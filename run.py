from app import create_app
import os

app = create_app()

if __name__ == '__main__':
    print("Starting Flask application...")
    print("Database is initialized on startup via SQLAlchemy (db.create_all).")
    
    app.run(
        host='0.0.0.0',
        port=5000,
        debug=True
    )
