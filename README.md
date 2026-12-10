# Café Rush

Café Rush is a single-player café game for IS218-003. Serve five orders in a 3D café. Each correct handoff earns 20 points. You can retry a wrong station without losing your recipe progress. The Flask version saves completed shifts to your private account history.

- [Play the 3D browser demo](https://khadija3005.github.io/is218-cafe-rush/play.html)
- [Project record](PROJECT_PLAN.md)
- [Programming research site](https://khadija3005.github.io/is218-cafe-rush/)
- [Career research site](https://khadija3005.github.io/is218-career-research/)
- [Classmate review task](https://github.com/Khadija3005/is218-cafe-rush/issues/1)
- [GitHub Actions results](https://github.com/Khadija3005/is218-cafe-rush/actions)

## Run locally

Open a terminal in the checkout or extracted preview folder. With Python 3.12 installed, create and activate a virtual environment:

```sh
python -m venv .venv
```

Use `.\.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` on macOS or Linux.

### Browser demo

```sh
python -m http.server 5787 --bind 127.0.0.1 --directory docs
```

Open [Play Café Rush](http://127.0.0.1:5787/play.html). This is the same play page used by GitHub Pages. Demo scores and preferences stay in this browser.

### Flask with private score history

```sh
python -m pip install -r requirements.txt
python -m flask --app app run
```

Open [Café Rush sign-in](http://127.0.0.1:5000/). Create a local account and select **Play or resume**. The **Classic game** button opens the original ingredient-selection game. Existing in-progress rounds remain resumable. The default database is `instance/cafe.sqlite3`. Results persist after restarting Flask. Without a stable `CAFE_SECRET`, restart requires signing in again.

Click or tap equipment or its label to use a station. You can also move with WASD, the arrow keys, or the touch direction pad and use the action button or E. After the first guided iced latte, use the order ticket to toggle station hints. The sound control is available throughout play.

## Checks

```sh
python -m unittest discover -s tests -v
python -m pip install playwright
python -m playwright install chromium
python tests/browser_check.py
```

The tests use temporary databases and synthetic accounts. Nine rule and request/database tests passed locally, covering the recipe table, invalid ingredients, duplicate username, wrong login/current password, expired and revoked sessions, second-user read/write denial, display-name validation, request replay and disk persistence. The mobile Chrome browser check passed sign-up, score persistence, profile edits, password changes, and logout. The polished 3D build was also played through in desktop Chrome and a phone-sized Flask session. The Actions link above shows the automated checks.

The pattern comparison is `experiments/recipe_patterns.py`. Run `$env:PYTHONPATH=".;tests"; python experiments/recipe_patterns.py` in PowerShell or `PYTHONPATH=.:tests python experiments/recipe_patterns.py` on macOS/Linux. Each implementation passed 48 scoring assertions and three invalid-input checks.

See [issue #2](https://github.com/Khadija3005/is218-cafe-rush/issues/2) for classmate feedback on sign-up, sign-in, and sign-out.


