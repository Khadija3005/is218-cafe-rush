import itertools
import re
import secrets
import sqlite3
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path

from app import create_app
from game import serve

# Independent expectations for all eight distinct ingredient sets.
SELECTIONS = [
    (), ("espresso",), ("milk",), ("chocolate",), ("espresso", "milk"),
    ("espresso", "chocolate"), ("milk", "chocolate"), ("espresso", "milk", "chocolate"),
]
EXPECTED = {
    "Espresso": [0, 20, 0, 0, 0, 0, 0, 0],
    "Latte": [0, 0, 0, 0, 20, 0, 0, 0],
    "Mocha": [0, 0, 0, 0, 0, 0, 0, 20],
}
PASSWORD = secrets.token_urlsafe(24)
NEW_PASSWORD = secrets.token_urlsafe(24)


class RulesTests(unittest.TestCase):
    def test_entire_recipe_table_and_order_independence(self):
        for (order, scores), (index, items) in itertools.product(EXPECTED.items(), enumerate(SELECTIONS)):
            with self.subTest(order=order, items=items):
                self.assertEqual(serve(order, items), scores[index])
                self.assertEqual(serve(order, items[::-1]), scores[index])

    def test_bad_rule_inputs(self):
        for order, items in (("Water", ()), ("Latte", ("ice",)), ("Latte", ("milk", "milk"))):
            with self.subTest(order=order, items=items), self.assertRaises(ValueError):
                serve(order, items)


class AppTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.config = {"TESTING": True, "DATABASE": str(Path(scratch.name) / "test.sqlite3"),
                       "SECRET_KEY": secrets.token_hex(32)}
        self.app = create_app(self.config)
        self.client = self.app.test_client()

    def post(self, path, fields=None, form=None, client=None):
        client = client or self.client
        page = client.get(form or path)
        csrf = re.search(rb'name="csrf" value="([^"]+)"', page.data)
        return client.post(path, data={"csrf": csrf[1].decode(), **(fields or {})})

    def register(self, client=None, username="barista"):
        return self.post("/register", {
            "username": username, "display_name": "Coffee Tester", "password": PASSWORD,
        }, client=client)

    def login(self, client=None, password=PASSWORD):
        return self.post("/login", {"username": "barista", "password": password}, client=client)

    def start_round(self):
        return self.post("/rounds", form="/dashboard").location

    def finish_round(self):
        url = self.start_round()
        self.assertEqual(self.start_round(), url)
        for step in range(5):
            page = self.client.get(url)
            order = re.search(rb"<h1>(Espresso|Latte|Mocha)</h1>", page.data)[1].decode()
            correct = {"Espresso": ["espresso"], "Latte": ["espresso", "milk"],
                       "Mocha": ["espresso", "milk", "chocolate"]}[order]
            fields = {"step": str(step), "ingredient": correct if step < 4 else [], "score": "100"}
            self.assertEqual(self.post(url, fields).status_code, 302)
            self.assertEqual(self.post(url, fields).status_code, 302)
        return url

    def test_account_errors_hash_and_empty_dashboard(self):
        self.assertIn(b"incorrect", self.login().data)
        self.assertEqual(self.register().location, "/dashboard")
        self.assertIn(b"No rounds yet", self.client.get("/dashboard").data)
        self.assertIn(b"already taken", self.register().data)
        with closing(sqlite3.connect(self.config["DATABASE"])) as db:
            self.assertTrue(db.execute("SELECT password_hash FROM users").fetchone()[0].startswith("scrypt:"))

    def test_round_persists_and_duplicate_requests_do_not_add_points(self):
        self.register()
        url = self.finish_round()
        self.assertIn(b"80 / 100", self.client.get(url).data)
        self.assertEqual(self.client.get("/dashboard").data.count(b"80 / 100"), 1)
        self.post("/logout", form="/dashboard")
        restarted = create_app(self.config).test_client()
        self.assertEqual(self.login(restarted).location, "/dashboard")
        self.assertEqual(restarted.get("/dashboard").data.count(b"80 / 100"), 1)
        self.client = restarted
        self.assertNotEqual(self.start_round(), url)

    def test_second_user_cannot_read_or_write_round(self):
        self.register()
        url = self.start_round()
        other = self.app.test_client()
        self.register(other, "second_user")
        self.assertIn(b"No rounds yet", other.get("/dashboard").data)
        self.assertEqual(other.get(url).status_code, 404)
        response = self.post(url, {"step": "0", "ingredient": "espresso"}, "/dashboard", other)
        self.assertEqual(response.status_code, 404)
        self.assertIn(b"Order 1 of 5", self.client.get(url).data)

    def test_name_scoped_to_current_user_and_csrf_required(self):
        self.register()
        other = self.app.test_client()
        self.register(other, "second_user")
        self.assertEqual(self.client.post("/account/name", data={"display_name": "Bad"}).status_code, 400)
        self.post("/account/name", {"display_name": "<Cup & Cream>", "user_id": "2"}, "/account")
        self.assertIn(b"&lt;Cup &amp; Cream&gt;", self.client.get("/dashboard").data)
        self.assertIn(b"Coffee Tester", other.get("/dashboard").data)
        self.post("/account/name", {"display_name": "   "}, "/account")
        self.assertIn(b"Enter a display name", self.client.get("/account").data)

    def test_password_change_rejects_wrong_current_and_revokes_both_sessions(self):
        self.register()
        other = self.app.test_client()
        self.login(other)
        fields = {"current_password": "wrong", "new_password": NEW_PASSWORD,
                  "confirm_password": NEW_PASSWORD}
        self.post("/account/password", fields, "/account")
        self.assertIn(b"Current password is incorrect", self.client.get("/account").data)
        self.assertEqual(other.get("/dashboard").status_code, 200)
        fields["current_password"] = PASSWORD
        self.assertEqual(self.post("/account/password", fields, "/account").location, "/login")
        for client in (self.client, other):
            self.assertEqual(client.get("/dashboard").location, "/login")
        self.assertIn(b"incorrect", self.login().data)
        self.assertEqual(self.login(password=NEW_PASSWORD).location, "/dashboard")

    def test_replayed_logout_cookie_and_expired_session_are_denied(self):
        self.register()
        url = self.start_round()
        stale = self.app.test_client()
        stale.set_cookie("session", self.client.get_cookie("session").value)
        with self.client.session_transaction() as data:
            csrf = data["csrf"]
        self.post("/logout", form="/dashboard")
        self.assertEqual(stale.post(url, data={"csrf": csrf, "step": "0"}).status_code, 400)
        self.assertEqual(stale.get(url).location, "/login")
        self.login()
        with closing(sqlite3.connect(self.config["DATABASE"])) as db:
            db.execute("UPDATE sessions SET expires = ?", (int(time.time()) - 1,))
            db.commit()
        self.assertEqual(self.client.get("/account").location, "/login")

    def test_invalid_ingredients_do_not_advance_round(self):
        self.register()
        url = self.start_round()
        self.post(url, {"step": "0", "ingredient": "ice"})
        page = self.client.get(url)
        self.assertIn(b"Choose ingredients from the menu", page.data)
        self.assertIn(b"Order 1 of 5", page.data)

