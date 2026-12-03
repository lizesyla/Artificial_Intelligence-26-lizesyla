#!/usr/bin/env python3
"""
Killer Sudoku - Constraint Programming (CSP)
============================================

Course : Artificial Intelligence - Assignment 2, Part 3
Rules  : https://sudoku.com/killer

Killer Sudoku: a 9x9 grid with no given digits.  The grid is divided into
CAGES (dashed groups of cells); every cage shows a sum.  Fill in 1..9 so that
    * every row, column and 3x3 box contains each digit once,
    * the digits of a cage add up to its sum,
    * a digit does not repeat inside a cage.

CSP model
---------
VARIABLES   : the 81 cells.
DOMAINS     : {1..9}, kept as 9-bit masks.
CONSTRAINTS : AllDifferent on the 27 units (rows, columns, boxes) -
              as binary constraints cell != peer (every cell has 20 peers);
              for every cage: AllDifferent + Sum.  The cage constraint is
              handled as one n-ary constraint through its valid digit
              COMBINATIONS (e.g. sum 10 in 3 cells -> {1,2,7} {1,3,6} {1,4,5} {2,3,5}).

Solvers (all complete: they find the solution or prove there is none)
----------------------------------------------------------------------
    bt      backtracking, cells in fixed order, consistency check only
    fc      + forward checking (remove the value from the peers and the cage)
    mrv     + MRV: choose the cell with the smallest domain (ties: degree)
    mac     + MAC: after every assignment, AC-3 on the != constraints and
              generalised arc consistency (GAC) on every cage; MRV ordering
    mac_lcv + LCV value ordering (least constraining value first)

Usage (run inside the killer_sudoku/ folder)
--------------------------------------------
    python killer_sudoku.py puzzles/medium_1.txt               # solve with MAC
    python killer_sudoku.py puzzles/hard_2.txt --method fc
    python killer_sudoku.py puzzles/expert_1.txt --all-methods
    python killer_sudoku.py --generate hard --seed 4           # new puzzle with a unique solution
    python killer_sudoku.py --generate easy --seed 1 --write puzzles/my.txt
    python killer_sudoku.py --experiment --save                # tables of report.md
    python killer_sudoku.py --test
"""

from __future__ import annotations

import argparse
import csv
import io
import itertools
import os
import random
import sys
import time
import unittest
from contextlib import redirect_stdout
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Sequence, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS_DIR = os.path.join(HERE, "results")
PUZZLE_DIR = os.path.join(HERE, "puzzles")

FOUND, NO_SOLUTION, LIMIT_REACHED = "FOUND", "NO_SOLUTION", "LIMIT_REACHED"
ALL = 0x1FF                                        # digits 1..9 -> bits 0..8
POP = [bin(m).count("1") for m in range(512)]
DIGITS = [[d + 1 for d in range(9) if m >> d & 1] for m in range(512)]
BIT = [0] + [1 << (d - 1) for d in range(1, 10)]   # BIT[d] = mask of digit d
VALUE = {1 << d: d + 1 for d in range(9)}          # single-bit mask -> digit

ROWS = [[r * 9 + c for c in range(9)] for r in range(9)]
COLS = [[r * 9 + c for r in range(9)] for c in range(9)]
BOXES = [[(br * 3 + r) * 9 + bc * 3 + c for r in range(3) for c in range(3)]
         for br in range(3) for bc in range(3)]
UNITS = ROWS + COLS + BOXES
PEERS = [sorted({p for u in UNITS if i in u for p in u} - {i}) for i in range(81)]

CAGE_IDS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"


def cell_name(i: int) -> str:
    return f"r{i // 9 + 1}c{i % 9 + 1}"


# --------------------------------------------------------------------------
# Puzzle
# --------------------------------------------------------------------------
@dataclass
class Cage:
    total: int
    cells: List[int]


@dataclass
class Puzzle:
    cages: List[Cage]
    name: str = "puzzle"
    level: str = ""

    def __post_init__(self):
        self.cage_of = [-1] * 81
        for k, cage in enumerate(self.cages):
            for i in cage.cells:
                self.cage_of[i] = k
        # valid digit combinations of every cage (bit masks)
        self.combos = [cage_combinations(c.total, len(c.cells)) for c in self.cages]


def cage_combinations(total: int, size: int) -> List[int]:
    out = []
    for comb in itertools.combinations(range(1, 10), size):
        if sum(comb) == total:
            m = 0
            for d in comb:
                m |= BIT[d]
            out.append(m)
    return out


