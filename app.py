import os
import sqlite3
from flask import Flask, render_template, request, redirect, url_for, flash
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "kehityksen-salainen-avain")
DATABASE = os.getenv("DATABASE_NAME", "oma_crm.db")

TILAT = ["Liidi", "Asiakas", "Entinen asiakas"]


def get_db():
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row
    return db


def init_db():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS companies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT,
                phone TEXT,
                contact_name TEXT,
                contact_email TEXT,
                contact_phone TEXT,
                status TEXT DEFAULT 'Liidi'
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS interactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company_id INTEGER NOT NULL,
                contact_date TEXT,
                interaction_type TEXT,
                discussion TEXT,
                customer_needs TEXT,
                agreement TEXT,
                next_steps TEXT,
                next_contact_date TEXT,
                FOREIGN KEY (company_id) REFERENCES companies(id)
            )
        """)
        existing = {
            row["name"] for row in
            db.execute("PRAGMA table_info(companies)").fetchall()
        }

        new_columns = [
            ("contact_name", "TEXT"),
            ("contact_email", "TEXT"),
            ("contact_phone", "TEXT"),
            ("status", "TEXT DEFAULT 'Liidi'")
        ]

        for column, definition in new_columns:
            if column not in existing:
                db.execute(
                    f"ALTER TABLE companies ADD COLUMN {column} {definition}"
                )


@app.route("/")
def index():
    return redirect(url_for("companies"))


@app.route("/contacts")
def contacts():
    return redirect(url_for("companies"))


@app.route("/companies")
def companies():
    search = request.args.get("search", "").strip()

    with get_db() as db:
        if search:
            rows = db.execute("""
                SELECT * FROM companies
                WHERE name LIKE ?
                   OR contact_name LIKE ?
                ORDER BY name
            """, (f"%{search}%", f"%{search}%")).fetchall()
        else:
            rows = db.execute(
                "SELECT * FROM companies ORDER BY name"
            ).fetchall()

    return render_template(
        "companies.html",
        companies=rows,
        search=search
    )


@app.route("/companies/new", methods=["GET", "POST"])
def company_new():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        status = request.form.get("status", "Liidi")

        if not name:
            flash("Yrityksen nimi on pakollinen.")
            return render_template(
                "company_form.html",
                company=request.form,
                tilat=TILAT
            )

        if status not in TILAT:
            status = "Liidi"

        with get_db() as db:
            db.execute("""
                INSERT INTO companies (
                    name, email, phone,
                    contact_name, contact_email, contact_phone, status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                name,
                request.form.get("email", "").strip(),
                request.form.get("phone", "").strip(),
                request.form.get("contact_name", "").strip(),
                request.form.get("contact_email", "").strip(),
                request.form.get("contact_phone", "").strip(),
                status
            ))

        flash("Yritys ja yhteyshenkilö tallennettiin.")
        return redirect(url_for("companies"))

    return render_template(
        "company_form.html",
        company=None,
        tilat=TILAT
    )

@app.route("/companies/<int:company_id>")
def company_detail(company_id):
    with get_db() as db:
        company = db.execute(
            "SELECT * FROM companies WHERE id = ?",
            (company_id,)
        ).fetchone()

        if company is None:
            flash("Yritystä ei löytynyt.")
            return redirect(url_for("companies"))

        interactions = db.execute("""
            SELECT * FROM interactions
            WHERE company_id = ?
            ORDER BY contact_date DESC, id DESC
        """, (company_id,)).fetchall()

    return render_template(
        "company_detail.html",
        company=company,
        interactions=interactions
    )


