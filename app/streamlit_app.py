"""Entry point of the demo app.

On a laptop:  uv run --with-requirements app/requirements.txt streamlit run app/streamlit_app.py
On the site:  the same file, started in the visitor's browser by app/site/index.html.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = str(Path(__file__).resolve().parent)
if HERE not in sys.path:  # the browser runtime does not put the folder of the entry point on the path
    sys.path.insert(0, HERE)

from spmm_app.views import frame, pages  # noqa: E402

frame.run(pages.navigation())
