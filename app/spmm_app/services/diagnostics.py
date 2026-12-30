"""The facts of the Diagnostics block (About page): where the app runs and what the engine can do there."""

from __future__ import annotations

from dataclasses import dataclass

from ..ports import Capabilities, Frozen, Manifest, SolverCheck, Stamp
from ..runtime import Build, Runtime
from .replay import Replayed

OK = "ok"
FAIL = "fail"
INFO = ""


@dataclass(frozen=True)
class Row:
    item: str
    value: str
    status: str = INFO  # OK, FAIL, or INFO for a fact that is not a check


def stamp(manifest: Manifest, build: Build) -> Stamp:
    return Stamp(
        code_version=manifest.code_version,
        commit=build.short,
        settings_hash=manifest.settings_hash,
        manifest_hash=manifest.hash,
    )


def runtime_rows(runtime: Runtime, versions: dict[str, str], build: Build) -> list[Row]:
    rows = [
        Row("Runs in", runtime.label),
        Row("Python", f"{runtime.python} ({runtime.platform})"),
        Row("App commit", f"{build.short} ({build.source})"),
    ]
    rows += [Row(name, v, FAIL if v == "not installed" else INFO) for name, v in versions.items()]
    return rows


def bundle_rows(manifest: Manifest, faults: list[str], frozen: Frozen) -> list[Row]:
    size = sum(f.bytes for f in manifest.files.values()) / 1e6
    text = f"{len(manifest.files)} files, {size:.1f} MB, manifest {manifest.hash}: "
    text += "; ".join(faults) if faults else "every file has its hash and can be read"
    same = manifest.code_version == frozen.code_version
    source = f"research code {manifest.code_version}, settings {manifest.settings_hash}"
    return [
        Row("Results bundle", text, FAIL if faults else OK),
        Row("Results produced by", source, OK if same else FAIL),
    ]


def engine_rows(caps: Capabilities) -> list[Row]:
    if caps.error is not None:
        return [Row("Research package", f"could not be loaded: {caps.error}", FAIL)]
    rows = [
        Row(
            "Code version computed here",
            f"{caps.code_version} (frozen by the study: {caps.expected_code_version})",
            OK if caps.code_matches else FAIL,
        )
    ]
    rows += [Row(c.solver, _check_text(c), OK if c.ok else FAIL) for c in caps.checks]
    return rows


def replay_rows(replayed: list[Replayed]) -> list[Row]:
    return [Row(f"{r.method}, {r.date}", _replay_text(r), OK if r.same else FAIL) for r in replayed]


def _replay_text(r: Replayed) -> str:
    gap = "same book" if r.difference == 0 else f"largest difference {r.difference:.0e} of NAV"
    seconds = "less than 0.01 s" if r.seconds < 0.01 else f"{r.seconds:.2f} s"
    return f"{gap}, {r.held} instruments held; {seconds}"


def _check_text(c: SolverCheck) -> str:
    if c.error is not None:
        return f"{c.problem}: failed ({c.error})"
    text = f"{c.problem}: value {c.found:.9f}, expected {c.expected:g}"
    if c.expected_solution:
        text += ", at (" + ", ".join(f"{v:.6f}" for v in c.solution) + ")"
    if c.seconds is not None:
        text += f"; {1000 * c.seconds:.1f} ms"
    return text


def as_dict(
    runtime: Runtime,
    versions: dict[str, str],
    build: Build,
    frozen: Frozen,
    caps: Capabilities,
    manifest: Manifest,
    faults: list[str],
    replayed: list[Replayed] | None = None,
) -> dict:
    """The same facts for a bug report and for the browser test (plain types only)."""
    return {
        "runtime": {"kind": runtime.kind, "python": runtime.python, "platform": runtime.platform},
        "build": {"commit": build.commit, "dirty": build.dirty, "source": build.source},
        "packages": dict(versions),
        "frozen": {"code_version": frozen.code_version, "frozen_at": frozen.frozen_at},
        "bundle": {
            "manifest": manifest.hash,
            "settings": manifest.settings_hash,
            "code_version": manifest.code_version,
            "files": len(manifest.files),
            "faults": list(faults),
        },
        "engine": {
            "code_version": caps.code_version,
            "code_matches": caps.code_matches,
            "can_solve": caps.can_solve,
            "error": caps.error,
            "checks": [
                {
                    "solver": c.solver,
                    "expected": c.expected,
                    "found": c.found,
                    "solution": list(c.solution),
                    "ok": c.ok,
                    "error": c.error,
                }
                for c in caps.checks
            ],
            "replay": [
                {
                    "method": r.method,
                    "date": r.date,
                    "difference": r.difference,
                    "held": r.held,
                    "seconds": r.seconds,
                    "same": r.same,
                }
                for r in replayed or []
            ],
        },
    }
