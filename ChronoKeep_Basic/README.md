# ChronoKeep — Document Expiry & Renewal Management System

An academic web application developed for managing personal and academic document validity lifecycles, tracking renewal deadlines, and maintaining historical audit logs.

**Academic Context:** 3rd Year B.Tech Computer Science (Data Science) Project  
**Backend:** Python 3.11, Flask 3.x, SQLite  
**Frontend:** HTML5, Modern CSS (Custom Dark/Light Themes), Vanilla JavaScript  
**Testing:** Python standard library `unittest`

---

## 1. Project Overview & Objective

Missing renewal deadlines for critical documents—such as passports, driving licenses, certifications, software subscriptions, insurance policies, and equipment warranties—can result in unexpected disruptions, financial penalties, or compliance invalidation.

**ChronoKeep** provides a secure, lightweight, and centralized dashboard where users can:
- Catalog documents under standardized categories.
- Monitor automated, real-time countdowns and status indicators.
- Renew documents with a single click while preserving a historical trail of previous validity dates.
- Search and filter records instantly on the client side without unnecessary server roundtrips.

---

## 2. Key Features

1. **User Authentication & Security:**
   - Registration and login with client and server-side validation.
   - Secure password hashing using Werkzeug (`generate_password_hash` / `check_password_hash`).
   - Strict per-user data isolation—users can only access, edit, or delete their own records.
   - CSRF protection enabled across all forms via `Flask-WTF`.
   - Hardened session cookies (`HttpOnly=True`, `SameSite='Lax'`).

2. **Document Management (CRUD):**
   - Add new documents with title, category, issue date (optional), expiry date, and notes.
   - Date validation ensuring issue date cannot exceed expiry date.
   - Edit document metadata or remove records with relational cascade deletion.

3. **Dynamic 5-Tier Expiry Status System:**
   - `Expired`: Deadline has passed (`remaining < 0 days`).
   - `Expires today`: Expiry date matches current date (`remaining == 0 days`).
   - `Critical`: Expiring within 1 to 7 days (`1 <= remaining <= 7 days`).
   - `Due soon`: Expiring within 8 to 30 days (`8 <= remaining <= 30 days`).
   - `Valid`: More than 30 days remaining (`remaining > 30 days`).

4. **Renewal Operations & Audit Trail:**
   - One-click renewal modal enforcing that the new expiry date is later than the current date.
   - Automatically records the previous expiry date, new expiry date, timestamp, and optional renewal notes in a separate `renewal_history` table.

5. **Client-Side Search & Filtering:**
   - Real-time search across document title, category, and notes.
   - Dropdown filtering by discrete expiry status bins.

6. **Responsive Interface & Dual Theme:**
   - Dark theme (default) and Light theme with persistent user preference stored in `localStorage`.
   - Responsive layouts optimized for desktop, tablet, and mobile browsers.

---

## 3. Database Schema (SQLite)

The local SQLite database (`chronokeep.db`) uses a clean relational structure with foreign key enforcement enabled:

```
[ users ]
  ├── id (INTEGER PRIMARY KEY)
  ├── email (TEXT UNIQUE)
  ├── password_hash (TEXT)
  └── created_at (TEXT)
        │
        ├──< [ documents ]
        │      ├── id (INTEGER PRIMARY KEY)
        │      ├── user_id (INTEGER FK -> users.id)
        │      ├── title (TEXT)
        │      ├── category (TEXT)
        │      ├── issue_date (TEXT, NULLABLE)
        │      ├── expiry_date (TEXT)
        │      ├── notes (TEXT, NULLABLE)
        │      ├── created_at (TEXT)
        │      └── updated_at (TEXT)
        │            │
        └────────────┼──< [ renewal_history ]
                     │      ├── id (INTEGER PRIMARY KEY)
                     │      ├── document_id (INTEGER FK -> documents.id)
                     │      ├── user_id (INTEGER FK -> users.id)
                     │      ├── previous_expiry_date (TEXT)
                     │      ├── new_expiry_date (TEXT)
                     │      ├── renewed_at (TEXT)
                     │      └── notes (TEXT, NULLABLE)
```