def validate_puzzle(p: Puzzle) -> List[str]:
    errors = []
    seen = [0] * 81
    for k, cage in enumerate(p.cages):
        for i in cage.cells:
            seen[i] += 1
        if not cage.cells:
            errors.append(f"cage {k + 1} is empty")
            continue
        if not p.combos[k]:
            errors.append(f"cage {k + 1}: sum {cage.total} is impossible with {len(cage.cells)} different digits")
        if not _connected(cage.cells):
            errors.append(f"cage {k + 1} is not connected")
    for i in range(81):
        if seen[i] != 1:
            errors.append(f"{cell_name(i)} is in {seen[i]} cages")
    if sum(c.total for c in p.cages) != 405 and not errors:
        errors.append(f"cage sums add up to {sum(c.total for c in p.cages)}, not 405 (= 9 x 45)")
    return errors


def _connected(cells: Sequence[int]) -> bool:
    cells = set(cells)
    start = next(iter(cells))
    seen, stack = {start}, [start]
    while stack:
        i = stack.pop()
        r, c = divmod(i, 9)
        for rr, cc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
            j = rr * 9 + cc
            if 0 <= rr < 9 and 0 <= cc < 9 and j in cells and j not in seen:
                seen.add(j)
                stack.append(j)
    return seen == cells


def parse_puzzle(text: str, name: str = "puzzle") -> Puzzle:
    """Format:
        # comments
        level: hard               (optional)
        9 lines of cage ids (one character per cell, spaces ignored)
        one line per cage:  <id> <sum>"""
    level = ""
    grid_lines, sums = [], {}
    for raw in text.splitlines():
        line = raw.split("#")[0].strip()
        if not line:
            continue
        if line.lower().startswith("level:"):
            level = line.split(":", 1)[1].strip()
            continue
        compact = line.replace(" ", "")
        if len(grid_lines) < 9:
            if len(compact) != 9:
                raise ValueError(f"grid line {len(grid_lines) + 1} has {len(compact)} cells, not 9")
            grid_lines.append(compact)
        else:
            parts = line.split()
            if len(parts) != 2 or not parts[1].isdigit():
                raise ValueError(f"bad cage line '{line}' (expected: <id> <sum>)")
            sums[parts[0]] = int(parts[1])
    if len(grid_lines) != 9:
        raise ValueError("the cage grid needs 9 lines")
    cells: Dict[str, List[int]] = {}
    for r, line in enumerate(grid_lines):
        for c, ch in enumerate(line):
            cells.setdefault(ch, []).append(r * 9 + c)
    missing = [k for k in cells if k not in sums]
    if missing:
        raise ValueError(f"no sum for cage(s) {', '.join(missing)}")
    extra = [k for k in sums if k not in cells]
    if extra:
        raise ValueError(f"sum given for unknown cage(s) {', '.join(extra)}")
    p = Puzzle([Cage(sums[k], cells[k]) for k in cells], name, level)
    errors = validate_puzzle(p)
    if errors:
        raise ValueError("; ".join(errors))
    return p


def format_puzzle(p: Puzzle) -> str:
    ids = [""] * 81
    for k, cage in enumerate(p.cages):
        for i in cage.cells:
            ids[i] = CAGE_IDS[k]
    lines = [f"# Killer Sudoku {p.name}"]
    if p.level:
        lines.append(f"level: {p.level}")
    for r in range(9):
        row = ids[r * 9:(r + 1) * 9]
        lines.append(" ".join("".join(row[b * 3:b * 3 + 3]) for b in range(3)))
    lines += [f"{CAGE_IDS[k]} {cage.total}" for k, cage in enumerate(p.cages)]
    return "\n".join(lines) + "\n"


def validate_solution(p: Puzzle, grid: Sequence[int]) -> List[str]:
    errors = []
    if len(grid) != 81 or any(not 1 <= v <= 9 for v in grid):
        return ["the grid must have 81 digits 1..9"]
    for name, units in (("row", ROWS), ("column", COLS), ("box", BOXES)):
        for k, u in enumerate(units):
            if sorted(grid[i] for i in u) != list(range(1, 10)):
                errors.append(f"{name} {k + 1} does not contain 1..9")
    for k, cage in enumerate(p.cages):
        vals = [grid[i] for i in cage.cells]
        if len(set(vals)) != len(vals):
            errors.append(f"cage {k + 1}: repeated digit")
        if sum(vals) != cage.total:
            errors.append(f"cage {k + 1}: sum {sum(vals)} != {cage.total}")
    return errors


