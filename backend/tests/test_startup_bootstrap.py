import re
from pathlib import Path

import yaml


def test_startup_runs_demo_sync_then_api_without_migration_credentials() -> None:
    script = (Path(__file__).parents[1] / "scripts" / "start.sh").read_text(
        encoding="utf-8"
    )

    sync_position = script.index("python -m app.cli sync-demo-accounts")
    api_position = script.index("exec uvicorn app.main:app")

    assert sync_position < api_position
    assert "alembic upgrade head" not in script
    assert "MIGRATION_DATABASE_URL" not in script


def test_alembic_uses_the_dedicated_migration_connection() -> None:
    alembic_environment = (Path(__file__).parents[1] / "alembic" / "env.py").read_text(
        encoding="utf-8"
    )

    assert "get_migration_database_url" in alembic_environment


def test_startup_fails_closed_with_sanitized_status_messages() -> None:
    script = (Path(__file__).parents[1] / "scripts" / "start.sh").read_text(
        encoding="utf-8"
    )

    assert re.search(
        r"if\s+python -m app\.cli sync-demo-accounts\s*;\s*then.*?"
        r"else.*?demo[^\n]*account[^\n]*fail.*?exit 1.*?fi",
        script,
        flags=re.IGNORECASE | re.DOTALL,
    )
    assert script.count("exit 1") >= 1
    assert "$DEMO_EMPLOYEE_PASSWORD" not in script
    assert "$DEMO_ADMIN_PASSWORD" not in script


def test_render_blueprint_supplies_the_free_plan_bootstrap_configuration() -> None:
    blueprint = (Path(__file__).parents[2] / "render.yaml").read_text(encoding="utf-8")

    assert re.search(r"plan:\s*free", blueprint)
    assert re.search(r"startCommand:\s*sh scripts/start\.sh", blueprint)
    assert re.search(r"autoDeployTrigger:\s*off", blueprint)
    assert "MIGRATION_DATABASE_URL" not in blueprint
    assert re.search(r"healthCheckPath:\s*/api/v1/health/ready", blueprint)
    assert re.search(r"- key:\s*AI_MODE\s+value:\s*openai", blueprint)
    for variable in ("DEMO_ADMIN_PASSWORD", "DEMO_EMPLOYEE_PASSWORD"):
        assert re.search(rf"- key:\s*{variable}\s+sync:\s*false", blueprint)


def test_production_workflow_migrates_before_triggering_render() -> None:
    workflow_path = (
        Path(__file__).parents[2] / ".github" / "workflows" / "deploy-production.yml"
    )
    workflow_text = workflow_path.read_text(encoding="utf-8")
    workflow = yaml.safe_load(workflow_text)
    deployment_job = workflow["jobs"]["migrate-and-deploy"]
    commands = [step.get("run", "") for step in deployment_job["steps"]]

    migration_position = commands.index("python -m alembic upgrade head")
    isolation_position = commands.index("python -m app.migration_permissions")
    deploy_position = next(
        index
        for index, command in enumerate(commands)
        if "RENDER_DEPLOY_HOOK_URL" in command
    )

    assert deployment_job["needs"] == "verify"
    assert deployment_job["environment"] == "production"
    assert deployment_job["if"] == "github.ref == 'refs/heads/main'"
    assert migration_position < isolation_position < deploy_position
    assert "secrets.MIGRATION_DATABASE_URL" in workflow_text
    assert "secrets.RENDER_DEPLOY_HOOK_URL" in workflow_text
    assert "actions/checkout@v4" not in workflow_text
    assert "actions/setup-python@v5" not in workflow_text
