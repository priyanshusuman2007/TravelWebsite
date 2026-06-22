from flask import Flask, render_template, request, redirect, session
from functools import wraps
import sqlite3
import os
import csv

app = Flask(__name__)
app.secret_key = "dev-secret-key-change-this-later-9f8a7b6c5d4e3f2a1b"

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "12345678"

os.makedirs("static/uploads", exist_ok=True)


def get_db():
    conn = sqlite3.connect("travel.db")
    conn.row_factory = sqlite3.Row
    return conn


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect("/login")
        return f(*args, **kwargs)
    return decorated


def init_db():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            email TEXT,
            phone TEXT,
            destination TEXT
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tours (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            days TEXT,
            price TEXT,
            image TEXT,
            description TEXT,
            highlights TEXT,
            location TEXT
        )
    """)
    conn.commit()
    conn.close()


init_db()


# ===== AUTH =====
@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session["logged_in"] = True
            return redirect("/admin")
        else:
            error = "Invalid username or password"
    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.pop("logged_in", None)
    return redirect("/login")


# ===== PUBLIC =====
@app.route("/")
def home():
    conn = get_db()
    tours = conn.execute("SELECT * FROM tours LIMIT 3").fetchall()
    conn.close()
    return render_template("index.html", tours=tours)


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/contact")
def contact():
    return render_template("contact.html")


@app.route("/contact-message", methods=["POST"])
def contact_message():
    name = request.form["name"]
    email = request.form["email"]
    subject = request.form.get("subject", "")
    message = request.form["message"]

    file_exists = os.path.isfile("messages.csv")
    with open("messages.csv", "a", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        if not file_exists:
            writer.writerow(["Name", "Email", "Subject", "Message"])
        writer.writerow([name, email, subject, message])

    return render_template("contact_success.html", name=name)


@app.route("/tours")
def tours():
    conn = get_db()
    all_tours = conn.execute("SELECT * FROM tours").fetchall()
    conn.close()
    return render_template("tours.html", tours=all_tours)


@app.route("/tour/<int:tour_id>")
def tour_details(tour_id):
    conn = get_db()
    tour = conn.execute("SELECT * FROM tours WHERE id=?", (tour_id,)).fetchone()
    conn.close()
    if tour is None:
        return render_template("404.html"), 404
    return render_template("tour_details.html", tour=tour)


@app.route("/search", methods=["POST"])
def search():
    destination = request.form["destination"].lower()
    conn = get_db()
    tour = conn.execute(
        "SELECT * FROM tours WHERE LOWER(name) LIKE ? OR LOWER(location) LIKE ?",
        (f"%{destination}%", f"%{destination}%")
    ).fetchone()
    conn.close()
    if tour:
        return redirect(f"/tour/{tour['id']}")
    return redirect("/tours")


@app.route("/booking", methods=["GET", "POST"])
def booking():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        phone = request.form["phone"]
        destination = request.form["destination"]

        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO bookings (name, email, phone, destination) VALUES (?, ?, ?, ?)",
                (name, email, phone, destination)
            )
            conn.commit()
        finally:
            conn.close()

        return render_template("success.html", name=name)

    conn = get_db()
    tours = conn.execute("SELECT * FROM tours").fetchall()
    conn.close()
    return render_template("booking.html", tours=tours)


@app.route("/subscribe", methods=["POST"])
def subscribe():
    email = request.form["email"]
    file_exists = os.path.isfile("subscribers.csv")
    with open("subscribers.csv", "a", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        if not file_exists:
            writer.writerow(["Email"])
        writer.writerow([email])
    return redirect("/")


# ===== ADMIN =====
@app.route("/admin")
@login_required
def admin():
    conn = get_db()
    bookings = conn.execute("SELECT * FROM bookings").fetchall()
    conn.close()
    return render_template("admin.html", bookings=bookings)


@app.route("/delete/<int:id>")
@login_required
def delete_booking(id):
    conn = get_db()
    conn.execute("DELETE FROM bookings WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return redirect("/admin")


@app.route("/admin/messages")
@login_required
def admin_messages():
    messages = []
    if os.path.isfile("messages.csv"):
        with open("messages.csv", "r", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            for row in reader:
                messages.append(row)
    return render_template("admin_messages.html", messages=messages)


@app.route("/manage-tours")
@login_required
def manage_tours():
    conn = get_db()
    tours = conn.execute("SELECT * FROM tours").fetchall()
    conn.close()
    return render_template("manage_tours.html", tours=tours)


@app.route("/add-tour", methods=["GET", "POST"])
@login_required
def add_tour():
    if request.method == "POST":
        name = request.form["name"]
        days = request.form["days"]
        price = request.form["price"]
        description = request.form["description"]
        highlights = request.form["highlights"]
        location = request.form["location"]

        image = request.files["image"]
        filename = image.filename
        image.save("static/uploads/" + filename)

        conn = get_db()
        try:
            conn.execute(
                """
                INSERT INTO tours (name, days, price, image, description, highlights, location)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (name, days, price, filename, description, highlights, location)
            )
            conn.commit()
        finally:
            conn.close()

        return redirect("/manage-tours")

    return render_template("add_tour.html")


@app.route("/edit-tour/<int:id>", methods=["GET", "POST"])
@login_required
def edit_tour(id):
    conn = get_db()

    if request.method == "POST":
        name = request.form["name"]
        days = request.form["days"]
        price = request.form["price"]
        description = request.form["description"]
        highlights = request.form["highlights"]
        location = request.form["location"]
        image_file = request.files.get("image")

        if image_file and image_file.filename != "":
            filename = image_file.filename
            image_file.save("static/uploads/" + filename)
            conn.execute("""
                UPDATE tours
                SET name=?, days=?, price=?, description=?, highlights=?, location=?, image=?
                WHERE id=?
            """, (name, days, price, description, highlights, location, filename, id))
        else:
            conn.execute("""
                UPDATE tours
                SET name=?, days=?, price=?, description=?, highlights=?, location=?
                WHERE id=?
            """, (name, days, price, description, highlights, location, id))

        conn.commit()
        conn.close()
        return redirect("/manage-tours")

    tour = conn.execute("SELECT * FROM tours WHERE id=?", (id,)).fetchone()
    conn.close()
    return render_template("edit_tour.html", tour=tour)


@app.route("/delete-tour/<int:id>")
@login_required
def delete_tour(id):
    conn = get_db()
    conn.execute("DELETE FROM tours WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return redirect("/manage-tours")


# ===== ERRORS =====
@app.errorhandler(404)
def page_not_found(e):
    return render_template("404.html"), 404


@app.errorhandler(500)
def server_error(e):
    return render_template("500.html"), 500


if __name__ == "__main__":
    app.run(debug=True)