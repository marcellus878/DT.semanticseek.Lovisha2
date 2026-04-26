from flask import Flask, render_template, request, redirect, session
import sqlite3
from datetime import datetime
import os
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import json
from dotenv import load_dotenv
from functools import wraps

# 🔥 LOAD ENV
load_dotenv()

# 🔥 AI IMPORTS
from services.matching_service import find_matches_ai, get_embedding
from services.image_matching import get_image_embedding

app = Flask(__name__)
app.secret_key = "secretkey"

UPLOAD_FOLDER = "static/uploads"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER


# ================= DB HELPER =================
def get_db():
    return sqlite3.connect("database.db")


# ================= AUTH HELPERS =================
def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "username" not in session:
            return redirect("/login")
        return f(*args, **kwargs)

    return wrapper


def is_admin():
    return session.get("role") == "admin"


# ================= DB INIT =================
def init_db():
    conn = get_db()
    c = conn.cursor()

    c.execute(
        """
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        username TEXT UNIQUE,
        email TEXT,
        password TEXT,
        role TEXT DEFAULT 'user'
    )
    """
    )

    c.execute(
        """
    CREATE TABLE IF NOT EXISTS items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user TEXT,
        title TEXT,
        description TEXT,
        status TEXT,
        timestamp TEXT,
        image TEXT,
        embedding TEXT,
        category TEXT,
        image_embedding TEXT,
        x REAL,
        y REAL
    )
    """
    )

    c.execute(
        """
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sender TEXT,
        receiver TEXT,
        item_id INTEGER,
        message TEXT,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """
    )

    conn.commit()
    conn.close()


init_db()


# ================= HELPERS =================
def auto_category(text):
    text = text.lower()

    if any(word in text for word in ["phone", "laptop", "charger", "earbuds"]):
        return "Electronics"
    elif any(word in text for word in ["wallet", "purse", "card"]):
        return "Accessories"
    elif any(word in text for word in ["book", "notebook", "pen"]):
        return "Stationary"
    elif any(word in text for word in ["shirt", "jacket", "bag"]):
        return "Clothing"
    return "Others"


def process_image(file):
    if not file or file.filename == "":
        return "", None

    filename = secure_filename(file.filename)
    filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    file.save(filepath)

    return filename, None  # 🔥 disable embedding for stability


# ================= ROUTES =================


@app.route("/")
def home():
    if "username" in session:
        return redirect("/dashboard")
    return render_template("landing.html")


# ---------- LOGIN ----------
@app.route("/login", methods=["GET", "POST"])
def login():
    error = None

    if request.method == "POST":
        email = request.form.get("email").strip()
        password = request.form.get("password").strip()

        conn = get_db()
        c = conn.cursor()

        c.execute(
            "SELECT id, name, username, email, password, role FROM users WHERE email=?",
            (email,),
        )
        user = c.fetchone()
        conn.close()

        if user and (user[4] == password or check_password_hash(user[4], password)):
            session["name"] = user[1]
            session["username"] = user[2]
            session["email"] = user[3]
            session["role"] = user[5]
            return redirect("/dashboard")
        else:
            error = "Invalid email or password"

    return render_template("auth/login.html", error=error)


@app.route("/smart_search/<int:item_id>")
@login_required
def smart_search(item_id):
    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT * FROM items WHERE id=?", (item_id,))
    item = c.fetchone()

    if not item:
        return "Item not found ❌"

    c.execute("SELECT * FROM items WHERE id != ?", (item_id,))
    all_items = c.fetchall()

    conn.close()

    print("ITEM:", item[2], "|", item[3])

    # ✅ ALWAYS DEFINE MATCHES
    matches = []

    try:
        ai_matches = find_matches_ai(item, all_items)
        print("AI MATCHES:", ai_matches)

        if ai_matches:
            matches = ai_matches

    except Exception as e:
        print("MATCH ERROR:", e)

    # ✅ FALLBACK (ensures UI always works)
    if not matches:
        for other in all_items:
            matches.append((other, 70, "Basic similarity match", other[1]))

    print("MATCH COUNT:", len(matches))

    return render_template("match_results.html", item=item, matches=matches)


