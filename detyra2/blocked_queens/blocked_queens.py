#!/usr/bin/env python3
"""
Blocked N-Queens - A* search with several heuristics
====================================================

Course : Artificial Intelligence - Assignment 2, Part 1
Problem: https://dtai.cs.kuleuven.be/events/ASP-competition/Benchmarks/BlockedQueens.shtml

Task: an N x N board with some BLOCKED squares.  Place N queens on free
squares so that no two queens share a row, a column or a diagonal.

Search model
------------
STATE  : queens already placed in rows 0..k-1 (a tuple of their columns).
ACTION : put a queen in row k on a square that is free (not blocked) and
         not attacked by the queens already on the board.
COST   : 1 per queen, so every solution costs exactly N.
GOAL   : k = N.
A*     : expand the open node with the smallest f = g + h; ties -> larger g
         (deeper node), then FIFO.  Every state is reached by exactly one
         path (rows are filled in order), so no closed list is needed.

Heuristics (h estimates the remaining cost = queens still to place)
-------------------------------------------------------------------
    h0  zero        : 0                                  (A* = uniform-cost search)
    h1  queens left : N - k                              admissible
    h2  attacked    : (N - k) + (attacked free squares in the
                      remaining rows) / N                not admissible
    h3  scarcity    : sum over remaining rows of N / avail(r)
                      (inf if some row has avail = 0)    not admissible
    h4  proposed    : N - k, or inf if the state can no longer be completed
                      by the tests: a remaining row with no safe square,
                      too few usable columns, or no perfect matching between
                      remaining rows and free columns.   admissible + consistent
                      Ties of f are broken by the attacked-squares count of h2
                      (fewer attacked squares first).  This only changes the
                      ORDER of nodes with equal f, so h4 stays admissible.
    h4a             : h4 without the tie-breaking (to measure its effect)

Usage (run inside the blocked_queens/ folder)
---------------------------------------------
    python blocked_queens.py --example                 # the 4x4 example of the task
    python blocked_queens.py instances/n8_b10_s0.lp    # an ASP-style instance file
    python blocked_queens.py --n 12 --density 0.15 --seed 3 --heuristic h4
    python blocked_queens.py --n 12 --density 0.15 --seed 3 --all-heuristics
    python blocked_queens.py --n 10 --seed 1 --save
    python blocked_queens.py --experiment --save       # the tables of report.md
    python blocked_queens.py --test
"""

from __future__ import annotations

import argparse
import csv
import heapq
import io
import itertools
import math
import os
import random
import re
import sys
import time
import unittest
from contextlib import redirect_stdout
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, Dict, List, Optional, Sequence, Set, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS_DIR = os.path.join(HERE, "results")
INF = math.inf

FOUND = "FOUND"
NO_SOLUTION = "NO_SOLUTION"
LIMIT_REACHED = "LIMIT_REACHED"


# --------------------------------------------------------------------------
# Instance: board size and blocked squares (0-based inside the program)
# --------------------------------------------------------------------------
@dataclass
class Instance:
    n: int
    blocked: Set[Tuple[int, int]] = field(default_factory=set)
    name: str = "instance"

    def __post_init__(self):
        self.full = (1 << self.n) - 1
        self.block_mask = [0] * self.n          # bit c of row r set = (r, c) blocked
        for r, c in self.blocked:
            self.block_mask[r] |= 1 << c


EXAMPLE_TEXT = """num(1). num(2). num(3). num(4).
block(1,1). block(2,2). block(4,3).
"""
EXAMPLE_SOLUTION = [(2, 1), (4, 2), (1, 3), (3, 4)]     # 1-based, from the task page


def parse_asp(text: str, name: str = "instance") -> Instance:
    """Reads facts num(i). and block(i,j). (1-based, as in the ASP competition)."""
    nums = [int(x) for x in re.findall(r"num\(\s*(\d+)\s*\)", text)]
    blocks = re.findall(r"block\(\s*(\d+)\s*,\s*(\d+)\s*\)", text)
    if not nums:
        raise ValueError("no num/1 facts found")
    n = max(nums)
    blocked = set()
    for i, j in blocks:
        i, j = int(i), int(j)
        if not (1 <= i <= n and 1 <= j <= n):
            raise ValueError(f"block({i},{j}) is outside the {n}x{n} board")
        blocked.add((i - 1, j - 1))
    return Instance(n, blocked, name)


