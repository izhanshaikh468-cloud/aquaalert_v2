# config.py
# All app-wide settings live here, in one place, so nothing is scattered
# across multiple files when we need to change something later.

import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    # Used by Flask to securely sign session cookies (login sessions).
    # In production (Render), set SECRET_KEY as an environment variable so
    # the real key isn't sitting in source control; this hardcoded value is
    # just a safe local-dev fallback.
    SECRET_KEY = os.environ.get("SECRET_KEY", "aquaalert-v2-secret-key-2026")

    # SQLite database file will be created at: aquaalert_v2/aquaalert.db
    SQLALCHEMY_DATABASE_URI = f"sqlite:///{os.path.join(BASE_DIR, 'aquaalert.db')}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Where uploaded photos (before/after) will be saved.
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")

    # Safety limit: reject uploads larger than 5 MB.
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024