# --------------------------------------------------------------------------
# Constraint propagation
# --------------------------------------------------------------------------
class Contradiction(Exception):
    pass


class Propagator:
    """Arc consistency for the two kinds of constraints."""

    def __init__(self, p: Puzzle):
        self.p = p
        self.cache: Dict[Tuple[int, Tuple[int, ...]], Tuple[int, ...]] = {}
        self.revisions = 0

    def cage_supports(self, k: int, doms: Tuple[int, ...]) -> Tuple[int, ...]:
        """GAC for cage k: for every cell, the values that appear in at least
        one assignment of the whole cage that uses different digits, respects
        all the domains and gives the right sum (cached)."""
        key = (k, doms)
        hit = self.cache.get(key)
        if hit is not None:
            return hit
        n = len(doms)
        sup = [0] * n
        for comb in self.p.combos[k]:
            ds = [d & comb for d in doms]
            if 0 in ds:
                continue
            u = 0
            for d in ds:
                u |= d
            if u != comb:                       # some digit of the combination has no cell
                continue
            # enumerate the bijections cells -> digits of comb (size <= 9, usually <= 5)
            order = sorted(range(n), key=lambda i: POP[ds[i]])
            assign = [0] * n

            def dfs(j: int, used: int) -> None:
                if j == n:
                    for i in range(n):
                        sup[i] |= assign[i]
                    return
                i = order[j]
                free = ds[i] & ~used
                while free:
                    b = free & -free
                    free ^= b
                    assign[i] = b
                    dfs(j + 1, used | b)

            dfs(0, 0)
        res = tuple(sup)
        if len(self.cache) > 200_000:
            self.cache.clear()
        self.cache[key] = res
        return res

    def propagate(self, dom: List[int], changed: List[int]) -> None:
        """AC-3 style loop.  dom is modified in place; raises Contradiction."""
        p = self.p
        queue = list(changed)
        in_q = set(queue)
        while queue:
            i = queue.pop()
            in_q.discard(i)
            d = dom[i]
            if d == 0:
                raise Contradiction
            self.revisions += 1
            if POP[d] == 1:                     # cell != peer: only a fixed value prunes
                for q in PEERS[i]:
                    if dom[q] & d:
                        dom[q] &= ~d
                        if dom[q] == 0:
                            raise Contradiction
                        if q not in in_q:
                            queue.append(q)
                            in_q.add(q)
            k = p.cage_of[i]
            cells = p.cages[k].cells
            sup = self.cage_supports(k, tuple(dom[c] for c in cells))
            for c, s in zip(cells, sup):
                if dom[c] != s:
                    if s == 0:
                        raise Contradiction
                    dom[c] = s
                    if c not in in_q:
                        queue.append(c)
                        in_q.add(c)


# --------------------------------------------------------------------------
# Search
# --------------------------------------------------------------------------
@dataclass
class Result:
    status: str
    grid: Optional[List[int]] = None
    solutions: int = 0
    nodes: int = 0                 # assignments tried
    backtracks: int = 0
    seconds: float = 0.0
    method: str = ""


class _Stop(Exception):
    pass