def to_asp(inst: Instance) -> str:
    lines = [" ".join(f"num({i})." for i in range(1, inst.n + 1))]
    lines += [f"block({r + 1},{c + 1})." for r, c in sorted(inst.blocked)]
    return "\n".join(lines) + "\n"


def random_instance(n: int, density: float, seed: int) -> Instance:
    """Blocks round(density * n * n) random squares."""
    rng = random.Random(seed)
    cells = [(r, c) for r in range(n) for c in range(n)]
    k = round(density * n * n)
    return Instance(n, set(rng.sample(cells, k)), f"n{n}_b{round(density * 100)}_s{seed}")


def validate_solution(inst: Instance, cols: Sequence[int]) -> List[str]:
    """cols[r] = column of the queen in row r.  Returns a list of problems."""
    errors = []
    if len(cols) != inst.n:
        errors.append(f"{len(cols)} queens instead of {inst.n}")
    for r, c in enumerate(cols):
        if not 0 <= c < inst.n:
            errors.append(f"row {r + 1}: column {c + 1} outside the board")
        elif (r, c) in inst.blocked:
            errors.append(f"queen on blocked square ({r + 1},{c + 1})")
    for (r1, c1), (r2, c2) in itertools.combinations(enumerate(cols), 2):
        if c1 == c2:
            errors.append(f"rows {r1 + 1} and {r2 + 1} share column {c1 + 1}")
        elif abs(r1 - r2) == abs(c1 - c2):
            errors.append(f"({r1 + 1},{c1 + 1}) and ({r2 + 1},{c2 + 1}) share a diagonal")
    return errors


# --------------------------------------------------------------------------
# State and the board masks
# --------------------------------------------------------------------------
class State:
    """Queens in rows 0..k-1.  cols / d1 / d2 are bitmasks of used columns,
    diagonals r+c and anti-diagonals c-r+n-1."""
    __slots__ = ("queens", "cols", "d1", "d2")

    def __init__(self, queens: Tuple[int, ...], cols: int, d1: int, d2: int):
        self.queens, self.cols, self.d1, self.d2 = queens, cols, d1, d2

    @property
    def k(self) -> int:
        return len(self.queens)

    def child(self, inst: Instance, c: int) -> "State":
        r = len(self.queens)
        return State(self.queens + (c,), self.cols | 1 << c,
                     self.d1 | 1 << (r + c), self.d2 | 1 << (c - r + inst.n - 1))


def initial_state() -> State:
    return State((), 0, 0, 0)


def safe_mask(inst: Instance, s: State, r: int) -> int:
    """Columns of row r that are free and not attacked by any placed queen."""
    n = inst.n
    att_d1 = (s.d1 >> r) & inst.full                      # r + c in d1
    att_d2 = ((s.d2 << r) >> (n - 1)) & inst.full          # c - r + n - 1 in d2
    return inst.full & ~inst.block_mask[r] & ~s.cols & ~att_d1 & ~att_d2


def popcount(x: int) -> int:
    return bin(x).count("1")


def bits(x: int):
    while x:
        low = x & -x
        yield low.bit_length() - 1
        x ^= low


# --------------------------------------------------------------------------
# Heuristics
# --------------------------------------------------------------------------
def h0_zero(inst: Instance, s: State) -> float:
    return 0


def h1_queens_left(inst: Instance, s: State) -> float:
    """Every remaining row needs one more queen (cost 1 each)."""
    return inst.n - s.k


def h2_attacked(inst: Instance, s: State) -> float:
    """Queens left + (free squares in the remaining rows that are attacked) / N.
    Prefers placements that attack few squares (the "least constraining
    value" idea).  It is larger than N - k almost always -> NOT admissible."""
    return (inst.n - s.k) + attacked_squares(inst, s) / inst.n


def h3_scarcity(inst: Instance, s: State) -> float:
    """Sum over the remaining rows of N / avail(r): a row with few safe
    squares is expensive, a row with none makes the state hopeless (inf).
    Rewards states where every row still has many options.  A row with
    avail < N already costs more than 1 -> NOT admissible."""
    total = 0.0
    for r in range(s.k, inst.n):
        a = popcount(safe_mask(inst, s, r))
        if a == 0:
            return INF
        total += inst.n / a
    return total


