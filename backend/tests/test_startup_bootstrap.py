import re
from pathlib import Path


def test_startup_runs_migrations_then_demo_sync_then_api() -> None:
    script = (Path(__file__).parents[1] / "scripts" / "start.sh").read_text(
        encoding="utf-8"
    )

    migration_position = script.index("alembic upgrade head")
    sync_position = script.index("python -m app.cli sync-demo-accounts")
    api_position = script.index("exec uvicorn app.main:app")

    assert migration_position < sync_position < api_position


def test_startup_fails_closed_with_sanitized_status_messages() -> None:
    script = (Path(__file__).parents[1] / "scripts" / "start.sh").read_text(
        encoding="utf-8"
    )

    assert re.search(
        r"if\s+alembic upgrade head\s*;\s*then.*?"
        r"else.*?migration[^\n]*fail.*?exit 1.*?fi",
        script,
        flags=re.IGNORECASE | re.DOTALL,
    )
    assert re.search(
        r"if\s+python -m app\.cli sync-demo-accounts\s*;\s*then.*?"
        r"else.*?demo[^\n]*account[^\n]*fail.*?exit 1.*?fi",
        script,
        flags=re.IGNORECASE | re.DOTALL,
    )
    assert script.count("exit 1") >= 2
    assert re.search(r"migration[^\n]*success", script, flags=re.IGNORECASE)
    assert "$DEMO_EMPLOYEE_PASSWORD" not in script
    assert "$DEMO_ADMIN_PASSWORD" not in script


def test_render_blueprint_supplies_the_free_plan_bootstrap_configuration() -> None:
    blueprint = (Path(__file__).parents[2] / "render.yaml").read_text(encoding="utf-8")

    assert re.search(r"plan:\s*free", blueprint)
    assert re.search(r"startCommand:\s*sh scripts/start\.sh", blueprint)
    assert re.search(r"healthCheckPath:\s*/api/v1/health/ready", blueprint)
    assert re.search(r"- key:\s*AI_MODE\s+value:\s*openai", blueprint)
    for variable in ("DEMO_ADMIN_PASSWORD", "DEMO_EMPLOYEE_PASSWORD"):
        assert re.search(rf"- key:\s*{variable}\s+sync:\s*false", blueprint)
