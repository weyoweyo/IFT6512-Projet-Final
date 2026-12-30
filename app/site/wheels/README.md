# Wheels shipped with the site

Streamlit needs these two pure-Python packages, and the Pyodide release behind the site does
not hold them. Left alone, the browser would fetch the newest version of each from PyPI at
every visit. Shipped with the site, they are exact, and the app asks no host but its own and
the package CDN. `app/tools/build_site.py` checks each file against the hash below.

| File | Licence | SHA-256 (as published on PyPI) |
|---|---|---|
| `python_multipart-0.0.37-py3-none-any.whl` | Apache-2.0 | `d5b93904aa435d764f9fe8136daf870671aeaba51655be8c1112131bfe8369cd` |
| `itsdangerous-2.2.0-py3-none-any.whl` | BSD-3-Clause | `c6242fc49e35958c8b15141343aa660db5fc54d4f13a1db01a3f5891b98700ef` |

The files are unchanged copies from PyPI (downloaded 2026-12-29); each holds its licence text.
To update one: download the new wheel, replace the file, and change its name and hash here and
in `build_site.py`.
