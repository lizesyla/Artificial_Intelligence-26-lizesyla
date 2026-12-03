#!/usr/bin/env python3
"""
Seating guests at tables - SAT formulation
==========================================

Course : Artificial Intelligence - Assignment 2, Part 2

Task: 100 guests, 10 tables with 10 chairs each.  Given
    * pairs of guests who may NOT sit at the same table   (apart pairs),
    * pairs of guests who MUST sit at the same table      (together pairs),
    * the gender of every guest: at every table the difference between
      the number of men and women is at most +-3,
seat everybody.  The task asks for the SAT formula; we also build the CNF,
write it in DIMACS format and solve it with our own CDCL SAT solver.

Variables
---------
    x(g, t)  = guest g sits at table t          g = 1..G, t = 1..T
    + auxiliary variables of the cardinality (sequential counter) encodings

Clauses
-------
    (1) every guest has a table            OR_t x(g,t)                       for every g
    (2) at most one table per guest        -x(g,t) v -x(g,u)                 for g, t < u
    (3) at most S guests per table         AtMost_S { x(g,t) : g }           for every t
    (4) apart pair (a, b)                  -x(a,t) v -x(b,t)                 for every t
    (5) together pair (a, b)               -x(a,t) v x(b,t),  x(a,t) v -x(b,t)   for every t
    (6) gender: men(t) - women(t) in [-D, D]; with S chairs filled this is
        lo <= men(t) <= hi, lo = ceil((S-D)/2), hi = floor((S+D)/2)
        -> AtMost_hi { x(g,t) : g man },  AtMost_{S-lo} { x(g,t) : g woman }
    (7) symmetry breaking (optional): tables are interchangeable, so guest
        number i may only use tables 1..i      -x(i,t) for t > i
AtMost_k is encoded with Sinz's sequential counter: O(n*k) clauses and
auxiliary variables, instead of C(n, k+1) clauses of the naive encoding.

Usage (run inside the sat_seating/ folder)
------------------------------------------
    python sat_seating.py instances/party_100.txt              # solve an instance
    python sat_seating.py --generate --apart 300 --together 40 --seed 1 --save
    python sat_seating.py instances/party_100.txt --dimacs party.cnf   # write the CNF
    python sat_seating.py instances/party_100.txt --no-symmetry
    python sat_seating.py --experiment --save                  # tables of report.md
    python sat_seating.py --test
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
import sys
import time
import unittest
from contextlib import redirect_stdout
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Sequence, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS_DIR = os.path.join(HERE, "results")
INSTANCE_DIR = os.path.join(HERE, "instances")

SAT, UNSAT, UNKNOWN = "SAT", "UNSAT", "UNKNOWN"


# --------------------------------------------------------------------------
# Instance
# --------------------------------------------------------------------------
@dataclass
class Instance:
    guests: int = 100
    tables: int = 10
    seats: int = 10
    max_diff: int = 3
    gender: List[str] = field(default_factory=list)          # gender[g] in {"M", "F"}, g = 0..G-1
    apart: List[Tuple[int, int]] = field(default_factory=list)      # 0-based guest numbers
    together: List[Tuple[int, int]] = field(default_factory=list)
    name: str = "instance"

    def men(self) -> List[int]:
        return [g for g in range(self.guests) if self.gender[g] == "M"]

    def women(self) -> List[int]:
        return [g for g in range(self.guests) if self.gender[g] == "F"]

    def men_bounds(self) -> Tuple[int, int]:
        """Allowed number of men at a FULL table: |m - (S - m)| <= D."""
        lo = max(0, math.ceil((self.seats - self.max_diff) / 2))
        hi = min(self.seats, (self.seats + self.max_diff) // 2)
        return lo, hi


def guest_name(g: int) -> str:
    return f"M{g + 1}"


def parse_instance(text: str, name: str = "instance") -> Instance:
    """Format (one statement per line, '#' starts a comment):
        guests 100 / tables 10 / seats 10 / max_diff 3
        gender M1 M          (M = man, F = woman)
        apart M1 M5
        together M3 M8"""
    inst = Instance(name=name)
    genders: Dict[int, str] = {}

    def gid(tok: str) -> int:
        t = tok.upper().lstrip("M") if tok.upper().startswith("M") and tok[1:].isdigit() else tok
        g = int(t) - 1
        if not 0 <= g < inst.guests:
            raise ValueError(f"unknown guest {tok}")
        return g

    for no, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#")[0].strip()
        if not line:
            continue
        p = line.split()
        key = p[0].lower()
        try:
            if key in ("guests", "tables", "seats", "max_diff"):
                setattr(inst, key, int(p[1]))
            elif key == "gender":
                if p[2].upper() not in ("M", "F"):
                    raise ValueError("gender must be M or F")
                genders[gid(p[1])] = p[2].upper()
            elif key in ("apart", "together"):
                a, b = gid(p[1]), gid(p[2])
                if a == b:
                    raise ValueError("a pair needs two different guests")
                getattr(inst, key).append((a, b))
            else:
                raise ValueError(f"unknown keyword '{p[0]}'")
        except (IndexError, ValueError) as e:
            raise ValueError(f"line {no}: {e}") from None
    missing = [guest_name(g) for g in range(inst.guests) if g not in genders]
    if missing:
        raise ValueError(f"no gender for {', '.join(missing[:5])}{' ...' if len(missing) > 5 else ''}")
    inst.gender = [genders[g] for g in range(inst.guests)]
    return inst


def format_instance(inst: Instance) -> str:
    lines = [f"guests {inst.guests}", f"tables {inst.tables}", f"seats {inst.seats}",
             f"max_diff {inst.max_diff}", ""]
    lines += [f"gender {guest_name(g)} {inst.gender[g]}" for g in range(inst.guests)]
    lines.append("")
    lines += [f"apart {guest_name(a)} {guest_name(b)}" for a, b in inst.apart]
    lines.append("")
    lines += [f"together {guest_name(a)} {guest_name(b)}" for a, b in inst.together]
    return "\n".join(lines) + "\n"


def generate_instance(guests=100, tables=10, seats=10, max_diff=3, men=None,
                      apart=300, together=40, seed=0, name=None) -> Instance:
    """Random instance.  Together pairs form small friend groups (at most 4
    people); apart pairs never join two guests of the same group."""
    rng = random.Random(seed)
    men = guests // 2 if men is None else men
    gender = ["M"] * men + ["F"] * (guests - men)
    rng.shuffle(gender)
    group = list(range(guests))                      # union-find of together groups

    def find(x):
        while group[x] != x:
            group[x] = group[group[x]]
            x = group[x]
        return x

    size = [1] * guests
    tog: List[Tuple[int, int]] = []
    tries = 0
    while len(tog) < together and tries < 100 * together + 100:
        tries += 1
        a, b = rng.sample(range(guests), 2)
        ra, rb = find(a), find(b)
        if ra == rb or size[ra] + size[rb] > 4:
            continue
        group[ra] = rb
        size[rb] += size[ra]
        tog.append((a, b))
    seen = set()
    apr: List[Tuple[int, int]] = []
    tries = 0
    while len(apr) < apart and tries < 100 * apart + 100:
        tries += 1
        a, b = sorted(rng.sample(range(guests), 2))
        if (a, b) in seen or find(a) == find(b):
            continue
        seen.add((a, b))
        apr.append((a, b))
    return Instance(guests, tables, seats, max_diff, gender, apr, tog,
                    name or f"g{guests}_a{apart}_t{together}_s{seed}")


def validate_seating(inst: Instance, table_of: Sequence[int]) -> List[str]:
    """Independent check of a seating (table_of[g] = table of guest g)."""
    errors = []
    if len(table_of) != inst.guests:
        return [f"{len(table_of)} guests seated instead of {inst.guests}"]
    for g, t in enumerate(table_of):
        if not 0 <= t < inst.tables:
            errors.append(f"{guest_name(g)}: no valid table")
    if errors:
        return errors
    for t in range(inst.tables):
        at = [g for g in range(inst.guests) if table_of[g] == t]
        if len(at) > inst.seats:
            errors.append(f"table {t + 1}: {len(at)} guests > {inst.seats} chairs")
        m = sum(inst.gender[g] == "M" for g in at)
        if abs(m - (len(at) - m)) > inst.max_diff:
            errors.append(f"table {t + 1}: {m} men and {len(at) - m} women")
    for a, b in inst.apart:
        if table_of[a] == table_of[b]:
            errors.append(f"{guest_name(a)} and {guest_name(b)} must sit apart (table {table_of[a] + 1})")
    for a, b in inst.together:
        if table_of[a] != table_of[b]:
            errors.append(f"{guest_name(a)} and {guest_name(b)} must sit together")
    return errors


# --------------------------------------------------------------------------
# CNF construction
# --------------------------------------------------------------------------
class CNF:
    def __init__(self):
        self.nvars = 0
        self.clauses: List[List[int]] = []
        self.groups: Dict[str, int] = {}          # clause count per constraint family
        self._group = "other"

    def new_var(self) -> int:
        self.nvars += 1
        return self.nvars

    def group(self, name: str) -> None:
        self._group = name

    def add(self, clause: List[int]) -> None:
        self.clauses.append(clause)
        self.groups[self._group] = self.groups.get(self._group, 0) + 1

    def at_most(self, lits: Sequence[int], k: int) -> None:
        """Sinz's sequential counter: s(i, j) = "at least j of the first i+1
        literals are true".  2nk + n - 3k - 1 clauses, k(n-1) aux variables."""
        n = len(lits)
        if k >= n:
            return
        if k == 0:
            for x in lits:
                self.add([-x])
            return
        s = [[self.new_var() for _ in range(k)] for _ in range(n - 1)]
        self.add([-lits[0], s[0][0]])
        for j in range(1, k):
            self.add([-s[0][j]])
        for i in range(1, n - 1):
            self.add([-lits[i], s[i][0]])
            self.add([-s[i - 1][0], s[i][0]])
            for j in range(1, k):
                self.add([-lits[i], -s[i - 1][j - 1], s[i][j]])
                self.add([-s[i - 1][j], s[i][j]])
            self.add([-lits[i], -s[i - 1][k - 1]])
        self.add([-lits[n - 1], -s[n - 2][k - 1]])

    def to_dimacs(self, comments: Sequence[str] = ()) -> str:
        out = [f"c {c}" for c in comments]
        out.append(f"p cnf {self.nvars} {len(self.clauses)}")
        out += [" ".join(map(str, c)) + " 0" for c in self.clauses]
        return "\n".join(out) + "\n"


