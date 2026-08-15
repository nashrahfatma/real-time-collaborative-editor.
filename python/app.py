"""
app.py
------------------------------------------------------------
Real-Time Collaborative Text Editor - Main Application
------------------------------------------------------------
Tech used:
  - Flask            -> web server & routing
  - Flask-SocketIO   -> real-time, two-way communication (WebSockets)
  - MySQL            -> stores users and documents

How the "real-time" part works:
  1. When a user opens a document, their browser joins a
     Socket.IO "room" named after that document's id.
  2. Every time they type or format text, the browser sends the
     updated HTML content to the server via a "text_change" event.
  3. The server immediately re-broadcasts that content to every
     other browser in the same room, so everyone sees the
     update instantly (no page refresh needed).
  4. 1.5 seconds after the user stops typing, the content is
     also saved to MySQL so it isn't lost.
------------------------------------------------------------
"""

import os
import mimetypes
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_socketio import SocketIO, join_room, emit
from werkzeug.security import generate_password_hash, check_password_hash
from db import get_connection

# ------------------------------------------------------------
# Windows sometimes has broken/missing MIME type registrations,
# which makes Flask serve .css and .js files with the wrong
# Content-Type. Browsers then silently refuse to apply the
# stylesheet. These two lines force the correct types so the
# CSS always loads correctly regardless of the OS's registry.
# ------------------------------------------------------------
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("application/javascript", ".js")

# ------------------------------------------------------------
# App setup
# ------------------------------------------------------------
# template_folder / static_folder point OUTSIDE the python/ folder
# so the project can keep separate "html" and "css" directories
# while Flask still finds them correctly.
app = Flask(
    __name__,
    template_folder="../html",
    static_folder="../css",
    static_url_path="/css"
)
# On your own machine this falls back to a default value.
# On the live server, set a real SECRET_KEY environment variable instead.
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key")

socketio = SocketIO(app)

# In-memory cache of the latest content for each open document.
# Key   -> document_id
# Value -> current HTML content
# This avoids hitting the database on every single keystroke.
live_documents = {}

# ------------------------------------------------------------
# Live presence tracking: who currently has each document open.
# active_users:  { doc_id: { socket_session_id: username } }
# sid_to_doc:    { socket_session_id: doc_id }  (used on disconnect,
#                 since a disconnect event only gives us the sid)
# ------------------------------------------------------------
active_users = {}
sid_to_doc = {}


def current_user_id():
    return session.get("user_id")


# ------------------------------------------------------------
# ROUTE: Home
# ------------------------------------------------------------
@app.route("/")
def home():
    if current_user_id():
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


# ------------------------------------------------------------
# ROUTE: Register
# ------------------------------------------------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        email = request.form["email"].strip()
        password = request.form["password"]
        password_hash = generate_password_hash(password)

        conn = get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO users (username, email, password_hash) VALUES (%s, %s, %s)",
                (username, email, password_hash)
            )
            conn.commit()
            flash("Account created! Please log in.", "success")
            return redirect(url_for("login"))
        except Exception as err:
            flash(f"Could not register: {err}", "error")
        finally:
            cursor.close()
            conn.close()

    return render_template("register.html")


# ------------------------------------------------------------
# ROUTE: Login
# ------------------------------------------------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip()
        password = request.form["password"]

        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid email or password.", "error")

    return render_template("login.html")


# ------------------------------------------------------------
# ROUTE: Logout
# ------------------------------------------------------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ------------------------------------------------------------
# ROUTE: Dashboard
# ------------------------------------------------------------
@app.route("/dashboard", methods=["GET", "POST"])
def dashboard():
    if not current_user_id():
        return redirect(url_for("login"))

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == "POST":
        title = request.form["title"].strip() or "Untitled Document"
        cursor.execute(
            "INSERT INTO documents (title, content, owner_id) VALUES (%s, '', %s)",
            (title, current_user_id())
        )
        conn.commit()

    cursor.execute(
        "SELECT id, title, updated_at FROM documents WHERE owner_id = %s ORDER BY updated_at DESC",
        (current_user_id(),)
    )
    documents = cursor.fetchall()
    cursor.close()
    conn.close()

    return render_template("dashboard.html", documents=documents, username=session.get("username"))


# ------------------------------------------------------------
# ROUTE: Editor page for one specific document
# ------------------------------------------------------------
@app.route("/editor/<int:doc_id>")
def editor(doc_id):
    if not current_user_id():
        return redirect(url_for("login"))

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM documents WHERE id = %s", (doc_id,))
    document = cursor.fetchone()
    cursor.close()
    conn.close()

    if not document:
        return "Document not found", 404

    return render_template("editor.html", document=document, username=session.get("username"))


# ------------------------------------------------------------
# SOCKET.IO EVENT: a user opens a document
# ------------------------------------------------------------
@socketio.on("join_document")
def handle_join(data):
    doc_id = str(data["doc_id"])
    username = data.get("username", "Guest")
    join_room(doc_id)

    # ---- Track this connection so we can show "who's online" ----
    sid = request.sid
    sid_to_doc[sid] = doc_id
    active_users.setdefault(doc_id, {})[sid] = username

    if doc_id in live_documents:
        emit("load_content", {"content": live_documents[doc_id]})
    else:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT content FROM documents WHERE id = %s", (doc_id,))
        row = cursor.fetchone()
        cursor.close()
        conn.close()

        content = row["content"] if row else ""
        live_documents[doc_id] = content
        emit("load_content", {"content": content})

    # Let everyone in the room (including the new joiner) know who's here
    emit(
        "presence_update",
        {"users": list(active_users[doc_id].values())},
        room=doc_id
    )


# ------------------------------------------------------------
# SOCKET.IO EVENT: a user closes the tab / disconnects
# Removes them from the presence list and notifies everyone else.
# ------------------------------------------------------------
@socketio.on("disconnect")
def handle_disconnect():
    sid = request.sid
    doc_id = sid_to_doc.pop(sid, None)

    if doc_id and doc_id in active_users:
        active_users[doc_id].pop(sid, None)
        emit(
            "presence_update",
            {"users": list(active_users[doc_id].values())},
            room=doc_id
        )


# ------------------------------------------------------------
# SOCKET.IO EVENT: content changed - broadcast in real time
# ------------------------------------------------------------
@socketio.on("text_change")
def handle_text_change(data):
    doc_id = str(data["doc_id"])
    new_content = data["content"]

    live_documents[doc_id] = new_content

    # include_self=False -> the person typing doesn't get their own update back
    emit("update_content", {"content": new_content}, room=doc_id, include_self=False)


# ------------------------------------------------------------
# SOCKET.IO EVENT: save the document to MySQL
# ------------------------------------------------------------
@socketio.on("save_document")
def handle_save(data):
    doc_id = data["doc_id"]
    content = data["content"]

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE documents SET content = %s WHERE id = %s",
        (content, doc_id)
    )
    conn.commit()
    cursor.close()
    conn.close()

    emit("save_status", {"status": "saved"})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    socketio.run(app, host="0.0.0.0", port=port, debug=False)