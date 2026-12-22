"""Lettura del .env e controlli sulla configurazione."""
import os
from pathlib import Path

import pytest

from saved_radar.config import DEFAULT_MODELS, ConfigError, check_analysis_config, load_settings, read_env
from scripts.setup_telegram_inbox import upsert_env

ROOT = Path(__file__).resolve().parent.parent


def test_env_file_wins_and_never_reaches_the_process_environment(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("ANALYSIS_BACKEND", "claude-api")
    path = tmp_path / "prova.env"
    path.write_text("ANALYSIS_BACKEND=openai-api\nFAKE_RADAR_SECRET=pa$$word${X}\n", encoding="utf-8")
    env = read_env(path)
    assert env["ANALYSIS_BACKEND"] == "openai-api"
    assert env["FAKE_RADAR_SECRET"] == "pa$$word${X}"  # le password non vanno interpretate
    assert "FAKE_RADAR_SECRET" not in os.environ


def test_example_file_is_valid_but_requires_a_choice() -> None:
    settings = load_settings(read_env(ROOT / ".env.example"))
    assert not settings.telegram_bot_token and not settings.email_smtp_host
    with pytest.raises(ConfigError, match="ANALYSIS_BACKEND"):
        check_analysis_config(settings)


@pytest.mark.parametrize(("backend", "key"), [("claude-api", "ANTHROPIC_API_KEY"), ("openai-api", "OPENAI_API_KEY")])
def test_api_backends_need_their_key(backend: str, key: str) -> None:
    with pytest.raises(ConfigError, match=key):
        check_analysis_config(load_settings({"ANALYSIS_BACKEND": backend}))
    check_analysis_config(load_settings({"ANALYSIS_BACKEND": backend, key: "x"}))


@pytest.mark.parametrize("backend", DEFAULT_MODELS)
def test_model_defaults_to_the_backend_one(backend: str) -> None:
    assert load_settings({"ANALYSIS_BACKEND": backend}).analysis_model == DEFAULT_MODELS[backend]
    assert load_settings({"ANALYSIS_BACKEND": backend, "ANALYSIS_MODEL": "altro"}).analysis_model == "altro"


@pytest.mark.parametrize("env", [{"MAX_POSTS_PER_RUN": "tanti"}, {"MAX_POSTS_PER_RUN": "0"}, {"EMAIL_SECURITY": "no"}])
def test_invalid_values_are_explained(env: dict) -> None:
    with pytest.raises(ConfigError, match=next(iter(env))):
        load_settings(env)


def test_upsert_env_replaces_or_appends(tmp_path: Path) -> None:
    path = tmp_path / "prova.env"
    path.write_text("# commento\nA=1\nB=2\n", encoding="utf-8")
    upsert_env(path, "A", "nuovo")
    upsert_env(path, "C", "3")
    assert path.read_text(encoding="utf-8") == "# commento\nA=nuovo\nB=2\nC=3\n"
