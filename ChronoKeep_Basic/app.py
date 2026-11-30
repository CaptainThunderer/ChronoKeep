"""
ChronoKeep - Document Expiry and Renewal Management System
Flask Backend Application
"""

import os
from datetime import date, datetime
from functools import wraps

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db, init_db, register_db

# Initialize Flask application
app = Flask(__name__)

# Security configuration
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "chronokeep-academic-dev-secret-key-2026")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = False  # Set to True only when running over HTTPS

# Enable Cross-Site Request Forgery (CSRF) protection
csrf = CSRFProtect(app)

# Register SQLite database teardown hook
register_db(app)

# List of supported document categories
VALID_CATEGORIES = {"Certificate", "Identity", "Warranty", "Subscription", "Insurance", "Other"}


def login_required(view):
    """
    Decorator that protects routes from unauthenticated access.
    Redirects unauthenticated users to the login page.
    """
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped_view


def expiry_status(expiry_date):
    """
    Calculates document status and remaining days based on today's date.
    
    Status classifications:
      - Expired: Expiry date is before today (remaining < 0)
      - Expires today: Expiry date matches today exactly (remaining == 0)
      - Critical: Expires within 1 to 7 days
      - Due soon: Expires within 8 to 30 days
      - Valid: More than 30 days remaining
    """
    remaining = (expiry_date - date.today()).days
    if remaining < 0:
        return "Expired", remaining
    if remaining == 0:
        return "Expires today", remaining
    if remaining <= 7:
        return "Critical", remaining
    if remaining <= 30:
        return "Due soon", remaining
    return "Valid", remaining


# -------------------------------------------------------------
# Authentication Routes
# -------------------------------------------------------------

