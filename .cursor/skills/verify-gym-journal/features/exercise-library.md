# Exercise library

Exercise library lets a signed-in user browse shared exercises, create and edit exercises with muscle groups, and delete unused exercises while blocking deletion of exercises that have logged sets.

## Sub-features

- `library-list` lists all seeded exercises on `/exercises/`.
- `library-create` creates a new exercise via `POST /exercises/create/`.
- `library-delete-unused` deletes an exercise with zero logged sets via `POST /exercises/<id>/delete/`.
- `library-delete-guard` refuses to delete an exercise that has logged sets.

## How to get to it (user POV)

- Click **Exercises** from `/` to open `/exercises/`.
- Click **New exercise** to open `/exercises/new/` and submit the form.
- Open an exercise on `/exercises/<id>/` to edit or delete it.

## Driving it with curl

Preconditions:

- `verify_server.py doctor --run-id "$RUN_ID"` passes.
- `$COOKIES` holds an authenticated `dev` session and `EVIDENCE="/tmp/gym-journal-evidence-$RUN_ID/exercise-library"` exists.

- **List exercises.** Run `curl -fsS -b "$COOKIES" "$BASE_URL/exercises/" > "$EVIDENCE/list.html"`. Output contains `Bench Press` and `Plank`.
- **Create an exercise.** Fetch `/exercises/new/`, extract `csrfmiddlewaretoken`, and POST a new exercise named `Cable Fly`:
  `CSRF=$(curl -fsS -b "$COOKIES" -c "$COOKIES" "$BASE_URL/exercises/new/" | python3 -c "import re,sys; print(re.search(r'name=\"csrfmiddlewaretoken\" value=\"([^\"]+)\"', sys.stdin.read()).group(1))")`
  `curl -fsS -b "$COOKIES" -c "$COOKIES" -L -d "csrfmiddlewaretoken=$CSRF&name=Cable+Fly&category=machine" "$BASE_URL/exercises/create/" > "$EVIDENCE/after_create.html"`
  `after_create.html` contains `Cable Fly`.
- **Delete the unused exercise.** Extract the `/exercises/<id>/` link for `Cable Fly`, fetch its detail page, and POST `/exercises/<id>/delete/`:
  `EX_ID=$(python3 -c "import re,sys; m=re.search(r'href=\"/exercises/(\d+)/\"[^>]*>.*?Cable Fly', open(sys.argv[1]).read(), re.S); print(m.group(1))" "$EVIDENCE/after_create.html")`
  `DEL_CSRF=$(curl -fsS -b "$COOKIES" -c "$COOKIES" "$BASE_URL/exercises/$EX_ID/" | python3 -c "import re,sys; print(re.search(r'name=\"csrfmiddlewaretoken\" value=\"([^\"]+)\"', sys.stdin.read()).group(1))")`
  `curl -fsS -b "$COOKIES" -c "$COOKIES" -L -d "csrfmiddlewaretoken=$DEL_CSRF" "$BASE_URL/exercises/$EX_ID/delete/" > "$EVIDENCE/after_delete.html"`
  `after_delete.html` contains `Exercise deleted.` and no longer lists `Cable Fly`.

## Gotchas

- Exercise names are globally unique across all users.
- Any logged `WorkoutSet` by any user blocks deleting that exercise.
