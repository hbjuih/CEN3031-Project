import os
import sqlite3
from datetime import timedelta
from functools import wraps

import io
from html.parser import HTMLParser

from flask import Flask, abort, g, jsonify, redirect, request, send_from_directory, session, render_template, send_file
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

BACKEND_DIR = os.path.join(os.path.dirname(__file__), "backend")
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BACKEND_DIR, "notesy.db")
FRONTEND_FOLDERS = {"sign_up", "log_in", "home", "images"}

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-only-change-me")
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=30)  # "Remember Me"


# database

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_error):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Makes tables if they don't exist yet."""
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row

    try:
        with open(os.path.join(BACKEND_DIR, "schema.sql")) as f:
            db.executescript(f.read())

        """ for notebook functionality """
        columns = {
            row["name"]
            for row in db.execute("PRAGMA table_info(notes)").fetchall()
        }
        if "notebook_id" not in columns:
            db.execute(
                "ALTER TABLE notes ADD COLUMN notebook_id "
                "INTEGER REFERENCES notebooks(id) ON DELETE SET NULL"
            )
            
        db.commit()
    finally:
        db.close()

def user_to_dict(row):
    return {"id": row["id"], "username": row["username"], "email": row["email"],
            "name": row["name"], "birthday": row["birthday"], "role": row["role"], "created_at": row["created_at"]}


def note_to_dict(row):
    keys = row.keys()
    
    return {
        "id": row["id"], "owner_id": row["owner_id"], "notebook_id": row["notebook_id"] if "notebook_id" in keys
    else None,
            "title": row["title"],
            "content": row["content"], "is_public": bool(row["is_public"]),
            "created_at": row["created_at"], "updated_at": row["updated_at"], "tags": get_note_tags(row["id"])}


# helpers

def get_note_tags(note_id_):
    rows = get_db().execute("SELECT tag FROM note_tags WHERE note_id = ?", (note_id_,)).fetchall()
    return [r["tag"] for r in rows]

def clean_tags(raw):
    """ Transforms multi word list into Tag1, Tag2 """
    if not raw:
        return []
    if isinstance(raw, list):
        raw = ",".join(raw)
    return [tag.strip() for tag in raw.split(",") if tag.strip()]

def save_tags(note_id, raw):
    db = get_db()
    db.execute("DELETE FROM note_tags WHERE note_id = ?", (note_id,))
    for tag in clean_tags(raw):
        db.execute("INSERT INTO note_tags (note_id, tag) VALUES (?, ?)", (note_id, tag))

def error(message, status):
    return jsonify({"error": message}), status


def current_user():
    user_id = session.get("user_id")
    if user_id is None:
        return None
    return get_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        user = current_user()
        if user is None:
            return error("You need to log in first.", 401)
        g.user = user
        return view(*args, **kwargs)
    return wrapper


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapper(*args, **kwargs):
        if g.user["role"] != "admin":
            return error("Admins only.", 403)
        return view(*args, **kwargs)
    return wrapper


def get_note_or_404(note_id):
    note = get_db().execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
    if note is None:
        abort(404)
    return note


def is_note_user(user, note):
    if user is None:
        return False
    row = get_db().execute("SELECT 1 FROM note_users WHERE note_id = ? AND user_id = ?", (note["id"], user["id"])).fetchone()
    return row is not None

def can_view(user, note):
    return note["is_public"] or can_edit(user, note)

def can_edit(user, note):
    return user is not None and (note["owner_id"] == user["id"] or is_note_user(user, note))


# auth

@app.post("/api/signup")
def signup():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip()
    password = data.get("password") or ""

    if not username:
        return error("Please enter a username.", 400)
    if not email:
        return error("Please enter an email.", 400)
    if len(password) < 6:
        return error("Password must be at least 6 characters long.", 400)

    db = get_db()
    try:
        cur = db.execute(
            "INSERT INTO users (username, email, password) VALUES (?, ?, ?)",
            (username, email, password),
        )
        db.commit()
    except sqlite3.IntegrityError:
        return error("That username is already taken; please try again.", 409)

    user = db.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
    return jsonify(user_to_dict(user)), 201


