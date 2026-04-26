from flask import Flask, request, redirect, session, render_template_string
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import mysql.connector
import os
import qrcode
import cv2
from datetime import datetime

app = Flask(__name__)
app.secret_key = "change_this_secret_key"

# ================= CONFIG =================
UPLOAD_FOLDER = "static/qrcodes"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

DB_CONFIG = {
    "host": "localhost",
    "user": "qruser",          # or root
    "password": "1234",       # change this
    "database": "qr_project"
}
# =========================================

def get_db():
    return mysql.connector.connect(**DB_CONFIG)

def init_db():
    db = get_db()
    cur = db.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS users(
        id INT AUTO_INCREMENT PRIMARY KEY,
        username VARCHAR(50) UNIQUE,
        email VARCHAR(100),
        password VARCHAR(255),
        role VARCHAR(20) DEFAULT 'user'
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS qr_logs(
        id INT AUTO_INCREMENT PRIMARY KEY,
        username VARCHAR(50),
        action VARCHAR(20),
        data TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    db.commit()
    db.close()

BASE_HTML = """
<!DOCTYPE html>
<html>
<head>
<title>QR Management System</title>
<style>
body{font-family:Arial;background:#f4f4f4;padding:30px;}
.box{background:white;max-width:550px;margin:auto;padding:25px;border-radius:12px;
box-shadow:0 0 12px rgba(0,0,0,.2);}
input,button{width:100%%;padding:10px;margin:8px 0;}
button{background:#0078d4;color:white;border:none;cursor:pointer;}
button:hover{background:#005fa3;}
a{text-decoration:none;color:#0078d4;}
img{max-width:250px;display:block;margin:auto;}
.msg{color:red;}
.success{color:green;}
hr{margin:15px 0;}
</style>
</head>
<body>
<div class="box">
%s
</div>
</body>
</html>
"""

@app.route("/")
def home():
    if "user" in session:
        return redirect("/dashboard")
    return redirect("/login")

# ================= REGISTER =================
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        email = request.form["email"]
        password = generate_password_hash(request.form["password"])

        try:
            db = get_db()
            cur = db.cursor()
            cur.execute(
                "INSERT INTO users(username,email,password) VALUES(%s,%s,%s)",
                (username, email, password)
            )
            db.commit()
            db.close()
            return redirect("/login")
        except Exception as e:
            return render_template_string(BASE_HTML % f"""
            <h2>Register</h2>
            <p class='msg'>Error: {e}</p>
            <a href='/register'>Back</a>
            """)

    return render_template_string(BASE_HTML % """
    <h2>Register</h2>
    <form method="post">
        <input name="username" placeholder="Username" required>
        <input name="email" type="email" placeholder="Email" required>
        <input name="password" type="password" placeholder="Password" required>
        <button type="submit">Register</button>
    </form>
    <a href="/login">Already have account? Login</a>
    """)

# ================= LOGIN =================
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        db = get_db()
        cur = db.cursor(dictionary=True)
        cur.execute("SELECT * FROM users WHERE username=%s", (username,))
        user = cur.fetchone()
        db.close()

        if user and check_password_hash(user["password"], password):
            session["user"] = user["username"]
            session["role"] = user["role"]
            return redirect("/dashboard")
        else:
            return render_template_string(BASE_HTML % """
            <h2>Login</h2>
            <p class='msg'>Invalid Username or Password</p>
            <a href='/login'>Try Again</a>
            """)

    return render_template_string(BASE_HTML % """
    <h2>Login</h2>
    <form method="post">
        <input name="username" placeholder="Username" required>
        <input name="password" type="password" placeholder="Password" required>
        <button type="submit">Login</button>
    </form>
    <a href="/register">Create Account</a>
    """)

# ================= DASHBOARD =================
@app.route("/dashboard", methods=["GET", "POST"])
def dashboard():
    if "user" not in session:
        return redirect("/login")

    qr_result = ""

    if request.method == "POST":
        data = request.form["data"]

        filename = secure_filename(
            session["user"] + "_" + datetime.now().strftime("%H%M%S") + ".png"
        )
        filepath = os.path.join(UPLOAD_FOLDER, filename)

        qrcode.make(data).save(filepath)

        db = get_db()
        cur = db.cursor()
        cur.execute(
            "INSERT INTO qr_logs(username,action,data) VALUES(%s,%s,%s)",
            (session["user"], "GENERATE", data)
        )
        db.commit()
        db.close()

        qr_result = f"""
        <img src='/{filepath}'>
        <p class='success'>{data}</p>
        """

    admin_link = ""
    if session.get("role") == "admin":
        admin_link = "<a href='/admin'>Admin Panel</a><br>"

    return render_template_string(BASE_HTML % f"""
    <h2>Welcome {session['user']}</h2>

    <form method="post">
        <input name="data" placeholder="Enter text or URL" required>
        <button type="submit">Generate QR</button>
    </form>

    {qr_result}

    <hr>
    <a href='/reader'>Read QR</a><br>
    <a href='/logs'>View Logs</a><br>
    {admin_link}
    <a href='/logout'>Logout</a>
    """)

# ================= QR READER =================
@app.route("/reader", methods=["GET", "POST"])
def reader():
    if "user" not in session:
        return redirect("/login")

    result = ""

    if request.method == "POST":
        file = request.files["file"]

        if file:
            filename = secure_filename(file.filename)
            path = os.path.join(UPLOAD_FOLDER, filename)
            file.save(path)

            img = cv2.imread(path)
            detector = cv2.QRCodeDetector()
            data, bbox, _ = detector.detectAndDecode(img)

            if data:
                result = data

                db = get_db()
                cur = db.cursor()
                cur.execute(
                    "INSERT INTO qr_logs(username,action,data) VALUES(%s,%s,%s)",
                    (session["user"], "READ", result)
                )
                db.commit()
                db.close()
            else:
                result = "No QR Code Found"

    return render_template_string(BASE_HTML % f"""
    <h2>QR Reader</h2>

    <form method="post" enctype="multipart/form-data">
        <input type="file" name="file" required>
        <button type="submit">Read QR</button>
    </form>

    <p class='success'>{result}</p>

    <a href='/dashboard'>Back</a>
    """)

# ================= LOGS =================
@app.route("/logs")
def logs():
    if "user" not in session:
        return redirect("/login")

    db = get_db()
    cur = db.cursor()
    cur.execute(
        "SELECT action,data,created_at FROM qr_logs WHERE username=%s",
        (session["user"],)
    )
    rows = cur.fetchall()
    db.close()

    content = "<h2>Your Logs</h2>"

    for row in rows:
        content += f"<p>{row[2]} | {row[0]} | {row[1]}</p>"

    content += "<a href='/dashboard'>Back</a>"

    return render_template_string(BASE_HTML % content)

# ================= ADMIN PANEL =================
@app.route("/admin")
def admin():
    if session.get("role") != "admin":
        return redirect("/dashboard")

    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT username,email,role FROM users")
    users = cur.fetchall()
    db.close()

    content = "<h2>Admin Panel</h2>"

    for user in users:
        content += f"<p>{user[0]} | {user[1]} | {user[2]}</p>"

    content += "<a href='/dashboard'>Back</a>"

    return render_template_string(BASE_HTML % content)

# ================= LOGOUT =================
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")
@app.route("/create_admin")
def create_admin():
    db = get_db()
    cur = db.cursor()
    pw = generate_password_hash("admin123")
    cur.execute(
        "INSERT INTO users(username,email,password,role) VALUES(%s,%s,%s,%s)",
        ("admin","admin@gmail.com",pw,"admin")
    )
    db.commit()
    db.close()
    return "Admin Created"

if __name__ == "__main__":
    init_db()
    app.run(debug=True)