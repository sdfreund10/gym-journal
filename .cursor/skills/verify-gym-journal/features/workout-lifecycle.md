# Workout lifecycle

Workout lifecycle lets a signed-in user start a workout, log and edit sets, observe the active rest timer, finish the workout, and confirm completed workouts become read-only in history.

## Sub-features

- `workout-start` creates one active workout via `POST /workouts/start/` and redirects to `/workout/<id>/`.
- `workout-log-set` logs a weighted set via `POST /workout/log/<exercise_id>/` and displays it on the workout page with `data-rest-timer`.
- `workout-edit-set` updates the logged set's weight and reps via `POST /workout/set/<set_id>/update/`.
- `workout-finish-history` finishes the workout via `POST /workouts/finish/`, lists it on `/workouts/`, and blocks edits to finished sets.

## How to get to it (user POV)

- Click **Start workout** on `/`.
- Click **Add Exercise** on `/workout/<id>/`, pick an exercise on `/workout/add/`, and submit **Log set** on `/workout/add/<exercise_id>/`.
- Tap a logged set on `/workout/<id>/` to open `/workout/set/<set_id>/edit/` and submit **Save changes**.
- Click **Finish** on `/workout/<id>/`, then open **History** (`/workouts/`).

## Driving it with curl

Preconditions:

- `verify_server.py doctor --run-id "$RUN_ID"` passes.
- `$COOKIES` holds an authenticated `dev` session and `EVIDENCE="/tmp/gym-journal-evidence-$RUN_ID/workout-lifecycle"` exists.
- `dev` has no active workout.

- **Start workout.** Fetch `/` to read `csrfmiddlewaretoken`, then POST `/workouts/start/` and follow the redirect:
  `CSRF=$(curl -fsS -b "$COOKIES" -c "$COOKIES" "$BASE_URL/" | python3 -c "import re,sys; print(re.search(r'name=\"csrfmiddlewaretoken\" value=\"([^\"]+)\"', sys.stdin.read()).group(1))")`
  `WORKOUT_URL=$(curl -fsS -b "$COOKIES" -c "$COOKIES" -o "$EVIDENCE/workout_started.html" -w "%{url_effective}" -L -d "csrfmiddlewaretoken=$CSRF" "$BASE_URL/workouts/start/")`
  `$WORKOUT_URL` matches `/workout/<id>/` and `workout_started.html` contains `Workout started.` and `action="/workouts/finish/"`.
- **Log a set.** Read the `Bench Press` exercise link from `/workout/add/`, load its log form, and POST weight `135` and reps `8`:
  `EX_ID=$(curl -fsS -b "$COOKIES" "$BASE_URL/workout/add/" | python3 -c "import re,sys; m=re.search(r'href=\"/workout/add/(\d+)/\"[^>]*>.*?Bench Press', sys.stdin.read(), re.S); print(m.group(1))")`
  `LOG_CSRF=$(curl -fsS -b "$COOKIES" -c "$COOKIES" "$BASE_URL/workout/add/$EX_ID/" | python3 -c "import re,sys; print(re.search(r'name=\"csrfmiddlewaretoken\" value=\"([^\"]+)\"', sys.stdin.read()).group(1))")`
  `curl -fsS -b "$COOKIES" -c "$COOKIES" -L -d "csrfmiddlewaretoken=$LOG_CSRF&weight=135&reps=8" "$BASE_URL/workout/log/$EX_ID/" > "$EVIDENCE/workout_after_log.html"`
  `workout_after_log.html` contains `Bench Press`, `135 lb`, `8 reps`, and `data-rest-timer`.
- **Edit the set.** Extract the `/workout/set/<set_id>/edit/` link from `workout_after_log.html`, fetch its form, and POST weight `145` and reps `6`:
  `SET_ID=$(python3 -c "import re,sys; print(re.search(r'/workout/set/(\d+)/edit/', open(sys.argv[1]).read()).group(1))" "$EVIDENCE/workout_after_log.html")`
  `EDIT_CSRF=$(curl -fsS -b "$COOKIES" -c "$COOKIES" "$BASE_URL/workout/set/$SET_ID/edit/" | python3 -c "import re,sys; print(re.search(r'name=\"csrfmiddlewaretoken\" value=\"([^\"]+)\"', sys.stdin.read()).group(1))")`
  `curl -fsS -b "$COOKIES" -c "$COOKIES" -L -d "csrfmiddlewaretoken=$EDIT_CSRF&weight=145&reps=6" "$BASE_URL/workout/set/$SET_ID/update/" > "$EVIDENCE/workout_after_edit.html"`
  `workout_after_edit.html` contains `145 lb` and `6 reps`.
- **Finish workout and confirm history + DB state.** Extract the CSRF token from `workout_after_edit.html`, POST `/workouts/finish/`, fetch `/workouts/`, and inspect SQLite:
  `FIN_CSRF=$(python3 -c "import re,sys; print(re.search(r'name=\"csrfmiddlewaretoken\" value=\"([^\"]+)\"', open(sys.argv[1]).read()).group(1))" "$EVIDENCE/workout_after_edit.html")`
  `curl -fsS -b "$COOKIES" -c "$COOKIES" -L -d "csrfmiddlewaretoken=$FIN_CSRF" "$BASE_URL/workouts/finish/" > "$EVIDENCE/home_after_finish.html"`
  `curl -fsS -b "$COOKIES" "$BASE_URL/workouts/" > "$EVIDENCE/history.html"`
  `python3 -c "import sqlite3,sys; con=sqlite3.connect(sys.argv[1]); print(con.execute('SELECT w.id, w.ended_at IS NOT NULL, s.weight, s.reps FROM gym_journal_workout w JOIN gym_journal_workoutset s ON s.workout_id=w.id').fetchall())" "$DB_PATH" > "$EVIDENCE/db_check.txt"`
  `home_after_finish.html` contains `1 workout finished` and `1 set logged`, `history.html` lists the finished workout, and `db_check.txt` shows `ended_at IS NOT NULL = 1`, weight `145`, reps `6`.

## Gotchas

- `start_workout` rejects a second active workout for the same user; finish any prior active workout first.
- Authenticated web GET views auto-close workouts inactive for more than 90 minutes.
- Deleting a set lives on `/workout/set/<set_id>/edit/`, not inline on `/workout/<id>/`.
