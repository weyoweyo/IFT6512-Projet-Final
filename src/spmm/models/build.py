"""A small sparse-model builder with named blocks of variables and rows.

Each model file writes its program block by block, in the order of the equations of
its memo, so that every row of the code can be pointed to in the report:

>>> lp = ModelBuilder()
>>> x = lp.add_vars("x", 2, lb=0.0, cost=[-1.0, -1.0])
>>> r = lp.add_rows("budget", 1, hi=1.0)
>>> lp.add_block(r, x, [[1.0, 1.0]])
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import scipy.sparse as sp

INF = np.inf


@dataclass
class Model:
    """A linear (or mixed-integer) program: min c'x + offset s.t. rl <= Ax <= ru, cl <= x <= cu."""

    c: np.ndarray
    A: sp.csc_matrix
    rl: np.ndarray
    ru: np.ndarray
    cl: np.ndarray
    cu: np.ndarray
    integer: np.ndarray
    offset: float = 0.0
    var_blocks: dict[str, np.ndarray] = field(default_factory=dict)
    row_blocks: dict[str, np.ndarray] = field(default_factory=dict)

    @property
    def shape(self) -> tuple[int, int]:
        return self.A.shape

    def fix(self, block: str, values: np.ndarray) -> Model:
        """Copy with the variables of a block fixed to ``values``."""
        cl, cu = self.cl.copy(), self.cu.copy()
        ix = self.var_blocks[block]
        cl[ix] = values
        cu[ix] = values
        return Model(
            self.c,
            self.A,
            self.rl,
            self.ru,
            cl,
            cu,
            self.integer,
            self.offset,
            self.var_blocks,
            self.row_blocks,
        )


class ModelBuilder:
    def __init__(self) -> None:
        self._n = 0
        self._m = 0
        self._c: list[np.ndarray] = []
        self._cl: list[np.ndarray] = []
        self._cu: list[np.ndarray] = []
        self._int: list[np.ndarray] = []
        self._rl: list[np.ndarray] = []
        self._ru: list[np.ndarray] = []
        self._ri: list[np.ndarray] = []
        self._ci: list[np.ndarray] = []
        self._v: list[np.ndarray] = []
        self.offset = 0.0
        self.var_blocks: dict[str, np.ndarray] = {}
        self.row_blocks: dict[str, np.ndarray] = {}

    @property
    def n_rows(self) -> int:
        return self._m

    @property
    def n_vars(self) -> int:
        return self._n

    @staticmethod
    def _vec(v, n: int) -> np.ndarray:
        a = np.asarray(v, float)
        return np.full(n, float(a)) if a.ndim == 0 else a.astype(float).reshape(n)

    def add_vars(self, name: str, n: int, lb=0.0, ub=INF, cost=0.0, integer: bool = False) -> np.ndarray:
        ix = np.arange(self._n, self._n + n)
        self._n += n
        self._c.append(self._vec(cost, n))
        self._cl.append(self._vec(lb, n))
        self._cu.append(self._vec(ub, n))
        self._int.append(np.full(n, integer))
        self.var_blocks[name] = ix
        return ix

    def add_rows(self, name: str, m: int, lo=-INF, hi=INF) -> np.ndarray:
        ix = np.arange(self._m, self._m + m)
        self._m += m
        self._rl.append(self._vec(lo, m))
        self._ru.append(self._vec(hi, m))
        self.row_blocks[name] = ix
        return ix

    def add_block(self, rows: np.ndarray, cols: np.ndarray, M) -> None:
        """Coefficients M (len(rows) x len(cols), dense or sparse) in the given rows and columns."""
        S = sp.coo_matrix(M) if not sp.issparse(M) else M.tocoo()
        keep = S.data != 0
        self._ri.append(np.asarray(rows)[S.row[keep]])
        self._ci.append(np.asarray(cols)[S.col[keep]])
        self._v.append(S.data[keep].astype(float))

    def add_diag(self, rows: np.ndarray, cols: np.ndarray, d) -> None:
        d = self._vec(d, len(rows))
        keep = d != 0
        self._ri.append(np.asarray(rows)[keep])
        self._ci.append(np.asarray(cols)[keep])
        self._v.append(d[keep])

    def add_entries(self, rows: np.ndarray, cols: np.ndarray, vals) -> None:
        """Triplets (row, col, value) with equal-length arrays."""
        vals = np.asarray(vals, float)
        keep = vals != 0
        self._ri.append(np.asarray(rows)[keep])
        self._ci.append(np.asarray(cols)[keep])
        self._v.append(vals[keep])

    def set_cost(self, cols: np.ndarray, cost) -> None:
        c = np.concatenate(self._c)
        c[cols] = cost
        self._c = [c]

    def build(self) -> Model:
        cat = lambda xs: np.concatenate(xs) if xs else np.zeros(0)
        ri, ci, v = cat(self._ri).astype(np.int64), cat(self._ci).astype(np.int64), cat(self._v)
        A = sp.csc_matrix((v, (ri, ci)), shape=(self._m, self._n))
        A.sum_duplicates()
        return Model(
            cat(self._c),
            A,
            cat(self._rl),
            cat(self._ru),
            cat(self._cl),
            cat(self._cu),
            cat(self._int).astype(bool),
            self.offset,
            dict(self.var_blocks),
            dict(self.row_blocks),
        )