def has_perfect_matching(rows_masks: List[int]) -> bool:
    """Can every remaining row get its own column (Kuhn's augmenting paths)?
    rows_masks[i] = safe columns of the i-th remaining row."""
    match_col: Dict[int, int] = {}

    def augment(i: int, seen: Set[int]) -> bool:
        for c in bits(rows_masks[i]):
            if c in seen:
                continue
            seen.add(c)
            if c not in match_col or augment(match_col[c], seen):
                match_col[c] = i
                return True
        return False

    order = sorted(range(len(rows_masks)), key=lambda i: popcount(rows_masks[i]))
    return all(augment(i, set()) for i in order)


def h4_proposed(inst: Instance, s: State) -> float:
    """PROPOSED admissible heuristic.
    The true remaining cost is N - k if the state can be completed and inf
    otherwise.  h4 returns N - k unless it can PROVE that no completion exists:
      1. some remaining row has no safe square            (forward checking)
      2. the remaining rows together see fewer than N - k columns
      3. there is no perfect matching rows -> columns       (Hall's theorem)
    Each test only says "impossible" when it really is, so h4 <= true cost."""
    masks = []
    union = 0
    for r in range(s.k, inst.n):
        m = safe_mask(inst, s, r)
        if m == 0:
            return INF
        masks.append(m)
        union |= m
    if popcount(union) < len(masks):
        return INF
    if not has_perfect_matching(masks):
        return INF
    return inst.n - s.k


def attacked_squares(inst: Instance, s: State) -> int:
    """Free squares of the remaining rows attacked by the placed queens."""
    total = 0
    for r in range(s.k, inst.n):
        free = inst.full & ~inst.block_mask[r]
        total += popcount(free & ~safe_mask(inst, s, r))
    return total


HEURISTICS: Dict[str, Callable[[Instance, State], float]] = {
    "h0": h0_zero, "h1": h1_queens_left, "h2": h2_attacked,
    "h3": h3_scarcity, "h4": h4_proposed, "h4a": h4_proposed,
}
HEURISTIC_NAMES = {
    "h0": "zero (UCS)", "h1": "queens left", "h2": "attacked squares",
    "h3": "scarcity", "h4": "proposed (FC + matching + tie-break)",
    "h4a": "proposed without tie-break",
}
ADMISSIBLE = {"h0": True, "h1": True, "h2": False, "h3": False, "h4": True, "h4a": True}
# secondary key for nodes with equal f and g (smaller first); default FIFO
TIE_BREAK: Dict[str, Callable[[Instance, State], float]] = {"h4": attacked_squares}


# --------------------------------------------------------------------------
# A*
# --------------------------------------------------------------------------
@dataclass
class Result:
    status: str
    queens: Optional[Tuple[int, ...]] = None
    cost: Optional[int] = None
    expanded: int = 0
    generated: int = 0
    pruned: int = 0                 # children with h = inf, never put in OPEN
    max_open: int = 0
    seconds: float = 0.0
    heuristic: str = ""


def astar(inst: Instance, heuristic: str = "h4", max_expanded: int = 200_000,
          time_limit: Optional[float] = None) -> Result:
    h = HEURISTICS[heuristic]
    tb = TIE_BREAK.get(heuristic)
    t0 = time.perf_counter()
    res = Result(NO_SOLUTION, heuristic=heuristic)
    tie = itertools.count()
    start = initial_state()
    h_start = h(inst, start)
    if h_start == INF:
        res.seconds = time.perf_counter() - t0
        return res
    # OPEN entries: (f, -g, tie-break key, insertion order, state)
    open_list = [(h_start, 0, 0, next(tie), start)]
    while open_list:
        f, neg_g, _, _, s = heapq.heappop(open_list)
        g = -neg_g
        if s.k == inst.n:                              # goal test on expansion
            res.status, res.queens, res.cost = FOUND, s.queens, g
            break
        if res.expanded >= max_expanded or (
                time_limit and time.perf_counter() - t0 > time_limit):
            res.status = LIMIT_REACHED
            break
        res.expanded += 1
        r = s.k
        for c in bits(safe_mask(inst, s, r)):
            child = s.child(inst, c)
            res.generated += 1
            hc = h(inst, child)
            if hc == INF:
                res.pruned += 1
                continue
            key = tb(inst, child) if tb else 0
            heapq.heappush(open_list, (g + 1 + hc, -(g + 1), key, next(tie), child))
        if len(open_list) > res.max_open:
            res.max_open = len(open_list)
    res.seconds = time.perf_counter() - t0
    return res


