"""Typed runtime settings, read from SIMOLA_* environment variables (fail fast)."""

from __future__ import annotations

import ipaddress
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SIMOLA_", env_file=None, extra="ignore")

    environment: Literal["development", "staging", "production"] = "development"
    version: str = "dev"
    log_level: str = "INFO"

    # postgresql+asyncpg://user:pass@host:5432/db
    database_url: str

    # CDP log share mount points and probe addresses, keyed by CDP code.
    # Deployment configuration only - never stored in the repository (NFR-SEC-010).
    cdp_paths: dict[str, str] = Field(default_factory=dict)
    cdp_addresses: dict[str, str] = Field(default_factory=dict)

    # Ingestion (FR-ING-001/006)
    ingest_interval_s: int = 60
    rescan_previous_day_hours: int = 2
    future_tolerance_s: int = 120
    file_io_timeout_s: float = 20.0

    # Systems whose CDP files are fetched from the AWOS web page (WIDB, FR-ING-016). Deployment configuration only:
    # the web page of each fetched CDP, keyed "<system code>:<CDP code>", and the HTTP proxy of SIMOLA's own
    # Tailscale device. The fetched copies are kept under fetch_root/<system code>/<CDP code>.
    fetch_urls: dict[str, str] = Field(default_factory=dict)
    fetch_proxy: str | None = None
    fetch_root: str = "/data/fetch"
    fetch_interval_s: int = 120
    fetch_logs_interval_s: int = 600
    fetch_timeout_s: float = 30.0
    fetch_history_pause_s: float = 2.0

    # AWS Digi (FR-ING-018): the server's web app on the station LAN, http://<address>:<port>, and the account SIMOLA
    # signs in with. Deployment configuration entered in Coolify by the Product Owner, the password as a secret
    # (H-6): never logged, shown or kept in the repository. Empty: AWS Digi is not fetched in this environment. Only the
    # worker is given the password.
    digi_url: str | None = None
    digi_username: str | None = None
    digi_password: SecretStr | None = None
    digi_timeout_s: float = 30.0
    digi_history_pause_s: float = 2.0

    # Network probes (FR-ING-007)
    probe_interval_s: int = 15
    probe_timeout_s: float = 3.0
    probe_ports: list[int] = Field(default_factory=lambda: [445])

    # The folder where ``netcheck`` leaves what it found about the station's network lines (FR-NET-001). None: not read.
    net_dir: Path | None = None

    # Pictures of the systems' own web pages (FR-PIC): the socket file of the drawing service. None: none are taken.
    pictures_socket: Path | None = None
    # How often the newest picture is renewed. None: every 5 minutes, but once an hour on staging, so the systems'
    # pages aren't asked twice as often (D:PIC-S2).
    pictures_interval_s: int | None = Field(default=None, ge=60)

    # The AWOS's own network (FR-NET-005). The socket file of SIMOLA's own Tailscale, read for which devices are online.
    # None: not read. And the address ranges, separated by commas, that are off limits: never given out to be checked.
    tailnet_socket: Path | None = None
    forbidden_nets: str = ""

    # The latest AWOS reports without a sign-in (D:RPT, PRD §11.7): the internet addresses, separated by commas, of
    # the applications that read them until they have a key of their own. Deployment configuration only. Empty: none.
    reports_open_to: str = ""

    # Backups (NFR-BAK-004): "backup overdue" problems. Off: backups run only on request, so compose does not set it.
    backup_expected: bool = False

    # Migrate step only: least-privilege application role to create/update (PRD DB-06)
    app_db_user: str | None = None
    app_db_password: str | None = None

    @field_validator("database_url")
    @classmethod
    def _async_driver(cls, v: str) -> str:
        if not v.startswith("postgresql+asyncpg://"):
            raise ValueError("SIMOLA_DATABASE_URL must use the postgresql+asyncpg:// scheme")
        return v

    @field_validator("digi_password", "app_db_password", mode="before")
    @classmethod
    def _not_given(cls, v: object) -> object:
        """docker-compose.yml puts the word ``none`` in place of a password this container doesn't need. It must never
        be taken for one: a command run in the wrong container would try to sign in to AWS Digi with it."""
        return None if v == "none" else v

    @field_validator("reports_open_to")
    @classmethod
    def _addresses(cls, v: str) -> str:
        return ",".join(str(ipaddress.ip_address(a.strip())) for a in v.split(",") if a.strip())

    @field_validator("forbidden_nets")
    @classmethod
    def _ranges(cls, v: str) -> str:
        return ",".join(str(ipaddress.IPv4Network(n.strip())) for n in v.split(",") if n.strip())

    @property
    def pictures_every_s(self) -> int:
        return self.pictures_interval_s or (3600 if self.environment == "staging" else 300)

    @property
    def digi_configured(self) -> bool:
        """Whether this environment fetches AWS Digi: the address, the username and the password are all set."""
        password = self.digi_password.get_secret_value() if self.digi_password else ""
        return bool(self.digi_url and self.digi_username and password)

    @property
    def asyncpg_dsn(self) -> str:
        """Plain DSN for direct asyncpg connections (migrations, locks)."""
        return self.database_url.replace("postgresql+asyncpg://", "postgresql://", 1)


@lru_cache
def get_settings() -> Settings:
    return Settings()
