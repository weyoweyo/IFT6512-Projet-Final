"""Typed access to ``config.yaml``.

The YAML file is the single source of every parameter (spec 16 §3). This module
turns it into nested frozen objects so that a typo in a key name fails at load time
instead of silently returning a default.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from spmm.paths import ROOT


class Section(Mapping[str, Any]):
    """Read-only attribute access to one section of the configuration."""

    __slots__ = ("_name", "_data")

    def __init__(self, name: str, data: Mapping[str, Any]):
        object.__setattr__(self, "_name", name)
        object.__setattr__(self, "_data", dict(data))

    def __getattr__(self, key: str) -> Any:
        try:
            return self._data[key]
        except KeyError as exc:  # pragma: no cover - message only
            raise AttributeError(f"config section '{self._name}' has no key '{key}'") from exc

    def __setattr__(self, key: str, value: Any) -> None:
        raise AttributeError("configuration is read-only; use Config.override")

    def __getitem__(self, key: str) -> Any:
        return self._data[key]

    def __iter__(self):
        return iter(self._data)

    def __len__(self) -> int:
        return len(self._data)

    def __repr__(self) -> str:
        return f"Section({self._name}, {self._data})"


@dataclass(frozen=True)
class Config:
    """All sections of ``config.yaml``; see that file for sources of each value."""

    raw: dict[str, Any]

    def __getattr__(self, name: str) -> Section:
        try:
            return Section(name, self.raw[name])
        except KeyError as exc:
            raise AttributeError(f"config has no section '{name}'") from exc

    def override(self, **sections: Mapping[str, Any]) -> Config:
        """Return a copy with some keys replaced, e.g. ``cfg.override(fund={"nav": 1e9})``.

        Used by robustness runs (E5) and tests; the file on disk never changes.
        """
        new = {k: dict(v) for k, v in self.raw.items()}
        for sec, values in sections.items():
            if sec not in new:
                raise KeyError(f"unknown config section '{sec}'")
            for key, val in values.items():
                if key not in new[sec]:
                    raise KeyError(f"unknown key '{sec}.{key}'")
                new[sec][key] = val
        return Config(new)


def load_config(path: str | Path | None = None) -> Config:
    """Load ``config.yaml`` (or another file with the same keys)."""
    p = Path(path) if path is not None else ROOT / "config.yaml"
    with p.open("r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)
    return Config(raw)


@lru_cache(maxsize=1)
def default_config() -> Config:
    """The project configuration, loaded once per process."""
    return load_config()
