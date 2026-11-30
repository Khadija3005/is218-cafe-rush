# Café Rush

Café Rush is a single-player café game for IS218-003. Make five drinks, save your score and come back to your private history. Each correct order earns 20 points. An incorrect or empty selection earns zero and advances the round.

- [Project record](PROJECT_PLAN.md)
- [Programming research site](https://khadija3005.github.io/is218-cafe-rush/)
- [Career research site](https://khadija3005.github.io/is218-career-research/)
- [Classmate review task](https://github.com/Khadija3005/is218-cafe-rush/issues/1)
- [GitHub Actions results](https://github.com/Khadija3005/is218-cafe-rush/actions)

## Run locally

Download [Cafe_Rush_Review_3.zip](https://github.com/Khadija3005/is218-cafe-rush/raw/refs/heads/main/Cafe_Rush_Review_3.zip), extract it and open the extracted folder with Python 3.12.

```sh
python -m venv .venv
```

Activate it with `.\.venv\Scripts\Activate.ps1` in Windows PowerShell or `source .venv/bin/activate` on macOS/Linux. Then run:

```sh
python -m pip install -r requirements.txt
python -m flask --app app run
```

Open http://127.0.0.1:5000/ and register a synthetic account. Play or resume from the dashboard. The account page supports display-name and password changes. A password change signs out all sessions. The default database is `instance/cafe.sqlite3`. Restarting preserves users and rounds and requires signing in again when no stable `CAFE_SECRET` is set. Keep the development server on loopback. GitHub Pages hosts the research site.

## Checks

```sh
python -m unittest discover -s tests -v
python -m pip install playwright
python -m playwright install chromium
python tests/browser_check.py
```

The tests use temporary databases and synthetic accounts. Nine rule and request/database tests passed locally, covering the recipe table, invalid ingredients, duplicate username, wrong login/current password, expired and revoked sessions, second-user read/write denial, display-name validation, request replay and disk persistence. The local browser check was attempted and blocked at loopback startup. The Actions link above shows the checks for the published package.

The pattern comparison is `experiments/recipe_patterns.py`. Run `$env:PYTHONPATH=".;tests"; python experiments/recipe_patterns.py` in PowerShell or `PYTHONPATH=.:tests python experiments/recipe_patterns.py` on macOS/Linux. Each implementation passed 48 scoring assertions and three invalid-input checks.

Peer feedback and the classmate retry are pending in issue #1.