# --------------------------------------------------------------------------
# Exact answers for the tests (small boards only)
# --------------------------------------------------------------------------
def completable(inst: Instance, s: State) -> bool:
    """Plain DFS: can this state be completed?  (tests only)"""
    if s.k == inst.n:
        return True
    return any(completable(inst, s.child(inst, c)) for c in bits(safe_mask(inst, s, s.k)))


def true_cost(inst: Instance, s: State) -> float:
    return inst.n - s.k if completable(inst, s) else INF


def all_states(inst: Instance, s: Optional[State] = None):
    s = s or initial_state()
    yield s
    if s.k < inst.n:
        for c in bits(safe_mask(inst, s, s.k)):
            yield from all_states(inst, s.child(inst, c))


# --------------------------------------------------------------------------
# Output, saving, experiments
# --------------------------------------------------------------------------
def board_text(inst: Instance, queens: Sequence[int] = ()) -> str:
    """Q = queen, # = blocked, . = free.  Rows/columns numbered from 1."""
    head = "    " + " ".join(f"{c + 1:>2}" for c in range(inst.n))
    rows = [head]
    for r in range(inst.n):
        cells = []
        for c in range(inst.n):
            if r < len(queens) and queens[r] == c:
                cells.append(" Q")
            elif (r, c) in inst.blocked:
                cells.append(" #")
            else:
                cells.append(" .")
        rows.append(f"{r + 1:>3} " + " ".join(cells))
    return "\n".join(rows)


def print_run(inst: Instance, res: Result) -> None:
    print(f"Instance : {inst.name}  (N = {inst.n}, blocked squares = {len(inst.blocked)})")
    print(f"Heuristic: {res.heuristic} - {HEURISTIC_NAMES[res.heuristic]}"
          f" ({'admissible' if ADMISSIBLE[res.heuristic] else 'not admissible'})")
    print(f"Status   : {res.status}")
    print(f"Nodes    : {res.expanded} expanded, {res.generated} generated, "
          f"{res.pruned} pruned (h = inf), max OPEN = {res.max_open}")
    print(f"Time     : {res.seconds:.4f} s")
    if res.status == FOUND:
        errors = validate_solution(inst, res.queens)
        print(f"Cost     : {res.cost}   validation: {'OK' if not errors else errors}")
        print("Answer   : " + " ".join(f"queen({r + 1},{c + 1})." for r, c in enumerate(res.queens)))
        print()
        print(board_text(inst, res.queens))
    elif res.status == NO_SOLUTION:
        print("The whole search space was explored: this board has NO solution.")
        print()
        print(board_text(inst))


def save_run(text: str, inst: Instance, res: Result) -> str:
    os.makedirs(RESULTS_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    tag = f"{inst.name}_{res.heuristic}_{stamp}"
    with open(os.path.join(RESULTS_DIR, tag + ".txt"), "w", encoding="utf-8") as f:
        f.write(text)
    row = {"timestamp": stamp, "instance": inst.name, "n": inst.n,
           "blocked": len(inst.blocked), "heuristic": res.heuristic,
           "admissible": ADMISSIBLE[res.heuristic], "status": res.status,
           "cost": res.cost if res.cost is not None else "",
           "expanded": res.expanded, "generated": res.generated, "pruned": res.pruned,
           "max_open": res.max_open, "seconds": f"{res.seconds:.4f}",
           "python": sys.version.split()[0]}
    path = os.path.join(RESULTS_DIR, "runs.csv")
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(row))
        if new:
            w.writeheader()
        w.writerow(row)
    return tag


def run_and_print(inst: Instance, heuristic: str, max_expanded: int, time_limit,
                  save: bool) -> Result:
    res = astar(inst, heuristic, max_expanded, time_limit)
    buf = io.StringIO()
    with redirect_stdout(buf):
        print_run(inst, res)
    print(buf.getvalue())
    if save:
        tag = save_run(buf.getvalue(), inst, res)
        print(f"Saved: results/{tag}.txt")
    return res


