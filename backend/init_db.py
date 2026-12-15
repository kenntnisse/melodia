import os
import sys

# Ensure we can import from app
sys.path.insert(0, os.path.dirname(__file__))

from app.database import engine
from app.models import Base

def main():
    print("Initializing database tables...")
    try:
        Base.metadata.create_all(bind=engine)
        print("Success! Tables 'songs' and 'melodies' are ready.")
    except Exception as e:
        print(f"Error creating tables: {e}")

if __name__ == "__main__":
    main()
