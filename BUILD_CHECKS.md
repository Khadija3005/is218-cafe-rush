# Café Rush Integrated Build checks

The Flask app stores scores in SQLite. The repository includes the app, templates, scoring experiment and tests. Use a synthetic account for review.

| Check | Observed in the earlier local request and database suite |
| --- | --- |
| Save and return | Four correct orders and one incorrect order produced one 80/100 entry. A fresh app instance reopened the database and showed it after login. |
| Incorrect password | Login displayed an error. An incorrect current password also left the account password unchanged. |
| Second account | The other account saw its own empty dashboard. Direct reads and updates to the first account's round returned HTTP 404. |
| Expired session | With the server-side expiry in the past, the account page redirected to login. |
| Repeat save | Replaying each order submission, including the final one, left one 80/100 record. |
| Account maintenance | The display-name update applied to the signed-in account. Changing the password revoked existing sessions and required signing in with the new password. |

All nine tests passed on the polished release. The [GitHub Actions workflow](https://github.com/Khadija3005/is218-cafe-rush/actions) reruns the suite and browser walkthrough. The mobile Chrome browser walkthrough passed sign-up, score persistence, profile edits, password changes, and logout. Desktop Chrome and a phone-sized Flask session also completed the polished 3D shift. The preview checks covered keyboard and touch controls, retrying a wrong ingredient, and finding saved scores after reload.

The AI-suggested recipe lookup and the conditional baseline each passed 48 score checks and three invalid-input checks. The lookup was selected because a fourth recipe with existing ingredients needs one dictionary entry. An untimed order ticket is the selected design. Timer preference and classmate feedback are pending.

[Integrated Build](https://khadija3005.github.io/is218-cafe-rush/#integrated-build) · [Classmate review and next steps](https://github.com/Khadija3005/is218-cafe-rush/issues/1)
