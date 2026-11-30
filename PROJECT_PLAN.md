# Café Rush - Creative Project Plan


**Course:** IS218-003 | **Stage:** Review 2 - Plan/SPEC | **Updated:** November 19, 2026


## Review 2 checkpoint

Café Rush is a single-player game where players sign up or sign in, make drinks for five orders, save a server-verified score, and sign out. The full project includes private score history, a best score, and account maintenance.

**Planned milestone:** Build an untimed round using Flask and SQLite. Compare recipe conditionals with a recipe lookup using the same tests.

**Planned check (unrun):** Complete five orders with four correct drinks and one incorrect drink. Sign out and back in, then verify that exactly one 80-point result appears in the player's private history.

**Peer review (pending):** Ask a classmate to predict the saved result and record their feedback, the decision, any change, verification and reviewer retry in the existing issue.

## Two concepts and choice


| Concept | Useful interaction | Saved record | Scope |
| --- | --- | --- | --- |
| Café Rush - selected | Make customer drinks | Verified round score and order outcomes | Three recipes, five orders, single player |
| Study Session Tracker | Enter study subject and minutes | Personal study history | Manual logging and totals |


Café Rush was selected because making drinks and completing orders is a more playful project. This is a preference and scope decision, not evidence that other players prefer it.


## Audience and complete promise


Audience: college students wanting a quick casual game. Register and log in, play a five-order café round, save the server-verified result, view a private score history and best score, update display name/password, and log out.

## Review 3 — Integrated build · November 23, 2026

### Presentation and architecture

**Chosen: relaxed order ticket.** The player sees one current order, three ingredient controls and a recipe card. The other approach was a timed rush with a countdown. The relaxed version makes the five-order flow easier to explain and lets a new player learn the controls at their own pace. The timer and its effect on enjoyment remain untested.

- **Interface:** Jinja renders registration, login, game, history and settings. Ingredient choices and the current step submit through HTML forms.
- **Application:** Flask resolves sessions and handles account and round actions. Werkzeug hashes passwords with scrypt. Flask signs the cookie; SQLite tracks the corresponding session so logout and password changes can revoke it. Password changes sign out all sessions. Forms require a CSRF token.
- **Rules and data:** The recipe lookup in `game.py` scores each drink. SQLite holds users, expiring sessions and round state. The last order update stores the completed result in the same row. Owner and step conditions keep a repeated request from scoring twice. History and best score read only the signed-in user's finished rounds.

### AI experiment

**Question asked of ChatGPT:** What is a simple alternative to one scoring branch per drink that keeps validation and independently expected outcomes intact? The suggestion was a recipe dictionary and a single set comparison. Expected result: both versions match the same three recipes, with fewer recipe-specific edit locations in the dictionary version.

**Observed:** Both the conditional baseline and the lookup passed 48 scoring assertions (24 combinations in both ingredient orders) and 3 invalid-input checks. For a fourth recipe using existing ingredients, the lookup needs one recipe entry; the baseline needs an allowed-name change and a new scoring branch. The lookup also drives the on-screen recipe card and order generation. Kept the lookup. Next time, test a fourth recipe before adopting the design if it needs different preparation rules.

**Disclosure:** ChatGPT helped implement the app, draft these updates and run the checks. The experiment measures rule agreement, not player enjoyment.

### Checks and review

See [README](README.md) for setup, test commands and observed results. The 80-point acceptance path serves four correct drinks and one empty selection. A new app instance reads the same single result from disk. Tests reject wrong passwords, stale sessions, second-user access and replayed submissions.

**Classmate task:** Play four correct drinks and leave the last order empty. Predict the score, reload the dashboard and confirm one 80-point entry. In a separate browser profile, make a second account and try opening the first account's round URL. Record where the flow was confusing and what happened in [issue #1](https://github.com/Khadija3005/is218-cafe-rush/issues/1).

**Peer evidence:** Participant, observation, decision, linked change, verification and classmate retry are pending real feedback.

[Programming research](https://khadija3005.github.io/is218-cafe-rush/) · [Career research](https://khadija3005.github.io/is218-career-research/)

