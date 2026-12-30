# Chess trainer for mulabs.co: handoff

Murad's request, Dec 30, 2026 (from his chess chat): put the chess trainer on the MuLabs site and let people log in with
accounts they already have. Those accounts are the MarketPlayground ones (`/v4/auth/*`); mulabs.co has no accounts itself.

## What this is
A static, phone-first trainer: 3D and flat board, Zero to Hero course (50 steps), 31 lessons, about 2,900 adaptive
puzzles, 8 computer opponents, game review. No build step, no server. `index.html` runs as it is from any folder.
Tested at 390 px wide in Chromium: lessons, drills, puzzles, a full game and its review. Not tested on a real iPhone.

## Part 1, Website manager (`web`): the page, in site/** only
- A product page in the site's look inside the Apps line, plus the trainer on its own page. You choose the name
  (naming rule: "MuLabs <Name>") and how far to restyle it. Sitemap, head tags and command center row as usual.
- Works without an account. Progress is in localStorage: `chess-s` (object `S`, counter `S.n`), plus `chess-game` and `chess-flat`.
- `window.claude` exists only inside claude.ai. On the site the AI coach stays hidden and the online save does nothing.
  Remove that dead code and don't advertise an AI coach: running one on the site would cost money per question (Murad's call).
- Sign in: a small panel using the contract below. Show it only when `GET /v4/chess/status` answers, so the page can go
  live before the backend part does. Email and password only (passkeys belong to the app's own address). "Forgot
  password" and "Create an account" link to the MarketPlayground app. Say plainly that it is the same account.
- After sign-in: load the saved progress, keep whichever copy has the higher `n`, save after each change (debounced).
  A failed save must keep the device copy and say so. Signing out leaves guest play working.
- Fonts: index.html loads Google Fonts. Self-host them like the rest of the site, or use the site's fonts.
- Privacy page: it says the site sets no cookies and mentions no sign-in. Add what is saved on the device and, when
  signed in, to the account.
- Licences: engine.js is Stockfish.js 10.0.2, GPL v3 (source: github.com/nmrugg/stockfish.js). Keep the licence file and
  the credit line on the Progress tab. chess.js is BSD-2, three.js MIT, the puzzles are from the Lichess open database (CC0).

## Part 2, Builder (`builder`): progress storage, additive only
Don't change the sign-in code itself; reuse `auth.require` through the existing bearer token.
- Allow `https://mulabs.co` and `https://www.mulabs.co` in `_origins` (backend/app.py), if not already allowed.
- `GET /v4/chess/status` -> `{"ok": true}`, public.
- `GET /v4/chess/progress` (bearer) -> `{"data": object|null, "n": int, "updated_at": iso|null}`.
- `PUT /v4/chess/progress` (bearer), body `{"data": object}`: `data.n` is an integer; at most 256 KB; one row per account.
  If the stored `n` is higher, answer 409 with the stored copy and don't overwrite it.
- Deleting an account deletes its chess row too. Tests: needs sign-in, one user can't read another's, size limit, 409, deletion.

## Done means
A test account in a local run signs in on the page, solves a puzzle, and sees the same progress in a second browser.
Never create accounts or sign in on the live site.