def build_cnf(inst: Instance, symmetry: bool = True) -> Tuple[CNF, List[List[int]]]:
    """Returns the CNF and x[g][t] (DIMACS variable of 'guest g at table t')."""
    G, T, S = inst.guests, inst.tables, inst.seats
    cnf = CNF()
    x = [[cnf.new_var() for _ in range(T)] for _ in range(G)]
    cnf.group("(1) every guest has a table")
    for g in range(G):
        cnf.add([x[g][t] for t in range(T)])
    cnf.group("(2) at most one table per guest")
    for g in range(G):
        for t, u in itertools.combinations(range(T), 2):
            cnf.add([-x[g][t], -x[g][u]])
    cnf.group("(3) at most S guests per table")
    for t in range(T):
        cnf.at_most([x[g][t] for g in range(G)], S)
    cnf.group("(4) apart pairs")
    for a, b in inst.apart:
        for t in range(T):
            cnf.add([-x[a][t], -x[b][t]])
    cnf.group("(5) together pairs")
    for a, b in inst.together:
        for t in range(T):
            cnf.add([-x[a][t], x[b][t]])
            cnf.add([x[a][t], -x[b][t]])
    cnf.group("(6) gender balance")
    lo, hi = inst.men_bounds()
    if G == T * S:
        # every table is full, so men(t) in [lo, hi]  <=>  men <= hi and women <= S - lo
        for t in range(T):
            cnf.at_most([x[g][t] for g in inst.men()], hi)
            cnf.at_most([x[g][t] for g in inst.women()], S - lo)
    else:
        # tables may be partly empty: |men - women| <= D needs a general
        # comparison; we use a direct pairwise counting encoding of
        # men <= women + D and women <= men + D via the counters below.
        for t in range(T):
            _diff_constraint(cnf, [x[g][t] for g in inst.men()],
                             [x[g][t] for g in inst.women()], inst.max_diff)
    if symmetry:
        cnf.group("(7) symmetry breaking")
        for g in range(min(G, T)):
            for t in range(g + 1, T):
                cnf.add([-x[g][t]])
    return cnf, x


