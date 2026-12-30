"""Workflow: from the download of the data to the report, and to this site."""

from __future__ import annotations

import streamlit as st

from ...content import REPOSITORY_URL
from ...content.cards.card import Code
from ...content.language import known, t
from ...services import quoted
from . import parts

QUESTION = """
*What happens between a file of prices and a table of the report, and how can someone else repeat it?*
"""
STAGES = (
    (
        "1. Data",
        "Download, check, repair the futures, build one table of daily returns. The test years are locked.",
    ),
    ("2. Signals", "Volatility, correlations, scores of the five sleeves, IC, forecast α."),
    ("3. Scenarios", "Rescaled past weeks, weights by VIX, center moved to α, sample."),
    ("4. Decision", "One of the seven methods turns this into a target book, inside the 24 limits."),
    ("5. Backtest", "Trade one day later, pay all costs, keep the accounts every day."),
    ("6. Evaluation", "Measures, comparisons, checks of luck. The settings are chosen on validation only."),
    (
        "7. Test and report",
        "Freeze, open the test years once, build tables and figures from the saved results.",
    ),
)
STAGES_READ = """
Steps 2 to 5 are repeated for each week, and each step uses only data known on the decision day. A method is
one interchangeable piece of step 4: the seven of them receive the same object and return a book. A new method
can be added without touching the rest.
"""
EXPERIMENTS = (
    ("E0", "How should past weeks be weighted?", "$b$, $\\tau$", "10_e0.py"),
    ("E2a", "How many scenarios are enough?", "$N$", "11_e2a.py"),
    ("E1", "Which form of the chance constraint, exact or approximate?", "form of CC", "12_e1.py"),
    ("E2c", "What weight for the CVaR?", "$\\lambda$", "13_e2c.py"),
    ("E2b, E2d", "What are scenarios worth (VSS, EVPI)? And for a larger fund?", "", "14_e2b_e2d.py"),
    ("Grids", "Settings of B3 and CC.", "$\\lambda_{mv}$, $\\varepsilon$", "15_grids.py"),
    ("E3b", "How many weeks should the tree see?", "$H$, $\\lambda_{ms}$", "20_e3b.py"),
    (
        "E3a, E3c",
        "Which algorithm solves the tree? Does a new tree give the same decision?",
        "",
        "21_e3a_e3c.py",
    ),
    ("E4", "The seven methods on validation.", "", "40_e4.py"),
    ("Freeze", "Settings and code are fixed.", "", "30_select.py"),
    ("E4, test", "The seven methods on 2020–2026, once.", "", "40_e4.py"),
    (
        "Checks",
        "Four other random draws; the algorithms without CVaR and with the published rule.",
        "",
        "22, 23, 24",
    ),
    ("Report", "Tables, figures and quoted numbers from the saved files.", "", "90 to 93"),
)
REPEAT = """
The [repository](«repository») holds the code, the settings, the tables and the figures. It does not hold
the market data: their terms do not allow publishing them, so the notebook downloads them.

```bash
git clone «repository».git
cd IFT6512-Projet-Final
uv sync
uv run python -m ipykernel install --user --name spmm --display-name "Python 3.12 (spmm)"
uv run jupyter lab notebooks/run_project.ipynb
```

The notebook has a *quick* mode (about 4 minutes: does everything run?) and a *full* mode (about 2 hours:
every experiment, every setting chosen again). Each run writes to its own folder, so the submitted results are
never overwritten. A full run repeated on the same machine gave the same numbers, computing times apart.
"""
QUALITY = """
- **116 automatic tests** check the formulas on cases that can be computed by hand: the farmer problem, a CVaR
  of five numbers, a day of accounting.
- **Fixed seeds.** Each random draw has a seed made from the date, the experiment and the number of the draw.
- **A fingerprint of the code** is saved with the settings. The test refuses to start if one character has
  changed.
"""
SITE = """
This app adds nothing to the results. A script reads the saved files of the study and writes a small
**bundle**: tables of results, the inputs of 24 decisions, and a list of fingerprints. The pages compute every
number they show from it. The app opens a page only if the fingerprints match, and its tests compare the
bundle with the tables of the report. The About page shows the version that is running, and can solve seven
saved decisions again on the spot.
"""


def render() -> None:
    results = parts.wiring.results()
    page = parts.page("Workflow", QUESTION, quoted.selection(results) | {"repository": REPOSITORY_URL})
    st.subheader(t("From data to decision to report"))
    for row in (STAGES[:4], STAGES[4:]):
        parts.moments(row)
    page.say(STAGES_READ)

    st.subheader(t("The experiments, in the order in which they ran"))
    rows = [
        (
            f"**{known(code)}**",
            t(question) + (t(" *Chooses* {chooses}.", chooses=chooses) if chooses else ""),
            f"`{known(script)}`",
        )
        for code, question, chooses, script in EXPERIMENTS
    ]
    parts.table(("Code", "Question", "Script"), rows)

    st.subheader(t("Repeating the study"))
    page.say(REPEAT)
    st.subheader(t("What protects the results from mistakes"))
    page.say(QUALITY)
    st.subheader(t("From the study to this app"))
    page.say(SITE)
    parts.code(
        (
            Code("what a method receives, and what it returns", "src/spmm/methods.py", "WeekContext"),
            Code("the engine that prepares a week", "src/spmm/methods.py", "Engine"),
            Code("the log of the trials", "src/spmm/experiments/common.py", "open_trial"),
        )
    )