class Solver:
    METHODS = ("bt", "fc", "mrv", "mac", "mac_lcv")

    def __init__(self, p: Puzzle, method: str = "mac", max_nodes: int = 2_000_000,
                 max_solutions: int = 1, rng: Optional[random.Random] = None):
        if method not in self.METHODS:
            raise ValueError(f"unknown method {method}")
        self.p, self.method = p, method
        self.max_nodes, self.max_solutions = max_nodes, max_solutions
        self.rng = rng
        self.prop = Propagator(p)
        self.res = Result(NO_SOLUTION, method=method)
        self.first: Optional[List[int]] = None

    # -- helpers for bt / fc ------------------------------------------------
    def _cage_ok(self, grid: List[int], k: int) -> bool:
        """Partial check of cage k: distinct digits, and the sum can still be
        reached (bounds with the smallest / largest unused digits)."""
        cage = self.p.cages[k]
        vals = [grid[i] for i in cage.cells if grid[i]]
        if len(set(vals)) != len(vals):
            return False
        s, left = sum(vals), len(cage.cells) - len(vals)
        if left == 0:
            return s == cage.total
        free = [d for d in range(1, 10) if d not in vals]
        return s + sum(free[:left]) <= cage.total <= s + sum(free[-left:])

    def _consistent(self, grid: List[int], i: int, v: int) -> bool:
        for q in PEERS[i]:
            if grid[q] == v:
                return False
        grid[i] = v
        ok = self._cage_ok(grid, self.p.cage_of[i])
        grid[i] = 0
        return ok

    # -- main -----------------------------------------------------------------
    def solve(self) -> Result:
        t0 = time.perf_counter()
        try:
            if self.method == "bt":
                self._bt([0] * 81, 0)
            else:
                dom = [ALL] * 81
                if self.method in ("mac", "mac_lcv"):
                    self.prop.propagate(dom, list(range(81)))       # initial AC-3
                else:
                    self._fc_init(dom)
                self._search(dom)
        except Contradiction:
            pass
        except _Stop:
            pass
        r = self.res
        if r.solutions:
            r.status = FOUND
            r.grid = self.first
        r.seconds = time.perf_counter() - t0
        return r

    def _count(self) -> None:
        self.res.nodes += 1
        if self.res.nodes > self.max_nodes:
            self.res.status = LIMIT_REACHED
            if self.res.solutions:
                pass
            raise _Stop

    def _found(self, grid: List[int]) -> None:
        self.res.solutions += 1
        if self.first is None:
            self.first = list(grid)
        if self.res.solutions >= self.max_solutions:
            raise _Stop

    # plain backtracking: fixed order r1c1, r1c2, ...
    def _bt(self, grid: List[int], i: int) -> None:
        if i == 81:
            self._found(grid)
            return
        for v in range(1, 10):
            if self._consistent(grid, i, v):
                self._count()
                grid[i] = v
                self._bt(grid, i + 1)
                grid[i] = 0
        self.res.backtracks += 1

    def _fc_init(self, dom: List[int]) -> None:
        """Node consistency for the cages: only digits that appear in some
        valid combination of the cage."""
        for k, cage in enumerate(self.p.cages):
            u = 0
            for comb in self.p.combos[k]:
                u |= comb
            for i in cage.cells:
                dom[i] &= u
                if dom[i] == 0:
                    raise Contradiction

    def _forward_check(self, dom: List[int], i: int, v: int) -> bool:
        """Remove v from the peers and the cage, and apply the cage bounds."""
        b = BIT[v]
        for q in PEERS[i]:
            if dom[q] & b:
                dom[q] &= ~b
                if dom[q] == 0:
                    return False
        k = self.p.cage_of[i]
        cage = self.p.cages[k]
        fixed = [VALUE[dom[c]] for c in cage.cells if POP[dom[c]] == 1 and c != i] + [v]
        open_cells = [c for c in cage.cells if POP[dom[c]] > 1 and c != i]
        rest = cage.total - sum(fixed)
        if not open_cells:
            return rest == 0
        used = 0
        for d in fixed:
            used |= BIT[d]
        free = [d for d in range(1, 10) if not used & BIT[d]]
        n = len(open_cells)
        if n > len(free):
            return False
        lo_others = sum(free[:n - 1])           # smallest possible sum of the other open cells
        hi_others = sum(free[-(n - 1):]) if n > 1 else 0
        for c in open_cells:
            m = dom[c] & ~used
            ok = 0
            for d in DIGITS[m]:
                # d plus n-1 other free digits must be able to make `rest`
                others = [x for x in free if x != d]
                lo = sum(others[:n - 1])
                hi = sum(others[-(n - 1):]) if n > 1 else 0
                if lo <= rest - d <= hi:
                    ok |= BIT[d]
            if ok == 0:
                return False
            dom[c] = ok
        return True

    def _select(self, dom: List[int], asg: List[bool]) -> int:
        """Next variable.  fc: first unassigned cell in fixed order.
        mrv / mac: smallest domain, ties broken by the degree.  For fc and mrv
        a cell whose domain shrank to one value is still assigned explicitly,
        so that its value is forward-checked too."""
        if self.method == "fc":
            for i in range(81):
                if not asg[i]:
                    return i
            return -1
        mac = self.method in ("mac", "mac_lcv")
        best, bi = 10, -1
        for i in range(81):
            if asg[i]:
                continue
            n = POP[dom[i]]
            if mac and n == 1:
                continue                        # MAC already propagated it
            if n < best:
                best, bi = n, i
            elif n == best and self._degree(dom, i) > self._degree(dom, bi):
                bi = i
        return bi

    @staticmethod
    def _degree(dom: List[int], i: int) -> int:
        return sum(1 for q in PEERS[i] if POP[dom[q]] > 1)

    def _order_values(self, dom: List[int], i: int) -> List[int]:
        vals = DIGITS[dom[i]]
        if self.rng is not None:
            vals = vals[:]
            self.rng.shuffle(vals)
        if self.method == "mac_lcv":
            # least constraining value: the value removed from the fewest peer domains
            def cost(v):
                b = BIT[v]
                return sum(1 for q in PEERS[i] if dom[q] & b)
            vals = sorted(vals, key=cost)
        return vals

    def _search(self, dom: List[int], asg: Optional[List[bool]] = None) -> None:
        asg = asg or [False] * 81
        i = self._select(dom, asg)
        if i < 0:
            self._found([VALUE[d] for d in dom])
            return
        for v in self._order_values(dom, i):
            self._count()
            new = list(dom)
            new[i] = BIT[v]
            if self.method in ("mac", "mac_lcv"):
                try:
                    self.prop.propagate(new, [i])
                except Contradiction:
                    continue
            elif not self._forward_check(new, i, v):
                continue
            new_asg = list(asg)
            new_asg[i] = True
            self._search(new, new_asg)
        self.res.backtracks += 1