def _unary_counter(cnf: CNF, lits: Sequence[int]) -> List[int]:
    """c[j] <-> at least j+1 of lits are true (totalizer-style, O(n^2))."""
    cur: List[int] = []
    for x in lits:
        new = [cnf.new_var() for _ in range(len(cur) + 1)]
        for j in range(len(new)):
            prev_j = cur[j] if j < len(cur) else None          # at least j+1 before
            prev_jm1 = cur[j - 1] if j >= 1 else None          # at least j before
            # new[j] <- prev_j ;  new[j] <- prev_jm1 & x  (j = 0: new[0] <- x)
            if prev_j is not None:
                cnf.add([-prev_j, new[j]])
            if j == 0:
                cnf.add([-x, new[0]])
            else:
                cnf.add([-prev_jm1, -x, new[j]])
            # new[j] -> prev_j or (prev_jm1 & x)
            if prev_j is None:                                  # j == len(cur)
                cnf.add([-new[j], x])
                if j >= 1:
                    cnf.add([-new[j], prev_jm1])
            else:
                cnf.add([-new[j], prev_j, x])
                if j >= 1:
                    cnf.add([-new[j], prev_j, prev_jm1])
        cur = new
    return cur


def _diff_constraint(cnf: CNF, a: Sequence[int], b: Sequence[int], d: int) -> None:
    """count(a) - count(b) <= d and count(b) - count(a) <= d."""
    ca, cb = _unary_counter(cnf, a), _unary_counter(cnf, b)
    for big, small in ((ca, cb), (cb, ca)):
        # count(big) >= j + d + 1  ->  count(small) >= j + 1
        for j in range(len(big)):
            need = j + 1 - d                   # big >= j+1 -> small >= j+1-d
            if need <= 0:
                continue
            if need > len(small):
                cnf.add([-big[j]])
            else:
                cnf.add([-big[j], small[need - 1]])


def precheck(inst: Instance) -> List[str]:
    """Simple COUNTING conditions that every seating needs.  They follow from
    the formula, but a SAT solver (resolution) can only prove them with an
    exponential number of steps - the same reason the pigeonhole formula is
    hard.  Checking them first gives an instant answer."""
    reasons = []
    G, T, S = inst.guests, inst.tables, inst.seats
    lo, hi = inst.men_bounds()
    if G > T * S:
        reasons.append(f"{G} guests > {T} x {S} chairs")
    if G == T * S:
        m, w = len(inst.men()), len(inst.women())
        if m > T * hi:
            reasons.append(f"{m} men > {T} tables x {hi} men")
        if w > T * (S - lo):
            reasons.append(f"{w} women > {T} tables x {S - lo} women")
    parent = list(range(G))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for a, b in inst.together:
        parent[find(a)] = find(b)
    sizes: Dict[int, int] = {}
    for g in range(G):
        sizes[find(g)] = sizes.get(find(g), 0) + 1
    big = [r for r, c in sizes.items() if c > S]
    if big:
        reasons.append(f"a 'together' group has {sizes[big[0]]} guests > {S} chairs")
    for a, b in inst.apart:
        if find(a) == find(b):
            reasons.append(f"{guest_name(a)} and {guest_name(b)} must sit apart but are in the same 'together' group")
            break
    return reasons