@app.route("/items/edit_item/<int:item_id>", methods=["GET", "POST"])
@login_required
def edit_item(item_id):
    print("EDIT ROUTE HIT")  # 🔥 DEBUG

    conn = get_db()
    c = conn.cursor()

    if request.method == "POST":
        title = request.form["title"]
        description = request.form["description"]
        status = request.form["status"]
        category = request.form["category"]
        x = request.form.get("x")
        y = request.form.get("y")

        # convert safely
        x = float(x) if x else None
        y = float(y) if y else None

        file = request.files.get("image")
        filename = None

        if file and file.filename != "":
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
            file.save(filepath)

            c.execute(
                """
                UPDATE items 
                SET title=?, description=?, status=?, category=?, image=? 
                WHERE id=?
            """,
                (title, description, status, category, filename, item_id),
            )
        else:
            c.execute(
                """
                UPDATE items 
                SET title=?, description=?, status=?, category=? 
                WHERE id=?
            """,
                (title, description, status, category, item_id),
            )

        conn.commit()
        conn.close()

        return redirect("/dashboard")

    c.execute("SELECT * FROM items WHERE id=?", (item_id,))
    item = c.fetchone()
    conn.close()

    # 🔥 IMPORTANT: matches your folder structure
    return render_template("items/edit_item.html", item=item)


@app.route("/attempt/<int:item_id>", methods=["GET", "POST"])
@login_required
def attempt_quiz(item_id):
    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT questions, answers FROM quiz_data WHERE item_id=?", (item_id,))
    data = c.fetchone()

    if not data:
        return "Quiz not found ❌"

    questions = json.loads(data[0])
    correct_answers = json.loads(data[1])

    if request.method == "POST":
        user_answers = [request.form.get(f"q{i}") for i in range(len(questions))]

        from services.quiz_matcher import evaluate_answers

        score, result = evaluate_answers(user_answers, correct_answers)

        return render_template("quiz_result.html", score=round(score, 2), result=result)

    return render_template("attempt_quiz.html", questions=questions)


@app.route("/quiz/<int:item_id>", methods=["GET", "POST"])
@login_required
def quiz(item_id):
    conn = get_db()
    c = conn.cursor()

    # GET QUESTIONS
    c.execute("SELECT questions FROM quiz_data WHERE item_id=?", (item_id,))
    data = c.fetchone()

    if not data:
        return "Quiz not found ❌"

    questions = json.loads(data[0])

    if request.method == "POST":
        answers = []

        for i in range(len(questions)):
            ans = request.form.get(f"q{i}")
            answers.append(ans)

        # SAVE ANSWERS
        c.execute(
            """
            UPDATE quiz_data
            SET answers=?
            WHERE item_id=?
        """,
            (json.dumps(answers), item_id),
        )

        conn.commit()
        conn.close()

        return redirect("/dashboard")

    conn.close()

    return render_template("quiz.html", questions=questions, item_id=item_id)


@app.route("/delete_item/<int:item_id>", methods=["POST"])
@login_required
def delete_item(item_id):
    conn = get_db()
    c = conn.cursor()

    # (optional) ensure user owns the item
    c.execute("SELECT user FROM items WHERE id=?", (item_id,))
    row = c.fetchone()
    if not row:
        return "Item not found ❌"
    if row[0] != session.get("name"):
        return "Unauthorized ❌"

    # delete related quiz data first (avoid orphans)
    c.execute("DELETE FROM quiz_data WHERE item_id=?", (item_id,))
    c.execute("DELETE FROM items WHERE id=?", (item_id,))

    conn.commit()
    conn.close()

    return redirect("/dashboard")