def solve(p: Puzzle, method: str = "mac", max_nodes: int = 2_000_000,
          max_solutions: int = 1, seed: Optional[int] = None) -> Result:
    rng = random.Random(seed) if seed is not None else None
    return Solver(p, method, max_nodes, max_solutions, rng).solve()


# --------------------------------------------------------------------------
# Puzzle generator
# --------------------------------------------------------------------------
LEVELS = {                     # cage sizes to draw from
    "easy":   [1, 2, 2, 2, 3, 3],
    "medium": [2, 2, 3, 3, 3, 4],
    "hard":   [2, 3, 3, 4, 4, 5],
    "expert": [3, 4, 4, 5, 5, 6],
}


def random_solution(rng: random.Random) -> List[int]:
    """A random complete Sudoku grid: backtracking with MRV and random value
    order on the plain Sudoku constraints (no cages)."""
    grid = [0] * 81

    def candidates(i):
        m = ALL
        for q in PEERS[i]:
            if grid[q]:
                m &= ~BIT[grid[q]]
        return m

    def fill() -> bool:
        best, bi, bm = 10, -1, 0
        for i in range(81):
            if not grid[i]:
                m = candidates(i)
                if POP[m] < best:
                    best, bi, bm = POP[m], i, m
        if bi < 0:
            return True
        vals = DIGITS[bm][:]
        rng.shuffle(vals)
        for v in vals:
            grid[bi] = v
            if fill():
                return True
        grid[bi] = 0
        return False

    fill()
    return grid


def random_cages(grid: List[int], sizes: List[int], rng: random.Random) -> List[Cage]:
    free = set(range(81))
    cages = []
    order = list(range(81))
    rng.shuffle(order)
    for start in order:
        if start not in free:
            continue
        target = rng.choice(sizes)
        cells = [start]
        free.discard(start)
        used = {grid[start]}
        while len(cells) < target:
            cand = []
            for i in cells:
                r, c = divmod(i, 9)
                for rr, cc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
                    j = rr * 9 + cc
                    if 0 <= rr < 9 and 0 <= cc < 9 and j in free and grid[j] not in used:
                        cand.append(j)
            if not cand:
                break
            j = rng.choice(cand)
            cells.append(j)
            free.discard(j)
            used.add(grid[j])
        cages.append(Cage(sum(grid[i] for i in cells), sorted(cells)))
    return cages


def generate(level: str, seed: int, tries: int = 200) -> Tuple[Puzzle, List[int]]:
    """Random puzzle with a UNIQUE solution: draw cages over a random solved
    grid until the solver finds exactly one solution."""
    rng = random.Random(seed)
    for _ in range(tries):
        grid = random_solution(rng)
        p = Puzzle(random_cages(grid, LEVELS[level], rng), f"{level}_s{seed}", level)
        r = solve(p, "mac", max_nodes=200_000, max_solutions=2)
        if r.status == FOUND and r.solutions == 1:
            return p, grid
    raise RuntimeError(f"no unique {level} puzzle found in {tries} tries")


