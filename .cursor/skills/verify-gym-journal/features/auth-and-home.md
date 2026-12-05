# Auth and home

Auth and home protects all workout and library pages behind session login, exposes public health and legal routes, and displays the signed-in user's session counts on `/`.

## Sub-features

- `auth-gate` redirects anonymous requests for `/` to `/login/?next=/`.
- `auth-login` signs in `dev` / `dev` with a CSRF token and redirects to `/`.
- `auth-public-health` serves `200 {"status": "ok"}` on `/health/` without authentication.
- `auth-logout` signs out via POST to `/logout/` and returns to `/login/`.

## How to get to it (user POV)

- Open `/` while signed out to be redirected to `/login/`.
- Submit the **Sign in** form on `/login/`.
- Click **Sign out** on `/`.
- Request `GET /health/` directly.

## Driving it with curl

Preconditions:

- `verify_server.py doctor --run-id "$RUN_ID"` passes.
- `BASE_URL="http://127.0.0.1:$PORT"`, `COOKIES="/tmp/gym-journal-verify-$RUN_ID/cookies.txt"`, and `EVIDENCE="/tmp/gym-journal-evidence-$RUN_ID/auth-and-home"` exist.

- **Check anonymous gate.** Run `curl -sS -o /dev/null -w "%{http_code} %{redirect_url}\n" "$BASE_URL/"`. Output shows `302` redirecting to `/login/?next=/`.
- **Check public health.** Run `curl -fsS "$BASE_URL/health/" | tee "$EVIDENCE/health.json"`. Output is `{"status": "ok"}`.
- **Sign in.** Fetch `/login/`, extract `csrfmiddlewaretoken`, and POST credentials:
  `CSRF=$(curl -fsS -c "$COOKIES" "$BASE_URL/login/" | python3 -c "import re,sys; print(re.search(r'name=\"csrfmiddlewaretoken\" value=\"([^\"]+)\"', sys.stdin.read()).group(1))")`
  `curl -fsS -b "$COOKIES" -c "$COOKIES" -L -d "csrfmiddlewaretoken=$CSRF&username=dev&password=dev" "$BASE_URL/login/" > "$EVIDENCE/home.html"`
  `home.html` contains `Gym Journal`, `Start workout`, and `0 sets logged`.
- **Sign out.** Extract the CSRF token from `$EVIDENCE/home.html` and POST to `/logout/`:
  `LOGOUT_CSRF=$(python3 -c "import re,sys; print(re.search(r'name=\"csrfmiddlewaretoken\" value=\"([^\"]+)\"', open(sys.argv[1]).read()).group(1))" "$EVIDENCE/home.html")`
  `curl -sS -b "$COOKIES" -c "$COOKIES" -o /dev/null -w "%{http_code} %{redirect_url}\n" -d "csrfmiddlewaretoken=$LOGOUT_CSRF" "$BASE_URL/logout/"`
  Output shows `302` redirecting to `/login/`.

## Gotchas

- `seed_dev` creates `dev` / `dev` only when `DEBUG = True`. `verify_server.py` inherits `DEBUG = True` from `config.settings`.
- Every POST form requires a fresh `csrfmiddlewaretoken` matching the `csrftoken` cookie in `$COOKIES`.