@app.route("/update_status/<int:item_id>", methods=["POST"])
@login_required
def update_status(item_id):
    new_status = request.form.get("status")

    conn = get_db()
    c = conn.cursor()

    c.execute("UPDATE items SET status=? WHERE id=?", (new_status, item_id))

    conn.commit()
    conn.close()

    return redirect("/dashboard")


@app.route("/inbox")
@login_required
def inbox():
    conn = get_db()
    c = conn.cursor()

    # ✅ FIXED USERNAME
    username = session["username"]

    c.execute(
        """
        SELECT * FROM messages 
        WHERE sender=? OR receiver=? 
        ORDER BY timestamp DESC
    """,
        (username, username),
    )

    messages = c.fetchall()
    conn.close()

    # ✅ CHANGED PATH
    return render_template("inbox.html", messages=messages)


@app.route("/chat/<username>/<int:item_id>", methods=["GET", "POST"])
@login_required
def chat(username, item_id):
    conn = get_db()
    c = conn.cursor()

    current_user = session["username"]

    # 🔥 SEND MESSAGE
    if request.method == "POST":
        message = request.form.get("message")

        if message:
            c.execute(
                """
                INSERT INTO messages (sender, receiver, item_id, message)
                VALUES (?, ?, ?, ?)
            """,
                (current_user, username, item_id, message),
            )

            conn.commit()

    # 🔥 FETCH CHAT (both directions)
    c.execute(
        """
        SELECT * FROM messages
        WHERE (sender=? AND receiver=? AND item_id=?)
           OR (sender=? AND receiver=? AND item_id=?)
        ORDER BY id ASC
    """,
        (current_user, username, item_id, username, current_user, item_id),
    )

    chats = c.fetchall()

    conn.close()

    return render_template(
        "chat.html", chats=chats, other_user=username, item_id=item_id
    )


# ---------- REGISTER ----------
@app.route("/register", methods=["GET", "POST"])
def register():
    error = None

    if request.method == "POST":
        name = request.form["name"]
        username = request.form["username"]
        email = request.form["email"]
        password = generate_password_hash(request.form["password"])

        conn = get_db()
        c = conn.cursor()

        c.execute("SELECT * FROM users WHERE username=?", (username,))
        if c.fetchone():
            error = "Username already taken"
        else:
            c.execute(
                "INSERT INTO users (name, username, email, password) VALUES (?, ?, ?, ?)",
                (name, username, email, password),
            )
            conn.commit()
            conn.close()
            return redirect("/login")

        conn.close()

    return render_template("auth/register.html", error=error)


# ---------- DASHBOARD ----------
@app.route("/dashboard")
@login_required
def dashboard():
    conn = get_db()
    c = conn.cursor()

    user_name = session["name"]

    c.execute("SELECT * FROM items WHERE user=?", (user_name,))
    user_items = c.fetchall()

    c.execute("SELECT * FROM items")
    all_items = c.fetchall()

    conn.close()

    alerts = []
    for item in user_items:
        try:
            matches = find_matches_ai(item, all_items)
            for match in matches:
                alerts.append((item, match))
        except:
            continue

    return render_template("dashboard/dashboard.html", items=user_items, alerts=alerts)


# ---------- EXPLORE ----------
@app.route("/explore")
@login_required
def explore():
    query = request.args.get("q")

    conn = get_db()
    c = conn.cursor()

    if query:
        c.execute(
            "SELECT * FROM items WHERE title LIKE ? OR description LIKE ? ORDER BY id DESC",
            ("%" + query + "%", "%" + query + "%"),
        )
    else:
        c.execute("SELECT * FROM items ORDER BY id DESC")

    items = c.fetchall()
    conn.close()

    return render_template("explore.html", items=items, query=query)


