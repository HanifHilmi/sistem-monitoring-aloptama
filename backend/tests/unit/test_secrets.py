"""Each container gets only the passwords and keys it needs (NFR-SEC-002).

Coolify hands every container all variables of the application, so docker-compose.yml puts the word ``none`` in place of
the ones a container doesn't need, and tools/security_check.py looks at the running containers after every deploy.
"""

import importlib.util
import re
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import yaml  # type: ignore[import-untyped]

from simola.core.config import Settings

REPO = Path(__file__).resolve().parents[3]
URL = "postgresql+asyncpg://x"


def _security_check() -> ModuleType:
    spec = importlib.util.spec_from_file_location("security_check", REPO / "tools" / "security_check.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = _security_check()
SERVICES: dict[str, dict[str, Any]] = yaml.safe_load((REPO / "docker-compose.yml").read_text("utf-8"))[
    "services"
]
# What the Product Owner enters in Coolify: every name in .env.example that is a password or a key.
IN_COOLIFY = {
    name: f"value-of-{name}"
    for name in re.findall(r"^([A-Z][A-Z0-9_]*)=", (REPO / ".env.example").read_text("utf-8"), re.M)
    if any(word in name for word in check.SECRET_NAMES)
}


def _environment(service: str) -> list[str]:
    """What the service gets in Coolify: all variables, with the service's own ``environment`` over them."""
    own = {k: str(v) for k, v in SERVICES[service].get("environment", {}).items()}
    filled = {
        k: re.sub(r"\$\{([A-Z0-9_]+)[^}]*\}", lambda m: IN_COOLIFY.get(m[1], "x"), v) for k, v in own.items()
    }
    return [f"{k}={v}" for k, v in (IN_COOLIFY | filled).items()]


def test_the_list_of_secrets_is_complete() -> None:
    assert set(IN_COOLIFY) == {
        "POSTGRES_PASSWORD",
        "SIMOLA_APP_DB_PASSWORD",
        "SIMOLA_DIGI_PASSWORD",
        "SIMOLA_TS_AUTHKEY",
    }
    assert set(SERVICES) == set(check.NEEDED)


@pytest.mark.parametrize("service", sorted(SERVICES))
def test_a_service_gets_what_it_needs_and_nothing_else(service: str) -> None:
    assert check.secrets_held(_environment(service)) == check.NEEDED[service]


@pytest.mark.parametrize("service", ["api", "worker"])
def test_the_everyday_account_reads_the_database(service: str) -> None:
    (url,) = [v for v in _environment(service) if v.startswith("SIMOLA_DATABASE_URL=")]
    assert IN_COOLIFY["SIMOLA_APP_DB_PASSWORD"] in url
    assert IN_COOLIFY["POSTGRES_PASSWORD"] not in url


def test_the_check_finds_a_password_by_its_name_or_in_an_address() -> None:
    env = [
        "A_PASSWORD=x",
        "B_PASSWORD=none",
        "C_TOKEN=",
        "GPG_KEY=public",
        "D=postgresql://u:p@db/x",
        "E=http://h:80/a@b",
    ]
    assert check.secrets_held(env) == {"A_PASSWORD", "D"}


def test_the_word_none_is_no_password() -> None:
    given = {"digi_url": "http://digi.test:8000", "digi_username": "u"}
    nothing = Settings(
        database_url=URL, digi_password="none", app_db_user="u", app_db_password="none", **given
    )
    assert nothing.digi_password is None
    assert not nothing.digi_configured
    assert (
        nothing.app_db_password is None
    )  # so "simola migrate" in the wrong container can't set it as the password
    real = Settings(database_url=URL, digi_password="p", app_db_password="q", **given)
    assert real.digi_configured
    assert real.app_db_password == "q"
