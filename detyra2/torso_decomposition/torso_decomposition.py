#!/usr/bin/env python3
"""
Torso Decompositions - Metaheuristics (Local Search)
====================================================

Course : Artificial Intelligence - Assignment 2, Part 4
Problem: ESA SpOC-3, Challenge 1 "Torso Decompositions"
         https://optimise.esa.int/challenge/spoc-3-torso-decompositions/About
         data + description: https://github.com/esa/SpOC3

Task (short version)
--------------------
Input : a connected undirected graph G with vertices 0..n-1.
Output: decision vectors x = [p_1, ..., p_n, t]
        - p_1..p_n is a PERMUTATION of the vertices,
        - t in {0..n-1} is a threshold; the last n - t vertices are the TORSO.
The permutation orients every edge from the earlier to the later vertex.
Scanning left to right, every vertex u makes its out-neighbours a clique
(new "fill" edges).  The WIDTH of the torso is the largest out-degree of a
torso vertex in the filled graph.

Two objectives (a Pareto problem):
    1. torso size n - t  -> as LARGE as possible  (t as small as possible)
    2. torso width       -> as SMALL as possible
Up to 20 vectors may be submitted; they are scored with the HYPERVOLUME of
the points (t, width).  If any elimination step has out-degree > 500,
the vector counts as width 501 (official rule).

How we solve it
---------------
* Fast evaluation: the elimination game on bitsets indexed by POSITION.
  One evaluation of a permutation gives the width for EVERY t at once
  (width(t) = max out-degree among positions t..n-1, a suffix maximum).
* Constructions: random, degree-ascending, MIN-DEGREE elimination and
  MIN-FRONTIER (grow one region, always adding the vertex that brings the
  fewest new vertices into its boundary).
* Metaheuristics:
      grasp - GRASP construction phase: many randomised min-frontier
              constructions (restricted candidate list of size rcl)
      hc    - Hill Climbing (accepts equal or better neighbours)
      sa    - Simulated Annealing (accepts a worse neighbour with prob. e^(d/T))
  hc and sa start from the best GRASP construction.  Two neighbourhoods:
      rebuild - ruin & recreate: keep a random prefix, rebuild the rest
                with the randomised min-frontier greedy   (default)
      insert  - small moves: move / swap vertices, move the "bottleneck"
                vertex (the one that sets the width) out of the torso
  Objective of the search: the hypervolume of the whole width curve.
* An ARCHIVE keeps, for every t, the smallest width ever seen (with its
  permutation).  At the end an exact dynamic program picks the 20 archive
  points with the largest hypervolume -> the submission.

Usage (run inside the torso_decomposition/ folder)
--------------------------------------------------
    python torso_decomposition.py easy                          # SA + rebuild (default)
    python torso_decomposition.py medium --algorithm hc --progress 500
    python torso_decomposition.py hard --time 120 --save        # save output + submission
    python torso_decomposition.py easy --algorithm sa --neighbourhood insert
    python torso_decomposition.py easy --algorithm greedy --start mindeg
    python torso_decomposition.py easy --algorithm grasp --starts 50
    python torso_decomposition.py easy --verify results/best_submission_easy.json
    python torso_decomposition.py --experiment --save           # tables of report.md
    python torso_decomposition.py --test
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import os
import random
import sys
import time
import unittest
from contextlib import redirect_stdout
from dataclasses import dataclass, field
from datetime import datetime
from itertools import combinations
from typing import Dict, List, Optional, Sequence, Tuple
import heapq

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data")
RESULTS_DIR = os.path.join(HERE, "results")

WIDTH_CAP = 501          # widths > 500 are scored as 501 (challenge rules)
# Official scoring (ESA graph_torso_udp + pygmo): hypervolume of the points
# (t, width), both minimised, against the reference point (n, n).  A point
# counts if t < n and width < n - also a capped point with width 501.  The
# leaderboard shows score = -HV, so MORE NEGATIVE IS BETTER.
MAX_VECTORS = 20         # at most 20 decision vectors per submission
CHALLENGE_ID = "spoc-3-torso-decompositions"
PROBLEM_IDS = {"easy": "small-graph", "medium": "medium-graph", "hard": "large-graph"}

try:                                  # int.bit_count exists from Python 3.10
    popcount = int.bit_count
except AttributeError:                # pragma: no cover - Python 3.8 / 3.9
    def popcount(x: int) -> int:
        return bin(x).count("1")


# --------------------------------------------------------------------------
# Graph
# --------------------------------------------------------------------------
@dataclass
class Graph:
    n: int
    adj: List[List[int]]
    name: str = "graph"

    @property
    def m(self) -> int:
        return sum(len(a) for a in self.adj) // 2


def graph_from_edges(edges: Sequence[Tuple[int, int]], name: str = "graph") -> Graph:
    es = set()
    for a, b in edges:
        if a != b:
            es.add((min(a, b), max(a, b)))
    n = max(max(e) for e in es) + 1
    adj: List[List[int]] = [[] for _ in range(n)]
    for a, b in sorted(es):
        adj[a].append(b)
        adj[b].append(a)
    return Graph(n, adj, name)


def load_graph(name_or_path: str) -> Graph:
    """'easy' / 'medium' / 'hard' or a path to an edge-list file."""
    path = name_or_path
    if name_or_path in PROBLEM_IDS:
        path = os.path.join(DATA_DIR, name_or_path + ".gr")
    edges = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            parts = line.split()
            if len(parts) >= 2 and not line.startswith(("#", "%")):
                edges.append((int(parts[0]), int(parts[1])))
    name = os.path.splitext(os.path.basename(path))[0]
    return graph_from_edges(edges, name)


# The 10-vertex example of the challenge description.
EXAMPLE_EDGES = [(0, 1), (0, 2), (1, 6), (2, 8), (3, 8), (3, 9), (4, 5), (4, 6), (4, 7)]
EXAMPLE_X = [0, 1, 2, 4, 5, 3, 6, 8, 9, 7, 6]       # torso size 4, width 2


# --------------------------------------------------------------------------
# Decision vectors and evaluation
# --------------------------------------------------------------------------
def validate_vector(x: Sequence[int], n: int) -> List[str]:
    errors = []
    if len(x) != n + 1:
        return [f"length {len(x)} != n + 1 = {n + 1}"]
    if any(not isinstance(v, int) for v in x):
        errors.append("all entries must be integers")
        return errors
    perm, t = list(x[:n]), x[n]
    if sorted(perm) != list(range(n)):
        errors.append("the first n entries are not a permutation of 0..n-1")
    if not 0 <= t <= n - 1:
        errors.append(f"threshold t = {t} is outside 0..{n - 1}")
    return errors


def out_degrees(g: Graph, perm: Sequence[int]) -> List[int]:
    """Elimination game.  Returns out[i] = out-degree (in the filled graph)
    of the vertex at POSITION i.

    hi[i] is a bitset of the positions > i adjacent to position i.  When the
    vertex at position i is processed, its out-neighbourhood H must become a
    clique.  It is enough to give H \\ {m} to the EARLIEST member m of H
    (lowest set bit): when m is processed later, it passes them on again.
    This produces exactly the filled graph of the challenge."""
    n = g.n
    pos = [0] * n
    for i, v in enumerate(perm):
        pos[v] = i
    hi = [0] * n
    adj = g.adj
    for i, v in enumerate(perm):
        mask = 0
        for w in adj[v]:
            p = pos[w]
            if p > i:
                mask |= 1 << p
        hi[i] = mask
    out = [0] * n
    for i in range(n):
        h = hi[i]
        if h:
            d = popcount(h)
            out[i] = d
            if d > 1:
                low = h & -h
                m = low.bit_length() - 1
                hi[m] |= h ^ low
    return out


def out_degrees_naive(g: Graph, perm: Sequence[int]) -> List[int]:
    """Literal implementation of the description (for the tests only)."""
    pos = {v: i for i, v in enumerate(perm)}
    nb = [set(a) for a in g.adj]
    out = []
    for u in perm:
        outs = [w for w in nb[u] if pos[w] > pos[u]]
        for v, w in combinations(outs, 2):
            nb[v].add(w)
            nb[w].add(v)
        out.append(len(outs))
    return out


def width_curve(out: Sequence[int]) -> List[int]:
    """w[t] = width of the torso made of positions t..n-1.
    Official rule (ESA graph_torso_udp): the cap of 500 applies to EVERY
    elimination step, also to the steps before t.  If any step of the
    permutation has out-degree > 500, the vector scores width 501 for every t."""
    n = len(out)
    if n and max(out) >= WIDTH_CAP:
        return [WIDTH_CAP] * n
    w = [0] * n
    best = 0
    for i in range(n - 1, -1, -1):
        if out[i] > best:
            best = out[i]
        w[i] = best
    return w


def fitness(g: Graph, x: Sequence[int]) -> Tuple[int, int]:
    """(t, width) of one decision vector - both to be minimised."""
    errors = validate_vector(x, g.n)
    if errors:
        raise ValueError("; ".join(errors))
    t = x[g.n]
    return t, width_curve(out_degrees(g, x[:g.n]))[t]


def curve_area(w: Sequence[int]) -> int:
    """Hypervolume of ALL points (t, w[t]) w.r.t. the reference (n, n).
    w is non-increasing, so the dominated area is a sum of unit columns."""
    n = len(w)
    return sum(n - v for v in w if v < n)


def search_value(out: Sequence[int], w: Optional[Sequence[int]] = None) -> int:
    """Objective of the local search (to maximise).
    Feasible permutation (every step <= 500): the curve hypervolume.
    Infeasible one (some step > 500): officially it is width 501 for every t,
    a flat curve; we subtract how far the steps go over 500, so that the
    search is pulled back to feasibility instead of wandering on the plateau."""
    n = len(out)
    excess = sum(o - (WIDTH_CAP - 1) for o in out if o >= WIDTH_CAP)
    if excess:
        return max(0, n - WIDTH_CAP) * n - excess
    return curve_area(w if w is not None else width_curve(out))


def hypervolume(points: Sequence[Tuple[int, int]], n: int) -> int:
    """Exact 2-D hypervolume of (t, width) points, both minimised, against
    the official reference point (n, n)."""
    pts = sorted(set((t, w) for t, w in points if t < n and w < n))
    area, best_w = 0, n
    for k, (t, w) in enumerate(pts):
        if w < best_w:
            best_w = w
        t_next = pts[k + 1][0] if k + 1 < len(pts) else n
        area += (t_next - t) * (n - best_w)
    return area


def official_score(area: int) -> int:
    """The number shown on the ESA leaderboard: minus the hypervolume."""
    return -area


def normalised(area: float, n: int) -> float:
    """Hypervolume as a share of the whole box n x n (0..1)."""
    return area / (n * n)


# --------------------------------------------------------------------------
# Archive (best width for every t) and the final 20-point selection
# --------------------------------------------------------------------------
class Archive:
    def __init__(self, n: int):
        self.n = n
        self.best = [n + WIDTH_CAP] * n          # "nothing yet" (worse than any width)
        self.perm: List[Optional[Tuple[int, ...]]] = [None] * n
        self.updates = 0

    def add(self, perm: Sequence[int], w: Sequence[int]) -> bool:
        snap = None
        improved = False
        best = self.best
        for t in range(self.n):
            if w[t] < best[t]:
                if snap is None:
                    snap = tuple(perm)
                best[t] = w[t]
                self.perm[t] = snap
                improved = True
        if improved:
            self.updates += 1
        return improved

    def merge(self, other: "Archive") -> None:
        for t in range(self.n):
            if other.best[t] < self.best[t]:
                self.best[t] = other.best[t]
                self.perm[t] = other.perm[t]

    def pareto(self) -> List[Tuple[int, int]]:
        """Non-dominated (t, width) points, t ascending, width descending."""
        pts, last = [], self.n                  # only points with width < n count
        for t in range(self.n):
            if self.best[t] < last:
                pts.append((t, self.best[t]))
                last = self.best[t]
        return pts

    def area(self) -> int:
        return hypervolume(self.pareto(), self.n)

    def add_point(self, t: int, w: int, perm: Sequence[int]) -> bool:
        if w < self.best[t]:
            self.best[t] = w
            self.perm[t] = tuple(perm)
            return True
        return False

    def add_submission(self, g: Graph, path: str) -> None:
        """Adds the whole width curve of every vector of a submission file."""
        with open(path, encoding="utf-8") as f:
            vectors = json.load(f)[0]["decisionVector"]
        for x in vectors:
            perm = x[:g.n]
            self.add(perm, width_curve(out_degrees(g, perm)))

    def score(self) -> int:
        """Official score of the best 20 points of the archive."""
        return official_score(hypervolume(select_points(self.pareto(), self.n), self.n))


def select_points(pareto: List[Tuple[int, int]], n: int, k: int = MAX_VECTORS
                  ) -> List[Tuple[int, int]]:
    """Exact DP: choose <= k of the Pareto points with maximum hypervolume.
    g[c][i] = best area when point i is the leftmost chosen and c points are
    used from i to the right."""
    P = len(pareto)
    if P <= k:
        return list(pareto)
    ts = [p[0] for p in pareto]
    hs = [n - p[1] for p in pareto]
    NEG = -1
    g = [[(n - ts[i]) * hs[i] for i in range(P)]]
    choice: List[List[int]] = [[-1] * P]
    for c in range(2, k + 1):
        prev = g[-1]
        row, ch = [NEG] * P, [-1] * P
        for i in range(P):
            ti, hi_ = ts[i], hs[i]
            best, arg = NEG, -1
            for l in range(i + 1, P):
                if prev[l] < 0:
                    continue
                val = (ts[l] - ti) * hi_ + prev[l]
                if val > best:
                    best, arg = val, l
            row[i], ch[i] = best, arg
        g.append(row)
        choice.append(ch)
    c = k
    i = max(range(P), key=lambda j: g[c - 1][j])
    chosen = []
    while i != -1 and c >= 1:
        chosen.append(pareto[i])
        i = choice[c - 1][i]
        c -= 1
    return chosen


def submission_vectors(arch: Archive, k: int = MAX_VECTORS) -> List[List[int]]:
    pts = select_points(arch.pareto(), arch.n, k)
    return [list(arch.perm[t]) + [t] for t, _ in pts]


def write_submission(vectors: List[List[int]], instance: str, path: str) -> None:
    problem = PROBLEM_IDS.get(instance, instance)
    data = [{"decisionVector": vectors, "problem": problem, "challenge": CHALLENGE_ID}]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)


def verify_submission(g: Graph, path: str) -> Tuple[List[Tuple[int, int]], int]:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    vectors = data[0]["decisionVector"]
    if len(vectors) > MAX_VECTORS:
        raise ValueError(f"{len(vectors)} vectors > {MAX_VECTORS}")
    pts = [fitness(g, x) for x in vectors]
    return pts, hypervolume(pts, g.n)


# --------------------------------------------------------------------------
# Constructive starting permutations
# --------------------------------------------------------------------------
def start_random(g: Graph, rng: random.Random) -> List[int]:
    p = list(range(g.n))
    rng.shuffle(p)
    return p


def start_degree(g: Graph, rng: random.Random) -> List[int]:
    """Static degree: low-degree vertices first (they leave early), the
    high-degree "core" at the end."""
    keys = {v: (len(g.adj[v]), rng.random()) for v in range(g.n)}
    return sorted(range(g.n), key=keys.__getitem__)


def start_min_degree(g: Graph, rng: random.Random) -> List[int]:
    """Greedy MIN-DEGREE elimination: repeatedly eliminate the vertex with
    the fewest remaining neighbours (ties at random) and turn its
    neighbourhood into a clique.  Out-degree in the result = degree at the
    moment of elimination, so the greedy keeps the out-degrees small."""
    n = g.n
    nb = [0] * n
    for v in range(n):
        for w in g.adj[v]:
            nb[v] |= 1 << w
    deg = [popcount(x) for x in nb]
    heap = [(deg[v], rng.random(), v) for v in range(n)]
    heapq.heapify(heap)
    alive = [True] * n
    order = []
    while heap:
        d, _, u = heapq.heappop(heap)
        if not alive[u] or d != deg[u]:
            continue
        alive[u] = False
        order.append(u)
        N = nb[u]
        rest = N
        while rest:
            low = rest & -rest
            w = low.bit_length() - 1
            rest ^= low
            nb[w] = (nb[w] | N) & ~low & ~(1 << u)
            deg[w] = popcount(nb[w])
            heapq.heappush(heap, (deg[w], rng.random(), w))
    return order


def frontier_build(g: Graph, prefix: Sequence[int], rng: random.Random,
                   rcl: int = 1) -> List[int]:
    """Greedy MIN-FRONTIER construction, continued after a given prefix.

    The vertices placed so far form a region R; the frontier F is the set of
    vertices outside R that touch R.  The out-degree of a new vertex is the
    size of the boundary of its component, so a small frontier means small
    out-degrees.  At every step we add the frontier vertex that brings the
    FEWEST new vertices into the frontier (randomised among the `rcl` best -
    restricted candidate list of GRASP).  newcnt[v] = number of neighbours
    of v that are still untouched (neither in R nor in F)."""
    n, adj = g.n, g.adj
    state = [0] * n                 # 0 untouched, 1 frontier, 2 placed
    newcnt = [len(a) for a in adj]
    heap: List[Tuple[int, float, int]] = []
    push, pop = heapq.heappush, heapq.heappop

    def touch(w: int) -> None:      # w leaves the "untouched" state
        for v in adj[w]:
            newcnt[v] -= 1
            if state[v] == 1:
                push(heap, (newcnt[v], rng.random(), v))

    def place(u: int) -> None:
        if state[u] == 0:
            touch(u)
        state[u] = 2
        for w in adj[u]:
            if state[w] == 0:
                state[w] = 1
                touch(w)
                push(heap, (newcnt[w], rng.random(), w))

    for u in prefix:
        place(u)
    order = list(prefix)
    while len(order) < n:
        cand: List[Tuple[int, float, int]] = []
        while heap and len(cand) < rcl:
            item = pop(heap)
            c, _, v = item
            if state[v] == 1 and c == newcnt[v] and all(x[2] != v for x in cand):
                cand.append(item)
        if cand:
            k = rng.randrange(len(cand)) if len(cand) > 1 else 0
            u = cand[k][2]
            for j, item in enumerate(cand):
                if j != k:
                    push(heap, item)
        else:                       # empty frontier: random new start vertex
            u = rng.choice([v for v in range(n) if state[v] == 0])
        place(u)
        order.append(u)
    return order


def start_frontier(g: Graph, rng: random.Random) -> List[int]:
    return frontier_build(g, [], rng, 1)


STARTS = {"random": start_random, "degree": start_degree, "mindeg": start_min_degree,
          "frontier": start_frontier}


# --------------------------------------------------------------------------
# Local search: neighbourhood and the two metaheuristics
# --------------------------------------------------------------------------
@dataclass
class Config:
    instance: str = "easy"
    algorithm: str = "sa"           # greedy | grasp | hc | sa | ne
    start: str = "frontier"         # construction used by greedy / grasp / the start of hc, sa
    neighbourhood: str = "rebuild"  # rebuild (ruin & recreate) | insert (small moves)
    iters: int = 3000
    time_limit: Optional[float] = None
    seed: int = 0
    starts: int = 10                # GRASP constructions (also the start of hc / sa)
    rcl: int = 2                    # restricted candidate list in the rebuild
    window: int = 50                # max distance of insert / swap moves
    p_start: float = 0.05           # SA: P(accept an average worsening) at the start
    t_end_ratio: float = 1e-3       # SA: T_end = T_start * ratio
    report_every: int = 0


@dataclass
class Result:
    cfg: Config
    graph: Graph
    archive: Archive
    start_area: int                 # curve hypervolume of the starting permutation
    start_curve: List[int]
    final_curve: List[int]
    iterations: int = 0
    accepted: int = 0
    seconds: float = 0.0
    t_start: float = 0.0
    history: List[Tuple[int, int, int]] = field(default_factory=list)
    ne_generations: int = 0
    ne_evaluations: int = 0


class Move:
    """Insert move: the vertex at position i goes to position j."""
    __slots__ = ("i", "j")

    def __init__(self, i: int, j: int):
        self.i, self.j = i, j

    def apply(self, perm: List[int]) -> None:
        perm.insert(self.j, perm.pop(self.i))

    def undo(self, perm: List[int]) -> None:
        perm.insert(self.i, perm.pop(self.j))


class Swap:
    __slots__ = ("i", "j")

    def __init__(self, i: int, j: int):
        self.i, self.j = i, j

    def apply(self, perm: List[int]) -> None:
        perm[self.i], perm[self.j] = perm[self.j], perm[self.i]

    undo = apply


def suffix_argmax(out: Sequence[int]) -> List[int]:
    """arg[c] = position of the largest out-degree among positions c..n-1."""
    n = len(out)
    arg = [0] * n
    best, b = -1, n - 1
    for i in range(n - 1, -1, -1):
        if out[i] > best:
            best, b = out[i], i
        arg[i] = b
    return arg


class PositionAdjacency:
    """Incremental evaluation for the small moves.

    A[i] is the bitset of the POSITIONS of all neighbours of the vertex at
    position i.  An insert move only renumbers the positions inside the window
    [min(i,j), max(i,j)], so every mask is updated with a few shifts instead of
    being rebuilt from the edge list (which costs O(m): 254 000 edges in hard).
    A swap only touches the masks of the neighbours of the two vertices."""

    def __init__(self, g: Graph, perm: Sequence[int]):
        n = g.n
        self.perm = list(perm)
        pos = [0] * n
        for i, v in enumerate(self.perm):
            pos[v] = i
        A = [0] * n
        for i, v in enumerate(self.perm):
            m = 0
            for w in g.adj[v]:
                m |= 1 << pos[w]
            A[i] = m
        self.A = A

    def out_degrees(self) -> List[int]:
        """Same elimination game as out_degrees(), starting from A."""
        A = self.A
        n = len(A)
        hi = [(A[i] >> (i + 1)) << (i + 1) for i in range(n)]
        out = [0] * n
        for i in range(n):
            h = hi[i]
            if h:
                d = popcount(h)
                out[i] = d
                if d > 1:
                    low = h & -h
                    m = low.bit_length() - 1
                    hi[m] |= h ^ low
        return out

    def insert(self, i: int, j: int) -> None:
        """The vertex at position i moves to position j."""
        if i == j:
            return
        A = self.A
        if i > j:                                   # earlier: [j, i-1] -> +1, i -> j
            lo_mask = (1 << j) - 1
            win = (1 << (i - j + 1)) - 1
            mid = (1 << (i - j)) - 1
            for k in range(len(A)):
                x = A[k]
                if (x >> j) & win:
                    A[k] = ((x & lo_mask) | ((x >> (i + 1)) << (i + 1))
                            | (((x >> j) & mid) << (j + 1)) | (((x >> i) & 1) << j))
        else:                                       # later: [i+1, j] -> -1, i -> j
            lo_mask = (1 << i) - 1
            win = (1 << (j - i + 1)) - 1
            mid = (1 << (j - i)) - 1
            for k in range(len(A)):
                x = A[k]
                if (x >> i) & win:
                    A[k] = ((x & lo_mask) | ((x >> (j + 1)) << (j + 1))
                            | (((x >> (i + 1)) & mid) << i) | (((x >> i) & 1) << j))
        A.insert(j, A.pop(i))
        self.perm.insert(j, self.perm.pop(i))

    def swap(self, i: int, j: int) -> None:
        if i == j:
            return
        A = self.A
        bi, bj = 1 << i, 1 << j
        affected = A[i] | A[j]
        while affected:
            low = affected & -affected
            affected ^= low
            k = low.bit_length() - 1
            x = A[k]
            if bool(x & bi) != bool(x & bj):
                A[k] = x ^ bi ^ bj
        A[i], A[j] = A[j], A[i]
        self.perm[i], self.perm[j] = self.perm[j], self.perm[i]


def propose_small(n: int, arg: Sequence[int], rng: random.Random, window: int):
    """Small neighbourhood ("insert"): 50 % bottleneck moves - for a random
    threshold c, the vertex that sets the torso width is moved out of the
    torso: ANYWHERE before c (45 %), just before c (35 %), or a little further
    right (20 %); 30 % insert moves near the vertex; 20 % swaps."""
    r = rng.random()
    if r < 0.5:
        c = rng.randrange(1, n)
        p = arg[c]
        q = rng.random()
        if q < 0.45:
            j = rng.randrange(0, c)
        elif q < 0.8:
            j = rng.randrange(max(0, c - window), c)
        else:
            j = rng.randrange(p, min(n, p + window))
        return Move(p, j)
    i = rng.randrange(n)
    j = min(n - 1, max(0, i + rng.randint(-window, window)))
    if i == j:
        j = (i + 1) % n
    return Move(i, j) if r < 0.8 else Swap(i, j)


def neighbour_rebuild(g: Graph, perm: List[int], rng: random.Random, rcl: int) -> List[int]:
    """Large neighbourhood ("rebuild", ruin & recreate): keep a random prefix
    perm[:k] and rebuild the rest with the randomised min-frontier greedy."""
    k = rng.randrange(g.n)
    return frontier_build(g, perm[:k], rng, rcl)


def grasp(g: Graph, cfg: Config, rng: random.Random, archive: Archive) -> List[int]:
    """GRASP construction phase: `starts` randomised constructions; every one
    goes to the archive; returns the one with the best curve."""
    best, best_perm = -1, None
    for s in range(max(1, cfg.starts)):
        if cfg.start == "frontier":
            # first one purely greedy, the rest with the candidate list
            perm = frontier_build(g, [], rng, 1 if s == 0 else cfg.rcl)
        else:
            perm = STARTS[cfg.start](g, rng)
        w = width_curve(out_degrees(g, perm))
        archive.add(perm, w)
        if curve_area(w) > best:
            best, best_perm = curve_area(w), perm
    return best_perm


# --------------------------------------------------------------------------
# Neuro-evolution: a small graph network ranks the vertices, ES evolves it
# --------------------------------------------------------------------------
def core_numbers(g: Graph) -> List[int]:
    """k-core number of every vertex (bucket algorithm, O(m))."""
    n = g.n
    deg = [len(a) for a in g.adj]
    md = max(deg) if n else 0
    bins = [[] for _ in range(md + 1)]
    for v in range(n):
        bins[deg[v]].append(v)
    core = [0] * n
    done = [False] * n
    cur = 0
    for d in range(md + 1):
        stack = bins[d]
        while stack:
            v = stack.pop()
            if done[v] or deg[v] != d:
                continue
            done[v] = True
            cur = max(cur, d)
            core[v] = cur
            for w in g.adj[v]:
                if not done[w] and deg[w] > d:
                    deg[w] -= 1
                    bins[deg[w]].append(w)
                    if deg[w] < d:
                        stack.append(w)
    return core


class VertexRanker:
    """score(v) = base_rank(v) + sum_h out_h * tanh(x_v . W_h + mean_{u~v} x_u . U_h + b_h)

    x_v are 5 standardised features of the vertex (degree, core number, rank
    and out-degree in the base order, mean neighbour degree); the second term
    passes information along the EDGES (mean over the neighbours).  The
    permutation is the vertices sorted by score.  With all weights 0 the
    ranker returns exactly the base order (the best GRASP construction)."""

    H = 6

    def __init__(self, g: Graph, base: Sequence[int]):
        n = g.n
        self.n = n
        pos = [0] * n
        for i, v in enumerate(base):
            pos[v] = i
        out = out_degrees(g, base)
        core = core_numbers(g)
        deg = [len(a) for a in g.adj]
        raw = []
        for v in range(n):
            nd = sum(deg[u] for u in g.adj[v]) / max(1, deg[v])
            raw.append([math.log1p(deg[v]), core[v], pos[v] / n, out[pos[v]], math.log1p(nd)])
        F = len(raw[0])
        for f in range(F):                       # standardise every feature
            col = [r[f] for r in raw]
            mu = sum(col) / n
            sd = math.sqrt(sum((c - mu) ** 2 for c in col) / n) or 1.0
            for r in raw:
                r[f] = (r[f] - mu) / sd
        self.X = raw
        self.M = [[sum(raw[u][f] for u in g.adj[v]) / max(1, deg[v]) for f in range(F)]
                  for v in range(n)]             # mean over the neighbours (edges)
        self.base = [pos[v] / n for v in range(n)]
        self.F = F
        self.size = 2 * F * self.H + 2 * self.H  # W, U, b, out

    def order(self, theta: Sequence[float]) -> List[int]:
        F, H = self.F, self.H
        W = theta[:F * H]
        U = theta[F * H:2 * F * H]
        b = theta[2 * F * H:2 * F * H + H]
        o = theta[2 * F * H + H:]
        score = []
        for v in range(self.n):
            x, m = self.X[v], self.M[v]
            s = self.base[v]
            for h in range(H):
                z = b[h]
                for f in range(F):
                    z += x[f] * W[f * H + h] + m[f] * U[f * H + h]
                s += o[h] * math.tanh(z)
            score.append((s, v))
        score.sort()
        return [v for _, v in score]


def neuro_evolution(g: Graph, base: Sequence[int], rng: random.Random, archive: Archive,
                    seconds: float, pairs: int = 6, sigma: float = 0.05,
                    lr: float = 0.03) -> Tuple[List[int], int, int]:
    """Evolution strategy with antithetic sampling and rank-based fitness:
    theta <- theta + lr / (pairs * sigma) * sum_k (r(theta + sigma e_k) - r(theta - sigma e_k)) e_k
    Fitness = curve hypervolume of the permutation the ranker produces.
    Returns (best permutation, generations, evaluations)."""
    net = VertexRanker(g, base)
    theta = [0.0] * net.size
    best_perm = list(net.order(theta))
    out = out_degrees(g, best_perm)
    w = width_curve(out)
    archive.add(best_perm, w)
    best = search_value(out, w)
    t0 = time.perf_counter()
    gens = evals = 0
    while time.perf_counter() - t0 < seconds:
        eps = [[rng.gauss(0, 1) for _ in range(net.size)] for _ in range(pairs)]
        fits = []
        for e in eps:
            for sign in (1, -1):
                th = [t + sign * sigma * x for t, x in zip(theta, e)]
                perm = net.order(th)
                out = out_degrees(g, perm)
                w = width_curve(out)
                archive.add(perm, w)
                f = search_value(out, w)
                evals += 1
                fits.append(f)
                if f > best:
                    best, best_perm = f, perm
        order = sorted(range(len(fits)), key=fits.__getitem__)
        rank = [0.0] * len(fits)
        for r, k in enumerate(order):            # centred ranks in [-0.5, 0.5]
            rank[k] = r / (len(fits) - 1) - 0.5 if len(fits) > 1 else 0.0
        for k, e in enumerate(eps):
            diff = rank[2 * k] - rank[2 * k + 1]
            for i in range(net.size):
                theta[i] += lr / (pairs * sigma) * diff * e[i]
        gens += 1
    return best_perm, gens, evals


def local_search(g: Graph, cfg: Config, rng: random.Random, perm: List[int],
                 archive: Archive, log=None) -> Result:
    """Hill Climbing (hc) or Simulated Annealing (sa) on permutations.
    Objective: curve hypervolume (maximise).  Every evaluated neighbour is
    offered to the archive, accepted or not."""
    n = g.n
    out = out_degrees(g, perm)
    w = width_curve(out)
    arg = suffix_argmax(out)
    cur = search_value(out, w)
    archive.add(perm, w)
    res = Result(cfg, g, archive, curve_area(w), w, w)
    sa = cfg.algorithm in ("sa", "ne")
    rebuild = cfg.neighbourhood == "rebuild"
    state = None if rebuild else PositionAdjacency(g, perm)
    if state is not None:
        perm = state.perm

    def apply_move(mv):
        if isinstance(mv, Move):
            state.insert(mv.i, mv.j)
        else:
            state.swap(mv.i, mv.j)

    def undo_move(mv):
        if isinstance(mv, Move):
            state.insert(mv.j, mv.i)
        else:
            state.swap(mv.i, mv.j)

    def neighbour():
        """returns (new_perm, move): small moves change the state in place."""
        if rebuild:
            return neighbour_rebuild(g, perm, rng, cfg.rcl), None
        mv = propose_small(n, arg, rng, cfg.window)
        apply_move(mv)
        return state.perm, mv

    def evaluate(cand):
        return state.out_degrees() if state is not None else out_degrees(g, cand)

    # SA start temperature: the median worsening of 30 random neighbours is
    # accepted with probability p_start.
    T0 = 0.0
    if sa:
        worse = []
        for _ in range(60):
            cand, mv = neighbour()
            o = evaluate(cand)
            d = search_value(o) - cur
            if mv:
                undo_move(mv)
            if d < 0 and max(o) < WIDTH_CAP:    # moves that break the cap do not count
                worse.append(-d)
        # median, not mean: a few moves that break the 500 cap would dominate the mean
        worse.sort()
        T0 = worse[len(worse) // 2] / math.log(1 / cfg.p_start) if worse else 1.0
    res.t_start = T0
    T_end = T0 * cfg.t_end_ratio

    t0 = time.perf_counter()
    it = 0
    while True:
        frac_it = it / cfg.iters if cfg.iters else 0.0
        frac_t = (time.perf_counter() - t0) / cfg.time_limit if cfg.time_limit else 0.0
        frac = max(frac_it, frac_t)
        if frac >= 1.0:
            break
        it += 1
        cand, mv = neighbour()
        new_out = evaluate(cand)
        new_w = width_curve(new_out)
        new = search_value(new_out, new_w)
        archive.add(cand, new_w)
        d = new - cur
        if d >= 0:
            accept = True
        elif sa:
            T = T0 * (T_end / T0) ** frac
            accept = rng.random() < math.exp(d / T)
        else:
            accept = False
        if accept:
            if rebuild:
                perm = cand
            out, w, cur = new_out, new_w, new
            if not rebuild:
                arg = suffix_argmax(out)
            res.accepted += 1
        elif mv:
            undo_move(mv)
        if cfg.report_every and it % cfg.report_every == 0:
            hv20 = hypervolume(select_points(archive.pareto(), n), n)
            res.history.append((it, cur, hv20))
            if log:
                log(f"  iter {it:>6}  current curve HV = {normalised(cur, n):.4f}   "
                    f"score of the best 20 points = {official_score(hv20):,}")
    res.iterations = it
    res.seconds = time.perf_counter() - t0
    res.final_curve = w
    return res


def solve(cfg: Config, g: Optional[Graph] = None, log=None,
          start_perm: Optional[Sequence[int]] = None) -> Result:
    g = g or load_graph(cfg.instance)
    rng = random.Random(cfg.seed)
    t0 = time.perf_counter()
    archive = Archive(g.n)
    if start_perm is not None and cfg.algorithm in ("hc", "sa"):
        res = local_search(g, cfg, rng, list(start_perm), archive, log)
        res.seconds = time.perf_counter() - t0
        return res
    if cfg.algorithm == "ne":
        # GRASP -> neuro-evolution (half of the budget) -> SA with small moves
        budget = cfg.time_limit or 60.0
        base = list(start_perm) if start_perm is not None else grasp(g, cfg, rng, archive)
        best, gens, evals = neuro_evolution(g, base, rng, archive, budget / 2)
        sa_cfg = Config(**{**cfg.__dict__, "algorithm": "sa", "neighbourhood": "insert",
                           "iters": 0, "time_limit": max(1.0, budget - (time.perf_counter() - t0))})
        res = local_search(g, sa_cfg, rng, best, archive, log)
        res.cfg = cfg
        res.ne_generations, res.ne_evaluations = gens, evals
        res.seconds = time.perf_counter() - t0
        return res
    if cfg.algorithm == "greedy":
        perm = STARTS[cfg.start](g, rng)
        w = width_curve(out_degrees(g, perm))
        archive.add(perm, w)
        res = Result(cfg, g, archive, curve_area(w), w, w)
    elif cfg.algorithm == "grasp":
        perm = grasp(g, cfg, rng, archive)
        w = width_curve(out_degrees(g, perm))
        res = Result(cfg, g, archive, curve_area(w), w, w)
    else:
        perm = grasp(g, cfg, rng, archive)
        res = local_search(g, cfg, rng, list(perm), archive, log)
    res.seconds = time.perf_counter() - t0
    return res


# --------------------------------------------------------------------------
# Output, saving, experiments
# --------------------------------------------------------------------------
def method_name(cfg: Config) -> str:
    if cfg.algorithm in ("hc", "sa"):
        return f"{cfg.algorithm}/{cfg.neighbourhood}"
    if cfg.algorithm == "ne":
        return "ne+sa/insert"
    return f"{cfg.algorithm}/{cfg.start}"


def print_run(res: Result) -> List[List[int]]:
    g, cfg, arch = res.graph, res.cfg, res.archive
    vectors = submission_vectors(arch)
    pts = [(x[-1], arch.best[x[-1]]) for x in vectors]
    hv20 = hypervolume(pts, g.n)
    print(f"Instance : {g.name}  (n = {g.n} nodes, m = {g.m} edges)")
    line = f"Algorithm: {cfg.algorithm}   start: {cfg.start}   seed: {cfg.seed}"
    if cfg.algorithm in ("grasp", "hc", "sa", "ne"):
        line += f"   GRASP starts: {cfg.starts}"
    if cfg.algorithm in ("hc", "sa"):
        line += f"   neighbourhood: {cfg.neighbourhood}"
    print(line)
    if cfg.algorithm == "ne":
        print(f"Neuro-ev.: {res.ne_generations} generations, {res.ne_evaluations} networks evaluated")
    if cfg.algorithm in ("hc", "sa", "ne"):
        print(f"Search   : {res.iterations} iterations, {res.accepted} accepted"
              + (f", T0 = {res.t_start:.1f}" if cfg.algorithm in ("sa", "ne") else ""))
    print(f"Time     : {res.seconds:.1f} s")
    print(f"Width of the whole permutation (t = 0): start {res.start_curve[0]}, "
          f"best {min(arch.best[0], WIDTH_CAP)}")
    print(f"Curve hypervolume (normalised): start {normalised(res.start_area, g.n):.4f}"
          f" -> final {normalised(curve_area(res.final_curve), g.n):.4f}")
    print(f"Archive  : {len(arch.pareto())} Pareto points, HV(all) = "
          f"{normalised(arch.area(), g.n):.4f}")
    print(f"Submission: {len(vectors)} vectors, hypervolume = {hv20:,} "
          f"(normalised {normalised(hv20, g.n):.4f})")
    print(f"SCORE (as on the ESA leaderboard, -hypervolume): {official_score(hv20):,}")
    print()
    print("    t   torso size   width")
    for t, wd in sorted(pts):
        print(f"{t:>5}   {g.n - t:>10}   {wd:>5}")
    return vectors


def save_run(text: str, res: Result, vectors: List[List[int]], submission: bool = True) -> str:
    os.makedirs(RESULTS_DIR, exist_ok=True)
    cfg, g, arch = res.cfg, res.graph, res.archive
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    tag = f"{cfg.instance}_{method_name(cfg).replace('/', '-')}_s{cfg.seed}_{stamp}"
    with open(os.path.join(RESULTS_DIR, tag + ".txt"), "w", encoding="utf-8") as f:
        f.write(text)
    if submission:
        sub_dir = os.path.join(RESULTS_DIR, "submissions")
        os.makedirs(sub_dir, exist_ok=True)
        write_submission(vectors, cfg.instance, os.path.join(sub_dir, tag + ".json"))
    pts = [(x[-1], arch.best[x[-1]]) for x in vectors]
    hv20 = hypervolume(pts, g.n)
    row = {
        "timestamp": stamp, "instance": cfg.instance, "n": g.n, "m": g.m,
        "algorithm": cfg.algorithm, "start": cfg.start,
        "neighbourhood": cfg.neighbourhood if cfg.algorithm in ("hc", "sa") else
        ("insert" if cfg.algorithm == "ne" else ""),
        "seed": cfg.seed, "iters": res.iterations, "seconds": f"{res.seconds:.1f}",
        "width_t0_start": res.start_curve[0], "width_t0_best": min(arch.best[0], WIDTH_CAP),
        "curve_hv_start": f"{normalised(res.start_area, g.n):.4f}",
        "curve_hv_final": f"{normalised(curve_area(res.final_curve), g.n):.4f}",
        "hv20": hv20, "hv20_norm": f"{normalised(hv20, g.n):.4f}", "score": official_score(hv20),
        "python": sys.version.split()[0],
    }
    csv_path = os.path.join(RESULTS_DIR, "runs.csv")
    new = not os.path.exists(csv_path)
    with open(csv_path, "a", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(row))
        if new:
            wr.writeheader()
        wr.writerow(row)
    return tag


def run_and_print(cfg: Config, save: bool, g: Optional[Graph] = None, verbose=True) -> Result:
    buf = io.StringIO()
    log = None
    if verbose and cfg.report_every:
        def log(s):
            print(s, flush=True)
            buf.write(s + "\n")
    res = solve(cfg, g, log)
    tmp = io.StringIO()
    with redirect_stdout(tmp):
        vectors = print_run(res)
    if verbose:
        print(tmp.getvalue(), end="")
    buf.write(tmp.getvalue())
    if save:
        tag = save_run(buf.getvalue(), res, vectors)
        if verbose:
            print(f"\nSaved: results/{tag}.txt and results/submissions/{tag}.json")
    return res


DEFAULT_ITERS = {"easy": 3000, "medium": 3000, "hard": 300}


def default_iters(g: Graph, instance: str) -> int:
    return DEFAULT_ITERS.get(instance, 300 if g.n > 2000 or g.m > 50000 else 3000)


def experiment(save: bool, instances=("easy", "medium", "hard"), seeds=(0, 1, 2)) -> None:
    """The tables of report.md.  Same seeds and iteration budgets for every
    metaheuristic, so the comparison is fair."""
    lines: List[str] = []

    def out(s=""):
        print(s, flush=True)
        lines.append(s)

    methods = [("greedy", s, "rebuild") for s in ("random", "degree", "mindeg", "frontier")]
    methods += [("grasp", "frontier", "rebuild"), ("hc", "frontier", "rebuild"),
                ("sa", "frontier", "rebuild"), ("sa", "frontier", "insert")]
    for inst in instances:
        g = load_graph(inst)
        iters = default_iters(g, inst)
        out(f"=== {inst}: n = {g.n}, m = {g.m}, local search budget = {iters} iterations ===")
        out(f"{'method':<18}{'seed':>5}{'w(t=0)':>8}{'curve HV':>10}{'score':>12}{'sec':>8}")
        combined = Archive(g.n)
        summary: Dict[str, List[float]] = {}
        for alg, start, nbh in methods:
            for s in seeds:
                cfg = Config(inst, alg, start, nbh, iters=iters, seed=s)
                r = solve(cfg, g)
                combined.merge(r.archive)
                vectors = submission_vectors(r.archive)
                pts = [(x[-1], r.archive.best[x[-1]]) for x in vectors]
                score = official_score(hypervolume(pts, g.n))
                name = method_name(cfg)
                summary.setdefault(name, []).append(score)
                out(f"{name:<18}{s:>5}{min(r.archive.best[0], WIDTH_CAP):>8}"
                    f"{normalised(curve_area(r.final_curve), g.n):>10.4f}"
                    f"{score:>12,}{r.seconds:>8.1f}")
                if save:
                    buf = io.StringIO()
                    with redirect_stdout(buf):
                        print_run(r)
                    save_run(buf.getvalue(), r, vectors, submission=False)
        out("")
        out(f"{'method':<18}{'mean score':>13}{'best score':>13}")
        for name, vals in summary.items():
            out(f"{name:<18}{round(sum(vals) / len(vals)):>13,}{min(vals):>13,}")
        vectors = submission_vectors(combined)
        pts = [(x[-1], combined.best[x[-1]]) for x in vectors]
        out(f"{'all runs combined':<18}{'':>13}{official_score(hypervolume(pts, g.n)):>13,}")
        if save:
            os.makedirs(RESULTS_DIR, exist_ok=True)
            path = os.path.join(RESULTS_DIR, f"best_submission_{inst}.json")
            if os.path.exists(path):                 # never lose an earlier, better front
                combined.add_submission(g, path)
                vectors = submission_vectors(combined)
                pts = [(x[-1], combined.best[x[-1]]) for x in vectors]
            write_submission(vectors, inst, path)
            out(f"best submission -> results/best_submission_{inst}.json "
                f"(score {combined.score():,}, merged with the earlier file)")
        out("    t   torso size   width")
        for t, wd in sorted(pts):
            out(f"{t:>5}   {g.n - t:>10}   {wd:>5}")
        out()
        if save:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            with open(os.path.join(RESULTS_DIR, f"experiment_{inst}_{stamp}.txt"), "w",
                      encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
            lines.clear()


def experiment_timed(save: bool, instances=("easy", "medium", "hard"), seconds: float = 60,
                     seeds=(0, 1, 2)) -> None:
    """Equal TIME for every method (the fair comparison once the evaluation
    speeds differ): sa/rebuild, hc/insert, sa/insert and ne (+ sa/insert)."""
    methods = [("sa", "rebuild"), ("hc", "insert"), ("sa", "insert"), ("ne", "insert")]
    lines: List[str] = []

    def out(s=""):
        print(s, flush=True)
        lines.append(s)

    for inst in instances:
        g = load_graph(inst)
        out(f"=== {inst}: n = {g.n}, m = {g.m}, {seconds:.0f} s per run ===")
        out(f"{'method':<16}{'seed':>5}{'iters':>8}{'w(t=0)':>8}{'score':>14}")
        combined = Archive(g.n)
        summary: Dict[str, List[int]] = {}
        for alg, nbh in methods:
            for sd in seeds:
                cfg = Config(inst, alg, "frontier", nbh, iters=0, time_limit=seconds, seed=sd)
                r = solve(cfg, g)
                combined.merge(r.archive)
                score = r.archive.score()
                name = method_name(cfg)
                summary.setdefault(name, []).append(score)
                out(f"{name:<16}{sd:>5}{r.iterations:>8}{min(r.archive.best[0], WIDTH_CAP):>8}{score:>14,}")
                if save:
                    buf = io.StringIO()
                    with redirect_stdout(buf):
                        vectors = print_run(r)
                    save_run(buf.getvalue(), r, vectors, submission=False)
        out("")
        out(f"{'method':<16}{'mean score':>14}{'best score':>14}")
        for name, vals in summary.items():
            out(f"{name:<16}{round(sum(vals) / len(vals)):>14,}{min(vals):>14,}")
        out(f"{'all runs':<16}{'':>14}{combined.score():>14,}")
        if save:
            path = os.path.join(RESULTS_DIR, f"best_submission_{inst}.json")
            if os.path.exists(path):
                combined.add_submission(g, path)
            write_submission(submission_vectors(combined), inst, path)
            out(f"best submission (merged with the earlier file): {combined.score():,}")
        out()
        if save:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            with open(os.path.join(RESULTS_DIR, f"experiment_timed_{inst}_{stamp}.txt"), "w",
                      encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
            lines.clear()


# --------------------------------------------------------------------------
# Long runs (hours, several CPU cores): laptop or Kaggle
# --------------------------------------------------------------------------
_GRAPHS: Dict[str, Graph] = {}

LONG_PLAN = [("sa", "insert"), ("hc", "insert"), ("ne", "insert"), ("sa", "rebuild")]


def _long_task(args):
    instance, alg, nbh, seed, seconds, start = args
    if instance not in _GRAPHS:
        _GRAPHS[instance] = load_graph(instance)
    g = _GRAPHS[instance]
    cfg = Config(instance, alg, "frontier", nbh, iters=0, time_limit=seconds, seed=seed)
    res = solve(cfg, g, start_perm=start)
    arch = res.archive
    entries = [(t, w, list(arch.perm[t])) for t, w in arch.pareto()]
    return alg, nbh, seed, entries, arch.score(), res.seconds


def long_run(instance: str, minutes: float, workers: int, run_minutes: float,
             out_path: Optional[str] = None, seed: int = 0) -> int:
    """Runs many searches of `run_minutes` each, `workers` at a time, until
    `minutes` have passed.  The methods take turns (LONG_PLAN); half of the
    hc / sa runs start from a permutation of the best front found so far.
    All fronts are merged, and the submission file is rewritten every time
    the official score improves - nothing is lost if the run is stopped."""
    import multiprocessing as mp
    g = load_graph(instance)
    out_path = out_path or os.path.join(RESULTS_DIR, f"best_submission_{os.path.basename(instance).split('.')[0]}.json")
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    arch = Archive(g.n)
    if os.path.exists(out_path):
        arch.add_submission(g, out_path)
    best = arch.score() if arch.pareto() else 0
    rng = random.Random(seed)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = os.path.join(RESULTS_DIR, f"long_{os.path.basename(instance).split('.')[0]}_{stamp}.txt")
    os.makedirs(RESULTS_DIR, exist_ok=True)

    def log(line):
        print(line, flush=True)
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    log(f"Long run on {instance} (n = {g.n}): {minutes:.0f} min, {workers} workers, "
        f"{run_minutes:.0f} min per run.  Start score: {best:,}")
    deadline = time.time() + minutes * 60
    k = 0

    def make_task():
        nonlocal k
        alg, nbh = LONG_PLAN[k % len(LONG_PLAN)]
        start = None
        pts = arch.pareto()
        if pts and alg in ("hc", "sa") and rng.random() < 0.5:
            start = list(arch.perm[rng.choice(pts)[0]])
        secs = max(10.0, min(run_minutes * 60, deadline - time.time()))
        k += 1
        return (instance, alg, nbh, seed * 100_000 + k, secs, start)

    with mp.Pool(workers) as pool:
        active = []
        while True:
            while len(active) < workers and time.time() < deadline - 10:
                active.append(pool.apply_async(_long_task, (make_task(),)))
            if not active:
                break
            time.sleep(1)
            for r in [x for x in active if x.ready()]:
                active.remove(r)
                alg, nbh, sd, entries, run_score, secs = r.get()
                for t, w, perm in entries:
                    arch.add_point(t, w, perm)
                new = arch.score()
                mark = ""
                if new < best:
                    best = new
                    write_submission(submission_vectors(arch), os.path.basename(instance).split('.')[0], out_path)
                    mark = "  -> new best, submission saved"
                log(f"{datetime.now():%H:%M:%S}  {alg}/{nbh:<8} seed {sd:<8} {secs:6.0f} s  "
                    f"run score {run_score:>14,}   best {best:>14,}{mark}")
    log(f"Finished.  Best score {best:,}  ({out_path})")
    return best


# --------------------------------------------------------------------------
# Tests
# --------------------------------------------------------------------------
def random_connected_graph(n: int, extra: int, rng: random.Random) -> Graph:
    edges = [(v, rng.randrange(v)) for v in range(1, n)]
    for _ in range(extra):
        a, b = rng.randrange(n), rng.randrange(n)
        edges.append((a, b))
    return graph_from_edges(edges)


class TestEvaluation(unittest.TestCase):
    def test_challenge_example(self):
        g = graph_from_edges(EXAMPLE_EDGES)
        self.assertEqual(g.n, 10)
        t, w = fitness(g, EXAMPLE_X)
        self.assertEqual((g.n - t, w), (4, 2))        # torso size 4, width 2

    def test_fast_equals_naive(self):
        rng = random.Random(1)
        for _ in range(60):
            g = random_connected_graph(rng.randint(2, 25), rng.randint(0, 40), rng)
            p = start_random(g, rng)
            self.assertEqual(out_degrees(g, p), out_degrees_naive(g, p))

    def test_validation(self):
        self.assertEqual(validate_vector(EXAMPLE_X, 10), [])
        self.assertTrue(validate_vector(EXAMPLE_X[:-1], 10))
        self.assertTrue(validate_vector([0, 0, 2, 4, 5, 3, 6, 8, 9, 7, 6], 10))
        self.assertTrue(validate_vector([0, 1, 2, 4, 5, 3, 6, 8, 9, 7, 10], 10))
        with self.assertRaises(ValueError):
            fitness(graph_from_edges(EXAMPLE_EDGES), [0] * 11)

    def test_width_curve_shape(self):
        rng = random.Random(2)
        g = random_connected_graph(40, 60, rng)
        w = width_curve(out_degrees(g, start_random(g, rng)))
        self.assertEqual(w[-1], 0)                     # one-vertex torso
        self.assertTrue(all(a >= b for a, b in zip(w, w[1:])))
        self.assertTrue(all(w[t] <= g.n - 1 - t for t in range(g.n)))

    def test_width_cap(self):
        # one step over 500 anywhere -> width 501 for every t (official rule)
        self.assertEqual(width_curve([800, 3, 0]), [WIDTH_CAP] * 3)
        self.assertEqual(width_curve([500, 3, 0]), [500, 3, 0])

    def test_complete_graph(self):
        g = graph_from_edges(list(combinations(range(6), 2)))
        self.assertEqual(out_degrees(g, list(range(6))), [5, 4, 3, 2, 1, 0])


class TestHypervolume(unittest.TestCase):
    def test_simple_hypervolume(self):
        # n = 10, reference (10, 10): points (2, 5) and (5, 4): 3*5 + 5*6
        self.assertEqual(hypervolume([(2, 5), (5, 4)], 10), 45)
        self.assertEqual(hypervolume([(5, 4), (2, 5), (7, 6), (1, 10)], 10), 45)
        # a capped point (width 501) still counts when n > 501
        self.assertEqual(hypervolume([(0, 501)], 1000), 1000 * 499)
        self.assertEqual(official_score(45), -45)

    def test_curve_area_equals_hypervolume(self):
        rng = random.Random(3)
        g = random_connected_graph(30, 50, rng)
        w = width_curve(out_degrees(g, start_random(g, rng)))
        self.assertEqual(curve_area(w), hypervolume(list(enumerate(w)), g.n))

    def test_dp_selection_is_optimal(self):
        rng = random.Random(4)
        for _ in range(25):
            n = 60
            ts = sorted(rng.sample(range(n), rng.randint(1, 9)))
            ws = sorted(rng.sample(range(n), len(ts)), reverse=True)
            pareto = list(zip(ts, ws))
            k = rng.randint(1, 4)
            got = hypervolume(select_points(pareto, n, k), n)
            best = max(hypervolume(list(c), n)
                       for r in range(1, min(k, len(pareto)) + 1)
                       for c in combinations(pareto, r))
            self.assertEqual(got, best)
            self.assertLessEqual(len(select_points(pareto, n, k)), k)


class TestSearch(unittest.TestCase):
    def setUp(self):
        self.g = random_connected_graph(80, 160, random.Random(5))

    def test_starts_are_permutations(self):
        for name, f in STARTS.items():
            p = f(self.g, random.Random(0))
            self.assertEqual(sorted(p), list(range(self.g.n)), name)

    def test_min_degree_beats_random(self):
        g = load_graph("easy") if os.path.exists(os.path.join(DATA_DIR, "easy.gr")) else self.g
        md = width_curve(out_degrees(g, start_min_degree(g, random.Random(0))))
        rd = width_curve(out_degrees(g, start_random(g, random.Random(0))))
        self.assertGreater(curve_area(md), curve_area(rd))

    def test_move_undo(self):
        rng = random.Random(6)
        p = list(range(30))
        for _ in range(200):
            i, j = rng.randrange(30), rng.randrange(30)
            for mv in (Move(i, j), Swap(i, j)):
                q = p[:]
                mv.apply(q)
                self.assertEqual(sorted(q), p)
                mv.undo(q)
                self.assertEqual(p, q)

    def test_frontier_build_keeps_prefix(self):
        rng = random.Random(8)
        base = start_random(self.g, rng)
        for k in (0, 1, 30, self.g.n - 1, self.g.n):
            p = frontier_build(self.g, base[:k], rng, 2)
            self.assertEqual(p[:k], base[:k])
            self.assertEqual(sorted(p), list(range(self.g.n)))

    def test_frontier_beats_random(self):
        rng = random.Random(9)
        fr = width_curve(out_degrees(self.g, start_frontier(self.g, rng)))
        rd = width_curve(out_degrees(self.g, start_random(self.g, rng)))
        self.assertGreater(curve_area(fr), curve_area(rd))

    def test_local_search_and_archive(self):
        for alg in ("hc", "sa"):
            for nbh in ("rebuild", "insert"):
                cfg = Config("test", alg, "frontier", nbh, iters=150, seed=1, starts=3)
                res = solve(cfg, self.g)
                if alg == "hc":       # hill climbing never gets worse
                    self.assertGreaterEqual(curve_area(res.final_curve), res.start_area)
                # every archive point is reproduced by re-evaluating its vector
                for x in submission_vectors(res.archive):
                    t, w = fitness(self.g, x)
                    self.assertEqual(w, res.archive.best[t])
                # the archive is at least as good as the final permutation
                self.assertGreaterEqual(res.archive.area(), curve_area(res.final_curve))

    def test_incremental_evaluation(self):
        rng = random.Random(10)
        for _ in range(20):
            g = random_connected_graph(rng.randint(3, 40), rng.randint(0, 80), rng)
            st = PositionAdjacency(g, start_random(g, rng))
            for _ in range(40):
                i, j = rng.randrange(g.n), rng.randrange(g.n)
                (st.insert if rng.random() < 0.6 else st.swap)(i, j)
                self.assertEqual(st.A, PositionAdjacency(g, st.perm).A)
                self.assertEqual(st.out_degrees(), out_degrees(g, st.perm))

    def test_search_value(self):
        self.assertEqual(search_value([2, 1, 0]), curve_area([2, 1, 0]))
        big = [0] * 600
        big[0] = 520                                  # infeasible: worse than any feasible curve
        self.assertLess(search_value(big), search_value([0] * 600))
        big2 = list(big)
        big2[1] = 530
        self.assertLess(search_value(big2), search_value(big))   # more excess is worse

    def test_core_numbers(self):
        g = graph_from_edges(list(combinations(range(5), 2)) + [(4, 5), (5, 6)])
        self.assertEqual(core_numbers(g), [4, 4, 4, 4, 4, 1, 1])

    def test_ranker_zero_weights_is_base_order(self):
        base = start_frontier(self.g, random.Random(2))
        net = VertexRanker(self.g, base)
        self.assertEqual(net.order([0.0] * net.size), base)

    def test_neuro_evolution_run(self):
        cfg = Config("test", "ne", time_limit=2.0, seed=4, starts=2)
        res = solve(cfg, self.g)
        self.assertGreater(res.ne_evaluations, 0)
        for x in submission_vectors(res.archive):
            t, w = fitness(self.g, x)
            self.assertEqual(w, res.archive.best[t])

    def test_grasp_not_worse_than_greedy(self):
        a = solve(Config("test", "greedy", "frontier", seed=3), self.g)
        b = solve(Config("test", "grasp", "frontier", seed=3, starts=5), self.g)
        self.assertGreaterEqual(b.archive.area(), a.archive.area())

    def test_reproducible(self):
        a = solve(Config("test", "sa", iters=100, seed=7, starts=2), self.g)
        b = solve(Config("test", "sa", iters=100, seed=7, starts=2), self.g)
        self.assertEqual(a.archive.best, b.archive.best)

    def test_submission_roundtrip(self):
        import tempfile
        res = solve(Config("test", "hc", iters=100, seed=0, starts=2), self.g)
        vectors = submission_vectors(res.archive)
        self.assertLessEqual(len(vectors), MAX_VECTORS)
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "s.json")
            write_submission(vectors, "easy", path)
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            self.assertEqual(data[0]["challenge"], CHALLENGE_ID)
            self.assertEqual(data[0]["problem"], "small-graph")
            pts, hv = verify_submission(self.g, path)
        self.assertEqual(hv, hypervolume(select_points(res.archive.pareto(), self.g.n), self.g.n))


# --------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Torso Decompositions with metaheuristics (local search)")
    ap.add_argument("instance", nargs="?", default="easy",
                    help="easy | medium | hard | path to an edge list (default easy)")
    ap.add_argument("--algorithm", "-a", choices=["greedy", "grasp", "hc", "sa", "ne"], default="sa",
                    help="ne = GRASP -> neuro-evolution -> SA (needs --time, default 60 s)")
    ap.add_argument("--start", choices=list(STARTS), default="frontier",
                    help="construction for greedy / grasp (default frontier)")
    ap.add_argument("--neighbourhood", "-n", choices=["rebuild", "insert"], default="rebuild")
    ap.add_argument("--iters", type=int, default=None,
                    help="local search iterations (default 3000; 300 for hard)")
    ap.add_argument("--time", type=float, default=None, help="time limit in seconds")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--starts", type=int, default=10, help="GRASP constructions (default 10)")
    ap.add_argument("--rcl", type=int, default=2, help="candidate list size (default 2)")
    ap.add_argument("--progress", type=int, default=0, help="print progress every N iterations")
    ap.add_argument("--save", action="store_true", help="save output + submission in results/")
    ap.add_argument("--experiment", nargs="*", metavar="INSTANCE",
                    help="run the experiments of report.md (all instances if none given)")
    ap.add_argument("--verify", metavar="JSON", help="check and score a submission file")
    ap.add_argument("--experiment-timed", nargs="*", metavar="INSTANCE",
                    help="every method with the same time (--seconds per run)")
    ap.add_argument("--seconds", type=float, default=60, help="seconds per run in --experiment-timed")
    ap.add_argument("--long", type=float, metavar="MINUTES",
                    help="long run: many searches in parallel, best submission kept up to date")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2)),
                    help="parallel searches in --long (default: number of CPU cores)")
    ap.add_argument("--run-minutes", type=float, default=10, help="length of one search in --long")
    ap.add_argument("--out", metavar="JSON", help="submission file of --long "
                    "(default results/best_submission_<instance>.json)")
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args(argv)

    if a.test:
        r = unittest.main(argv=[sys.argv[0], "-v"], exit=False)
        return 0 if r.result.wasSuccessful() else 1
    if a.experiment is not None:
        experiment(a.save, tuple(a.experiment) or ("easy", "medium", "hard"))
        return 0
    if a.experiment_timed is not None:
        experiment_timed(a.save, tuple(a.experiment_timed) or ("easy", "medium", "hard"), a.seconds)
        return 0
    if a.long:
        long_run(a.instance, a.long, a.workers, a.run_minutes, a.out, a.seed)
        return 0
    g = load_graph(a.instance)
    if a.verify:
        pts, hv = verify_submission(g, a.verify)
        print(f"{len(pts)} valid vectors on {g.name} (n = {g.n})")
        for t, w in sorted(pts):
            print(f"  t = {t:>5}  torso size = {g.n - t:>5}  width = {w}")
        print(f"Hypervolume = {hv:,}  (normalised {normalised(hv, g.n):.4f})")
        print(f"SCORE (as on the ESA leaderboard): {official_score(hv):,}")
        return 0
    iters = a.iters
    if a.algorithm == "ne" and not a.time:
        a.time = 60.0
    if iters is None:
        iters = 0 if a.time else default_iters(g, a.instance)
    cfg = Config(a.instance, a.algorithm, a.start, a.neighbourhood, iters=iters,
                 time_limit=a.time, seed=a.seed, starts=a.starts, rcl=a.rcl,
                 report_every=a.progress)
    run_and_print(cfg, a.save, g)
    return 0


if __name__ == "__main__":
    sys.exit(main())
