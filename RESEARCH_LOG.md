# Research log (append-only trials ledger, spec 15)

One `start` line is written before each validation backtest and one `end` line with its
score after it. Nothing is ever deleted. Tag `quick` marks smoke runs on a few weeks.

| time (UTC) | event | trial | method | parameters | code | tag | score S |
|---|---|---|---|---|---|---|---|
| 2026-12-29 03:10:06 | start | c97517be2d | B1 | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "e0-b1", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "B1", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 1402765d9147 | quick | |
| 2026-12-29 03:10:06 | end | c97517be2d | B1 | | 1402765d9147 | quick | 0.0517975 |
| 2026-12-29 03:13:26 | start | d924b55fd8 | SP | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "e2c-lam0_recourse", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "SP", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 60a15b6396ac | quick | |
| 2026-12-29 03:13:31 | end | d924b55fd8 | SP | | 60a15b6396ac | quick | -0.000227879 |
| 2026-12-29 03:13:31 | start | 8313c96128 | SP-static | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "e2c-lam0_static", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "SP-static", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 60a15b6396ac | quick | |
| 2026-12-29 03:13:38 | end | 8313c96128 | SP-static | | 60a15b6396ac | quick | -0.000274723 |
| 2026-12-29 03:13:38 | start | 32ba769feb | SP | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "e2c-lam0.05_recourse", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "SP", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 60a15b6396ac | quick | |
| 2026-12-29 03:13:43 | end | 32ba769feb | SP | | 60a15b6396ac | quick | -9.57084e-05 |
| 2026-12-29 03:13:43 | start | f33b7ec988 | SP-static | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "e2c-lam0.05_static", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "SP-static", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 60a15b6396ac | quick | |
| 2026-12-29 03:13:52 | end | f33b7ec988 | SP-static | | 60a15b6396ac | quick | -9.5117e-05 |
| 2026-12-29 03:14:05 | start | 528919f402 | B3 | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "grid-b3-5", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 5.0, "max_weeks": 26, "method": "B3", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 60a15b6396ac | quick | |
| 2026-12-29 03:14:05 | end | 528919f402 | B3 | | 60a15b6396ac | quick | 0.0070443 |
| 2026-12-29 03:14:05 | start | 8a6403d407 | B3 | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "grid-b3-10", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "B3", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 60a15b6396ac | quick | |
| 2026-12-29 03:14:05 | end | 8a6403d407 | B3 | | 60a15b6396ac | quick | 0.0248219 |
| 2026-12-29 03:14:05 | start | cd2b22cec6 | CC | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.01, "label": "grid-cc-0.01", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "CC", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 60a15b6396ac | quick | |
| 2026-12-29 03:14:32 | end | cd2b22cec6 | CC | | 60a15b6396ac | quick | -0.000193265 |
| 2026-12-29 03:17:45 | start | f519dc5fb6 | B1 | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "e4-B1", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "B1", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 3140e39728e9 | quick | |
| 2026-12-29 03:17:45 | end | f519dc5fb6 | B1 | | 3140e39728e9 | quick | 0.0517975 |
| 2026-12-29 03:17:45 | start | 048b38defd | B2 | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "e4-B2", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "B2", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 3140e39728e9 | quick | |
| 2026-12-29 03:17:45 | end | 048b38defd | B2 | | 3140e39728e9 | quick | -0.000234111 |
| 2026-12-29 03:17:45 | start | 66200aafd4 | B3 | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "e4-B3", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "B3", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 3140e39728e9 | quick | |
| 2026-12-29 03:17:45 | end | 66200aafd4 | B3 | | 3140e39728e9 | quick | 0.0248219 |
| 2026-12-29 03:17:45 | start | 12bff9fed9 | CC | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "e4-CC", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "CC", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 3140e39728e9 | quick | |
| 2026-12-29 03:18:28 | end | 12bff9fed9 | CC | | 3140e39728e9 | quick | -0.000215892 |
| 2026-12-29 03:18:28 | start | 9532754637 | SP | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "e4-SP", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "SP", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 3140e39728e9 | quick | |
| 2026-12-29 03:18:33 | end | 9532754637 | SP | | 3140e39728e9 | quick | -0.000227879 |
| 2026-12-29 03:18:33 | start | 5071fa86f3 | SP-CVaR | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "e4-SP-CVaR", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "SP-CVaR", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 3140e39728e9 | quick | |
| 2026-12-29 03:18:38 | end | 5071fa86f3 | SP-CVaR | | 3140e39728e9 | quick | -9.57084e-05 |
| 2026-12-29 03:18:38 | start | 4582d5628a | SP-MS | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "e4-SP-MS", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "SP-MS", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 3140e39728e9 | quick | |
| 2026-12-29 03:18:48 | end | 4582d5628a | SP-MS | | 3140e39728e9 | quick | -0.000157709 |
| 2026-12-29 03:39:52 | start | 2feb14a6bd | B1 | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "e0-b1", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "B1", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 0389639ebb26 | quick | |
| 2026-12-29 03:39:52 | end | 2feb14a6bd | B1 | | 0389639ebb26 | quick | 0.0510942 |
| 2026-12-29 03:40:18 | start | d6798eeb59 | SP | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "e2c-lam0_recourse", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "SP", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 0389639ebb26 | quick | |
| 2026-12-29 03:40:18 | start | 8373af0168 | SP-static | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "e2c-lam0_static", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "SP-static", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 0389639ebb26 | quick | |
| 2026-12-29 03:40:18 | start | e9d8f0d076 | SP | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "e2c-lam0.05_recourse", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "SP", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 0389639ebb26 | quick | |
| 2026-12-29 03:40:18 | start | e4631da775 | SP-static | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "e2c-lam0.05_static", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "SP-static", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 0389639ebb26 | quick | |
| 2026-12-29 03:40:24 | end | d6798eeb59 | SP | | 0389639ebb26 | quick | -0.000227987 |
| 2026-12-29 03:40:24 | end | e9d8f0d076 | SP | | 0389639ebb26 | quick | -8.71302e-05 |
| 2026-12-29 03:40:26 | end | 8373af0168 | SP-static | | 0389639ebb26 | quick | -0.000275188 |
| 2026-12-29 03:40:27 | end | e4631da775 | SP-static | | 0389639ebb26 | quick | -8.93536e-05 |
| 2026-12-29 03:40:34 | start | 9fb4efcb03 | B3 | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "grid-b3-5", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 5.0, "max_weeks": 26, "method": "B3", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 0389639ebb26 | quick | |
| 2026-12-29 03:40:34 | start | aac52e95df | B3 | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "grid-b3-10", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "B3", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 0389639ebb26 | quick | |
| 2026-12-29 03:40:34 | end | 9fb4efcb03 | B3 | | 0389639ebb26 | quick | 0.00775826 |
| 2026-12-29 03:40:34 | end | aac52e95df | B3 | | 0389639ebb26 | quick | 0.0260992 |
| 2026-12-29 03:40:34 | start | 50a5e1b013 | CC | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.01, "label": "grid-cc-0.01", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "CC", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 0389639ebb26 | quick | |
| 2026-12-29 03:40:59 | end | 50a5e1b013 | CC | | 0389639ebb26 | quick | -0.000193279 |
| 2026-12-29 03:41:47 | start | 13e750acbd | B2 | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "e4-B2", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "B2", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 0389639ebb26 | quick | |
| 2026-12-29 03:41:47 | start | 86ff3a61d3 | B1 | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "e4-B1", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "B1", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 0389639ebb26 | quick | |
| 2026-12-29 03:41:47 | start | 632b07c826 | B3 | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "e4-B3", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "B3", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 0389639ebb26 | quick | |
| 2026-12-29 03:41:47 | start | da4e8c1770 | CC | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "e4-CC", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "CC", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 0389639ebb26 | quick | |
| 2026-12-29 03:41:47 | end | 86ff3a61d3 | B1 | | 0389639ebb26 | quick | 0.0510942 |
| 2026-12-29 03:41:47 | start | 31efa941a3 | SP | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "e4-SP", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "SP", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 0389639ebb26 | quick | |
| 2026-12-29 03:41:47 | end | 13e750acbd | B2 | | 0389639ebb26 | quick | -0.000234111 |
| 2026-12-29 03:41:47 | start | 53d52445f7 | SP-CVaR | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "e4-SP-CVaR", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "SP-CVaR", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 0389639ebb26 | quick | |
| 2026-12-29 03:41:47 | end | 632b07c826 | B3 | | 0389639ebb26 | quick | 0.0260992 |
| 2026-12-29 03:41:47 | start | 7b63ce1761 | SP-MS | `{"H": 3, "b": 0.3, "beta": 0.95, "cap_from_tree": true, "cc_form": "A", "eps": 0.05, "label": "e4-SP-MS", "lam": 0.05, "lam_ms": 0.05, "lam_mv": 10.0, "max_weeks": 26, "method": "SP-MS", "n": 250, "n_chance": 250, "tau": 1260.0, "theta": 0.5, "tree_no": 1}` | 0389639ebb26 | quick | |
| 2026-12-29 03:41:52 | end | 31efa941a3 | SP | | 0389639ebb26 | quick | -0.000227987 |
| 2026-12-29 03:41:52 | end | 53d52445f7 | SP-CVaR | | 0389639ebb26 | quick | -8.71302e-05 |
| 2026-12-29 03:41:57 | end | 7b63ce1761 | SP-MS | | 0389639ebb26 | quick | -0.000102697 |
| 2026-12-29 03:42:25 | end | da4e8c1770 | CC | | 0389639ebb26 | quick | -0.000214478 |
