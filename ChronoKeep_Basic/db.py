"""
Database module for ChronoKeep.
Handles SQLite connection lifecycle and schema initialization.
"""

import os
import sqlite3
from flask import g

# Database file is stored locally in the same directory as this file.
DB_PATH = os.path.join(os.path.dirname(__file__), "chronokeep.db")


def get_db():
    """
    Returns an active SQLite database connection for the current request context.
    Uses Flask's 'g' object to ensure one connection per request.
    """
    if "db" not in g:
        conn = sqlite3.connect(DB_PATH)
        # Enable column access by name (e.g., row['title'])
        conn.row_factory = sqlite3.Row
        # Enforce foreign key constraints in SQLite
        conn.execute("PRAGMA foreign_keys = ON")
        g.db = conn
    return g.db


def close_db(_error=None):
    """
    Closes the database connection at the end of the request.
    Called automatically by Flask teardown context.
    """
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db():
    """
    Creates the required database tables and indexes if they do not exist.
    Called on application startup.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript("""
    -- Table: users
    -- Stores registered user accounts with hashed passwords.
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT NOT NULL UNIQUE COLLATE NOCASE,
        password_hash TEXT NOT NULL,
        created_at TEXT NOT NULL
    );

    -- Table: documents
    -- Stores document records belonging to specific users.
    CREATE TABLE IF NOT EXISTS documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        category TEXT NOT NULL DEFAULT 'Other',
        issue_date TEXT,
        expiry_date TEXT NOT NULL,
        notes TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );

    -- Index on user_id and expiry_date for efficient dashboard sorting and filtering
    CREATE INDEX IF NOT EXISTS idx_documents_owner_expiry
    ON documents(user_id, expiry_date);

    -- Table: renewal_history
    -- Maintains an audit trail of previous expiry dates and renewal notes.
    CREATE TABLE IF NOT EXISTS renewal_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        document_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        previous_expiry_date TEXT NOT NULL,
        new_expiry_date TEXT NOT NULL,
        renewed_at TEXT NOT NULL,
        notes TEXT,
        FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );
    """)
    conn.commit()
    conn.close()


def register_db(app):
    """Registers the teardown handler with the Flask application."""
    app.teardown_appcontext(close_db)