@app.route("/")
def index():
    """Landing route: redirects to dashboard if authenticated, else login."""
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    """Handles new user registration with input validation and password hashing."""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        # Form validations
        if not email or len(email) > 254 or "@" not in email:
            flash("Enter a valid email address.", "danger")
            return render_template("register.html", email=email)

        if len(password) < 8:
            flash("Password must contain at least 8 characters.", "danger")
            return render_template("register.html", email=email)

        if password != confirm:
            flash("Passwords do not match.", "danger")
            return render_template("register.html", email=email)

        db = get_db()
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        try:
            # Hash password with secure default algorithm (scrypt/pbkdf2)
            db.execute(
                "INSERT INTO users (email, password_hash, created_at) VALUES (?, ?, ?)",
                (email, generate_password_hash(password), timestamp),
            )
            db.commit()
        except Exception:
            db.rollback()
            flash("Could not create account. The email may already be registered.", "danger")
            return render_template("register.html", email=email)

        flash("Account created successfully! Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    """Handles user login and session initialization."""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = get_db().execute(
            "SELECT id, email, password_hash FROM users WHERE email = ?",
            (email,),
        ).fetchone()

        if not user or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.", "danger")
            return render_template("login.html", email=email)

        # Establish user session
        session.clear()
        session["user_id"] = user["id"]
        session["email"] = user["email"]
        session.permanent = False

        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    """Clears the active session and logs out the user."""
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


# -------------------------------------------------------------
# Document Management Routes
# -------------------------------------------------------------

@app.route("/dashboard")
@login_required
def dashboard():
    """
    Main user dashboard: fetches user documents, computes dynamic
    status classifications, and compiles summary statistics.
    """
    db = get_db()
    rows = db.execute(
        "SELECT * FROM documents WHERE user_id = ? ORDER BY expiry_date ASC, id DESC",
        (session["user_id"],),
    ).fetchall()

    documents = []
    counts = {"total": len(rows), "expired": 0, "soon": 0, "valid": 0}

    for row in rows:
        expiry = date.fromisoformat(row["expiry_date"])
        status, remaining = expiry_status(expiry)

        item = dict(row)
        item["status"] = status
        item["days_remaining"] = remaining
        documents.append(item)

        if status == "Expired":
            counts["expired"] += 1
        elif status in ("Expires today", "Critical", "Due soon"):
            counts["soon"] += 1
        else:
            counts["valid"] += 1

    return render_template(
        "dashboard.html",
        documents=documents,
        counts=counts,
        today=date.today().isoformat(),
    )


@app.route("/documents/new", methods=["GET", "POST"])
@login_required
def add_document():
    """Creates a new document record for the logged-in user."""
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        category = request.form.get("category", "Other").strip()
        issue_date = request.form.get("issue_date", "").strip() or None
        expiry_date = request.form.get("expiry_date", "").strip()
        notes = request.form.get("notes", "").strip()

        # Validation checks
        if not title or len(title) > 150:
            flash("Document title is required (maximum 150 characters).", "danger")
            return render_template("document_form.html", document=request.form, mode="Add")

        if not expiry_date:
            flash("Expiry date is required.", "danger")
            return render_template("document_form.html", document=request.form, mode="Add")

        try:
            expiry_obj = date.fromisoformat(expiry_date)
            issue_obj = date.fromisoformat(issue_date) if issue_date else None
        except ValueError:
            flash("Please enter valid dates.", "danger")
            return render_template("document_form.html", document=request.form, mode="Add")

        if issue_obj and issue_obj > expiry_obj:
            flash("Issue date cannot be later than expiry date.", "danger")
            return render_template("document_form.html", document=request.form, mode="Add")

        if category not in VALID_CATEGORIES:
            category = "Other"

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        db = get_db()
        db.execute(
            """INSERT INTO documents
            (user_id, title, category, issue_date, expiry_date, notes, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (session["user_id"], title, category, issue_date, expiry_date, notes[:1000], now, now),
        )
        db.commit()

        flash("Document added successfully.", "success")
        return redirect(url_for("dashboard"))

    return render_template("document_form.html", document={}, mode="Add")


@app.route("/documents/<int:document_id>/edit", methods=["GET", "POST"])
@login_required
def edit_document(document_id):
    """Edits an existing document belonging to the logged-in user."""
    db = get_db()
    row = db.execute(
        "SELECT * FROM documents WHERE id = ? AND user_id = ?",
        (document_id, session["user_id"]),
    ).fetchone()

    if not row:
        abort(404)

    document = dict(row)

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        category = request.form.get("category", "Other").strip()
        issue_date = request.form.get("issue_date", "").strip() or None
        expiry_date = request.form.get("expiry_date", "").strip()
        notes = request.form.get("notes", "").strip()

        try:
            expiry_obj = date.fromisoformat(expiry_date)
            issue_obj = date.fromisoformat(issue_date) if issue_date else None
        except ValueError:
            flash("Please enter valid dates.", "danger")
            return render_template("document_form.html", document=request.form, mode="Edit")

        if not title or len(title) > 150:
            flash("Document title is required (maximum 150 characters).", "danger")
            return render_template("document_form.html", document=request.form, mode="Edit")

        if issue_obj and issue_obj > expiry_obj:
            flash("Issue date cannot be later than expiry date.", "danger")
            return render_template("document_form.html", document=request.form, mode="Edit")

        if category not in VALID_CATEGORIES:
            category = "Other"

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        db.execute(
            """UPDATE documents SET title=?, category=?, issue_date=?, expiry_date=?,
            notes=?, updated_at=? WHERE id=? AND user_id=?""",
            (title, category, issue_date, expiry_date, notes[:1000], now, document_id, session["user_id"]),
        )
        db.commit()

        flash("Document updated successfully.", "success")
        return redirect(url_for("dashboard"))

    return render_template("document_form.html", document=document, mode="Edit")


@app.route("/documents/<int:document_id>/delete", methods=["POST"])
@login_required
def delete_document(document_id):
    """Deletes a document and its renewal history."""
    db = get_db()
    row = db.execute(
        "SELECT id FROM documents WHERE id = ? AND user_id = ?",
        (document_id, session["user_id"]),
    ).fetchone()

    if not row:
        abort(404)

    db.execute("DELETE FROM documents WHERE id = ? AND user_id = ?", (document_id, session["user_id"]))
    db.commit()

    flash("Document deleted successfully.", "success")
    return redirect(url_for("dashboard"))


@app.route("/documents/<int:document_id>/renew", methods=["POST"])
@login_required
def renew_document(document_id):
    """
    Extends a document's expiry date and logs the previous expiry
    and notes into the renewal_history table for auditing.
    """
    new_expiry = request.form.get("new_expiry_date", "").strip()
    note = request.form.get("renewal_note", "").strip()[:500]

    try:
        new_date = date.fromisoformat(new_expiry)
    except ValueError:
        flash("Enter a valid new expiry date.", "danger")
        return redirect(url_for("dashboard"))

    db = get_db()
    document = db.execute(
        "SELECT * FROM documents WHERE id = ? AND user_id = ?",
        (document_id, session["user_id"]),
    ).fetchone()

    if not document:
        abort(404)

    old_expiry = date.fromisoformat(document["expiry_date"])
    if new_date <= old_expiry:
        flash("The new expiry date must be later than the current expiry date.", "danger")
        return redirect(url_for("dashboard"))

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Record renewal in history table
    db.execute(
        """INSERT INTO renewal_history
        (document_id, user_id, previous_expiry_date, new_expiry_date, renewed_at, notes)
        VALUES (?, ?, ?, ?, ?, ?)""",
        (document_id, session["user_id"], old_expiry.isoformat(), new_date.isoformat(), now, note),
    )

    # Update document with new expiry date
    db.execute(
        "UPDATE documents SET expiry_date = ?, updated_at = ? WHERE id = ? AND user_id = ?",
        (new_date.isoformat(), now, document_id, session["user_id"]),
    )
    db.commit()

    flash("Renewal recorded and expiry date updated.", "success")
    return redirect(url_for("dashboard"))


@app.route("/documents/<int:document_id>/history")
@login_required
def renewal_history(document_id):
    """Displays the renewal timeline and audit trail for a specific document."""
    db = get_db()
    document = db.execute(
        "SELECT id, title FROM documents WHERE id = ? AND user_id = ?",
        (document_id, session["user_id"]),
    ).fetchone()

    if not document:
        abort(404)

    history = db.execute(
        """SELECT * FROM renewal_history
        WHERE document_id = ? AND user_id = ? ORDER BY renewed_at DESC""",
        (document_id, session["user_id"]),
    ).fetchall()

    return render_template("history.html", document=document, history=history)


# -------------------------------------------------------------
# System & Error Handlers
# -------------------------------------------------------------

@app.route("/api/health")
def api_health():
    """Basic health check endpoint for monitoring."""
    return {"status": "ok", "service": "chronokeep-basic"}


@app.errorhandler(404)
def not_found(_error):
    """Custom 404 page for missing or unauthorized resources."""
    return render_template("404.html"), 404


if __name__ == "__main__":
    init_db()
    app.run(debug=True, host="127.0.0.1", port=5000)
