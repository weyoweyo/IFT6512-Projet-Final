"""The built site: what it holds, that it is reproducible, and that its archive works alone."""

from __future__ import annotations

import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import threading
import urllib.error
import urllib.request
import zipfile
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

import build_site
import serve_site

REPO = Path(__file__).resolve().parents[2]
SELECTED = json.loads((REPO / "results" / "selected.json").read_text(encoding="utf-8"))
ALLOWED = ("app/", "src/spmm/", "config.yaml", "data/static/", "results/selected.json")


def members(out: Path, version: dict) -> dict[str, bytes]:
    with zipfile.ZipFile(out / version["archive"]) as zf:
        return {name: zf.read(name) for name in zf.namelist()}


def tree(folder: Path) -> dict[str, str]:
    return {
        str(f.relative_to(folder)): hashlib.sha256(f.read_bytes()).hexdigest()
        for f in sorted(folder.rglob("*"))
        if f.is_file()
    }


# ------------------------------------------------------------------------------ content
def test_the_site_holds_its_five_parts(site) -> None:
    out, version = site
    names = set(tree(out))
    assert names == {
        "index.html",
        "404.html",
        ".nojekyll",
        "version.json",
        version["archive"],
        *(f"wheels/{name}" for name in build_site.WHEELS),
    }
    assert re.fullmatch(r"app-[0-9a-f]{12}\.zip", version["archive"])
    assert json.loads((out / "version.json").read_text(encoding="utf-8")) == version
    assert version["code_version"] == SELECTED["code_version"]
    assert version["archive_bytes"] == (out / version["archive"]).stat().st_size <= build_site.ARCHIVE_BUDGET


def test_two_builds_give_the_same_bytes(site, tmp_path: Path) -> None:
    out, _ = site
    build_site.build(tmp_path / "again")
    assert tree(tmp_path / "again") == tree(out)


def test_the_page_starts_the_runtime_at_exact_versions(site) -> None:
    out, version = site
    html = (out / "index.html").read_text(encoding="utf-8")
    cdn = f"https://cdn.jsdelivr.net/npm/@stlite/browser@{build_site.STLITE}/build/"
    assert f'href="{cdn}stlite.css"' in html and f'import("{cdn}stlite.js")' in html
    assert f'"url": "./{version["archive"]}"' in html
    assert '"entrypoint": "app/streamlit_app.py"' in html
    assert '"browser.gatherUsageStats": false' in html  # no usage statistics are sent
    assert "{{" not in html and '"server.' not in html  # no option of a server
    # every outside address is the pinned CDN or the link to the repository, and none floats
    outside = set(re.findall(r"https?://[^\s\"'<>)]+", html)) - {
        "http://www.w3.org/2000/svg"
    }  # a name, not a request
    # the name that stlite puts in place of a server: the page answers it itself, nothing is sent
    assert 'address.startsWith("https://stlite.invalid/") ? Promise.resolve(' in html
    outside.remove("https://stlite.invalid/")
    assert all(u.startswith((cdn, "https://github.com/")) for u in outside), outside
    assert "@latest" not in html
    assert re.search(r'^\s*"\./wheels/[^"]+\.whl",?$', html, flags=re.MULTILINE)


def test_the_redirect_page_knows_the_depth_of_the_base(site, tmp_path: Path) -> None:
    out, _ = site
    assert "var depth = 1;" in (out / "404.html").read_text(encoding="utf-8")
    build_site.build(tmp_path / "root", base="/")
    assert "var depth = 0;" in (tmp_path / "root" / "404.html").read_text(encoding="utf-8")


def test_the_archive_holds_the_app_and_the_frozen_package_only(site) -> None:
    out, version = site
    files = members(out, version)
    assert list(files) == sorted(files)
    assert all(name.startswith(ALLOWED) for name in files), [n for n in files if not n.startswith(ALLOWED)]
    assert not [n for n in files if "__pycache__" in n or "/." in n or n.startswith(".")]
    assert not [n for n in files if n.startswith(("app/tests/", "app/tools/", "app/site/"))]
    sources = sorted(p.relative_to(REPO).as_posix() for p in (REPO / "src").rglob("*.py"))
    assert sorted(n for n in files if n.startswith("src/")) == sources
    for name in ("app/streamlit_app.py", "config.yaml", "results/selected.json", "data/static/futures.csv"):
        assert files[name] == (REPO / name).read_bytes()
    assert json.loads(files["app/build_info.json"])["commit"] == version["commit"]


