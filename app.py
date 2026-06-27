from flask import Flask, render_template, request, redirect, session, flash, url_for
from flask_mysqldb import MySQL
import bcrypt

app = Flask(__name__)
app.secret_key = "secret_key"

# ---------------------- DATABASE CONFIG ----------------------
app.config["MYSQL_HOST"] = "localhost"
app.config["MYSQL_USER"] = "root"
app.config["MYSQL_PASSWORD"] = "M.thamizh12@"  # Change if necessary
app.config["MYSQL_DB"] = "organ_transport"

mysql = MySQL(app)

# ---------------------- FRONT PAGE ----------------------
@app.route("/")
def front_page():
    return render_template("frontpage.html")

# ---------------------- STATIC PAGES ----------------------
@app.route("/faq")
def faq():
    return render_template("faq.html")

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/get_started")
def get_started():
    return render_template("next_page.html")

# ---------------------- AUTHENTICATION ----------------------
@app.route("/home")
def home():
    return redirect(url_for("login"))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]
        role = request.form["role"]

        hashed_password = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

        try:
            cur = mysql.connection.cursor()
            cur.execute("INSERT INTO users (name, email, password, role) VALUES (%s, %s, %s, %s)", 
                        (name, email, hashed_password, role))
            mysql.connection.commit()
            cur.close()

            flash("Account created successfully! Please log in.", "success")
            return redirect(url_for("login"))

        except Exception as e:
            flash("Error: " + str(e), "danger")

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"].encode("utf-8")

        cur = mysql.connection.cursor()
        cur.execute("SELECT id, name, password, role FROM users WHERE email=%s", (email,))
        user = cur.fetchone()
        cur.close()

        if user:
            hashed_password = user[2].encode("utf-8")
            if bcrypt.checkpw(password, hashed_password):
                session["user_id"] = user[0]
                session["user_name"] = user[1]
                session["user_role"] = user[3]

                if user[3] == "admin":
                    return redirect(url_for("admin_dashboard"))
                elif user[3] == "donor":
                    return redirect(url_for("donor_dashboard"))
                elif user[3] == "hospital":
                    return redirect(url_for("hospital_dashboard"))

        flash("Invalid email or password", "danger")
        return redirect(url_for("login"))

    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# ---------------------- DASHBOARDS ----------------------
@app.route("/admin_dashboard")
def admin_dashboard():
    if "user_id" not in session or session.get("user_role") != "admin":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("login"))

    cur = mysql.connection.cursor()
    cur.execute("""
    SELECT o.id, u.name AS donor_name, u.email AS donor_email, 
           o.organ_type, o.blood_group, o.status, 
           h.name AS hospital_name, h.email AS hospital_email
    FROM organs o
    JOIN users u ON o.donor_id = u.id
    LEFT JOIN users h ON o.hospital_id = h.id  
    WHERE o.status IN ('pending', 'requested', 'approved')
    """)
    pending_organs = cur.fetchall()
    cur.close()

    return render_template("admin_dashboard.html", pending_organs=pending_organs)

@app.route("/approve_organ/<int:organ_id>")
def approve_organ(organ_id):
    if "user_id" not in session or session["user_role"] != "admin":
        return redirect(url_for("login"))

    cur = mysql.connection.cursor()
    cur.execute("SELECT hospital_id FROM organs WHERE id = %s", (organ_id,))
    organ = cur.fetchone()

    if organ and organ[0]:
        cur.execute("UPDATE organs SET status = 'approved' WHERE id = %s", (organ_id,))
    else:
        cur.execute("UPDATE organs SET status = 'available', hospital_id = NULL WHERE id = %s", (organ_id,))

    mysql.connection.commit()
    cur.close()
    flash("Organ approved!", "success")
    return redirect(url_for("admin_dashboard"))

@app.route("/decline_organ/<int:organ_id>")
def decline_organ(organ_id):
    if "user_id" not in session or session["user_role"] != "admin":
        return redirect(url_for("login"))

    cur = mysql.connection.cursor()
    cur.execute("UPDATE organs SET status = 'declined' WHERE id = %s", (organ_id,))
    mysql.connection.commit()
    cur.close()
    flash("Organ disapproved!", "danger")
    return redirect(url_for("admin_dashboard"))

@app.route("/donor_dashboard")
def donor_dashboard():
    if "user_id" not in session or session["user_role"] != "donor":
        flash("Please log in first!", "warning")
        return redirect(url_for("login"))

    cur = mysql.connection.cursor()
    cur.execute("SELECT organ_type, blood_group, status FROM organs WHERE donor_id = %s", (session["user_id"],))
    organs = cur.fetchall()
    cur.close()

    return render_template("donor_dashboard.html", organs=organs)

@app.route("/add_organ", methods=["POST"])
def add_organ():
    if "user_id" not in session or session["user_role"] != "donor":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("login"))

    organ_type = request.form["organ_type"]
    blood_group = request.form["blood_group"]

    cur = mysql.connection.cursor()
    cur.execute("INSERT INTO organs (donor_id, organ_type, blood_group, status) VALUES (%s, %s, %s, 'pending')",
                (session["user_id"], organ_type, blood_group))
    mysql.connection.commit()
    cur.close()

    flash("Organ donation submitted for approval!", "success")
    return redirect(url_for("donor_dashboard"))

@app.route("/hospital_dashboard")
def hospital_dashboard():
    if "user_id" not in session or session["user_role"] != "hospital":
        flash("Please log in first!", "warning")
        return redirect(url_for("login"))

    cur = mysql.connection.cursor()
    cur.execute("SELECT id, organ_type, blood_group, status FROM organs WHERE status = 'available'")
    available_organs = cur.fetchall()
    cur.close()

    return render_template("hospital_dashboard.html", available_organs=available_organs)

@app.route("/request_organ/<int:organ_id>")
def request_organ(organ_id):
    if "user_id" not in session or session["user_role"] != "hospital":
        return redirect(url_for("login"))

    cur = mysql.connection.cursor()
    cur.execute("SELECT id FROM organs WHERE id = %s AND status = 'available'", (organ_id,))
    organ = cur.fetchone()

    if not organ:
        flash("Organ not available!", "danger")
        return redirect(url_for("hospital_dashboard"))

    cur.execute("UPDATE organs SET status = 'requested', hospital_id = %s WHERE id = %s", (session["user_id"], organ_id))
    mysql.connection.commit()
    cur.close()

    flash("Organ requested successfully!", "success")
    return redirect(url_for("hospital_dashboard"))

if __name__ == "__main__":
    app.run(debug=True)