@app.post("/api/login")
def login():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    user = get_db().execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    if user is None or user["password"] != password:
        return error("Username or password is incorrect.", 401)

    session.clear()
    session["user_id"] = user["id"]
    session.permanent = bool(data.get("remember"))
    return jsonify(user_to_dict(user))


@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify({"message": "Logged out."})


@app.get("/api/me")
@login_required
def me():
    return jsonify(user_to_dict(g.user))


# notes

@app.get("/api/notes")
@login_required
def list_notes():
    rows = get_db().execute("SELECT * FROM notes WHERE owner_id = ? OR id IN (SELECT note_id FROM note_users WHERE user_id = ?) ORDER BY updated_at DESC", (g.user["id"], g.user["id"]),).fetchall()
    notes= [note_to_dict(r) for r in rows]
    for note in notes:
        note["is_admin"] = note["owner_id"] == g.user["id"]
    return jsonify(notes)


@app.post("/api/notes")
@login_required
def create_note():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title:
        return error("A note needs a title.", 400)

    db = get_db()
    is_public = int(bool(data.get("is_public", False)))

    notebook_id = data.get("notebook_id")
    if notebook_id is not None:
        notebook = get_db().execute(
            "SELECT id FROM notebooks WHERE id = ? AND owner_id = ?", (notebook_id, g.user["id"]),).fetchone()
        if notebook is None:
            return error("Notebook not found.", 404)
            
    cur = db.execute(
        "INSERT INTO notes (owner_id, notebook_id, title, content, is_public) VALUES (?, ?, ?, ?, ?)",
        (g.user["id"], notebook_id, title, data.get("content") or "", is_public),
    )
    save_tags(cur.lastrowid, data.get("tags"))
    db.commit()
    return jsonify(note_to_dict(get_note_or_404(cur.lastrowid))), 201


@app.get("/api/notes/<int:note_id>")
def get_note(note_id):
    note = get_note_or_404(note_id)
    if not can_view(current_user(), note):
        return error("You don't have access to this note.", 403)
    return jsonify(note_to_dict(note))


@app.put("/api/notes/<int:note_id>")
@login_required
def update_note(note_id):
    note = get_note_or_404(note_id)
    if not can_edit(g.user, note):
        return error("Only the owner can edit this note.", 403)

    data = request.get_json(silent=True) or {}
    title = (data.get("title", note["title"]) or "").strip()
    if not title:
        return error("A note needs a title.", 400)
    content = data.get("content", note["content"])
    is_public = int(bool(data.get("is_public", note["is_public"])))

    notebook_id = data.get("notebook_id", note["notebook_id"])
    if "notebook_id" in data and notebook_id is not None:
        notebook = get_db().execute(
            "SELECT id FROM notebooks WHERE id = ? AND owner_id = ?", (notebook_id, g.user["id"]),).fetchone()
        if notebook is None:
            return error("Notebook not found.", 404)
            

    db = get_db()
    db.execute(
        "UPDATE notes SET title = ?, content = ?, is_public = ?, notebook_id = ?, updated_at = CURRENT_TIMESTAMP "
        "WHERE id = ?",
        (title, content, is_public, notebook_id, note_id),
    )
    if "tags" in data:
        save_tags(note_id, data.get("tags"))
    db.commit()
    return jsonify(note_to_dict(get_note_or_404(note_id)))


@app.delete("/api/notes/<int:note_id>")
@login_required
def delete_note(note_id):
    note = get_note_or_404(note_id)
    if note["owner_id"] != g.user["id"]:
        return error("Only the owner can delete this note.", 403)

    db = get_db()
    db.execute("DELETE FROM notes WHERE id = ?", (note_id,))
    db.commit()
    return jsonify({"message": "Note deleted."})