# --------------------------------------------------------------------------
# Output, saving, experiments
# --------------------------------------------------------------------------
def grid_text(p: Puzzle, grid: Optional[Sequence[int]] = None) -> str:
    """The grid with cage ids (left) and the digits (right)."""
    ids = [""] * 81
    for k, cage in enumerate(p.cages):
        for i in cage.cells:
            ids[i] = CAGE_IDS[k]
    out = []
    for r in range(9):
        if r % 3 == 0:
            out.append("+-------+-------+-------+   +-------+-------+-------+")
        left = " | ".join(" ".join(ids[r * 9 + b * 3 + c] for c in range(3)) for b in range(3))
        right = " | ".join(" ".join(str(grid[r * 9 + b * 3 + c]) if grid else "."
                                    for c in range(3)) for b in range(3))
        out.append(f"| {left} |   | {right} |")
    out.append("+-------+-------+-------+   +-------+-------+-------+")
    sums = "  ".join(f"{CAGE_IDS[k]}={c.total}" for k, c in enumerate(p.cages))
    return "\n".join(out) + "\nCage sums: " + sums


def print_run(p: Puzzle, r: Result) -> None:
    print(f"Puzzle   : {p.name}{'  (' + p.level + ')' if p.level else ''}, "
          f"{len(p.cages)} cages, sizes {min(len(c.cells) for c in p.cages)}-"
          f"{max(len(c.cells) for c in p.cages)}")
    print(f"Method   : {r.method}")
    print(f"Status   : {r.status}")
    print(f"Search   : {r.nodes} assignments, {r.backtracks} backtracks, {r.seconds:.3f} s")
    if r.grid:
        errors = validate_solution(p, r.grid)
        print(f"Check    : {'all constraints satisfied' if not errors else errors}")
    print()
    print(grid_text(p, r.grid))


def save_run(text: str, p: Puzzle, r: Result) -> str:
    os.makedirs(RESULTS_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    tag = f"{p.name}_{r.method}_{stamp}"
    with open(os.path.join(RESULTS_DIR, tag + ".txt"), "w", encoding="utf-8") as f:
        f.write(text)
    row = {"timestamp": stamp, "puzzle": p.name, "level": p.level, "cages": len(p.cages),
           "method": r.method, "status": r.status, "nodes": r.nodes,
           "backtracks": r.backtracks, "seconds": f"{r.seconds:.4f}",
           "python": sys.version.split()[0]}
    path = os.path.join(RESULTS_DIR, "runs.csv")
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(row))
        if new:
            w.writeheader()
        w.writerow(row)
    return tag


def load(path: str) -> Puzzle:
    with open(path, encoding="utf-8") as f:
        return parse_puzzle(f.read(), os.path.splitext(os.path.basename(path))[0])


def puzzle_files() -> List[str]:
    order = {lv: k for k, lv in enumerate(LEVELS)}
    files = [f for f in os.listdir(PUZZLE_DIR) if f.endswith(".txt")]
    return [os.path.join(PUZZLE_DIR, f) for f in
            sorted(files, key=lambda f: (order.get(f.split("_")[0], 9), f))]