def decode(inst: Instance, x: List[List[int]], model: Dict[int, bool]) -> List[int]:
    table_of = []
    for g in range(inst.guests):
        ts = [t for t in range(inst.tables) if model.get(x[g][t], False)]
        table_of.append(ts[0] if len(ts) == 1 else -1)
    return table_of


# --------------------------------------------------------------------------
# CDCL SAT solver
# --------------------------------------------------------------------------
class Solver:
    """Conflict-Driven Clause Learning:
        * unit propagation with two watched literals,
        * conflict analysis to the first UIP, learned clause, backjumping,
        * VSIDS variable activity (decayed) with phase saving,
        * Luby restarts.
    Literals are DIMACS integers; internally lit l has index 2*v + (l < 0)."""

    def __init__(self, nvars: int, clauses: Sequence[Sequence[int]]):
        self.n = nvars
        self.value = [0] * (nvars + 1)          # 0 unassigned, 1 true, -1 false
        self.level = [0] * (nvars + 1)
        self.reason: List[Optional[List[int]]] = [None] * (nvars + 1)
        self.trail: List[int] = []
        self.trail_lim: List[int] = []
        self.watches: Dict[int, List[List[int]]] = {}
        self.activity = [0.0] * (nvars + 1)
        self.inc = 1.0
        self.phase = [False] * (nvars + 1)
        self.qhead = 0
        self.conflicts = self.decisions = self.propagations = 0
        self.learned = 0
        self.ok = True
        self.units: List[int] = []
        for c in clauses:
            c = list(dict.fromkeys(c))           # drop duplicate literals
            if any(-l in c for l in c):
                continue                          # tautology
            if not c:
                self.ok = False
            elif len(c) == 1:
                self.units.append(c[0])
            else:
                self._watch(c)
        # initial activity: how often a variable occurs (good first guesses)
        for c in clauses:
            for l in c:
                self.activity[abs(l)] += 1.0 / len(c)
        self.heap = [(-self.activity[v], v) for v in range(1, nvars + 1)]
        heapq.heapify(self.heap)

    def _watch(self, c: List[int]) -> None:
        self.watches.setdefault(-c[0], []).append(c)
        self.watches.setdefault(-c[1], []).append(c)

    def _val(self, lit: int) -> int:
        v = self.value[abs(lit)]
        return v if lit > 0 else -v

    def _assign(self, lit: int, reason) -> None:
        v = abs(lit)
        self.value[v] = 1 if lit > 0 else -1
        self.level[v] = len(self.trail_lim)
        self.reason[v] = reason
        self.trail.append(lit)

    def _propagate(self) -> Optional[List[int]]:
        """Returns a conflicting clause or None."""
        watches, value = self.watches, self.value
        while self.qhead < len(self.trail):
            lit = self.trail[self.qhead]           # lit became true; -lit false
            self.qhead += 1
            self.propagations += 1
            ws = watches.get(lit)
            if not ws:
                continue
            i = 0
            new_ws = []
            false_lit = -lit
            while i < len(ws):
                c = ws[i]
                i += 1
                if c[0] == false_lit:
                    c[0], c[1] = c[1], c[0]
                first = c[0]
                fv = value[abs(first)]
                if (fv if first > 0 else -fv) == 1:
                    new_ws.append(c)
                    continue
                for k in range(2, len(c)):
                    lk = c[k]
                    lv = value[abs(lk)]
                    if (lv if lk > 0 else -lv) != -1:
                        c[1], c[k] = lk, c[1]
                        watches.setdefault(-lk, []).append(c)
                        break
                else:
                    new_ws.append(c)
                    if (fv if first > 0 else -fv) == -1:
                        new_ws.extend(ws[i:])
                        watches[lit] = new_ws
                        return c
                    self._assign(first, c)
            watches[lit] = new_ws
        return None

    def _analyze(self, confl: List[int]) -> Tuple[List[int], int]:
        seen = set()
        learnt = [0]
        counter = 0
        p = None
        idx = len(self.trail) - 1
        cur_level = len(self.trail_lim)
        clause = confl
        while True:
            for q in clause:
                if p is not None and q == p:
                    continue
                v = abs(q)
                if v not in seen and self.level[v] > 0:
                    seen.add(v)
                    self._bump(v)
                    if self.level[v] >= cur_level:
                        counter += 1
                    else:
                        learnt.append(q)
            while abs(self.trail[idx]) not in seen:
                idx -= 1
            p = self.trail[idx]
            idx -= 1
            counter -= 1
            seen.discard(abs(p))
            clause = self.reason[abs(p)]
            if counter == 0:
                break
        learnt[0] = -p
        if len(learnt) == 1:
            back = 0
        else:
            j = max(range(1, len(learnt)), key=lambda i: self.level[abs(learnt[i])])
            learnt[1], learnt[j] = learnt[j], learnt[1]
            back = self.level[abs(learnt[1])]
        self.inc *= 1.05
        return learnt, back

    def _bump(self, v: int) -> None:
        self.activity[v] += self.inc
        if self.activity[v] > 1e100:
            self.activity = [a * 1e-100 for a in self.activity]
            self.inc *= 1e-100
            self.heap = [(-self.activity[u], u) for u in range(1, self.n + 1) if self.value[u] == 0]
            heapq.heapify(self.heap)
        elif self.value[v] == 0:
            heapq.heappush(self.heap, (-self.activity[v], v))

    def _backjump(self, level: int) -> None:
        if len(self.trail_lim) <= level:
            return
        lim = self.trail_lim[level]
        heap, act = self.heap, self.activity
        for lit in self.trail[lim:]:
            v = abs(lit)
            self.phase[v] = lit > 0
            self.value[v] = 0
            self.reason[v] = None
            heapq.heappush(heap, (-act[v], v))
        del self.trail[lim:]
        del self.trail_lim[level:]
        self.qhead = len(self.trail)

    def _pick(self) -> int:
        """Unassigned variable with the highest activity (lazy heap: stale
        entries are skipped)."""
        heap, value, act = self.heap, self.value, self.activity
        while heap:
            a, v = heapq.heappop(heap)
            if value[v] == 0 and -a == act[v]:
                return v
        for v in range(1, self.n + 1):          # heap exhausted: linear fallback
            if value[v] == 0:
                return v
        return 0

    @staticmethod
    def _luby(i: int) -> int:
        k = 1
        while (1 << k) - 1 < i:
            k += 1
        while (1 << k) - 1 != i:
            i -= (1 << (k - 1)) - 1
            k = 1
            while (1 << k) - 1 < i:
                k += 1
        return 1 << (k - 1)

    def solve(self, time_limit: Optional[float] = None) -> str:
        t0 = time.perf_counter()
        if not self.ok:
            return UNSAT
        for u in self.units:
            if self._val(u) == -1:
                return UNSAT
            if self._val(u) == 0:
                self._assign(u, None)
        if self._propagate() is not None:
            return UNSAT
        restart_no, budget = 1, 100 * self._luby(1)
        since_restart = 0
        while True:
            confl = self._propagate()
            if confl is not None:
                self.conflicts += 1
                since_restart += 1
                if not self.trail_lim:
                    return UNSAT
                learnt, back = self._analyze(confl)
                self._backjump(back)
                if len(learnt) == 1:
                    self._assign(learnt[0], None)
                else:
                    self._watch(learnt)
                    self._assign(learnt[0], learnt)
                    self.learned += 1
                if time_limit and self.conflicts % 100 == 0 and time.perf_counter() - t0 > time_limit:
                    return UNKNOWN
            else:
                if since_restart >= budget:
                    restart_no += 1
                    budget = 100 * self._luby(restart_no)
                    since_restart = 0
                    self._backjump(0)
                    continue
                v = self._pick()
                if v == 0:
                    return SAT
                self.decisions += 1
                self.trail_lim.append(len(self.trail))
                self._assign(v if self.phase[v] else -v, None)

    def model(self) -> Dict[int, bool]:
        return {v: self.value[v] == 1 for v in range(1, self.n + 1)}


