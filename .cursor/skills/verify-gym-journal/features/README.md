# Gym Journal verification map

This directory is the maintained source for verifying user-facing behavior in Gym Journal. Read this index first, then run the recipe in the matching feature file.

## Baseline preconditions

- Start an isolated server with `uv run python .cursor/skills/verify-gym-journal/scripts/verify_server.py start --run-id "$RUN_ID" --port "$PORT"`.
- Run `verify_server.py doctor --run-id "$RUN_ID"` and require `"ok": true`.
- Seeded data from `seed_dev` provides the `dev` / `dev` account, starter muscle groups, and starter exercises including `Bench Press` and `Plank`.
- Store scratch cookies in `/tmp/gym-journal-verify-$RUN_ID/cookies.txt` and proof artifacts in `/tmp/gym-journal-evidence-$RUN_ID/<feature-id>/`.
- Never drive an instance not created by this verification run.

## Driving conventions

- Start each recipe from a clean `dev` user session with no active workout unless stated otherwise.
- Submit real HTML forms with the CSRF token rendered on the preceding page.
- Confirm every write with a follow-up read request and a read-only SQLite query against `db_path`.
- Run `verify_server.py stop --run-id "$RUN_ID"` at the end of every run; verify proof artifacts remain in `/tmp/gym-journal-evidence-$RUN_ID/`.

## Feature entry contract

Each feature file starts with an H1 title and one summary paragraph, followed by four H2 sections in order:

1. `Sub-features` lists short IDs and one-line descriptions.
2. `How to get to it (user POV)` lists user entry points.
3. `Driving it with curl` starts with `Preconditions:` and pairs each action with its literal command and observable result.
4. `Gotchas` lists real failure traps.

## Features

- [Auth and home](./auth-and-home.md) covers unauthenticated redirect, login, home stats, health endpoint, and sign-out.
- [Workout lifecycle](./workout-lifecycle.md) covers starting a workout, picking an exercise, logging and editing a set, rest timer wiring, finishing, and history read-only state.
- [Exercise library](./exercise-library.md) covers listing, creating, editing, and deleting exercises plus the logged-set delete guard.
- [JSON API](./json-api.md) covers token login, summary, active workout, logging and deleting sets, and logout.