def test_the_archive_alone_runs_the_frozen_code(site, tmp_path: Path) -> None:
    """What the browser does, on this Python: unpack, start from the archive's own files, check."""
    out, version = site
    with zipfile.ZipFile(out / version["archive"]) as zf:
        zf.extractall(tmp_path)
    code = (
        "import json, sys\n"
        "sys.path.insert(0, 'app')\n"
        "from spmm_app import runtime\n"
        "from spmm_app.engine import EngineAdapter\n"
        "caps, build = EngineAdapter().capabilities(), runtime.build()\n"
        "import spmm\n"
        "facts = {'code': caps.code_version, 'can_solve': caps.can_solve, 'error': caps.error}\n"
        "facts.update({'from': spmm.__file__, 'commit': build.commit, 'source': build.source})\n"
        "print(json.dumps(facts))\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", code], cwd=tmp_path, capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stderr
    facts = json.loads(done.stdout.strip().splitlines()[-1])
    assert (
        Path(facts["from"]).resolve().is_relative_to(tmp_path.resolve())
    )  # the archive's copy, not the repository's
    assert facts["code"] == SELECTED["code_version"] and facts["can_solve"] and facts["error"] is None
    assert facts["commit"] == version["commit"] and facts["source"] == "site build"


# ------------------------------------------------------------------------------ guards of the build
def copy_of_the_shipped_tree(target: Path) -> Path:
    for rel, _, required in build_site.SHIPPED:
        source = REPO / rel
        if not source.exists():
            assert not required
            continue
        (target / rel).parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(
                source, target / rel, ignore=shutil.ignore_patterns("__pycache__", "node_modules")
            )
        else:
            shutil.copy2(source, target / rel)
    for extra in ("app/site", "app/.streamlit", "app/requirements.txt"):
        source = REPO / extra
        if source.is_dir():
            shutil.copytree(source, target / extra)
        else:
            shutil.copy2(source, target / extra)
    return target


def test_a_changed_research_file_stops_the_build(tmp_path: Path) -> None:
    repo = copy_of_the_shipped_tree(tmp_path / "repo")
    assert build_site.build(tmp_path / "ok", repo=repo)["code_version"] == SELECTED["code_version"]
    with (repo / "src" / "spmm" / "costs.py").open("a", encoding="utf-8") as fh:
        fh.write("\n# one more line\n")
    with pytest.raises(build_site.BuildError, match="the study froze"):
        build_site.build(tmp_path / "changed", repo=repo)
    assert not (tmp_path / "changed").exists()


def test_a_change_of_any_source_of_the_site_is_told(tmp_path: Path) -> None:
    def git(*args: str) -> None:
        name = ("-c", "user.name=t", "-c", "user.email=t", "-c", "commit.gpgsign=false")
        subprocess.run(["git", *name, *args], cwd=repo, check=True, capture_output=True)

    repo = copy_of_the_shipped_tree(tmp_path / "repo")
    if not (tmp_path / ".git").exists():
        assert build_site.git_state(repo)["dirty"] is None  # not a checkout: nobody can say
    git("init", "-q")
    git("add", "-A")
    git("commit", "-q", "-m", "all")
    assert build_site.git_state(repo)["dirty"] is False
    for changed in ("app/site/index.html", "app/.streamlit/config.toml", "app/streamlit_app.py"):
        file = repo / changed
        before = file.read_bytes()
        file.write_bytes(before + b"\n")
        assert build_site.git_state(repo)["dirty"] is True, changed
        file.write_bytes(before)
    assert build_site.git_state(repo)["dirty"] is False


def test_the_local_server_is_for_this_machine_only() -> None:
    import tomllib

    options = tomllib.loads((REPO / "app" / ".streamlit" / "config.toml").read_text(encoding="utf-8"))
    assert options["server"]["address"] == "localhost"
    assert options["logger"]["hideWelcomeMessage"]  # no offer of Streamlit to write into the project
    assert {name.split(".")[0] for name in build_site.streamlit_options()} == {"browser", "client", "theme"}


def test_a_changed_wheel_stops_the_build(tmp_path: Path) -> None:
    repo = copy_of_the_shipped_tree(tmp_path / "repo")
    wheel = repo / "app" / "site" / "wheels" / next(iter(build_site.WHEELS))
    wheel.write_bytes(wheel.read_bytes() + b"x")
    with pytest.raises(build_site.BuildError, match="published hash"):
        build_site.build(tmp_path / "out", repo=repo)