# --------------------------------------------------------------------------
# Running, output, experiments
# --------------------------------------------------------------------------
@dataclass
class Result:
    status: str
    table_of: Optional[List[int]] = None
    nvars: int = 0
    nclauses: int = 0
    groups: Dict[str, int] = field(default_factory=dict)
    conflicts: int = 0
    decisions: int = 0
    learned: int = 0
    build_s: float = 0.0
    solve_s: float = 0.0
    precheck: List[str] = field(default_factory=list)


def solve_instance(inst: Instance, symmetry: bool = True,
                   time_limit: Optional[float] = None, use_precheck: bool = True) -> Result:
    t0 = time.perf_counter()
    cnf, x = build_cnf(inst, symmetry)
    if use_precheck:
        reasons = precheck(inst)
        if reasons:
            return Result(UNSAT, None, cnf.nvars, len(cnf.clauses), dict(cnf.groups),
                          build_s=time.perf_counter() - t0, precheck=reasons)
    t1 = time.perf_counter()
    s = Solver(cnf.nvars, cnf.clauses)
    status = s.solve(time_limit)
    t2 = time.perf_counter()
    res = Result(status, None, cnf.nvars, len(cnf.clauses), dict(cnf.groups),
                 s.conflicts, s.decisions, s.learned, t1 - t0, t2 - t1)
    if status == SAT:
        res.table_of = decode(inst, x, s.model())
    return res


def print_run(inst: Instance, res: Result, symmetry: bool) -> None:
    lo, hi = inst.men_bounds()
    print(f"Instance : {inst.name}  ({inst.guests} guests, {inst.tables} tables x {inst.seats} chairs, "
          f"{len(inst.men())} men / {len(inst.women())} women)")
    print(f"Pairs    : {len(inst.apart)} apart, {len(inst.together)} together;  "
          f"gender difference <= {inst.max_diff}  ->  {lo}..{hi} men per full table")
    print(f"CNF      : {res.nvars} variables, {res.nclauses} clauses "
          f"(symmetry breaking {'on' if symmetry else 'off'})")
    for g, c in res.groups.items():
        print(f"           {g:<36} {c:>7} clauses")
    if res.precheck:
        print(f"Precheck : UNSAT - {'; '.join(res.precheck)}  (the SAT solver was not needed)")
    print(f"Solver   : {res.status}   {res.conflicts} conflicts, {res.decisions} decisions, "
          f"{res.learned} learned clauses")
    print(f"Time     : build {res.build_s:.2f} s, solve {res.solve_s:.2f} s")
    if res.status == SAT:
        errors = validate_seating(inst, res.table_of)
        print(f"Check    : {'all constraints satisfied' if not errors else errors}")
        print()
        for t in range(inst.tables):
            at = [g for g in range(inst.guests) if res.table_of[g] == t]
            m = sum(inst.gender[g] == "M" for g in at)
            names = " ".join(f"{guest_name(g)}{inst.gender[g].lower()}" for g in at)
            print(f"Table {t + 1:>2} ({m} M, {len(at) - m} F): {names}")
    elif res.status == UNSAT:
        print("The formula is UNSATISFIABLE: no seating meets all the conditions.")