def experiment(save: bool, max_nodes: int = 200_000) -> None:
    lines: List[str] = []

    def out(s=""):
        print(s, flush=True)
        lines.append(s)

    methods = list(Solver.METHODS)
    out(f"Every method on every puzzle of puzzles/ (limit {max_nodes} assignments)")
    out(f"{'puzzle':<12}{'cages':>6}" + "".join(f"{m:>18}" for m in methods))
    out(f"{'':<18}" + "".join(f"{'nodes':>10}{'sec':>8}" for _ in methods))
    summary: Dict[Tuple[str, str], List[Result]] = {}
    for path in puzzle_files():
        p = load(path)
        cells = []
        for m in methods:
            r = solve(p, m, max_nodes=max_nodes)
            if r.status == FOUND:
                assert not validate_solution(p, r.grid)
            summary.setdefault((p.level, m), []).append(r)
            n = f">{max_nodes}" if r.status == LIMIT_REACHED else str(r.nodes)
            cells.append(f"{n:>10}{r.seconds:>8.2f}")
            if save:
                buf = io.StringIO()
                with redirect_stdout(buf):
                    print_run(p, r)
                save_run(buf.getvalue(), p, r)
        out(f"{p.name:<12}{len(p.cages):>6}" + "".join(cells))
    out()
    out("Mean per level: solved / puzzles, mean assignments, mean seconds")
    out(f"{'level':<8}" + "".join(f"{m:>24}" for m in methods))
    for lv in LEVELS:
        cells = []
        for m in methods:
            rs = summary.get((lv, m), [])
            if not rs:
                continue
            ok = sum(r.status == FOUND for r in rs)
            cells.append(f"{ok}/{len(rs)} {sum(r.nodes for r in rs) / len(rs):>9.0f} "
                         f"{sum(r.seconds for r in rs) / len(rs):>8.3f}")
        if cells:
            out(f"{lv:<8}" + "".join(f"{c:>24}" for c in cells))
    out()
    out("Propagation alone (initial AC-3 + cage GAC, no search): cells fixed")
    for path in puzzle_files():
        p = load(path)
        dom = [ALL] * 81
        Propagator(p).propagate(dom, list(range(81)))
        fixed = sum(POP[d] == 1 for d in dom)
        out(f"  {p.name:<12} {fixed:>3}/81 cells fixed, "
            f"{sum(POP[d] for d in dom)} values left (of 729)")
    if save:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        with open(os.path.join(RESULTS_DIR, f"experiment_{stamp}.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")


# --------------------------------------------------------------------------
# Tests
# --------------------------------------------------------------------------
def _puzzle_from_grid(grid: List[int], sizes, seed) -> Puzzle:
    return Puzzle(random_cages(grid, sizes, random.Random(seed)), f"t{seed}")


class TestModel(unittest.TestCase):
    def test_combinations(self):
        self.assertEqual(sorted(DIGITS[m] for m in cage_combinations(10, 3)),
                         [[1, 2, 7], [1, 3, 6], [1, 4, 5], [2, 3, 5]])
        self.assertEqual(cage_combinations(45, 9), [ALL])
        self.assertEqual(cage_combinations(3, 1), [BIT[3]])
        self.assertEqual(cage_combinations(2, 2), [])           # 1 + 1 not allowed

    def test_peers(self):
        self.assertTrue(all(len(p) == 20 for p in PEERS))

    def test_parse_roundtrip(self):
        p, _ = generate("medium", 3)
        q = parse_puzzle(format_puzzle(p))
        self.assertEqual(sorted((c.total, c.cells) for c in p.cages),
                         sorted((c.total, c.cells) for c in q.cages))

    def test_parse_errors(self):
        good = format_puzzle(generate("easy", 1)[0])
        with self.assertRaises(ValueError):
            parse_puzzle("\n".join(good.splitlines()[:5]))           # grid too short
        lines = good.splitlines()
        bad_sum = [l if not l.startswith("A ") else "A 99" for l in lines]
        with self.assertRaises(ValueError):
            parse_puzzle("\n".join(bad_sum))                         # impossible sum / total != 405

    def test_validate_solution(self):
        p, grid = generate("easy", 2)
        self.assertEqual(validate_solution(p, grid), [])
        bad = list(grid)
        bad[0], bad[1] = bad[1], bad[0]
        self.assertTrue(validate_solution(p, bad))


class TestPropagation(unittest.TestCase):
    def test_cage_gac_exact(self):
        """Supports = values used by at least one valid cage assignment
        (compared with brute force over random domains)."""
        rng = random.Random(1)
        for _ in range(300):
            n = rng.randint(1, 4)
            total = rng.randint(n * (n + 1) // 2, 45 - (9 - n) * (10 - n) // 2)
            p = Puzzle([Cage(total, list(range(n)))])
            doms = tuple(rng.randint(1, ALL) for _ in range(n))
            got = Propagator(p).cage_supports(0, doms)
            want = [0] * n
            for vals in itertools.product(*(DIGITS[d] for d in doms)):
                if len(set(vals)) == n and sum(vals) == total:
                    for i, v in enumerate(vals):
                        want[i] |= BIT[v]
            self.assertEqual(list(got), want)

    def test_propagation_never_removes_the_solution(self):
        for seed in range(2):
            p, grid = generate("hard", seed)
            dom = [ALL] * 81
            Propagator(p).propagate(dom, list(range(81)))
            self.assertTrue(all(dom[i] & BIT[grid[i]] for i in range(81)))


class TestSolvers(unittest.TestCase):
    def test_all_methods_find_the_unique_solution(self):
        p, grid = generate("easy", 0)
        for m in Solver.METHODS:
            r = solve(p, m, max_nodes=500_000)
            self.assertEqual(r.status, FOUND, m)
            self.assertEqual(r.grid, grid, m)
        for level, seed in (("medium", 2), ("hard", 1)):
            p, grid = generate(level, seed)
            for m in ("mac", "mac_lcv"):
                r = solve(p, m)
                self.assertEqual(r.grid, grid, (level, m))

    def test_small_methods_agree_on_random_cages(self):
        # many cages of size 1-2: every method must give the same (valid) grid
        rng = random.Random(3)
        for _ in range(3):
            grid = random_solution(rng)
            p = Puzzle(random_cages(grid, [1, 1, 2], rng))
            results = [solve(p, m, max_nodes=300_000) for m in Solver.METHODS]
            for r in results:
                self.assertEqual(r.status, FOUND)
                self.assertEqual(validate_solution(p, r.grid), [])

    def test_uniqueness_count(self):
        p, _ = generate("hard", 5)
        self.assertEqual(solve(p, "mac", max_solutions=2).solutions, 1)

    def test_no_solution(self):
        p, grid = generate("easy", 4)
        # move 1 from one cage sum to another one in the same row: totals still 405,
        # but no grid can satisfy it... detected as NO_SOLUTION or as a different solution
        cages = [Cage(c.total, list(c.cells)) for c in p.cages]
        k1 = next(k for k, c in enumerate(cages) if len(c.cells) == 1)
        old = cages[k1].total
        cages[k1].total = old % 9 + 1                           # a different single digit
        k2 = next(k for k, c in enumerate(cages) if k != k1 and len(c.cells) >= 2)
        cages[k2].total += old - cages[k1].total                # total stays 405
        q = Puzzle(cages)
        for m in ("fc", "mrv", "mac", "mac_lcv"):
            r = solve(q, m, max_solutions=1)
            if r.status == FOUND:
                self.assertEqual(validate_solution(q, r.grid), [])
            else:
                self.assertEqual(r.status, NO_SOLUTION)

    def test_limit(self):
        p, _ = generate("hard", 1)
        r = solve(p, "bt", max_nodes=100)
        self.assertEqual(r.status, LIMIT_REACHED)

    def test_generator_levels(self):
        for level in ("easy", "medium", "hard"):       # expert takes ~1 min per puzzle
            p, grid = generate(level, 7)
            self.assertEqual(validate_puzzle(p), [])
            self.assertEqual(validate_solution(p, grid), [])


# --------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Killer Sudoku with constraint programming")
    ap.add_argument("file", nargs="?", help="puzzle file")
    ap.add_argument("--method", "-m", choices=Solver.METHODS, default="mac")
    ap.add_argument("--all-methods", action="store_true")
    ap.add_argument("--max-nodes", type=int, default=2_000_000)
    ap.add_argument("--count", action="store_true", help="check that the solution is unique")
    ap.add_argument("--generate", choices=list(LEVELS), help="make a new puzzle")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--write", metavar="FILE", help="write the generated puzzle to FILE")
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--experiment", action="store_true")
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args(argv)

    if a.test:
        r = unittest.main(argv=[sys.argv[0], "-v"], exit=False)
        return 0 if r.result.wasSuccessful() else 1
    if a.experiment:
        experiment(a.save)
        return 0
    if a.generate:
        p, _ = generate(a.generate, a.seed)
        if a.write:
            p.name = os.path.splitext(os.path.basename(a.write))[0]
            with open(a.write, "w", encoding="utf-8") as f:
                f.write(format_puzzle(p))
            print(f"Written: {a.write}")
    elif a.file:
        p = load(a.file)
    else:
        ap.error("give a puzzle file or --generate LEVEL")
    for m in (Solver.METHODS if a.all_methods else [a.method]):
        r = solve(p, m, a.max_nodes, 2 if a.count else 1)
        buf = io.StringIO()
        with redirect_stdout(buf):
            print_run(p, r)
            if a.count:
                print("\nUnique solution: " + ("yes" if r.solutions == 1 and r.status != LIMIT_REACHED
                                               else "no" if r.solutions > 1 else "unknown"))
        print(buf.getvalue())
        if a.save:
            print(f"Saved: results/{save_run(buf.getvalue(), p, r)}.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
