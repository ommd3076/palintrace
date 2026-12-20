"""OpenAI-compatible policy parsing, config precedence and key redaction."""
from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from pydantic import SecretStr

from deopt.config import (
    ByokConfig,
    load_config,
    parse_env_file,
    public_view,
    save_user_config,
    user_config_path,
)
from deopt.policy import OpenAICompatPolicy, PolicyError, parse_decision
from deopt.schema import Action, Element, Snapshot

KEY = "sk-test-0123456789abcdef"
ENV_NAMES = (
    "DEOPT_PROVIDER",
    "DEOPT_BASE_URL",
    "DEOPT_MODEL",
    "NVIDIA_API_KEY",
    "GROQ_API_KEY",
    "OPENAI_API_KEY",
    "GEMINI_API_KEY",
    "DEOPT_API_KEY",
)


@pytest.fixture()
def clean_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    for name in ENV_NAMES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("DEOPT_HOME", str(tmp_path / "home"))
    return tmp_path


def _snap() -> Snapshot:
    return Snapshot(
        url="http://app.test/",
        title="Patients",
        elements=[Element(ref="e1", role="link", name="Ana Silva")],
    )


def _policy(handler: httpx.MockTransport | None, captured: list[httpx.Request] | None = None) -> OpenAICompatPolicy:
    def route(request: httpx.Request) -> httpx.Response:
        if captured is not None:
            captured.append(request)
        assert handler is not None
        return handler.handle_request(request)

    cfg = ByokConfig(
        provider="groq",
        base_url="https://example.test/v1",
        model="test-model",
        api_key=SecretStr(KEY),
    )
    client = httpx.Client(transport=httpx.MockTransport(route))
    return OpenAICompatPolicy(cfg, client=client)


def _reply(content: str, total: int | None = None) -> httpx.Response:
    body: dict[str, object] = {"choices": [{"message": {"content": content}}]}
    if total is not None:
        body["usage"] = {"total_tokens": total}
    return httpx.Response(200, json=body)


def test_plain_json_action_and_usage_tokens() -> None:
    policy = _policy(httpx.MockTransport(lambda request: _reply('{"type":"click","target":"e1","value":null}', 123)))
    decision = policy.next_action("goal", _snap(), [])
    assert decision.action == Action(type="click", target="e1")
    assert decision.done is False
    assert decision.tokens == 123


def test_fenced_json_is_accepted() -> None:
    content = '```json\n{"type": "type", "target": "e2", "value": "Hives"}\n```'
    policy = _policy(httpx.MockTransport(lambda request: _reply(content)))
    decision = policy.next_action("goal", _snap(), [])
    assert decision.action == Action(type="type", target="e2", value="Hives")
    assert decision.tokens > 0


def test_done_reply_has_no_action() -> None:
    policy = _policy(httpx.MockTransport(lambda request: _reply('{"done": true}', 5)))
    decision = policy.next_action("goal", _snap(), [])
    assert decision.done is True
    assert decision.action is None


def test_request_uses_bearer_auth_and_zero_temperature() -> None:
    captured: list[httpx.Request] = []
    policy = _policy(
        httpx.MockTransport(lambda request: _reply('{"done": true}')),
        captured=captured,
    )
    policy.next_action("goal", _snap(), [])
    request = captured[0]
    assert str(request.url) == "https://example.test/v1/chat/completions"
    assert request.headers["Authorization"] == f"Bearer {KEY}"
    body = json.loads(request.content)
    assert body["temperature"] == 0
    assert body["model"] == "test-model"


def test_deopt_timeout_env_overrides_default(monkeypatch: pytest.MonkeyPatch) -> None:
    cfg = ByokConfig(provider="groq", base_url="https://example.test/v1", model="m", api_key=SecretStr(KEY))
    monkeypatch.setenv("DEOPT_TIMEOUT", "45")
    assert OpenAICompatPolicy(cfg)._client.timeout.read == 45.0
    monkeypatch.delenv("DEOPT_TIMEOUT")
    assert OpenAICompatPolicy(cfg)._client.timeout.read == 120.0


def test_http_500_raises_policy_error() -> None:
    policy = _policy(httpx.MockTransport(lambda request: httpx.Response(500, text="boom")))
    with pytest.raises(PolicyError, match="HTTP 500"):
        policy.next_action("goal", _snap(), [])