"""Helpers to parse notes and create PDF downloads."""
class NoteParser(HTMLParser):
    BLOCK_TAGS = {
        "address", "article", "blockquote", "br", "div", "h1", "h2",
        "h3", "h4", "h5", "h6", "li", "p", "pre", "tr",
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag.lower() in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)

    def text(self):
        lines = [" ".join(line.split()) for line in "".join(self.parts).splitlines()]
        return "\n".join(line for line in lines if line)


def create_note_pdf(title, content):
    """Create a PDF and return its bytes."""
    output = io.BytesIO()
    pdf = canvas.Canvas(output, pagesize=letter)
    _, page_height = letter
    left_margin = 50
    y = page_height - 50

    def draw_wrapped(text, font, size, leading, max_width):
        nonlocal y
        pdf.setFont(font, size)

        for paragraph in text.splitlines() or [""]:
            words = paragraph.split()
            line = ""

            for word in words:
                candidate = f"{line} {word}".strip()
                if line and pdf.stringWidth(candidate, font, size) > max_width:
                    if y < 50:
                        pdf.showPage()
                        y = page_height - 50
                        pdf.setFont(font, size)
                    pdf.drawString(left_margin, y, line)
                    y -= leading
                    line = word
                else:
                    line = candidate

            if y < 50:
                pdf.showPage()
                y = page_height - 50
                pdf.setFont(font, size)
            pdf.drawString(left_margin, y, line)
            y -= leading

    draw_wrapped(title, "Times-Bold", 16, 22, 510)
    y -= 8
    draw_wrapped(content, "Times-Roman", 11, 15, 510)

    pdf.save()
    return output.getvalue()


@app.get("/api/notes/<int:note_id>/download")
@login_required
def download_note(note_id):
    note = get_note_or_404(note_id)

    if not can_edit(g.user, note):
        return error("You don't have permission to download this note.", 403)

    try:
        parser = NoteParser()
        parser.feed(note["content"] or "")
        pdf_bytes = create_note_pdf(note["title"], parser.text())

        filename = "".join(
            char for char in note["title"]
            if char.isalnum() or char in (" ", "-", "_")
        ).strip() or "note"

        return send_file(
            io.BytesIO(pdf_bytes),
            mimetype="application/pdf",
            as_attachment=True,
            download_name=f"{filename}.pdf",
        )
    except Exception:
        app.logger.exception("Could not export note %s as PDF", note_id)
        return error("Could not export this note. Please try again.", 500)


@app.get("/api/notebooks")
@login_required
def list_notebooks():
    rows = get_db().execute(
        "SELECT id, name, created_at FROM notebooks "
        "WHERE owner_id = ? ORDER BY name COLLATE NOCASE",
        (g.user["id"],),
    ).fetchall()
    return jsonify([dict(row) for row in rows])


@app.post("/api/notebooks")
@login_required
def create_notebook():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()

    if not name:
        return error("A notebook needs a name.", 400)

    db = get_db()
    try:
        cur = db.execute(
            "INSERT INTO notebooks (owner_id, name) VALUES (?, ?)",
            (g.user["id"], name),
        )
        db.commit()
    except sqlite3.IntegrityError:
        return error("You already have a notebook with that name.", 409)

    row = db.execute(
        "SELECT id, name, created_at FROM notebooks WHERE id = ?",
        (cur.lastrowid,),
    ).fetchone()
    return jsonify(dict(row)), 201


@app.get("/api/notebooks/<int:notebook_id>")
@login_required
def get_notebook(notebook_id):
    notebook = get_db().execute(
        "SELECT id, name, created_at FROM notebooks "
        "WHERE id = ? AND owner_id = ?",
        (notebook_id, g.user["id"]),
    ).fetchone()

    if notebook is None:
        return error("Notebook not found.", 404)

    notes = get_db().execute(
        "SELECT * FROM notes WHERE notebook_id = ? AND owner_id = ? "
        "ORDER BY updated_at DESC",
        (notebook_id, g.user["id"]),
    ).fetchall()

    return jsonify({
        "notebook": dict(notebook),
        "notes": [note_to_dict(note) for note in notes],
    })