@pytest.mark.parametrize(
    ("damage", "message"),
    [
        (lambda b: (b / "runs.parquet").write_bytes((b / "years.parquet").read_bytes()), "hash differs"),
        (lambda b: (b / "sharpe.parquet").unlink(), "do not list the same files"),
        (lambda b: (b / "extra.csv").write_text("a\n1\n"), "do not list the same files"),
        (lambda b: (b / "manifest.json").unlink(), "manifest of the results bundle"),
        (lambda b: change_manifest(b, code_version="0" * 12), "another code version"),
        (lambda b: change_manifest(b, settings={"lam": 0.1}), "other settings"),
    ],
    ids=["swapped", "missing", "extra", "no manifest", "other code", "other settings"],
)
def test_a_damaged_bundle_stops_the_build(tmp_path: Path, damage, message: str) -> None:
    repo = copy_of_the_shipped_tree(tmp_path / "repo")
    damage(repo / "app" / "bundle")
    with pytest.raises(build_site.BuildError, match=message):
        build_site.build(tmp_path / "out", repo=repo)


def change_manifest(bundle: Path, **fields) -> None:
    file = bundle / "manifest.json"
    file.write_text(json.dumps(json.loads(file.read_text(encoding="utf-8")) | fields), encoding="utf-8")


def test_another_streamlit_than_the_browser_one_stops_the_build(tmp_path: Path) -> None:
    repo = copy_of_the_shipped_tree(tmp_path / "repo")
    (repo / "app" / "requirements.txt").write_text("streamlit==1.68.0\n", encoding="utf-8")
    with pytest.raises(build_site.BuildError, match="stlite"):
        build_site.build(tmp_path / "out", repo=repo)


def test_the_archive_budget_is_enforced(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(build_site, "ARCHIVE_BUDGET", 1000)
    with pytest.raises(build_site.BuildError, match="budget"):
        build_site.build(tmp_path / "out")


@pytest.mark.parametrize("base", ["IFT6512-Projet-Final/", "/IFT6512-Projet-Final", ""])
def test_a_base_address_must_be_a_folder(tmp_path: Path, base: str) -> None:
    with pytest.raises(build_site.BuildError, match="base address"):
        build_site.build(tmp_path / "out", base=base)


def test_a_folder_that_is_not_a_build_is_never_replaced(tmp_path: Path) -> None:
    precious = tmp_path / "notes"
    precious.mkdir()
    (precious / "keep.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(build_site.BuildError, match="not a previous build"):
        build_site.build(precious)
    assert (precious / "keep.txt").read_text(encoding="utf-8") == "keep"


def test_a_template_field_without_a_value_stops_the_build() -> None:
    with pytest.raises(build_site.BuildError, match="OTHER"):
        build_site.render("{{ONE}} {{OTHER}}", {"ONE": "1"})


def test_text_put_in_a_script_cannot_close_it() -> None:
    assert "</script>" not in build_site.script_json({"a": "</script><script>alert(1)"})


def test_the_archive_is_a_plain_reproducible_zip() -> None:
    blob = build_site.archive({"b.txt": b"2", "a/x.txt": b"1" * 500})
    assert blob == build_site.archive({"b.txt": b"2", "a/x.txt": b"1" * 500})
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        assert zf.testzip() is None
        assert {i.date_time for i in zf.infolist()} == {(1980, 1, 1, 0, 0, 0)}
        assert {i.external_attr >> 16 for i in zf.infolist()} == {0o644}


# ------------------------------------------------------------------------------ the stand-in server
@pytest.fixture()
def served(site):
    out, version = site
    server = ThreadingHTTPServer(("127.0.0.1", 0), serve_site.handler(out, version["base"], verbose=False))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}", version
    server.shutdown()
    server.server_close()


def get(url: str, method: str = "GET") -> tuple[int, bytes, str]:
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None

    opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(urllib.request.Request(url, method=method), timeout=10) as answer:
            return answer.status, answer.read(), answer.headers.get("Location", "")
    except urllib.error.HTTPError as answer:
        return answer.code, answer.read(), answer.headers.get("Location", "")


def test_the_stand_in_server_answers_like_a_static_host(served) -> None:
    host, version = served
    base = version["base"]
    index = get(host + base)
    assert index[0] == 200 and b'id="boot"' in index[1]
    assert get(host + base + "index.html")[1] == index[1]
    assert get(host + base + version["archive"])[0] == 200
    assert get(host + base + "version.json", method="HEAD")[:2] == (200, b"")
    assert get(host + base.rstrip("/")) == (301, b"", base)
    # a page address has no file: the redirect page comes back with status 404
    missing = get(host + base + "about?period=test")
    assert missing[0] == 404 and b"var depth = 1;" in missing[1]
    # outside the base, or above the folder: nothing
    assert get(host + "/elsewhere")[0] == 404
    assert get(host + base + "../../../etc/passwd")[0] == 404
    assert b"root:" not in get(host + base + "%2e%2e/%2e%2e/%2e%2e/etc/passwd")[1]
