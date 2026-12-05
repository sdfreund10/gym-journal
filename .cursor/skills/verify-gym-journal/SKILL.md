---
name: verify-gym-journal
description: Launch an isolated Gym Journal Django server, drive its server-rendered web UI and /api/v1/ endpoints as a user, capture proof artifacts, and clean up. Reach for this skill whenever verifying web views, forms, templates, middleware, auth, or JSON API behavior end to end.
---

# Verify Gym Journal

Gym Journal's primary surface is a server-rendered Django web app (`/`), paired with a token-authenticated JSON API (`/api/v1/`). Verification runs against a real `manage.py runserver` process backed by a disposable SQLite database seeded with `seed_dev` (`dev` / `dev` login plus starter muscles and exercises), so two runs can execute side by side on different `--run-id` values and ports without requiring PostgreSQL.

Read [`features/README.md`](features/README.md) before driving a journey.

## Launch

Pick a unique `RUN_ID` and free local port (default `18000`), then start the isolated instance:

```bash
RUN_ID="verify-$(date +%s)"
PORT=18000
uv run python .cursor/skills/verify-gym-journal/scripts/verify_server.py start \
  --run-id "$RUN_ID" \
  --port "$PORT"
```

`start` creates `/tmp/gym-journal-verify-$RUN_ID/` (disposable SQLite DB, temporary verification settings module `verify_settings.py`, and `server.log`), runs `migrate --noinput` and `seed_dev`, starts `manage.py runserver 127.0.0.1:$PORT --noreload`, and blocks until both `GET /health/` returns `200 {"status": "ok"}` and `GET /login/` returns `200`. It prints JSON containing `base_url`, `pid`, `db_path`, and `evidence_dir` (`/tmp/gym-journal-evidence-$RUN_ID`).

Never drive a server that was not started by your run.

## Doctor

Run this read-only check before driving any feature and whenever behavior looks off:

```bash
uv run python .cursor/skills/verify-gym-journal/scripts/verify_server.py doctor \
  --run-id "$RUN_ID"
```

Exit code `0` confirms five conditions: the recorded PID is alive and runs `runserver 127.0.0.1:$PORT`, the isolated SQLite DB exists, `GET /health/` returns `200 {"status": "ok"}`, `GET /login/` renders `Sign in`, and `POST /api/v1/auth/login/` accepts `dev` / `dev`.

## Drive

Drive the server-rendered web UI with `curl` using a per-run cookie jar and real CSRF tokens extracted from the rendered HTML, and drive `/api/v1/` with `Authorization: Token <key>`. Follow the exact recipes in `features/`.

Helper pattern to sign in to the web UI with `curl`:

```bash
BASE_URL="http://127.0.0.1:$PORT"
COOKIES="/tmp/gym-journal-verify-$RUN_ID/cookies.txt"

CSRF=$(curl -fsS -c "$COOKIES" "$BASE_URL/login/" \
  | python3 -c "import re,sys; print(re.search(r'name=\"csrfmiddlewaretoken\" value=\"([^\"]+)\"', sys.stdin.read()).group(1))")

curl -fsS -b "$COOKIES" -c "$COOKIES" -L \
  -d "csrfmiddlewaretoken=$CSRF&username=dev&password=dev" \
  "$BASE_URL/login/"
```

Helper pattern to obtain a JSON API token:

```bash
TOKEN=$(curl -fsS -X POST "$BASE_URL/api/v1/auth/login/" \
  -H "Content-Type: application/json" \
  -d '{"username":"dev","password":"dev"}' \
  | python3 -c "import json,sys; print(json.load(sys.stdin)['token'])")
```

For browser-only JS changes (`stepper.js`, `timer.js`, `rest_timer.js`, `disable_on_navigate.js`, `timezone.js`), use headless Chrome (`google-chrome --headless --dump-dom`) or the repo's browser subagent pointed at `$BASE_URL`.

## Evidence

Save every proof artifact under `/tmp/gym-journal-evidence-$RUN_ID/<feature-id>/`.

Proof standards:

- Exercise the real HTTP routes, forms, CSRF tokens, redirects, and token auth. Never mutate the database directly to fake a user step.
- Capture both the action response (status code, redirect target, body) and a second read-only view or SQLite row query confirming persisted state.
- Record the feature ID and entry point in each saved artifact.
- Never weaken a journey to pass when a precondition is missing; record the failure in the feature file's `Gotchas`.

## Cleanup

Always stop the instance you started, including after failed runs:

```bash
uv run python .cursor/skills/verify-gym-journal/scripts/verify_server.py stop \
  --run-id "$RUN_ID"
```

`stop` terminates only the PID recorded in `/tmp/gym-journal-verify-$RUN_ID/state.json` (never by process name), deletes `/tmp/gym-journal-verify-$RUN_ID/`, and preserves `/tmp/gym-journal-evidence-$RUN_ID/`. After `stop`, verify that your saved artifacts still exist in `/tmp/gym-journal-evidence-$RUN_ID/`.

## Helpers

- `.cursor/skills/verify-gym-journal/scripts/verify_server.py`: executable lifecycle script with `start --run-id <id> --port <port>`, `doctor --run-id <id>`, and `stop --run-id <id>`.