def experiment(save: bool, sizes=(8, 12, 16, 20, 24, 28, 32), densities=(0.10, 0.20),
               seeds=range(5), max_expanded=50_000) -> None:
    """Every heuristic on the same random boards; the tables of report.md."""
    lines: List[str] = []

    def out(s=""):
        print(s, flush=True)
        lines.append(s)

    order = ["h0", "h1", "h2", "h3", "h4a", "h4"]
    out(f"A* on random Blocked N-Queens boards, limit {max_expanded} expanded nodes")
    out(f"{'N':>3} {'block':>6} {'seed':>4}  {'answer':<12}" +
        "".join(f"{h:>10}" for h in order))
    summary: Dict[Tuple[int, float, str], List[Result]] = {}
    for n in sizes:
        for dens in densities:
            for seed in seeds:
                inst = random_instance(n, dens, seed)
                results = {h: astar(inst, h, max_expanded) for h in order}
                statuses = {r.status for r in results.values()}
                answer = "solvable" if FOUND in statuses else (
                    "no solution" if NO_SOLUTION in statuses else "unknown")
                cells = []
                for h in order:
                    r = results[h]
                    summary.setdefault((n, dens, h), []).append(r)
                    cells.append(f"{r.expanded:>10}" if r.status != LIMIT_REACHED else f"{'>' + str(max_expanded):>10}")
                    if r.status == FOUND:
                        assert not validate_solution(inst, r.queens)
                out(f"{n:>3} {dens:>6.2f} {seed:>4}  {answer:<12}" + "".join(cells))
                if save:
                    os.makedirs(os.path.join(HERE, "instances"), exist_ok=True)
                    with open(os.path.join(HERE, "instances", inst.name + ".lp"), "w",
                              encoding="utf-8") as f:
                        f.write(to_asp(inst))
                    for h in order:
                        buf = io.StringIO()
                        with redirect_stdout(buf):
                            print_run(inst, results[h])
                        save_run(buf.getvalue(), inst, results[h])
    out()
    out("Summary: boards finished within the limit, mean expanded nodes, mean time (s)")
    out(f"{'N':>3} {'block':>6}" + "".join(f"{h:>22}" for h in order))
    for n in sizes:
        for dens in densities:
            cells = []
            for h in order:
                rs = summary[(n, dens, h)]
                done = [r for r in rs if r.status != LIMIT_REACHED]
                mean_e = sum(r.expanded for r in rs) / len(rs)
                mean_t = sum(r.seconds for r in rs) / len(rs)
                cells.append(f"{len(done)}/{len(rs)} {mean_e:>8.0f} {mean_t:>7.3f}")
            out(f"{n:>3} {dens:>6.2f}" + "".join(f"{c:>22}" for c in cells))
    if save:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        with open(os.path.join(RESULTS_DIR, f"experiment_{stamp}.txt"), "w",
                  encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")


NO_SOLUTION_BOARDS = [(8, 0.30, 12), (8, 0.35, 4), (8, 0.40, 0), (10, 0.40, 4)]


def experiment_no_solution(save: bool, max_expanded=50_000) -> None:
    """Boards WITHOUT a solution: A* must prove it by emptying OPEN."""
    order = ["h0", "h1", "h2", "h3", "h4a", "h4"]
    lines = ["Boards with no solution (expanded nodes until OPEN is empty)",
             f"{'instance':<14}" + "".join(f"{h:>8}" for h in order)]
    for n, dens, seed in NO_SOLUTION_BOARDS:
        inst = random_instance(n, dens, seed)
        results = {h: astar(inst, h, max_expanded) for h in order}
        assert all(r.status == NO_SOLUTION for r in results.values())
        lines.append(f"{inst.name:<14}" + "".join(f"{results[h].expanded:>8}" for h in order))
        if save:
            os.makedirs(os.path.join(HERE, "instances"), exist_ok=True)
            with open(os.path.join(HERE, "instances", inst.name + ".lp"), "w", encoding="utf-8") as f:
                f.write(to_asp(inst))
            for h in order:
                buf = io.StringIO()
                with redirect_stdout(buf):
                    print_run(inst, results[h])
                save_run(buf.getvalue(), inst, results[h])
    print("\n".join(lines))
    if save:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        with open(os.path.join(RESULTS_DIR, f"experiment_nosolution_{stamp}.txt"), "w",
                  encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")


def admissibility_check(sizes=(5, 6, 7, 8), seeds=range(10), density=0.15) -> Dict[str, Tuple[int, int]]:
    """Compares every heuristic with the TRUE remaining cost on every state of
    small boards.  Returns {h: (states where h > true cost, states checked)}."""
    over = {h: 0 for h in HEURISTICS}
    total = 0
    for n in sizes:
        for seed in seeds:
            inst = random_instance(n, density, seed)
            for s in all_states(inst):
                t = true_cost(inst, s)
                total += 1
                for name, h in HEURISTICS.items():
                    if h(inst, s) > t:
                        over[name] += 1
    return {h: (over[h], total) for h in HEURISTICS}


# --------------------------------------------------------------------------
# Tests
# --------------------------------------------------------------------------
class TestModel(unittest.TestCase):
    def test_parse_example(self):
        inst = parse_asp(EXAMPLE_TEXT)
        self.assertEqual(inst.n, 4)
        self.assertEqual(inst.blocked, {(0, 0), (1, 1), (3, 2)})

    def test_task_solution_is_valid(self):
        inst = parse_asp(EXAMPLE_TEXT)
        cols = [0] * 4
        for r, c in EXAMPLE_SOLUTION:
            cols[r - 1] = c - 1
        self.assertEqual(validate_solution(inst, cols), [])

    def test_validation_catches_errors(self):
        inst = parse_asp(EXAMPLE_TEXT)
        self.assertTrue(validate_solution(inst, [0, 2, 1, 3]))      # blocked + diagonal
        self.assertTrue(validate_solution(inst, [1, 1, 3, 0]))      # same column
        self.assertTrue(validate_solution(inst, [1, 3, 0]))         # too few queens

    def test_asp_roundtrip(self):
        inst = random_instance(9, 0.2, 4)
        again = parse_asp(to_asp(inst))
        self.assertEqual((again.n, again.blocked), (inst.n, inst.blocked))

    def test_bad_block(self):
        with self.assertRaises(ValueError):
            parse_asp("num(1). num(2). block(3,1).")

    def test_safe_mask_matches_definition(self):
        rng = random.Random(1)
        for _ in range(200):
            inst = random_instance(rng.randint(4, 9), 0.15, rng.randint(0, 999))
            s = initial_state()
            for _ in range(rng.randint(0, inst.n - 1)):
                m = safe_mask(inst, s, s.k)
                if not m:
                    break
                s = s.child(inst, rng.choice(list(bits(m))))
            for r in range(s.k, inst.n):
                expect = 0
                for c in range(inst.n):
                    ok = (r, c) not in inst.blocked and all(
                        c != qc and abs(r - qr) != abs(c - qc) for qr, qc in enumerate(s.queens))
                    if ok:
                        expect |= 1 << c
                self.assertEqual(safe_mask(inst, s, r), expect)


class TestAStar(unittest.TestCase):
    def test_example_all_heuristics(self):
        inst = parse_asp(EXAMPLE_TEXT)
        for h in HEURISTICS:
            r = astar(inst, h)
            self.assertEqual(r.status, FOUND, h)
            self.assertEqual(r.cost, 4)
            self.assertEqual(validate_solution(inst, r.queens), [])

    def test_classic_queens_without_blocks(self):
        for n in (1, 4, 5, 6, 8):
            r = astar(Instance(n), "h4")
            self.assertEqual(r.status, FOUND)
            self.assertEqual(validate_solution(Instance(n), r.queens), [])

    def test_no_solution(self):
        for n in (2, 3):                                  # classic: no solution
            for h in HEURISTICS:
                self.assertEqual(astar(Instance(n), h).status, NO_SOLUTION)
        full_row = Instance(5, {(2, c) for c in range(5)})
        self.assertEqual(astar(full_row, "h4").status, NO_SOLUTION)
        self.assertEqual(astar(full_row, "h4").expanded, 0)   # h4 sees it at once

    def test_agrees_with_dfs(self):
        rng = random.Random(2)
        for _ in range(40):
            inst = random_instance(rng.randint(4, 8), rng.choice([0.1, 0.2, 0.3]), rng.randint(0, 999))
            truth = completable(inst, initial_state())
            for h in HEURISTICS:
                r = astar(inst, h)
                self.assertEqual(r.status == FOUND, truth, (inst.name, h))
                if truth:
                    self.assertEqual(validate_solution(inst, r.queens), [])

    def test_tie_break_keeps_cost(self):
        rng = random.Random(4)
        for _ in range(20):
            inst = random_instance(rng.randint(6, 12), 0.15, rng.randint(0, 999))
            a, b = astar(inst, "h4"), astar(inst, "h4a")
            self.assertEqual(a.status, b.status)
            self.assertEqual(a.cost, b.cost)

    def test_limit(self):
        r = astar(random_instance(14, 0.1, 0), "h0", max_expanded=50)
        self.assertEqual(r.status, LIMIT_REACHED)

    def test_h4_never_expands_more_than_h1(self):
        # same tie-breaking, h4 only removes hopeless subtrees
        rng = random.Random(3)
        for _ in range(30):
            inst = random_instance(rng.randint(6, 12), 0.15, rng.randint(0, 999))
            self.assertLessEqual(astar(inst, "h4a").expanded, astar(inst, "h1").expanded)


class TestHeuristics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.check = admissibility_check(sizes=(5, 6, 7), seeds=range(6))

    def test_admissible_ones_never_overestimate(self):
        for h in ("h0", "h1", "h4", "h4a"):
            self.assertEqual(self.check[h][0], 0, h)

    def test_inadmissible_ones_do_overestimate(self):
        for h in ("h2", "h3"):
            self.assertGreater(self.check[h][0], 0, h)

    def test_matching(self):
        self.assertTrue(has_perfect_matching([0b011, 0b110, 0b100]))
        self.assertFalse(has_perfect_matching([0b001, 0b001, 0b110]))   # Hall violated
        self.assertTrue(has_perfect_matching([]))

    def test_h4_is_consistent(self):
        # h(s) <= 1 + h(child) for every edge (finite values)
        rng = random.Random(5)
        for _ in range(20):
            inst = random_instance(rng.randint(5, 8), 0.15, rng.randint(0, 999))
            for s in all_states(inst):
                hs = h4_proposed(inst, s)
                for c in bits(safe_mask(inst, s, s.k)) if s.k < inst.n else []:
                    hc = h4_proposed(inst, s.child(inst, c))
                    if hs != INF and hc != INF:
                        self.assertLessEqual(hs, 1 + hc)

    def test_h4_inf_means_dead_end(self):
        rng = random.Random(6)
        for _ in range(20):
            inst = random_instance(rng.randint(5, 8), 0.2, rng.randint(0, 999))
            for s in all_states(inst):
                if h4_proposed(inst, s) == INF:
                    self.assertFalse(completable(inst, s))


# --------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Blocked N-Queens with A*")
    ap.add_argument("file", nargs="?", help="instance file with num/1 and block/2 facts")
    ap.add_argument("--example", action="store_true", help="the 4x4 example of the task")
    ap.add_argument("--n", type=int, help="random board of size N")
    ap.add_argument("--density", type=float, default=0.15, help="share of blocked squares (default 0.15)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--heuristic", choices=list(HEURISTICS), default="h4")
    ap.add_argument("--all-heuristics", action="store_true")
    ap.add_argument("--max-expanded", type=int, default=200_000)
    ap.add_argument("--time-limit", type=float, default=None)
    ap.add_argument("--save", action="store_true", help="save output in results/")
    ap.add_argument("--experiment", action="store_true")
    ap.add_argument("--admissibility", action="store_true",
                    help="compare every heuristic with the true cost on small boards")
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args(argv)

    if a.test:
        r = unittest.main(argv=[sys.argv[0], "-v"], exit=False)
        return 0 if r.result.wasSuccessful() else 1
    if a.experiment:
        experiment(a.save)
        print()
        experiment_no_solution(a.save)
        return 0
    if a.admissibility:
        for h, (over, total) in admissibility_check().items():
            print(f"{h:<3} {HEURISTIC_NAMES[h]:<38} h > true cost in {over:>6} of {total} states"
                  f"  -> {'admissible' if over == 0 else 'NOT admissible'}")
        return 0
    if a.example:
        inst = parse_asp(EXAMPLE_TEXT, "example4")
    elif a.file:
        with open(a.file, encoding="utf-8") as f:
            inst = parse_asp(f.read(), os.path.splitext(os.path.basename(a.file))[0])
    elif a.n:
        inst = random_instance(a.n, a.density, a.seed)
    else:
        ap.error("give an instance file, --example or --n")
    for h in (HEURISTICS if a.all_heuristics else [a.heuristic]):
        run_and_print(inst, h, a.max_expanded, a.time_limit, a.save)
    return 0


if __name__ == "__main__":
    sys.exit(main())
