"""Build the static site: one page that starts the app in the browser, a redirect page, one archive.

    uv run python app/tools/build_site.py [--out dist] [--base /IFT6512-Projet-Final/]

The archive keeps the repository's own paths (``app/``, ``src/``, ``config.yaml``,
``data/static/``, ``results/selected.json``), so the app and the research package find their
files in the browser exactly as on a laptop. Its name carries a hash of its content, so a new
build is never mixed with an old one in a browser's cache.

Nothing is downloaded and no clock is read: two builds of the same commit give the same bytes.
Needs Python 3.11 or later and no package outside the standard library.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "app"))
from spmm_app import content  # noqa: E402  (fixed texts only: no Streamlit, no solver)
from spmm_app.bundle import MANIFEST, BundleAdapter  # noqa: E402
from spmm_app.content.zh import TEXTS as CHINESE  # noqa: E402
from spmm_app.ports import Manifest, PortError  # noqa: E402

# The browser runtime, at exact versions. stlite 1.16.0 is Streamlit 1.69.0 on Pyodide 314.0.8;
# app/requirements.txt pins the same Streamlit for a laptop, and the build refuses a mismatch.
STLITE = "1.16.0"
STLITE_STREAMLIT = "1.69.0"
# Installed in the browser besides Streamlit and its own dependencies (pandas, pyarrow, altair).
# scipy comes with clarabel. Versions are fixed by the Pyodide release that stlite pins.
REQUIREMENTS = ("highspy", "clarabel", "pyyaml")
# Two dependencies of Streamlit that this Pyodide release does not hold. Left alone, the browser
# would take the newest version of each from PyPI at every visit. Shipped with the site they are
# exact, and the app asks no host but its own and the CDN. File -> SHA-256 published on PyPI.
WHEELS = {
    "python_multipart-0.0.37-py3-none-any.whl": (
        "d5b93904aa435d764f9fe8136daf870671aeaba51655be8c1112131bfe8369cd"
    ),
    "itsdangerous-2.2.0-py3-none-any.whl": "c6242fc49e35958c8b15141343aa660db5fc54d4f13a1db01a3f5891b98700ef",
}
ENTRYPOINT = "app/streamlit_app.py"
DEFAULT_BASE = "/IFT6512-Projet-Final/"
ARCHIVE_BUDGET = 10 * 1024 * 1024  # bytes (memo 21 §5)

# What the archive holds: (repository path, suffixes kept or None for a single file, required).
SHIPPED = (
    ("app/streamlit_app.py", None, True),
    ("app/spmm_app", (".py", ".md", ".json", ".csv", ".txt"), True),
    ("app/bundle", (".parquet", ".npz", ".json", ".csv"), True),
    ("src", (".py",), True),  # exactly the files that the study's code version covers
    ("config.yaml", None, True),
    ("data/static", (".csv",), True),
    ("results/selected.json", None, True),
)
# Not in the archive, but the site is made from them too.
MADE_FROM = ("app/site", "app/.streamlit", "app/requirements.txt", "app/tools/build_site.py")
SKIPPED_PARTS = {"__pycache__", "node_modules"}


class BuildError(RuntimeError):
    pass


# ------------------------------------------------------------------------------ what is shipped
def collect(repo: Path = REPO) -> dict[str, bytes]:
    """Archive members by name (repository path with forward slashes), sorted."""
    files: dict[str, bytes] = {}
    for rel, suffixes, required in SHIPPED:
        path = repo / rel
        if not path.exists():
            if required:
                raise BuildError(f"{rel} is missing")
            continue
        if suffixes is None:
            files[rel] = path.read_bytes()
            continue
        for f in path.rglob("*"):
            parts = f.relative_to(repo).parts
            hidden = any(p.startswith(".") or p in SKIPPED_PARTS for p in parts)
            if f.is_file() and f.suffix in suffixes and not hidden:
                files["/".join(parts)] = f.read_bytes()
    return dict(sorted(files.items()))


def frozen_code_version(files: dict[str, bytes]) -> str:
    """The study's code version, computed from the files that go into the archive.

    Same recipe as ``spmm.experiments.common.code_version``: SHA-256 over the path and the bytes
    of every ``src/**/*.py`` (sorted as paths), then of ``config.yaml``; first 12 hex digits.
    A test compares the two functions.
    """
    sources = sorted(
        (n for n in files if n.startswith("src/") and n.endswith(".py")), key=lambda n: n.split("/")
    )
    h = hashlib.sha256()
    for name in [*sources, "config.yaml"]:
        h.update(name.encode())
        h.update(files[name])
    return h.hexdigest()[:12]


def checked_bundle(files: dict[str, bytes], repo: Path = REPO) -> Manifest:
    """The manifest of the results bundle, once the shipped files are exactly the ones it lists."""
    folder = "app/bundle/"
    try:
        manifest = BundleAdapter(repo / folder).manifest()
    except PortError as exc:
        raise BuildError(str(exc)) from exc
    shipped = {n[len(folder) :]: data for n, data in files.items() if n.startswith(folder)}
    shipped.pop(MANIFEST, None)
    if odd := sorted(set(shipped) ^ set(manifest.files)):
        raise BuildError(f"the results bundle and its manifest do not list the same files: {', '.join(odd)}")
    for name, entry in manifest.files.items():
        if hashlib.sha256(shipped[name]).hexdigest() != entry.sha256:
            raise BuildError(f"app/bundle/{name} is not the file that was built (its hash differs)")
    selected = json.loads(files["results/selected.json"])
    settings = {k: "inf" if v == float("inf") else v for k, v in selected["settings"].items()}
    if manifest.code_version != selected["code_version"] or dict(manifest.settings) != settings:
        raise BuildError("the results bundle was built from another code version or other settings")
    return manifest


def content_hash(files: dict[str, bytes]) -> str:
    """Hash of names and contents: the same on every machine, whatever the compression library."""
    h = hashlib.sha256()
    for name, data in files.items():
        h.update(f"{name}\0{hashlib.sha256(data).hexdigest()}\n".encode())
    return h.hexdigest()[:12]


def archive(files: dict[str, bytes]) -> bytes:
    """A zip with fixed order, dates and permissions."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for name, data in files.items():
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3  # Unix, on every machine
            info.external_attr = 0o644 << 16
            zf.writestr(info, data, compresslevel=9)
    return buffer.getvalue()