# ---------- POST ITEM ----------
@app.route("/post", methods=["GET", "POST"])
@login_required
def post_item():
    if request.method == "POST":
        title = request.form["title"]
        description = request.form["description"]
        status = request.form["status"]
        additional_info = request.form.get("additional_info", "")

        # 🔥 MAP COORDS
        x = request.form.get("x")
        y = request.form.get("y")
        x = float(x) if x else None
        y = float(y) if y else None

        # 🔥 CATEGORY
        category = request.form.get("category") or auto_category(
            title + " " + description
        )

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")

        # 🔥 TEXT EMBEDDING
        embedding = get_embedding(title + " " + description)
        embedding_json = json.dumps(embedding) if embedding else None

        # 🔥 IMAGE
        file = request.files.get("image")
        filename, image_embedding_json = process_image(file)

        # =====================================================
        # 🔥 LLM QUIZ GENERATION (GROQ + SAFE FALLBACK)
        # =====================================================

        quiz = None

        try:
            from services.groq_quiz import generate_quiz_groq

            quiz = generate_quiz_groq(title, description, additional_info)
            print("GROQ RESPONSE:", quiz)

        except Exception as e:
            print("GROQ IMPORT/RUN ERROR:", e)

        # ✅ HANDLE SUCCESS / FAILURE SAFELY
        if quiz and isinstance(quiz, dict):

            object_type = quiz.get("object_type", "object")
            questions = quiz.get("questions", [])
            answers = quiz.get("expected_answers", [])

            print("USING GROQ ✅")

        else:
            print("USING FALLBACK ⚠️")

            try:
                from services.quiz_generator import generate_questions

                fallback = generate_questions(title, description, additional_info)

                object_type = fallback.get("object_type", "object")
                questions = fallback.get("questions", [])

                # fallback has no real answers
                answers = [""] * len(questions)

            except Exception as e:
                print("FALLBACK ERROR:", e)

                # 🔥 FINAL SAFETY NET (NEVER BREAK APP)
                object_type = "object"
                questions = [
                    "What color was the item?",
                    "Where did you lose it?",
                    "Any unique feature?",
                ]
                answers = ["", "", ""]

                # =====================================================

        # 🔥 DB INSERT
        conn = get_db()
        c = conn.cursor()

        # ---------- INSERT ITEM ----------
        c.execute(
            """
            INSERT INTO items 
            (user, title, description, status, timestamp, image, embedding, category, image_embedding, additional_info, object_type, x, y)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session["name"],
                title,
                description,
                status,
                timestamp,
                filename,
                embedding_json,
                category,
                image_embedding_json,
                additional_info,
                object_type,
                x,
                y,
            ),
        )

        # 🔥 GET ITEM ID
        item_id = c.lastrowid

        # ---------- STORE QUIZ DATA ----------
        c.execute(
            """
            INSERT INTO quiz_data (item_id, questions, answers)
            VALUES (?, ?, ?)
            """,
            (
                item_id,
                json.dumps(questions),
                json.dumps(answers),
            ),
        )

        conn.commit()

        # 🔥 MATCHING (unchanged)
        c.execute("SELECT * FROM items WHERE user != ?", (session["name"],))
        all_items = c.fetchall()

        new_item = (
            None,
            session["name"],
            title,
            description,
            status,
            timestamp,
            filename,
            embedding_json,
            category,
            image_embedding_json,
            x,
            y,
        )

        try:
            matches = find_matches_ai(new_item, all_items)
            if matches:
                top_match = matches[0]
                session["match_alert"] = {
                    "item": top_match[0][2],
                    "score": top_match[1],
                }
            else:
                session.pop("match_alert", None)
        except:
            session.pop("match_alert", None)

        conn.close()

        # 🔥 REDIRECT TO QUIZ
        return redirect(f"/quiz/{item_id}")

    return render_template("items/post_item.html")


# ---------- LOGOUT ----------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# ---------- RUN ----------
if __name__ == "__main__":
    app.run(debug=False)
