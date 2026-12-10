import json
import os
import random
import re
import secrets
import sqlite3
import time
from datetime import timedelta
from functools import wraps
from pathlib import Path

from flask import Flask, abort, flash, g, redirect, render_template, request, send_file, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from game import INGREDIENTS, ORDERS_PER_ROUND, POINTS_PER_DRINK, RECIPES, serve

PLAY_PAGE = Path(__file__).resolve().parent / "docs" / "play.html"
MENU = json.loads(PLAY_PAGE.read_text(encoding="utf-8").split(
    '<script type="application/json" id="menu-data">', 1
)[1].split("</script>", 1)[0])
MENU_BY_ID = {recipe["id"]: recipe for recipe in MENU}
STATION_LABELS = {
    "cups": "Cups & plates", "ice": "Ice dispenser", "espresso": "Espresso",
    "steam": "Steam", "milk": "Cold milk", "chocolate": "Chocolate",
    "pastry": "Pastry case", "oven": "Warmer",
}

SESSION_SECONDS = 8 * 60 * 60

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    display_name TEXT NOT NULL,
    password_hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS rounds (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    orders TEXT NOT NULL,
    outcomes TEXT NOT NULL DEFAULT '[]',
    step INTEGER NOT NULL DEFAULT 0 CHECK (step BETWEEN 0 AND 5),
    score INTEGER NOT NULL DEFAULT 0 CHECK (score BETWEEN 0 AND 100),
    finished_at TEXT
);
CREATE TABLE IF NOT EXISTS shift_progress (
    round_id INTEGER PRIMARY KEY REFERENCES rounds(id),
    progress INTEGER NOT NULL DEFAULT 0,
    revision INTEGER NOT NULL DEFAULT 0,
    tutorial INTEGER NOT NULL,
    personal_best INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS history ON rounds(user_id, finished_at, id);
CREATE UNIQUE INDEX IF NOT EXISTS active_round ON rounds(user_id)
    WHERE finished_at IS NULL;
CREATE INDEX IF NOT EXISTS sessions_user ON sessions(user_id);
"""


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.update(
        SECRET_KEY=os.environ.get("CAFE_SECRET") or secrets.token_hex(32),
        DATABASE=os.environ.get("CAFE_DATABASE") or str(Path(app.instance_path) / "cafe.sqlite3"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("CAFE_HTTPS") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(seconds=SESSION_SECONDS),
        SESSION_REFRESH_EACH_REQUEST=False,
        MAX_CONTENT_LENGTH=8192,
    )
    if test_config:
        app.config.update(test_config)

    def db():
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DATABASE"])
            g.db.row_factory = sqlite3.Row
            g.db.execute("PRAGMA foreign_keys = ON")
        return g.db

    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    with app.app_context():
        db().executescript(SCHEMA)

    @app.teardown_appcontext
    def close_database(_error):
        connection = g.pop("db", None)
        if connection is not None:
            connection.close()

    @app.before_request
    def identify_player():
        token = session.get("token")
        g.player = None
        if token:
            g.player = db().execute(
                """SELECT users.* FROM users JOIN sessions ON users.id = sessions.user_id
                   WHERE sessions.token = ? AND sessions.expires > ?""",
                (token, int(time.time())),
            ).fetchone()
            if g.player is None:
                session.clear()
        if request.method == "POST":
            expected = session.get("csrf")
            supplied = request.form.get("csrf", "")
            if not expected or not secrets.compare_digest(expected, supplied.encode("utf-8")):
                abort(400, "This form expired. Reload the page and try again.")

    @app.after_request
    def protect_response(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.context_processor
    def form_token():
        return {"csrf": lambda: session.setdefault("csrf", secrets.token_hex(32).encode()).decode()}

    @app.errorhandler(400)
    @app.errorhandler(404)
    def show_error(error):
        return render_template("page.html", page="error", error=error.description), error.code

    def signed_in(view):
        @wraps(view)
        def guarded(*args, **kwargs):
            if g.player is None:
                return redirect(url_for("login"))
            return view(*args, **kwargs)
        return guarded

    def start_session(user_id):
        token = secrets.token_urlsafe(32)
        with db():
            db().execute("DELETE FROM sessions WHERE expires <= ?", (int(time.time()),))
            db().execute("DELETE FROM sessions WHERE token = ?", (session.get("token"),))
            db().execute(
                "INSERT INTO sessions VALUES (?, ?, ?)",
                (token, user_id, int(time.time()) + SESSION_SECONDS),
            )
        session.clear()
        session.permanent = True
        session["token"] = token

    @app.get("/")
    def home():
        return redirect(url_for("dashboard" if g.player else "login"))

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            username = request.form.get("username", "").strip().lower()
            name = request.form.get("display_name", "").strip()
            password = request.form.get("password", "")
            if not re.fullmatch(r"[a-z0-9_]{3,24}", username):
                flash("Use 3–24 letters, numbers or underscores for your username.", "error")
            elif not 1 <= len(name) <= 40 or not 8 <= len(password) <= 128:
                flash("Use a display name of 1–40 characters and a password of 8–128 characters.", "error")
            else:
                try:
                    with db():
                        result = db().execute(
                            "INSERT INTO users(username, display_name, password_hash) VALUES (?, ?, ?)",
                            (username, name, generate_password_hash(password)),
                        )
                except sqlite3.IntegrityError:
                    flash("That username is already taken.", "error")
                else:
                    start_session(result.lastrowid)
                    return redirect(url_for("dashboard"))
        return render_template("page.html", page="register")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            username = request.form.get("username", "").strip().lower()
            password = request.form.get("password", "")
            player = db().execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
            if player and len(password) <= 128 and check_password_hash(player["password_hash"], password):
                start_session(player["id"])
                return redirect(url_for("dashboard"))
            flash("Username or password is incorrect.", "error")
        return render_template("page.html", page="login")

    @app.post("/logout")
    @signed_in
    def logout():
        with db():
            db().execute("DELETE FROM sessions WHERE token = ?", (session["token"],))
        session.clear()
        return redirect(url_for("login"))

    @app.get("/dashboard")
    @signed_in
    def dashboard():
        user_id = g.player["id"]
        stats = db().execute(
            "SELECT count(*) AS total, max(score) AS best FROM rounds WHERE user_id = ? AND finished_at IS NOT NULL",
            (user_id,),
        ).fetchone()
        recent = db().execute(
            """SELECT id, score, finished_at FROM rounds WHERE user_id = ? AND finished_at IS NOT NULL
               ORDER BY finished_at DESC, id DESC LIMIT 10""",
            (user_id,),
        ).fetchall()
        return render_template("page.html", page="dashboard", stats=stats, recent=recent)

    @app.post("/rounds")
    @signed_in
    def start_round():
        user_id = g.player["id"]
        with db():
            db().execute(
                """INSERT INTO rounds(user_id, orders) VALUES (?, ?)
                   ON CONFLICT(user_id) WHERE finished_at IS NULL DO NOTHING""",
                (user_id, json.dumps(random.choices(tuple(RECIPES), k=ORDERS_PER_ROUND))),
            )
            active = db().execute(
                "SELECT id FROM rounds WHERE user_id = ? AND finished_at IS NULL", (user_id,)
            ).fetchone()
        return redirect(url_for("round_page", round_id=active["id"]))

    def owned_round(round_id):
        row = db().execute(
            "SELECT * FROM rounds WHERE id = ? AND user_id = ?", (round_id, g.player["id"])
        ).fetchone()
        if row is None:
            abort(404, "Round not found.")
        return row

    @app.post("/shifts")
    @signed_in
    def start_shift():
        user_id = g.player["id"]
        connection = db()
        with connection:
            connection.execute("BEGIN IMMEDIATE")
            active = connection.execute(
                "SELECT id FROM rounds WHERE user_id = ? AND finished_at IS NULL",
                (user_id,),
            ).fetchone()
            if active:
                return redirect(url_for("round_page", round_id=active["id"]))
            previous = connection.execute(
                """SELECT 1 FROM shift_progress JOIN rounds ON rounds.id = shift_progress.round_id
                   WHERE rounds.user_id = ? AND rounds.finished_at IS NOT NULL LIMIT 1""",
                (user_id,),
            ).fetchone()
            round_id = connection.execute(
                "INSERT INTO rounds(user_id, orders) VALUES (?, ?)",
                (user_id, json.dumps(list(MENU_BY_ID))),
            ).lastrowid
            connection.execute(
                "INSERT INTO shift_progress(round_id, tutorial) VALUES (?, ?)",
                (round_id, previous is None),
            )
        return redirect(url_for("shift_page", round_id=round_id))

    def owned_shift(round_id):
        row = owned_round(round_id)
        progress = db().execute(
            "SELECT * FROM shift_progress WHERE round_id = ?", (round_id,)
        ).fetchone()
        if progress is None:
            abort(404, "Shift not found.")
        return row, progress

    @app.get("/shift/<int:round_id>")
    @signed_in
    def shift_page(round_id):
        owned_shift(round_id)
        return send_file(PLAY_PAGE)

    @app.route("/shift/<int:round_id>/state", methods=["GET", "POST"])
    @signed_in
    def shift_state(round_id):
        connection = db()
        with connection:
            # Serialize revision checks, progress, and final score/history updates.
            connection.execute("BEGIN IMMEDIATE" if request.method == "POST" else "BEGIN")
            row, shift = owned_shift(round_id)
            order, score = row["step"], row["score"]
            progress, revision = shift["progress"], shift["revision"]
            finished, tutorial = bool(row["finished_at"]), bool(shift["tutorial"])
            personal_best = bool(shift["personal_best"])
            feedback = None
            if request.method == "POST" and not finished and request.form.get("revision") == str(revision):
                valid_session = connection.execute(
                    "SELECT 1 FROM sessions WHERE token = ? AND user_id = ? AND expires > ?",
                    (session["token"], g.player["id"], int(time.time())),
                ).fetchone()
                if not valid_session:
                    return redirect(url_for("login"))
                station = request.form.get("station")
                orders = json.loads(row["orders"])
                recipe = MENU_BY_ID[orders[order]]
                steps = recipe["steps"]
                expected = steps[progress] if progress < len(steps) else ("serve", "Serve the order")
                if station == "discard":
                    progress = 0
                    feedback = "Order reset. Pick up a fresh cup or plate."
                elif station == "serve" and tutorial and order == 0 and expected[0] != "serve":
                    feedback = expected[1] + " before serving the iced latte."
                elif station == "serve":
                    points = POINTS_PER_DRINK if expected[0] == "serve" else 0
                    score += points
                    order += 1
                    progress = 0
                    finished = order == len(orders)
                    feedback = "Perfect, thank you! +20 points" if points else "That’s not quite right. +0 points"
                    outcomes = json.loads(row["outcomes"])
                    outcomes.append({"order": recipe["name"], "points": points})
                    if finished:
                        best = connection.execute(
                            "SELECT max(score) FROM rounds WHERE user_id = ? AND finished_at IS NOT NULL",
                            (g.player["id"],),
                        ).fetchone()[0]
                        personal_best = best is not None and score > best
                    connection.execute(
                        """UPDATE rounds SET outcomes = ?, step = ?, score = ?,
                           finished_at = CASE WHEN ? THEN CURRENT_TIMESTAMP END WHERE id = ?""",
                        (json.dumps(outcomes), order, score, finished, round_id),
                    )
                elif station == expected[0]:
                    progress += 1
                    feedback = "✓ " + expected[1] + " complete."
                elif station in STATION_LABELS:
                    feedback = STATION_LABELS[station] + " is for another step. " + expected[1] + " next."
                else:
                    abort(400, "Choose a café station.")
                revision += 1
                connection.execute(
                    "UPDATE shift_progress SET progress = ?, revision = ?, personal_best = ? WHERE round_id = ?",
                    (progress, revision, personal_best, round_id),
                )
        return {
            "order": order, "progress": progress, "revision": revision, "score": score,
            "finished": finished, "tutorial": tutorial, "personalBest": personal_best,
            "feedback": feedback, "csrf": form_token()["csrf"](),
        }

    @app.route("/rounds/<int:round_id>", methods=["GET", "POST"])
    @signed_in
    def round_page(round_id):
        row = owned_round(round_id)
        if db().execute("SELECT 1 FROM shift_progress WHERE round_id = ?", (round_id,)).fetchone():
            return redirect(url_for("shift_page", round_id=round_id))
        orders = json.loads(row["orders"])
        outcomes = json.loads(row["outcomes"])
        step = row["step"]
        if request.method == "POST":
            location = url_for("round_page", round_id=round_id)
            if row["finished_at"] or request.form.get("step") != str(step):
                return redirect(location)
            ingredients = request.form.getlist("ingredient")
            try:
                points = serve(orders[step], ingredients)
            except ValueError as error:
                flash(str(error), "error")
                return redirect(location)
            outcomes.append({"order": orders[step], "ingredients": ingredients, "points": points})
            with db():
                db().execute(
                    """UPDATE rounds SET outcomes = ?, step = step + 1, score = score + ?,
                       finished_at = CASE WHEN step + 1 = ? THEN CURRENT_TIMESTAMP END
                       WHERE id = ? AND user_id = ? AND step = ? AND finished_at IS NULL
                       AND EXISTS (SELECT 1 FROM sessions WHERE token = ? AND user_id = ? AND expires > ?)""",
                    (json.dumps(outcomes), points, ORDERS_PER_ROUND, round_id, g.player["id"], step,
                     session["token"], g.player["id"], int(time.time())),
                )
            return redirect(location)
        return render_template(
            "page.html", page="round", row=row, orders=orders, outcomes=outcomes,
            ingredients=INGREDIENTS, recipes=RECIPES, max_score=ORDERS_PER_ROUND * POINTS_PER_DRINK,
        )

    @app.get("/account")
    @signed_in
    def account():
        return render_template("page.html", page="account")

    @app.post("/account/name")
    @signed_in
    def change_name():
        name = request.form.get("display_name", "").strip()
        if 1 <= len(name) <= 40:
            with db():
                db().execute("UPDATE users SET display_name = ? WHERE id = ?", (name, g.player["id"]))
            flash("Display name saved.")
        else:
            flash("Enter a display name of 1–40 characters.", "error")
        return redirect(url_for("account"))

    @app.post("/account/password")
    @signed_in
    def change_password():
        current = request.form.get("current_password", "")
        new = request.form.get("new_password", "")
        previous_hash = g.player["password_hash"]
        if len(current) > 128 or not check_password_hash(previous_hash, current):
            flash("Current password is incorrect.", "error")
            return redirect(url_for("account"))
        if not 8 <= len(new) <= 128 or new == current or new != request.form.get("confirm_password"):
            flash("Use a different password of 8–128 characters and enter it twice.", "error")
            return redirect(url_for("account"))
        with db():
            updated = db().execute(
                "UPDATE users SET password_hash = ? WHERE id = ? AND password_hash = ?",
                (generate_password_hash(new), g.player["id"], previous_hash),
            )
            if updated.rowcount:
                db().execute("DELETE FROM sessions WHERE user_id = ?", (g.player["id"],))
        session.clear()
        flash("Sign in with your new password." if updated.rowcount else "Sign in again to continue.")
        return redirect(url_for("login"))

    return app

