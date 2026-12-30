"""Adapter 1: the results bundle ``app/bundle``, a derived copy of the study's saved results.

The one module that knows the files of the bundle. Each file is compared with its hash in
``manifest.json`` before it is parsed, so a page shows the numbers that were built or a named
error, never something in between. It reads; ``app/tools/build_bundle.py`` writes.
"""

from __future__ import annotations

import hashlib
import io
import json
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

from . import paths
from .ports import BundleFile, Manifest, PortError

SCHEMA = 2  # raised when a file, a column or a meaning changes
MANIFEST = "manifest.json"
TABLES = (".parquet", ".csv")


def short_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:12]


def canonical(value: object) -> bytes:
    """JSON with sorted keys and no spaces: the same bytes for the same content."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


class BundleAdapter:
    """Implements :class:`spmm_app.ports.Results`."""

    def __init__(self, root: Path = paths.BUNDLE) -> None:
        self._root = root
        self._manifest: Manifest | None = None
        self._cache: dict[str, object] = {}

    def manifest(self) -> Manifest:
        if self._manifest is None:
            try:
                raw = (self._root / MANIFEST).read_bytes()
                data = json.loads(raw)
                if data["schema"] != SCHEMA:
                    raise PortError(
                        f"the results bundle has schema {data['schema']}, and this app reads schema {SCHEMA}"
                    )
                files = {name: _file(entry) for name, entry in data["files"].items()}
                self._manifest = Manifest(
                    schema=data["schema"],
                    code_version=data["code_version"],
                    settings=MappingProxyType(data["settings"]),
                    settings_hash=short_hash(canonical(data["settings"])),
                    hash=short_hash(raw),
                    files=MappingProxyType(files),
                )
            except (OSError, ValueError, KeyError, TypeError) as exc:
                raise PortError(
                    f"the manifest of the results bundle cannot be read ({type(exc).__name__})"
                ) from exc
        return self._manifest

    def table(self, name: str):
        """The table, as a copy: a page may change what it gets without changing the next page's."""
        file = self._named(name, TABLES)
        return self._parsed(file, _table).copy()

    def arrays(self, name: str) -> Mapping:
        return self._parsed(self._named(name, (".npz",)), _arrays)

    def facts(self, name: str) -> dict:
        return json.loads(self._checked(self._named(name, (".json",))))

    def faults(self) -> list[str]:
        found = []
        for file in self.manifest().files:
            try:
                if file.endswith(TABLES):
                    self._parsed(file, _table)
                elif file.endswith(".npz"):
                    self._parsed(file, _arrays)
                else:
                    json.loads(self._checked(file))
            except PortError as exc:
                found.append(str(exc))
        return found

    # ------------------------------------------------------------------ one file
    def _named(self, name: str, suffixes: tuple[str, ...]) -> str:
        for suffix in suffixes:
            if name + suffix in self.manifest().files:
                return name + suffix
        raise PortError(f"the results bundle has no file {name} ({' or '.join(suffixes)})")

    def _checked(self, file: str) -> bytes:
        """The bytes of a file whose hash is the one of the manifest."""
        entry = self.manifest().files[file]
        try:
            data = (self._root / file).read_bytes()
        except OSError as exc:
            raise PortError(f"{file} of the results bundle is missing") from exc
        if hashlib.sha256(data).hexdigest() != entry.sha256:
            raise PortError(f"{file} of the results bundle is not the file that was built (its hash differs)")
        return data

    def _parsed(self, file: str, parse):
        if file not in self._cache:
            data = self._checked(file)
            try:
                value = parse(file, data)
            except Exception as exc:  # whatever the reader of the format raises
                raise PortError(
                    f"{file} of the results bundle cannot be read here ({type(exc).__name__})"
                ) from exc
            entry = self.manifest().files[file]
            if entry.rows is not None and (len(value), tuple(value.columns)) != (entry.rows, entry.columns):
                raise PortError(f"{file} of the results bundle does not have the rows and columns it should")
            self._cache[file] = value
        return self._cache[file]


def _file(entry: dict) -> BundleFile:
    return BundleFile(
        sha256=entry["sha256"],
        bytes=entry["bytes"],
        rows=entry["rows"],
        columns=tuple(entry["columns"]),
        recomputable=entry["recomputable"],
        sources=tuple(entry["sources"]),
    )


def _table(file: str, data: bytes):
    import pandas as pd

    if file.endswith(".csv"):
        return pd.read_csv(io.BytesIO(data))
    return pd.read_parquet(io.BytesIO(data))


def _arrays(file: str, data: bytes) -> Mapping:
    import numpy as np

    with np.load(io.BytesIO(data), allow_pickle=False) as z:
        out = {name: z[name] for name in z.files}
    for array in out.values():
        array.setflags(write=False)
    return MappingProxyType(out)
