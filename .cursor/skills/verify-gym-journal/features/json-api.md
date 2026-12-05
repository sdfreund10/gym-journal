# JSON API

JSON API exposes token-authenticated workout, set, muscle, and exercise endpoints under `/api/v1/` for external clients.

## Sub-features

- `api-auth` issues a DRF token at `POST /api/v1/auth/login/` and revokes it at `POST /api/v1/auth/logout/`.
- `api-workout-sets` starts a workout, logs a set, deletes a set, and finishes the workout.
- `api-summary` returns active and finished workout counts at `GET /api/v1/summary/`.

## How to get to it (user POV)

- Exchange username and password for a token at `POST /api/v1/auth/login/`.
- Send `Authorization: Token <key>` to `/api/v1/` endpoints.

## Driving it with curl

Preconditions:

- `verify_server.py doctor --run-id "$RUN_ID"` passes.
- `EVIDENCE="/tmp/gym-journal-evidence-$RUN_ID/json-api"` exists.
- `dev` has no active workout.

- **Obtain token.** Run `curl -fsS -X POST "$BASE_URL/api/v1/auth/login/" -H "Content-Type: application/json" -d '{"username":"dev","password":"dev"}' > "$EVIDENCE/login.json"` and read `TOKEN`. Response contains `token` and `user.username == "dev"`.
- **Start workout.** Run `curl -fsS -X POST "$BASE_URL/api/v1/workouts/start/" -H "Authorization: Token $TOKEN" > "$EVIDENCE/start.json"`. Status is `201` with `ended_at: null`.
- **Log a set.** Pick the first exercise ID from `GET /api/v1/exercises/`, then POST `/api/v1/workouts/active/sets/`:
  `EX_ID=$(curl -fsS "$BASE_URL/api/v1/exercises/" -H "Authorization: Token $TOKEN" | python3 -c "import json,sys; print(json.load(sys.stdin)['results'][0]['id'])")`
  `curl -fsS -X POST "$BASE_URL/api/v1/workouts/active/sets/" -H "Authorization: Token $TOKEN" -H "Content-Type: application/json" -d "{\"exercise\": $EX_ID, \"weight\": \"135.0\", \"reps\": 8}" > "$EVIDENCE/set.json"`
  Response has `set_number: 1` and `reps: 8`.
- **Finish workout and check summary.** Run `curl -fsS -X POST "$BASE_URL/api/v1/workouts/finish/" -H "Authorization: Token $TOKEN" > "$EVIDENCE/finish.json"` and `curl -fsS "$BASE_URL/api/v1/summary/" -H "Authorization: Token $TOKEN" > "$EVIDENCE/summary.json"`. `finish.json` has non-null `ended_at` and `summary.json` has `active_workout_id: null`.

## Gotchas

- API GET endpoints do not run `close_inactive_workouts`.
- `/api/v1/` has no set-update endpoint; sets on active workouts can be logged or deleted only.
- `/api/v1/auth/logout/` revokes the token immediately; subsequent requests return `401`.