# ------------------------------------------------------------------------------ facts of the build
def git_state(repo: Path = REPO) -> dict:
    """Commit of the tree, and whether a file that the site is made from has uncommitted changes."""

    def git(*args: str) -> str:
        done = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True)
        return done.stdout.strip()

    try:
        sources = [*(rel for rel, _, _ in SHIPPED), *MADE_FROM]
        return {
            "commit": git("rev-parse", "HEAD"),
            "commit_time": git("log", "-1", "--format=%cI"),
            "dirty": bool(git("status", "--porcelain", "--", *sources)),
        }
    except (OSError, subprocess.CalledProcessError):  # not a checkout, or no git
        return {"commit": None, "commit_time": None, "dirty": None}


def wheels(repo: Path = REPO) -> dict[str, bytes]:
    """The shipped wheels, each checked against its published hash."""
    found = {}
    for name, sha256 in WHEELS.items():
        file = repo / "app" / "site" / "wheels" / name
        if not file.is_file():
            raise BuildError(f"app/site/wheels/{name} is missing")
        data = file.read_bytes()
        if hashlib.sha256(data).hexdigest() != sha256:
            raise BuildError(f"app/site/wheels/{name} does not have the published hash")
        found[name] = data
    return found


def streamlit_options(repo: Path = REPO) -> dict:
    """``app/.streamlit/config.toml`` as the flat options that the browser runtime takes. The options of
    a server and of its terminal are left out: the browser has neither."""

    def flatten(table: dict, prefix: str = ""):
        for key, value in table.items():
            if isinstance(value, dict):
                yield from flatten(value, f"{prefix}{key}.")
            else:
                yield f"{prefix}{key}", value

    with (repo / "app" / ".streamlit" / "config.toml").open("rb") as fh:
        options = dict(flatten(tomllib.load(fh)))
    return {name: value for name, value in options.items() if not name.startswith(("server.", "logger."))}


def pinned_streamlit(repo: Path = REPO) -> str:
    text = (repo / "app" / "requirements.txt").read_text(encoding="utf-8")
    found = re.search(r"^streamlit==([0-9.]+)\s*$", text, flags=re.MULTILINE)
    if not found:
        raise BuildError("app/requirements.txt must pin streamlit==<version>")
    return found.group(1)


def render(template: str, fields: dict[str, str]) -> str:
    """Fill the fields of a template and drop its note to the reader (``<!--template ... -->``)."""
    out = re.sub(r"<!--template.*?-->\n?", "", template, flags=re.DOTALL)
    for key, value in fields.items():
        out = out.replace("{{" + key + "}}", value)
    left = sorted(set(re.findall(r"\{\{[A-Z_]+\}\}", out)))
    if left:
        raise BuildError(f"template fields without a value: {', '.join(left)}")
    return out


def script_json(value) -> str:
    """JSON that is safe inside a <script> element."""
    return json.dumps(value, indent=2).replace("</", "<\\/")