- An index `idx_documents_owner_expiry` is created on `(user_id, expiry_date)` to optimize dashboard queries and chronological sorting.

---

## 4. Project Directory Structure

```
ChronoKeep_Basic/
│
├── app.py                  # Main Flask application: route handlers and business logic
├── db.py                   # SQLite schema, connection management, and teardown handlers
├── requirements.txt        # Minimal Python package dependencies
├── README.md               # Project documentation and viva guide
│
├── static/
│   ├── css/
│   │   └── style.css       # Formatted CSS with variables for Dark and Light themes
│   └── js/
│       └── app.js          # Theme toggler, dynamic search/filter, and modal logic
│
├── templates/
│   ├── base.html           # Base layout template with topbar, flash alerts, and footer
│   ├── login.html          # User sign-in page
│   ├── register.html       # User registration page
│   ├── dashboard.html      # Main dashboard with stat cards, search, table, and modal
│   ├── document_form.html  # Reusable form for Adding and Editing documents
│   ├── history.html        # Renewal history and audit trail table
│   └── 404.html            # User-friendly 404 error page
│
└── tests/
    └── test_expiry.py      # Standard library unittest suite (Unit & Integration tests)
```

---

## 5. How to Run the Application

### Prerequisites
- Python 3.10+ (Python 3.11 recommended).

### Step 1: Open Terminal & Navigate to Project
```powershell
cd D:\Coding\ChronoKeep\ChronoKeep_Basic
```

### Step 2: (Optional) Create & Activate Virtual Environment
```powershell
# Create virtual environment
python -m venv venv

# Activate in PowerShell
.\venv\Scripts\Activate.ps1
# (or in Command Prompt: venv\Scripts\activate.bat)
```

### Step 3: Install Required Dependencies
```powershell
pip install -r requirements.txt
```
*(Only two standard packages: `Flask` and `Flask-WTF`)*

### Step 4: Run the Server
```powershell
python app.py
```

### Step 5: Open in Browser
Open your browser and navigate to:
**[http://127.0.0.1:5000](http://127.0.0.1:5000)** or **[http://localhost:5000](http://localhost:5000)**

Create an account on the **Register** page to get started.

---

## 6. How to Run the Test Suite

The project includes unit and integration tests using Python's standard library `unittest`:

```powershell
python -m unittest discover -s tests -v
```

This runs 10 automated test cases covering:
- Date calculation and status classification for all 5 tiers (`Expired`, `Expires today`, `Critical`, `Due soon`, `Valid`).
- Route authorization and redirects for unauthenticated requests.
- User registration and login flow.
- Complete document CRUD lifecycle (Add, Edit, Renew, History check, Delete).
- Per-user data isolation security checks.

---

## 7. Viva Q&A / Design Discussion Points

- **Why SQLite instead of MySQL/PostgreSQL?**  
  SQLite is serverless, zero-configuration, and stores data in a single local file (`chronokeep.db`). For a desktop/student project, this guarantees portability and zero external database configuration while supporting full ACID compliance and relational integrity with foreign keys.

- **How is SQL Injection prevented?**  
  All database queries utilize parameterized queries (`?` placeholders) through Python's `sqlite3` driver. User input is never concatenated directly into SQL strings.

- **How are passwords secured?**  
  Passwords are never stored in plaintext. They are hashed using Werkzeug's `generate_password_hash` function, which applies modern salted cryptographic hashing algorithms (scrypt/pbkdf2).

- **How is data isolated between users?**  
  Every query selecting, updating, or deleting documents explicitly filters by `WHERE user_id = session["user_id"]`. Direct manipulation of IDs in URL routes returns a 404 error if the document does not belong to the active user.

- **Why vanilla JavaScript instead of a frontend framework?**  
  For an intermediate academic project, vanilla JavaScript provides direct DOM manipulation without the overhead of Node.js build pipelines, bundle sizes, or external dependencies.
