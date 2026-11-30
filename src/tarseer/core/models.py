"""Data types shared by the core modules."""

from __future__ import annotations

import os
import re
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path


@dataclass
class Paths:
    """Every host location Tarseer reads or writes. Injectable for tests."""

    install_root: Path
    applications_dir: Path
    config_file: Path
    # Replies from GitHub kept to make cheap conditional requests; losing it
    # only costs requests. Default: next to config_file.
    cache_file: Path | None = None

    def __post_init__(self):
        if self.cache_file is None:
            self.cache_file = self.config_file.parent / "releases-cache.json"

    @classmethod
    def default(cls) -> "Paths":
        # Development: keep everything inside one throwaway folder.
        if dev_root := os.environ.get("TARSEER_DEV_ROOT"):
            root = Path(dev_root)
            return cls(root / "opt", root / "applications", root / "config" / "apps.json",
                       root / "cache" / "releases.json")
        home = Path.home()
        # Inside Flatpak, XDG_CONFIG_HOME points to ~/.var/app/<id>/config,
        # which is exactly where our own config should live.
        config_home = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
        cache_home = Path(os.environ.get("XDG_CACHE_HOME") or home / ".cache")
        return cls(
            install_root=home / ".local" / "opt",
            # Deliberately NOT $XDG_DATA_HOME: Flatpak redirects that into the
            # sandbox, but menu entries must land in the real ~/.local/share.
            applications_dir=home / ".local" / "share" / "applications",
            config_file=config_home / "tarseer" / "apps.json",
            cache_file=cache_home / "tarseer" / "releases.json",
        )


# What slugify() produces: also the folder and .desktop name, so never "",
# "..", a path, or a name ending in ".bak"/".swap".
_ID_RE = re.compile(r"[a-z0-9][a-z0-9-]*")


def is_valid_id(app_id: object) -> bool:
    return isinstance(app_id, str) and _ID_RE.fullmatch(app_id) is not None


@dataclass
class ManagedApp:
    """An app installed and tracked by Tarseer."""

    id: str                          # slug, also the folder name in install_root
    name: str                        # display name
    repo: str                        # "owner/repo"
    asset_pattern: str               # regex matched against release file names
    installed_tag: str | None = None
    previous_tag: str | None = None  # tag of the .bak copy, used by rollback
    executable: str | None = None    # path relative to the install dir
    icon: str | None = None          # path relative to the install dir
    desktop_file: str | None = None  # name of the .desktop file Tarseer wrote (and owns)
    # StartupWMClass of the menu entry, so docks match the app's windows to it.
    # Detected from .desktop files the app ships unless the user set it (wm_class_custom).
    wm_class: str | None = None
    wm_class_custom: bool = False

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "ManagedApp":
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass
class Asset:
    """A file attached to a GitHub release."""

    name: str
    url: str
    size: int = 0
    digest: str | None = None  # e.g. "sha256:<hex>"; GitHub omits it for old uploads


@dataclass
class Release:
    tag: str
    name: str = ""
    html_url: str = ""
    assets: list[Asset] = field(default_factory=list)
    # GitHub's ETag for this response, for a conditional request next time
    # (see github.get_latest_release).
    etag: str | None = None


@dataclass
class CheckResult:
    """Outcome of looking up an app's latest release: `release` or `error`."""

    release: Release | None = None
    error: Exception | None = None
    checked_at: float = 0.0  # time.time() of the lookup
