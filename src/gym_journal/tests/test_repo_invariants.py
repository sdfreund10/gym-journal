from pathlib import Path

from django.test import SimpleTestCase
from django.urls import URLPattern, URLResolver, get_resolver

REPO_ROOT = Path(__file__).resolve().parents[3]
STATIC_DIR = REPO_ROOT / "src" / "gym_journal" / "static"


def _iter_url_patterns(patterns, prefix=""):
    for entry in patterns:
        if isinstance(entry, URLResolver):
            yield from _iter_url_patterns(
                entry.url_patterns, prefix=f"{prefix}{entry.pattern}"
            )
        elif isinstance(entry, URLPattern):
            yield f"{prefix}{entry.pattern}", entry.name or ""


class RepoInvariantTests(SimpleTestCase):
    def test_static_js_never_calls_json_api(self):
        offenders = [
            path.name
            for path in sorted(STATIC_DIR.glob("*.js"))
            if "/api/v1/" in path.read_text(encoding="utf-8")
        ]
        self.assertEqual(
            offenders,
            [],
            f"Static JS file(s) reference /api/v1/: {offenders}. "
            "Browser UI uses server-rendered Django templates and form posts, "
            "not the token JSON API.",
        )

    def test_no_public_signup_route_exists(self):
        forbidden = ("signup", "sign-up", "register")
        matches = [
            (route, name)
            for route, name in _iter_url_patterns(get_resolver().url_patterns)
            if any(token in route.lower() or token in name.lower() for token in forbidden)
        ]
        self.assertEqual(
            matches,
            [],
            f"Public signup route(s) found: {matches}. "
            "Provision users via createsuperuser or Django admin.",
        )

    def test_no_node_or_typescript_toolchain_files_exist(self):
        disallowed = [
            path.relative_to(REPO_ROOT).as_posix()
            for path in (
                REPO_ROOT / "package.json",
                REPO_ROOT / "tsconfig.json",
                *REPO_ROOT.glob("src/**/*.ts"),
                *REPO_ROOT.glob("src/**/*.tsx"),
            )
            if path.exists()
        ]
        self.assertEqual(
            disallowed,
            [],
            f"Unexpected JS/TS toolchain file(s): {disallowed}. "
            "This app uses server-rendered Django templates and vanilla JS in "
            "src/gym_journal/static/.",
        )

    def test_dev_database_settings_do_not_shadow_production_pooling_options(self):
        from config import settings as dev_settings

        dev_db = dev_settings.DATABASES["default"]
        shadowed = [
            key for key in ("CONN_MAX_AGE", "CONN_HEALTH_CHECKS") if key in dev_db
        ]
        self.assertEqual(
            shadowed,
            [],
            f"config/settings.py sets {shadowed} in DATABASES['default']. "
            "config/production.py replaces DATABASES via config/database_url.py "
            "(DJANGO_CONN_MAX_AGE); configure production pooling there instead.",
        )