# ------------------------------------------------------------------------------ the build
def build(out: Path, base: str = DEFAULT_BASE, repo: Path = REPO) -> dict:
    """Write the site into ``out`` and return the content of its ``version.json``."""
    if not (base.startswith("/") and base.endswith("/")):
        raise BuildError("the base address must start and end with '/', for example /IFT6512-Projet-Final/")
    if pinned_streamlit(repo) != STLITE_STREAMLIT:
        raise BuildError(
            f"app/requirements.txt pins Streamlit {pinned_streamlit(repo)}, "
            f"but stlite {STLITE} runs Streamlit {STLITE_STREAMLIT}"
        )

    files = collect(repo)
    frozen = json.loads(files["results/selected.json"])["code_version"]
    found = frozen_code_version(files)
    if found != frozen:
        raise BuildError(
            f"the research code has version {found}, but the study froze {frozen}: "
            "src/ or config.yaml changed"
        )

    bundle = checked_bundle(files, repo)

    state = git_state(repo)
    files["app/build_info.json"] = json.dumps(
        {"commit": state["commit"], "dirty": state["dirty"]}, sort_keys=True
    ).encode()
    files = dict(sorted(files.items()))
    blob = archive(files)
    if len(blob) > ARCHIVE_BUDGET:
        raise BuildError(
            f"the archive is {len(blob) / 1e6:.1f} MB, over the budget of {ARCHIVE_BUDGET / 1e6:.0f} MB"
        )
    name = f"app-{content_hash(files)}.zip"

    shipped_wheels = wheels(repo)
    mount = {
        "entrypoint": ENTRYPOINT,
        "requirements": [*REQUIREMENTS, *(f"./wheels/{name}" for name in shipped_wheels)],
        "archives": [{"url": f"./{name}", "format": "zip", "options": {"extractDir": "."}}],
        "streamlitConfig": streamlit_options(repo),
        "disableProgressToasts": True,  # the loading screen of the page shows the progress
    }
    site = repo / "app" / "site"
    index = render(
        (site / "index.html").read_text(encoding="utf-8"),
        {
            "TITLE": content.STUDY_TITLE,
            "TITLE_ZH": CHINESE[content.STUDY_TITLE],
            "REPOSITORY": content.REPOSITORY_URL,
            "STLITE": STLITE,
            "MOUNT": script_json(mount),
        },
    )
    not_found = render(
        (site / "404.html").read_text(encoding="utf-8"),
        {"TITLE": content.STUDY_TITLE, "DEPTH": str(len([p for p in base.split("/") if p]))},
    )
    version = {
        "base": base,
        **state,
        "code_version": found,
        "bundle": bundle.hash,
        "archive": name,
        "archive_bytes": len(blob),
        "files": len(files),
        "stlite": STLITE,
        "streamlit": STLITE_STREAMLIT,
        "requirements": list(REQUIREMENTS),
        "wheels": list(shipped_wheels),
    }

    _clear(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(index, encoding="utf-8")
    (out / "404.html").write_text(not_found, encoding="utf-8")
    (out / ".nojekyll").write_bytes(b"")  # GitHub Pages: serve the files as they are
    (out / name).write_bytes(blob)
    (out / "wheels").mkdir()
    for wheel, data in shipped_wheels.items():
        (out / "wheels" / wheel).write_bytes(data)
    (out / "version.json").write_text(json.dumps(version, indent=1) + "\n", encoding="utf-8")
    return version


def _clear(out: Path) -> None:
    """Remove a previous build, and nothing else."""
    if not out.exists():
        return
    if not out.is_dir() or (any(out.iterdir()) and not (out / "version.json").is_file()):
        raise BuildError(f"{out} exists and is not a previous build: it is left untouched")
    shutil.rmtree(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=REPO / "dist", help="folder to write (default: dist)")
    parser.add_argument(
        "--base", default=DEFAULT_BASE, help=f"address of the site on its host (default: {DEFAULT_BASE})"
    )
    args = parser.parse_args(argv)
    try:
        version = build(args.out, args.base)
    except BuildError as exc:
        print(f"build failed: {exc}", file=sys.stderr)
        return 1
    commit = (version["commit"] or "unknown")[:7] + (" with uncommitted changes" if version["dirty"] else "")
    size = f"{version['archive_bytes'] / 1e6:.2f} MB"
    print(f"site written to {args.out}")
    print(f"  archive       {version['archive']}  {size}  {version['files']} files")
    print(f"  code version  {version['code_version']}  (the frozen one)")
    print(f"  results       bundle {version['bundle']}")
    print(f"  commit        {commit}")
    print(f"  address       {version['base']}")
    print(f"  runtime       stlite {version['stlite']} (Streamlit {version['streamlit']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
