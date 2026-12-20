"""BYOK (bring your own key) configuration for OpenAI-compatible model providers.

Resolution order for every setting: environment variables, then the `.env` file, then the
user config file (`$DEOPT_HOME/config.json`, default `~/.deopt/config.json`), then the
preset defaults. Without any API key for the resolved provider the provider is `mock`.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, SecretStr

USER_KEY = "api_key"
DEFAULT_PROVIDER = "nvidia_nim"


class ConfigError(ValueError):
    """The configuration names an unknown provider or cannot be read."""


@dataclass(frozen=True)
class ProviderPreset:
    id: str
    label: str
    base_url: str | None
    default_model: str
    env_key: str | None


PROVIDER_PRESETS: dict[str, ProviderPreset] = {
    "nvidia_nim": ProviderPreset(
        id="nvidia_nim",
        label="NVIDIA NIM",
        base_url="https://integrate.api.nvidia.com/v1",
        default_model="qwen/qwen4-35b-a3b",
        env_key="NVIDIA_API_KEY",
    ),
    "groq": ProviderPreset(
        id="groq",
        label="Groq",
        base_url="https://api.groq.com/openai/v1",
        default_model="llama-3.3-70b-versatile",
        env_key="GROQ_API_KEY",
    ),
    "openai": ProviderPreset(
        id="openai",
        label="OpenAI",
        base_url="https://api.openai.com/v1",
        default_model="gpt-4o-mini",
        env_key="OPENAI_API_KEY",
    ),
    "gemini": ProviderPreset(
        id="gemini",
        label="Google Gemini (OpenAI-compatible)",
        base_url="https://generativelanguage.googleapis.com/v1beta/openai",
        default_model="gemini-2.0-flash",
        env_key="GEMINI_API_KEY",
    ),
    "custom": ProviderPreset(
        id="custom",
        label="Custom OpenAI-compatible endpoint",
        base_url=None,
        default_model="",
        env_key="DEOPT_API_KEY",
    ),
    "mock": ProviderPreset(
        id="mock",
        label="Mock (offline, deterministic)",
        base_url=None,
        default_model="mock",
        env_key=None,
    ),
}


class ByokConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: str
    base_url: str | None = None
    model: str
    api_key: SecretStr | None = None


def deopt_home() -> Path:
    override = os.environ.get("DEOPT_HOME")
    if override:
        return Path(override)
    return Path.home() / ".deopt"


def user_config_path() -> Path:
    return deopt_home() / "config.json"


def parse_env_file(path: Path) -> dict[str, str]:
    """Parse simple KEY=VALUE lines. Blank lines, comments and an optional `export ` prefix are
    ignored; one pair of matching surrounding quotes is removed from the value."""
    if not path.is_file():
        return {}
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        values[key.strip()] = value
    return values


def _read_user_file(path: Path) -> dict[str, str]:
    """Return the user file as the same flat keys the environment uses, plus `api_key`."""
    if not path.is_file():
        return {}
    try:
        data: Any = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"user config {path} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"user config {path} must contain a JSON object")
    mapping = {"provider": "DEOPT_PROVIDER", "base_url": "DEOPT_BASE_URL", "model": "DEOPT_MODEL"}
    values: dict[str, str] = {}
    for json_key, env_name in mapping.items():
        value = data.get(json_key)
        if isinstance(value, str) and value:
            values[env_name] = value
    key = data.get(USER_KEY)
    if isinstance(key, str) and key:
        values[USER_KEY] = key
    return values


def load_config(env_file: Path = Path(".env"), user_file: Path | None = None) -> ByokConfig:
    user_path = user_file if user_file is not None else user_config_path()
    environment = dict(os.environ)
    dotenv = parse_env_file(env_file)
    user = _read_user_file(user_path)
    layers: tuple[dict[str, str], ...] = (environment, dotenv, user)

    def pick(name: str) -> str | None:
        for layer in layers:
            value = layer.get(name, "").strip()
            if value:
                return value
        return None

    provider_id = pick("DEOPT_PROVIDER") or DEFAULT_PROVIDER
    preset = PROVIDER_PRESETS.get(provider_id)
    if preset is None:
        raise ConfigError(f"unknown provider '{provider_id}'. Known: {', '.join(PROVIDER_PRESETS)}")
    if preset.env_key is None:
        return ByokConfig(provider="mock", base_url=None, model="mock", api_key=None)

    api_key = _resolve_key(preset, environment, dotenv, user, provider_id, user_provider=user.get("DEOPT_PROVIDER"))
    if api_key is None:
        return ByokConfig(provider="mock", base_url=None, model="mock", api_key=None)

    base_url = pick("DEOPT_BASE_URL") or preset.base_url
    model = pick("DEOPT_MODEL") or preset.default_model
    return ByokConfig(provider=provider_id, base_url=base_url, model=model, api_key=SecretStr(api_key))


def _resolve_key(
    preset: ProviderPreset,
    environment: dict[str, str],
    dotenv: dict[str, str],
    user: dict[str, str],
    provider_id: str,
    user_provider: str | None,
) -> str | None:
    assert preset.env_key is not None
    for layer in (environment, dotenv):
        value = layer.get(preset.env_key, "").strip()
        if value:
            return value
    # The user file key belongs to the provider it was saved with.
    if user_provider in (None, provider_id) and user.get(USER_KEY):
        return user[USER_KEY]
    return None


def save_user_config(cfg: ByokConfig, user_file: Path | None = None) -> Path:
    path = user_file if user_file is not None else user_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "provider": cfg.provider,
        "base_url": cfg.base_url,
        "model": cfg.model,
        "api_key": cfg.api_key.get_secret_value() if cfg.api_key is not None else None,
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return path


def public_view(cfg: ByokConfig) -> dict[str, object]:
    """Settings safe to show in the UI. Never includes the key itself."""
    hint: str | None = None
    api_key_set = cfg.api_key is not None
    if cfg.api_key is not None:
        secret = cfg.api_key.get_secret_value()
        hint = "…" + secret[-4:] if len(secret) >= 8 else "…"
    return {
        "provider": cfg.provider,
        "base_url": cfg.base_url,
        "model": cfg.model,
        "api_key_set": api_key_set,
        "api_key_hint": hint,
    }