def save_run(text: str, inst: Instance, res: Result, symmetry: bool, tag_extra: str = "") -> str:
    os.makedirs(RESULTS_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    tag = f"{inst.name}{tag_extra}_{stamp}"
    with open(os.path.join(RESULTS_DIR, tag + ".txt"), "w", encoding="utf-8") as f:
        f.write(text)
    row = {"timestamp": stamp, "instance": inst.name, "guests": inst.guests,
           "tables": inst.tables, "seats": inst.seats, "max_diff": inst.max_diff,
           "men": len(inst.men()), "apart": len(inst.apart), "together": len(inst.together),
           "symmetry": symmetry, "status": res.status, "vars": res.nvars,
           "clauses": res.nclauses, "conflicts": res.conflicts, "decisions": res.decisions,
           "build_s": f"{res.build_s:.3f}", "solve_s": f"{res.solve_s:.3f}",
           "python": sys.version.split()[0]}
    path = os.path.join(RESULTS_DIR, "runs.csv")
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(row))
        if new:
            w.writeheader()
        w.writerow(row)
    return tag


def run_and_print(inst, symmetry, time_limit, save, dimacs=None, use_precheck=True) -> Result:
    if dimacs:
        cnf, _ = build_cnf(inst, symmetry)
        with open(dimacs, "w", encoding="utf-8") as f:
            f.write(cnf.to_dimacs([f"seating instance {inst.name}",
                                   f"x(g,t) = (g-1)*{inst.tables} + t  for guest g, table t (1-based)"]))
        print(f"CNF written to {dimacs} ({cnf.nvars} variables, {len(cnf.clauses)} clauses)")
    res = solve_instance(inst, symmetry, time_limit, use_precheck)
    buf = io.StringIO()
    with redirect_stdout(buf):
        print_run(inst, res, symmetry)
    print(buf.getvalue(), end="")
    if save:
        tag = save_run(buf.getvalue(), inst, res, symmetry, "" if symmetry else "_nosym")
        print(f"\nSaved: results/{tag}.txt")
    return res


