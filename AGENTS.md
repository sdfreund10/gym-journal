# Working Guidelines

## Judgment calls

Rules that automated checks cannot catch live here. Every enforced rule belongs in the table below.

- Keep code direct and easy to trace. Prefer simple function-based views, manual `request.POST` + `full_clean()`, and DRF serializers over extra layers, form libraries, repository wrappers, or `{success, data, error}` envelopes.
- Keep interfaces small and avoid flag parameters that switch a function between unrelated paths.
- Let callers branch to clearly named helpers instead of adding speculative abstractions or defensive paths for states that cannot occur.
- Use type hints where they already appear; do not add `mypy` unless asked.
- Keep web and `/api/v1/` rules aligned when changing workout or exercise behavior, or call out gaps explicitly instead of widening them silently.
- Keep user-facing copy short, direct, and in English.
- Do not add social or public-discovery features, an E2E/Playwright suite, or invented exercises in `src/gym_journal/seed_data.py` unless asked.
- When product intent is unclear, check `README.md`, `privacy.html`, `terms.html`, and the tests.
- Write tests for observable behavior and outcomes, stubbing as little as practical.

## Enforced rules

| Rule | Enforced by |
| --- | --- |
| Static JS in `src/gym_journal/static/` never calls `/api/v1/` | `RepoInvariantTests.test_static_js_never_calls_json_api` |
| No public signup routes | `RepoInvariantTests.test_no_public_signup_route_exists` |
| No Node or TypeScript toolchain files | `RepoInvariantTests.test_no_node_or_typescript_toolchain_files_exist` |
| Production DB pooling lives in `config/database_url.py`, not `config/settings.py` | `RepoInvariantTests.test_dev_database_settings_do_not_shadow_production_pooling_options` |
| One active workout per user; timed sets require 5–900s duration; non-timed require reps | `models.py` + `test_models.py` |
| Workouts and sets are scoped to the signed-in user | `test_views.py` + `test_api.py` + `test_models.py` |
| Web views auto-close stale workouts after 90 minutes; `/api/v1/` does not | `CloseInactiveWorkoutsDecoratorTests` (`test_views.py`) |
| `robots.txt` disallows indexing | `PublicMetaTests.test_robots_txt_disallows_all_crawlers` |
| Tests and Ruff lint pass before deploy | `.github/workflows/deploy.yml` (`uv run pytest`, `ruff`) |