@app.get("/api/notes/unfiled")
@login_required
def list_unfiled_notes():
    rows = get_db().execute(
        "SELECT * FROM notes WHERE owner_id = ? AND notebook_id IS NULL "
        "ORDER BY updated_at DESC",
        (g.user["id"],),
    ).fetchall()
    return jsonify([note_to_dict(row) for row in rows])

@app.delete("/api/tags/<tag>")
@login_required
def delete_tag(tag):
    db = get_db()
    db.execute(
        "DELETE FROM note_tags "
        "WHERE tag = ? AND note_id IN "
        "(SELECT id FROM notes WHERE owner_id = ?)",
        (tag, g.user["id"]),
    )
    db.execute(
        "DELETE FROM tags WHERE tag = ? AND owner_id = ?",
        (tag, g.user["id"]),
    )
    db.commit()
    return jsonify({"message": "Tag deleted."})


@app.get("/api/tags")
@login_required
def list_tags():
    rows = get_db().execute(
        "SELECT tag FROM tags WHERE owner_id = ? "
        "UNION "
        "SELECT note_tags.tag FROM note_tags "
        "JOIN notes ON notes.id = note_tags.note_id "
        "WHERE notes.owner_id = ? "
        "ORDER BY tag",
        (g.user["id"], g.user["id"]),
    ).fetchall()
    return jsonify([row["tag"] for row in rows])


@app.post("/api/tags")
@login_required
def create_tag():
    data = request.get_json(silent=True) or {}
    tag = (data.get("tag") or "").strip()

    if not tag:
        return error("Enter a tag name.", 400)
    if "," in tag:
        return error("Tag names cannot contain commas.", 400)

    db = get_db()
    db.execute(
        "INSERT INTO tags (owner_id, tag) VALUES (?, ?)",
        (g.user["id"], tag),
    )
    db.commit()
    return jsonify({"tag": tag}), 201

# admin

@app.get("/api/admin/users")
@admin_required
def admin_list_users():
    rows = get_db().execute("SELECT * FROM users ORDER BY id").fetchall()
    return jsonify([user_to_dict(r) for r in rows])


# frontend

@app.get("/<folder>/<path:filename>")
def frontend(folder, filename):
    # Only the frontend folders are served, never backend/ (keeps notesy.db private).
    if folder not in FRONTEND_FOLDERS:
        abort(404)
    return send_from_directory(os.path.join(PROJECT_DIR, folder), filename)


@app.errorhandler(404)
def not_found(_error):
    if request.path.startswith("/api/"):
        return error("Not found.", 404)
    return "Page not found", 404

@app.route('/')
def home():
    if current_user():
        return redirect('/home')
    return render_template('landing-page.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/plans')
def plans():
    return render_template('plans.html')

@app.route('/signup')
def signup_page():
    return render_template('signup.html')

@app.route('/login')
def login_page():
    return render_template('login.html')

@app.route('/home')
def home_page():
    user = current_user()
    if user is None:
        return redirect("/login")
    recent_notes = get_db().execute("SELECT * FROM notes WHERE owner_id = ? ORDER BY updated_at DESC LIMIT 3", (user["id"],)).fetchall()
    return render_template('home.html', current_user=user, recent_notes=recent_notes)

@app.route("/search")
@login_required
def search():
    q = request.args.get("query", "").strip()

    notes = []
    if q:
        rows = get_db().execute("SELECT DISTINCT notes.* FROM NOTES LEFT JOIN note_tags ON note_tags.note_id = notes.id WHERE notes.owner_id = ? AND (notes.title LIKE ? OR note_tags.tag LIKE ?) ORDER BY notes.updated_at DESC", (g.user["id"], f"%{q}%", f"%{q}%"),).fetchall()
        notes = [note_to_dict(r) for r in rows]

    return render_template("search.html", query=q, notes=notes)