def test_unparseable_output_raises_policy_error() -> None:
    policy = _policy(httpx.MockTransport(lambda request: _reply("I cannot help with that.")))
    with pytest.raises(PolicyError):
        policy.next_action("goal", _snap(), [])


def test_parse_decision_rejects_unknown_action_type() -> None:
    with pytest.raises(PolicyError):
        parse_decision('{"type": "teleport", "target": "e1"}')


def test_test_connection_reports_success_and_failure() -> None:
    ok = _policy(httpx.MockTransport(lambda request: _reply("ok", 1)))
    success, latency, error = ok.test_connection()
    assert success is True and error is None and latency >= 0.0

    bad = _policy(httpx.MockTransport(lambda request: httpx.Response(401, text="no")))
    success, _, error = bad.test_connection()
    assert success is False and error is not None and "401" in error


def test_no_env_or_file_resolves_to_mock(clean_env: Path) -> None:
    cfg = load_config(env_file=clean_env / ".env", user_file=clean_env / "config.json")
    assert cfg.provider == "mock"
    assert cfg.api_key is None


def test_environment_beats_env_file_beats_user_file(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env_file = clean_env / ".env"
    env_file.write_text("DEOPT_PROVIDER=groq\nGROQ_API_KEY=file-key\nDEOPT_MODEL=file-model\n", encoding="utf-8")
    user_file = clean_env / "config.json"
    user_file.write_text(json.dumps({"provider": "openai", "model": "user-model", "api_key": "user-key"}), encoding="utf-8")

    cfg = load_config(env_file=env_file, user_file=user_file)
    assert cfg.provider == "groq"
    assert cfg.api_key is not None and cfg.api_key.get_secret_value() == "file-key"
    assert cfg.model == "file-model"

    monkeypatch.setenv("GROQ_API_KEY", "env-key")
    monkeypatch.setenv("DEOPT_MODEL", "env-model")
    cfg = load_config(env_file=env_file, user_file=user_file)
    assert cfg.api_key is not None and cfg.api_key.get_secret_value() == "env-key"
    assert cfg.model == "env-model"


def test_user_file_supplies_key_for_its_own_provider(clean_env: Path) -> None:
    user_file = clean_env / "config.json"
    user_file.write_text(json.dumps({"provider": "openai", "model": "gpt-4o-mini", "api_key": "user-key-1234"}), encoding="utf-8")
    cfg = load_config(env_file=clean_env / ".env", user_file=user_file)
    assert cfg.provider == "openai"
    assert cfg.base_url == "https://api.openai.com/v1"
    assert cfg.api_key is not None and cfg.api_key.get_secret_value() == "user-key-1234"


def test_save_then_load_round_trip(clean_env: Path) -> None:
    cfg = ByokConfig(provider="nvidia_nim", base_url="https://integrate.api.nvidia.com/v1", model="m", api_key=SecretStr(KEY))
    path = save_user_config(cfg, user_file=clean_env / "saved" / "config.json")
    assert path.is_file()
    loaded = load_config(env_file=clean_env / ".env", user_file=path)
    assert loaded.provider == "nvidia_nim"
    assert loaded.api_key is not None and loaded.api_key.get_secret_value() == KEY


def test_public_view_never_contains_the_key(clean_env: Path) -> None:
    cfg = ByokConfig(provider="groq", base_url="https://api.groq.com/openai/v1", model="m", api_key=SecretStr(KEY))
    view = public_view(cfg)
    assert view["api_key_set"] is True
    assert view["api_key_hint"] == "…" + KEY[-4:]
    assert KEY not in json.dumps(view)
    assert KEY[:-4] not in json.dumps(view)

    empty = public_view(ByokConfig(provider="mock", model="mock"))
    assert empty["api_key_set"] is False and empty["api_key_hint"] is None


def test_deopt_home_relocates_user_config(clean_env: Path) -> None:
    assert user_config_path() == clean_env / "home" / "config.json"


def test_parse_env_file_handles_comments_quotes_and_export(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text('# comment\n\nexport GROQ_API_KEY="quoted-key"\nDEOPT_MODEL=plain\nnot a pair\n', encoding="utf-8")
    assert parse_env_file(env) == {"GROQ_API_KEY": "quoted-key", "DEOPT_MODEL": "plain"}
    assert parse_env_file(tmp_path / "missing.env") == {}