@app.route("/companies/<int:company_id>/interactions/new", methods=["GET", "POST"])
def interaction_new(company_id):
    with get_db() as db:
        company = db.execute(
            "SELECT * FROM companies WHERE id = ?",
            (company_id,)
        ).fetchone()

        if company is None:
            flash("Yritystä ei löytynyt.")
            return redirect(url_for("companies"))

        if request.method == "POST":
            db.execute("""
                INSERT INTO interactions (
                    company_id, contact_date, interaction_type,
                    discussion, customer_needs, agreement,
                    next_steps, next_contact_date
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                company_id,
                request.form.get("contact_date"),
                request.form.get("interaction_type"),
                request.form.get("discussion"),
                request.form.get("customer_needs"),
                request.form.get("agreement"),
                request.form.get("next_steps"),
                request.form.get("next_contact_date")
            ))

            flash("Yhteydenotto tallennettiin!")
            return redirect(url_for("company_detail", company_id=company_id))

    return render_template("interaction_form.html", company=company)
@app.route("/companies/<int:company_id>/interactions/<int:interaction_id>/edit", methods=["GET", "POST"])
def interaction_edit(company_id, interaction_id):
    with get_db() as db:
        company = db.execute(
            "SELECT * FROM companies WHERE id = ?",
            (company_id,)
        ).fetchone()

        interaction = db.execute("""
            SELECT * FROM interactions
            WHERE id = ? AND company_id = ?
        """, (interaction_id, company_id)).fetchone()

        if company is None or interaction is None:
            flash("Yhteydenottoa ei löytynyt.")
            return redirect(url_for("company_detail", company_id=company_id))

        if request.method == "POST":
            db.execute("""
                UPDATE interactions
                SET contact_date = ?,
                    interaction_type = ?,
                    discussion = ?,
                    customer_needs = ?,
                    agreement = ?,
                    next_steps = ?,
                    next_contact_date = ?
                WHERE id = ? AND company_id = ?
            """, (
                request.form.get("contact_date"),
                request.form.get("interaction_type"),
                request.form.get("discussion"),
                request.form.get("customer_needs"),
                request.form.get("agreement"),
                request.form.get("next_steps"),
                request.form.get("next_contact_date"),
                interaction_id,
                company_id
            ))

            flash("Yhteydenotto päivitettiin!")
            return redirect(url_for("company_detail", company_id=company_id))

    return render_template(
        "interaction_form.html",
        company=company,
        interaction=interaction
    )


@app.route("/companies/<int:company_id>/edit", methods=["GET", "POST"])
def company_edit(company_id):
    with get_db() as db:
        company = db.execute(
            "SELECT * FROM companies WHERE id = ?",
            (company_id,)
        ).fetchone()

        if company is None:
            flash("Yritystä ei löytynyt.")
            return redirect(url_for("companies"))

        if request.method == "POST":
            name = request.form.get("name", "").strip()
            status = request.form.get("status", "Liidi")

            if not name:
                flash("Yrityksen nimi on pakollinen.")
            else:
                if status not in TILAT:
                    status = "Liidi"

                db.execute("""
                    UPDATE companies
                    SET name = ?, email = ?, phone = ?,
                        contact_name = ?, contact_email = ?,
                        contact_phone = ?, status = ?
                    WHERE id = ?
                """, (
                    name,
                    request.form.get("email", "").strip(),
                    request.form.get("phone", "").strip(),
                    request.form.get("contact_name", "").strip(),
                    request.form.get("contact_email", "").strip(),
                    request.form.get("contact_phone", "").strip(),
                    status,
                    company_id
                ))

                flash("Yrityksen tiedot päivitettiin.")
                return redirect(url_for("companies"))

        company = db.execute(
            "SELECT * FROM companies WHERE id = ?",
            (company_id,)
        ).fetchone()

    return render_template(
        "company_form.html",
        company=company,
        tilat=TILAT
    )


@app.route("/companies/<int:company_id>/delete", methods=["POST"])
def company_delete(company_id):
    with get_db() as db:
        db.execute("DELETE FROM companies WHERE id = ?", (company_id,))

    flash("Yritys poistettiin.")
    return redirect(url_for("companies"))


if __name__ == "__main__":
    init_db()
    app.run(debug=True)