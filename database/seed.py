import sys
import os

# Add parent directory to python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.database import create_tables, create_user, get_user_by_username
from werkzeug.security import generate_password_hash
from config import Config

def seed_database():
    """
    Initialize SQLite database tables and seed a default admin/test user if none exists.
    """
    print("Initializing SQLite database structure...")
    Config.init_app(None)
    create_tables()
    
    # Check if demo user exists
    demo_user = get_user_by_username('professor_demo')
    if not demo_user:
        hashed_pw = generate_password_hash("SmartClassroom2026!", method='scrypt')
        user_id = create_user(
            full_name="Dr. Alan Turing",
            username="professor_demo",
            email="turing@smartclassroom.edu",
            password_hash=hashed_pw,
            profile_picture="default-profile.png"
        )
        print(f"Database seeded successfully! Created demo user ID: {user_id}")
    else:
        print("Database initialized. Demo user already present.")

if __name__ == '__main__':
    seed_database()