def experiment(save: bool) -> None:
    lines: List[str] = []

    def out(s=""):
        print(s, flush=True)
        lines.append(s)

    def run(inst, symmetry=True, limit=120, use_precheck=True):
        res = solve_instance(inst, symmetry, limit, use_precheck)
        if res.status == SAT:
            assert not validate_seating(inst, res.table_of)
        if save:
            os.makedirs(INSTANCE_DIR, exist_ok=True)
            with open(os.path.join(INSTANCE_DIR, inst.name + ".txt"), "w", encoding="utf-8") as f:
                f.write(format_instance(inst))
            buf = io.StringIO()
            with redirect_stdout(buf):
                print_run(inst, res, symmetry)
            save_run(buf.getvalue(), inst, res, symmetry,
                     ("" if symmetry else "_nosym") + ("" if use_precheck else "_noprecheck"))
        return res

    head = f"{'instance':<22}{'men':>4}{'apart':>6}{'tog.':>5}{'sym':>5}{'pre':>6}{'vars':>7}{'clauses':>9}" \
           f"{'answer':>8}{'confl.':>8}{'build s':>8}{'solve s':>8}"

    def row(inst, res, symmetry=True):
        pre = "UNSAT" if res.precheck else "ok"
        out(f"{inst.name:<22}{len(inst.men()):>4}{len(inst.apart):>6}{len(inst.together):>5}"
            f"{'on' if symmetry else 'off':>5}{pre:>6}{res.nvars:>7}{res.nclauses:>9}{res.status:>8}"
            f"{res.conflicts:>8}{res.build_s:>8.2f}{res.solve_s:>8.2f}")

    out("1) More and more apart pairs (100 guests, 50 men, 40 together pairs, seeds 0-1, limit 120 s)")
    out(head)
    for a in (0, 200, 400, 600, 800, 900, 1000, 1100, 1200, 1400):
        for seed in (0, 1):
            inst = generate_instance(apart=a, together=40, seed=seed)
            row(inst, run(inst))
    out()
    out("2) Gender: the number of men (max 6 men and 6 women per table -> 40..60 men)")
    out(head)
    for m in (40, 50, 55, 60):
        inst = generate_instance(men=m, apart=300, together=40, seed=1, name=f"men{m}_a300_t40_s1")
        row(inst, run(inst))
    for m in (61, 70):
        inst = generate_instance(men=m, apart=300, together=40, seed=1, name=f"men{m}_a300_t40_s1")
        row(inst, run(inst))
        out("  same instance without the counting precheck (SAT solver alone, limit 60 s):")
        row(inst, run(inst, limit=60, use_precheck=False))
    out()
    out("3) Contradictory pairs (UNSAT on purpose)")
    out(head)
    inst = generate_instance(apart=300, together=40, seed=2, name="conflict_pair")
    a, b = inst.together[0]
    inst.apart.append((a, b))                       # must sit together AND apart
    row(inst, run(inst))
    row(inst, run(inst, use_precheck=False))
    inst = generate_instance(apart=0, together=0, seed=3, name="group_of_11")
    inst.together = [(0, g) for g in range(1, 11)]  # 11 friends, 10 chairs
    row(inst, run(inst))
    row(inst, run(inst, use_precheck=False))
    out()
    out("4) Effect of symmetry breaking (same instances, seeds 0-2, limit 120 s)")
    out(head)
    for seed in range(3):
        inst = generate_instance(apart=800, together=40, seed=seed)
        row(inst, run(inst, True), True)
        row(inst, run(inst, False), False)
    out()
    out("5) Symmetry breaking on UNSAT instances (limit 120 s)")
    out(head)
    for a, seed in ((1100, 1), (1200, 1), (1200, 0)):
        inst = generate_instance(apart=a, together=40, seed=seed)
        row(inst, run(inst, True), True)
        row(inst, run(inst, False), False)
    if save:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        with open(os.path.join(RESULTS_DIR, f"experiment_{stamp}.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")


# --------------------------------------------------------------------------
# Tests
# --------------------------------------------------------------------------
def brute_force(inst: Instance) -> bool:
    """Tries every assignment of guests to tables (tiny instances only)."""
    for table_of in itertools.product(range(inst.tables), repeat=inst.guests):
        if not validate_seating(inst, list(table_of)):
            return True
    return False


def solve_cnf(nvars, clauses):
    s = Solver(nvars, [list(c) for c in clauses])
    return s.solve(), s.model()


class TestSolver(unittest.TestCase):
    def test_small_formulas(self):
        self.assertEqual(solve_cnf(1, [[1], [-1]])[0], UNSAT)
        self.assertEqual(solve_cnf(2, [[1, 2], [-1], [-2, 1]])[0], UNSAT)
        st, m = solve_cnf(3, [[1, 2], [-1, 3], [-3]])
        self.assertEqual(st, SAT)
        self.assertTrue(m[2] and not m[1] and not m[3])

    def test_pigeonhole_unsat(self):
        # 5 pigeons, 4 holes
        p, h = 5, 4
        var = lambda i, j: i * h + j + 1
        cls = [[var(i, j) for j in range(h)] for i in range(p)]
        cls += [[-var(i, j), -var(k, j)] for j in range(h) for i, k in itertools.combinations(range(p), 2)]
        self.assertEqual(solve_cnf(p * h, cls)[0], UNSAT)

    def test_random_3sat_against_brute_force(self):
        rng = random.Random(1)
        for _ in range(150):
            n = rng.randint(3, 10)
            cls = [[rng.choice([-1, 1]) * rng.randint(1, n) for _ in range(3)]
                   for _ in range(rng.randint(1, 5 * n))]
            truth = any(all(any((l > 0) == bits[abs(l) - 1] for l in c) for c in cls)
                        for bits in itertools.product([False, True], repeat=n))
            st, m = solve_cnf(n, cls)
            self.assertEqual(st == SAT, truth)
            if st == SAT:
                self.assertTrue(all(any(m[abs(l)] == (l > 0) for l in c) for c in cls))


class TestEncoding(unittest.TestCase):
    def test_at_most_k_exact(self):
        # for every n <= 7, k, the counter accepts exactly the assignments with <= k true
        for n in range(1, 8):
            for k in range(0, n + 1):
                cnf = CNF()
                xs = [cnf.new_var() for _ in range(n)]
                cnf.at_most(xs, k)
                for bits in itertools.product([False, True], repeat=n):
                    fixed = [[x if b else -x] for x, b in zip(xs, bits)]
                    st, _ = solve_cnf(cnf.nvars, cnf.clauses + fixed)
                    self.assertEqual(st == SAT, sum(bits) <= k, (n, k, bits))

    def test_diff_constraint_exact(self):
        for na, nb, d in ((3, 2, 0), (3, 3, 1), (4, 2, 2), (2, 4, 1)):
            cnf = CNF()
            a = [cnf.new_var() for _ in range(na)]
            b = [cnf.new_var() for _ in range(nb)]
            _diff_constraint(cnf, a, b, d)
            for bits in itertools.product([False, True], repeat=na + nb):
                fixed = [[v if bt else -v] for v, bt in zip(a + b, bits)]
                st, _ = solve_cnf(cnf.nvars, cnf.clauses + fixed)
                self.assertEqual(st == SAT, abs(sum(bits[:na]) - sum(bits[na:])) <= d)

    def test_men_bounds(self):
        self.assertEqual(Instance(seats=10, max_diff=3).men_bounds(), (4, 6))
        self.assertEqual(Instance(seats=10, max_diff=0).men_bounds(), (5, 5))
        self.assertEqual(Instance(seats=9, max_diff=3).men_bounds(), (3, 6))

    def test_symmetry_breaking_is_safe(self):
        rng = random.Random(4)
        for _ in range(25):
            inst = generate_instance(guests=6, tables=3, seats=2, max_diff=rng.choice([0, 2]),
                                     apart=rng.randint(0, 6), together=rng.randint(0, 2),
                                     seed=rng.randint(0, 999))
            a = solve_instance(inst, True).status
            b = solve_instance(inst, False).status
            self.assertEqual(a, b)

    def test_against_brute_force(self):
        rng = random.Random(5)
        for _ in range(40):
            G, T = rng.choice([(4, 2), (6, 2), (6, 3), (5, 3)])
            S = rng.choice([G // T, G // T + 1]) if G % T == 0 else G // T + 1
            inst = generate_instance(guests=G, tables=T, seats=S, max_diff=rng.choice([0, 1, 2]),
                                     men=rng.randint(0, G), apart=rng.randint(0, 5),
                                     together=rng.randint(0, 2), seed=rng.randint(0, 999))
            res = solve_instance(inst, symmetry=rng.random() < 0.5)
            self.assertEqual(res.status == SAT, brute_force(inst), inst)
            if res.status == SAT:
                self.assertEqual(validate_seating(inst, res.table_of), [])


class TestProblem(unittest.TestCase):
    def test_parse_roundtrip(self):
        inst = generate_instance(apart=50, together=10, seed=7)
        again = parse_instance(format_instance(inst))
        self.assertEqual((again.gender, again.apart, again.together),
                         (inst.gender, inst.apart, inst.together))

    def test_parse_errors(self):
        with self.assertRaises(ValueError):
            parse_instance("guests 2\ngender M1 M\n")                 # M2 has no gender
        with self.assertRaises(ValueError):
            parse_instance("guests 2\ngender M1 M\ngender M2 X\n")
        with self.assertRaises(ValueError):
            parse_instance("guests 2\ngender M1 M\ngender M2 F\napart M1 M3\n")

    def test_validation(self):
        inst = Instance(4, 2, 2, 0, ["M", "F", "M", "F"], [(0, 2)], [(0, 1)])
        self.assertEqual(validate_seating(inst, [0, 0, 1, 1]), [])
        self.assertTrue(validate_seating(inst, [0, 1, 1, 0]))         # together broken
        self.assertTrue(validate_seating(inst, [0, 0, 0, 1]))         # 3 at a table, apart broken

    def test_full_size_instance(self):
        inst = generate_instance(apart=300, together=40, seed=11)
        res = solve_instance(inst)
        self.assertEqual(res.status, SAT)
        self.assertEqual(validate_seating(inst, res.table_of), [])

    def test_unsat_cases(self):
        inst = generate_instance(men=61, apart=0, together=0, seed=0)     # > 6 men at some table
        res = solve_instance(inst)
        self.assertEqual(res.status, UNSAT)
        self.assertTrue(res.precheck)
        inst = generate_instance(apart=0, together=0, seed=0)
        inst.together = [(0, g) for g in range(1, 11)]                    # 11 friends
        self.assertEqual(solve_instance(inst).status, UNSAT)
        self.assertEqual(solve_instance(inst, use_precheck=False).status, UNSAT)   # SAT proves it too
        inst = generate_instance(apart=100, together=20, seed=0)
        inst.apart.append(inst.together[0])                               # together AND apart
        self.assertEqual(solve_instance(inst, use_precheck=False).status, UNSAT)

    def test_precheck_never_wrong(self):
        rng = random.Random(8)
        for _ in range(40):
            G, T = rng.choice([(4, 2), (6, 2), (6, 3)])
            inst = generate_instance(guests=G, tables=T, seats=G // T, max_diff=rng.choice([0, 1, 2]),
                                     men=rng.randint(0, G), apart=rng.randint(0, 4),
                                     together=rng.randint(0, 3), seed=rng.randint(0, 999))
            if precheck(inst):
                self.assertFalse(brute_force(inst))

    def test_dimacs(self):
        cnf, _ = build_cnf(generate_instance(apart=10, together=2, seed=0))
        text = cnf.to_dimacs(["test"])
        head = [l for l in text.splitlines() if l.startswith("p ")][0].split()
        self.assertEqual((int(head[2]), int(head[3])), (cnf.nvars, len(cnf.clauses)))
        self.assertTrue(all(l.endswith(" 0") for l in text.splitlines() if l and l[0] not in "cp"))


# --------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Seating guests at tables with SAT")
    ap.add_argument("file", nargs="?", help="instance file")
    ap.add_argument("--generate", action="store_true", help="random instance")
    ap.add_argument("--guests", type=int, default=100)
    ap.add_argument("--tables", type=int, default=10)
    ap.add_argument("--seats", type=int, default=10)
    ap.add_argument("--max-diff", type=int, default=3)
    ap.add_argument("--men", type=int, default=None)
    ap.add_argument("--apart", type=int, default=300)
    ap.add_argument("--together", type=int, default=40)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--no-symmetry", action="store_true")
    ap.add_argument("--no-precheck", action="store_true", help="skip the counting precheck")
    ap.add_argument("--time-limit", type=float, default=None)
    ap.add_argument("--dimacs", metavar="FILE", help="also write the CNF in DIMACS format")
    ap.add_argument("--write-instance", metavar="FILE", help="write the (generated) instance")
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
    if a.file:
        with open(a.file, encoding="utf-8") as f:
            inst = parse_instance(f.read(), os.path.splitext(os.path.basename(a.file))[0])
    elif a.generate:
        inst = generate_instance(a.guests, a.tables, a.seats, a.max_diff, a.men,
                                 a.apart, a.together, a.seed)
    else:
        ap.error("give an instance file or --generate")
    if a.write_instance:
        with open(a.write_instance, "w", encoding="utf-8") as f:
            f.write(format_instance(inst))
    run_and_print(inst, not a.no_symmetry, a.time_limit, a.save, a.dimacs, not a.no_precheck)
    return 0


if __name__ == "__main__":
    sys.exit(main())