@app.route('/templates')
def templates():
    return render_template('templates.html')

@app.route('/tags')
def tags_page():
    return render_template("tags.html")

@app.route('/shared')
def shared():
    return render_template("notes.html", shared_page=True)

@app.route('/notes')
def notes_page():
    return render_template("notes.html")

@app.route("/notes/<int:note_id>")
@login_required
def note_page(note_id):
    note = get_note_or_404(note_id)
    if not can_view(g.user, note):
        abort(403)

    shared_users = get_db().execute("SELECT users.id, users.username FROM note_users JOIN users ON users.id = note_users.user_id WHERE note_users.note_id = ?", (note_id,),).fetchall()
    return render_template("note.html", note=note_to_dict(note), is_admin=note["owner_id"] == g.user["id"], can_edit=can_edit(g.user, note), shared_users=shared_users, error=request.args.get("error"))

@app.post("/notes/<int:note_id>/users")
@login_required
def add_note_user(note_id):
    note = get_note_or_404(note_id)
    if note["owner_id"] != g.user["id"]:
        abort(403)

    username = request.form.get("username", "").strip()
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()

    if user is None:
        return redirect(f"/notes/{note_id}?error=No user named {username}")
    if user["id"] == g.user["id"]:
        return redirect(f"/notes/{note_id}?error=You are already the admin of this note.")

    db.execute("INSERT OR IGNORE INTO note_users (note_id, user_id) VALUES (?, ?)", (note_id, user["id"]))
    db.commit()
    return redirect(f"/notes/{note_id}")

@app.post("/notes/<int:note_id>/users/<int:user_id>/remove")
@login_required
def remove_note_user(note_id, user_id):
    note = get_note_or_404(note_id)
    if note["owner_id"] != g.user["id"]:
        abort(403)

    db = get_db()
    db.execute("DELETE FROM note_users WHERE note_id = ? AND user_id = ?", (note_id, user_id))
    db.commit()
    return redirect(f"/notes/{note_id}")

@app.route('/notebooks')
def notebooks_page():
    return render_template("notebooks.html")

@app.route('/account')
def account_page():
    user = current_user()
    if user is None:
        return redirect("/login")
    return render_template("account.html", current_user=user, birthday=format_date(user["birthday"]), member_since=format_date(user["created_at"]))

@app.route('/account-edit', methods=["GET", "POST"])
def account_edit_page():
    user = current_user()
    if user is None:
        return redirect("/login")

    if request.method == "GET":
        return render_template("account-edit.html", current_user=user)

    name = request.form.get("name", "").strip()
    username = request.form.get("username", "").strip()
    email = request.form.get("email", "").strip()
    password = request.form.get("password", "")
    birthday = request.form.get("birthday", "").strip()

    def show_error(message):
        return render_template("account-edit.html", current_user=user, error=message), 400

    if not username:
        return show_error("Please enter a username.")
    if not email:
        return show_error("Please enter an email.")
    if password and len(password) < 6:
        return show_error("Password must be at least 6 characters long.")

    db = get_db()
    try:
        db.execute("UPDATE users SET name = ?, username = ?, email = ?, birthday = ? WHERE id = ?", (name, username, email, birthday, user["id"]))
        if password:
            db.execute("UPDATE users SET password = ? WHERE id = ?", (password, user["id"]))
        db.commit()
    except sqlite3.IntegrityError:
        return show_error("That username is already taken; please try again.")
    
    return redirect("/account")

def format_date(value):
    """'2026-10-26 16:12:44' or '2026-10-26' -> '10-26-2026'."""
    if not value:
        return "Not set"
    year, month, day = value[:10].split("-")
    return f"{month}-{day}-{year}"

init_db()

if __name__ == "__main__":
    app.run(debug=True)
