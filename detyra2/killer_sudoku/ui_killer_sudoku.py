#!/usr/bin/env python3
"""
Killer Sudoku - visualizer for the CSP solvers (tkinter)
========================================================

    python ui_killer_sudoku.py              # open the window
    python ui_killer_sudoku.py --selftest   # check: visual search == killer_sudoku.solve()

SteppingSolver inherits killer_sudoku.Solver (same variable selection, same
value order, same forward checking, same AC-3 + cage GAC) and only replaces
the recursive search with a generator that pauses after every event.  The
self test checks that both give the same grid and the same numbers of
assignments and backtracks.

What you see
  * Grid: dashed lines = cages (sum in the top-left corner), thick lines =
    3x3 boxes.  Big blue digit = assigned by the search, big grey digit =
    fixed by propagation, yellow = the cell being assigned now, red frame =
    the value just failed (wipe-out of some domain).
  * Small digits (option "Show candidates") = the current domain of every
    open cell: watch MAC shrink them after every assignment.
  * "Compare methods" solves the puzzle with all five methods and fills the
    table - the experiment of the report, on any puzzle you like.
"""

from __future__ import annotations

import io
import os
import sys
import time
from contextlib import redirect_stdout

import killer_sudoku as ks

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
except ImportError:
    tk = None


# =============================================================================
# 1. STEP-BY-STEP SEARCH (same rules as ks.Solver)
# =============================================================================

class SteppingSolver(ks.Solver):
    """Events:
        ("init", dom)                    domains after the initial consistency
        ("try", i, v, depth)             assignment X_i = v (one node)
        ("ok", i, v, dom)                propagation / forward checking succeeded
        ("fail", i, v)                   a domain became empty -> next value
        ("backtrack", i)                 all values of X_i failed
        ("solution", grid)
        ("end", Result)
    For "bt" there are no domains: dom is None and the grid is in self.grid."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.grid = [0] * 81

    def steps(self):
        t0 = time.perf_counter()
        self.grid = [0] * 81
        try:
            if self.method == "bt":
                yield ("init", None)
                yield from self._gbt(self.grid, 0)
            else:
                dom = [ks.ALL] * 81
                if self.method in ("mac", "mac_lcv"):
                    self.prop.propagate(dom, list(range(81)))
                else:
                    self._fc_init(dom)
                yield ("init", list(dom))
                yield from self._gsearch(dom, [False] * 81, 0)
        except ks.Contradiction:
            pass
        except ks._Stop:
            pass
        r = self.res
        if r.solutions:
            r.status = ks.FOUND
            r.grid = self.first
        r.seconds = time.perf_counter() - t0
        yield ("end", r)

    def _gbt(self, grid, i):
        if i == 81:
            yield ("solution", list(grid))
            self._found(grid)
            return
        for v in range(1, 10):
            if self._consistent(grid, i, v):
                self._count()
                grid[i] = v
                yield ("try", i, v, i)
                yield ("ok", i, v, None)
                yield from self._gbt(grid, i + 1)
                grid[i] = 0
        self.res.backtracks += 1
        yield ("backtrack", i)

    def _gsearch(self, dom, asg, depth):
        i = self._select(dom, asg)
        if i < 0:
            grid = [ks.VALUE[d] for d in dom]
            yield ("solution", grid)
            self._found(grid)
            return
        for v in self._order_values(dom, i):
            self._count()
            yield ("try", i, v, depth)
            new = list(dom)
            new[i] = ks.BIT[v]
            if self.method in ("mac", "mac_lcv"):
                try:
                    self.prop.propagate(new, [i])
                except ks.Contradiction:
                    yield ("fail", i, v)
                    continue
            elif not self._forward_check(new, i, v):
                yield ("fail", i, v)
                continue
            yield ("ok", i, v, new)
            new_asg = list(asg)
            new_asg[i] = True
            yield from self._gsearch(new, new_asg, depth + 1)
        self.res.backtracks += 1
        yield ("backtrack", i)

    def run_all(self) -> ks.Result:
        for _ in self.steps():
            pass
        return self.res


def selftest() -> int:
    puzzles = [ks.load(p) for p in ks.puzzle_files()]
    for level, seed in (("easy", 11), ("medium", 12)):
        puzzles.append(ks.generate(level, seed)[0])
    ok = True
    count = 0
    for p in puzzles:
        for m in ks.Solver.METHODS:
            limit = 30_000 if m in ("bt", "fc", "mrv") else 200_000
            ref = ks.solve(p, m, max_nodes=limit)
            vis = SteppingSolver(p, m, max_nodes=limit).run_all()
            a = (ref.status, ref.grid, ref.nodes, ref.backtracks, ref.solutions)
            b = (vis.status, vis.grid, vis.nodes, vis.backtracks, vis.solutions)
            count += 1
            if a != b:
                ok = False
                print("FAIL", p.name, m, a[0], a[2:], b[0], b[2:])
    print(f"{count} runs compared ({len(puzzles)} puzzles x {len(ks.Solver.METHODS)} methods).  "
          f"SELFTEST", "PASSED" if ok else "FAILED")
    return 0 if ok else 1


# =============================================================================
# 2. WINDOW
# =============================================================================

SPEEDS = [(900, 1), (450, 1), (220, 1), (110, 1), (50, 1), (15, 1), (15, 10),
          (15, 100), (10, 2_000), (5, 30_000)]
VERBOSE_MAX = 10
CELL = 56
ASSIGNED, PROPAGATED, CUR, FAIL, OK, CAGE = "#1f5fbf", "#555555", "#fff2a8", "#d00000", "#1a7f37", "#7a7a7a"
CAGE_COLORS = ["#eef4ff", "#fff1e6", "#eefbea", "#fbeefb", "#fffbe0", "#e9fbfb"]
METHOD_NAMES = {
    "bt": "backtracking (fixed order, consistency check)",
    "fc": "forward checking (fixed order)",
    "mrv": "forward checking + MRV / degree",
    "mac": "MAC: AC-3 + cage GAC, MRV / degree",
    "mac_lcv": "MAC + LCV value order",
}


class App:
    def __init__(self, root):
        self.root = root
        root.title("Killer Sudoku - Constraint Programming (visualizer)")
        root.geometry("1320x880")
        root.minsize(1100, 720)
        self.after_id = None
        self.running = False
        self.engine = None
        self.puzzle = None
        self._controls()
        self._body()
        files = ks.puzzle_files() if os.path.isdir(ks.PUZZLE_DIR) else []
        if files:
            self.load_path(files[min(4, len(files) - 1)])
        else:
            self.generate()
        root.protocol("WM_DELETE_WINDOW", self.close)

    # ------------------------------------------------------------ layout
    def _controls(self):
        bar = ttk.Frame(self.root, padding=(8, 6))
        bar.pack(fill="x")
        r0 = ttk.Frame(bar)
        r0.pack(fill="x")
        ttk.Label(r0, text="Puzzle:").pack(side="left")
        files = ks.puzzle_files() if os.path.isdir(ks.PUZZLE_DIR) else []
        self.files = {os.path.splitext(os.path.basename(f))[0]: f for f in files}
        self.cb_p = ttk.Combobox(r0, values=list(self.files), width=14, state="readonly")
        self.cb_p.bind("<<ComboboxSelected>>", lambda e: self.load_path(self.files[self.cb_p.get()]))
        self.cb_p.pack(side="left", padx=4)
        ttk.Button(r0, text="Open file...", command=self.open_file).pack(side="left", padx=4)
        ttk.Label(r0, text="   or generate level:").pack(side="left")
        self.cb_level = ttk.Combobox(r0, values=list(ks.LEVELS), width=8, state="readonly")
        self.cb_level.current(1)
        self.cb_level.pack(side="left", padx=4)
        self.v_seed = tk.IntVar(value=1)
        ttk.Label(r0, text="seed:").pack(side="left")
        ttk.Spinbox(r0, from_=0, to=9999, textvariable=self.v_seed, width=5).pack(side="left", padx=2)
        ttk.Button(r0, text="Generate (unique solution)", command=self.generate).pack(side="left", padx=6)

        r1 = ttk.Frame(bar)
        r1.pack(fill="x", pady=(6, 0))
        ttk.Label(r1, text="Method:").pack(side="left")
        self.cb_m = ttk.Combobox(r1, values=[f"{m} - {METHOD_NAMES[m]}" for m in ks.Solver.METHODS],
                                 width=46, state="readonly")
        self.cb_m.current(3)
        self.cb_m.bind("<<ComboboxSelected>>", lambda e: self.reset())
        self.cb_m.pack(side="left", padx=4)
        self.v_cand = tk.BooleanVar(value=True)
        ttk.Checkbutton(r1, text="Show candidates (domains)", variable=self.v_cand,
                        command=self._redraw).pack(side="left", padx=10)
        self.v_max = tk.StringVar(value="2000000")
        ttk.Label(r1, text="Max assignments:").pack(side="left", padx=(8, 2))
        ttk.Entry(r1, textvariable=self.v_max, width=9).pack(side="left")
        ttk.Button(r1, text="Compare methods", command=self.compare).pack(side="left", padx=12)

        r2 = ttk.Frame(bar)
        r2.pack(fill="x", pady=(6, 0))
        ttk.Button(r2, text="Step", width=8, command=self.step).pack(side="left")
        self.b_play = ttk.Button(r2, text="Play", width=8, command=self.toggle)
        self.b_play.pack(side="left", padx=4)
        ttk.Button(r2, text="Next assignment", command=self.next_assignment).pack(side="left")
        ttk.Button(r2, text="Run to end", command=self.run_to_end).pack(side="left", padx=4)
        ttk.Button(r2, text="Reset", command=self.reset).pack(side="left")
        ttk.Label(r2, text="Speed:").pack(side="left", padx=(12, 2))
        self.v_speed = tk.IntVar(value=3)
        tk.Scale(r2, from_=0, to=len(SPEEDS) - 1, orient="horizontal", showvalue=0, length=180,
                 variable=self.v_speed, command=lambda v: self._speed_label()).pack(side="left")
        self.l_speed = ttk.Label(r2, width=26)
        self.l_speed.pack(side="left", padx=6)
        self.b_save = ttk.Button(r2, text="Save result", command=self.save, state="disabled")
        self.b_save.pack(side="left", padx=8)
        self._speed_label()

    def _body(self):
        body = ttk.Frame(self.root, padding=(8, 0, 8, 8))
        body.pack(fill="both", expand=True)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(1, weight=1)
        gf = ttk.LabelFrame(body, text="Grid")
        gf.grid(row=0, column=0, sticky="nw")
        side = CELL * 9 + 20
        self.cv = tk.Canvas(gf, width=side, height=side, bg="white", highlightthickness=0)
        self.cv.pack(padx=6, pady=6)

        mid = ttk.Frame(body)
        mid.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        st = ttk.LabelFrame(mid, text="Search state", padding=6)
        st.pack(fill="x")
        self.stats = {}
        for name in ("Status", "Method", "Puzzle", "Assignments (nodes)", "Backtracks",
                     "Depth", "Cells fixed", "Values left (of 729)", "Search time (s)"):
            row = ttk.Frame(st)
            row.pack(fill="x")
            ttk.Label(row, text=name + ":", width=22).pack(side="left")
            lab = ttk.Label(row, text="-", font=("Helvetica", 10, "bold"))
            lab.pack(side="left")
            self.stats[name] = lab
        tf = ttk.LabelFrame(mid, text="Compare methods on this puzzle")
        tf.pack(fill="x", pady=(8, 0))
        cols = ("m", "status", "nodes", "back", "sec")
        self.tree = ttk.Treeview(tf, columns=cols, show="headings", height=6)
        for c, t, w in zip(cols, ("method", "status", "assignments", "backtracks", "seconds"),
                           (90, 130, 110, 100, 80)):
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor="w" if c in ("m", "status") else "e")
        self.tree.pack(fill="x", padx=6, pady=6)

        bottom = ttk.Frame(body)
        bottom.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(8, 0))
        bottom.columnconfigure(0, weight=1)
        bottom.rowconfigure(1, weight=1)
        self.l_explain = tk.Label(bottom, text="", anchor="w", justify="left",
                                  font=("Helvetica", 12, "bold"), wraplength=1260)
        self.l_explain.grid(row=0, column=0, sticky="ew")
        lf = ttk.LabelFrame(bottom, text="Log")
        lf.grid(row=1, column=0, sticky="nsew")
        lf.columnconfigure(0, weight=1)
        lf.rowconfigure(0, weight=1)
        self.log = tk.Text(lf, height=7, font=("Courier", 10), state="disabled", wrap="word")
        sb = ttk.Scrollbar(lf, command=self.log.yview)
        self.log.configure(yscrollcommand=sb.set)
        self.log.grid(row=0, column=0, sticky="nsew")
        sb.grid(row=0, column=1, sticky="ns")
        for tag, col in (("try", ASSIGNED), ("ok", OK), ("fail", FAIL), ("back", "#ff8c1a"),
                         ("goal", OK), ("info", "#000080")):
            self.log.tag_configure(tag, foreground=col)

    def _speed_label(self):
        d, n = SPEEDS[self.v_speed.get()]
        self.l_speed.configure(text=f"{n:,} step(s) every {d} ms")

    # ------------------------------------------------------------ puzzles
    def load_path(self, path):
        try:
            self.puzzle = ks.load(path)
        except (OSError, ValueError) as e:
            messagebox.showerror("Puzzle", str(e))
            return
        name = os.path.splitext(os.path.basename(path))[0]
        if name in self.files:
            self.cb_p.set(name)
        self.reset()

    def open_file(self):
        path = filedialog.askopenfilename(initialdir=ks.PUZZLE_DIR,
                                          filetypes=[("Killer Sudoku", "*.txt"), ("All files", "*.*")])
        if path:
            self.load_path(path)

    def generate(self):
        try:
            seed = int(self.v_seed.get())
        except (ValueError, tk.TclError):
            seed = 0
        level = self.cb_level.get() or "medium"
        self.l_explain.configure(text=f"Generating a {level} puzzle with a unique solution ...",
                                 fg="black")
        self.root.update_idletasks()
        self.puzzle, _ = ks.generate(level, seed)
        self.cb_p.set("")
        self.reset()

    def _method(self) -> str:
        return self.cb_m.get().split(" ")[0]

    def reset(self):
        self.pause()
        if self.puzzle is None:
            return
        try:
            max_n = int(self.v_max.get())
        except ValueError:
            max_n = 2_000_000
        self.engine = SteppingSolver(self.puzzle, self._method(), max_nodes=max_n)
        self.gen = self.engine.steps()
        self.dom = None                       # current domains (None before init / for bt)
        self.cur = None                       # (cell, value) being tried
        self.failed = None
        self.assigned = set()
        self.depth = 0
        self.done = False
        self.solution = None
        self.t_search = 0.0
        self.b_save.configure(state="disabled")
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")
        p = self.puzzle
        self._log(f"Puzzle {p.name} ({p.level or 'custom'}): {len(p.cages)} cages.  "
                  f"Method {self._method()} - {METHOD_NAMES[self._method()]}.", "info")
        self.l_explain.configure(text="Press Step: the first step is the initial consistency "
                                      "(node consistency of the cages; for MAC: AC-3 + cage GAC).",
                                 fg="black")
        self._redraw()
        self._stats()

    # ------------------------------------------------------------ drawing
    def _cell_value(self, i):
        if self.solution:
            return self.solution[i]
        if self.engine.method == "bt":
            return self.engine.grid[i] or None
        if self.dom is not None and ks.POP[self.dom[i]] == 1:
            return ks.VALUE[self.dom[i]]
        return None

    def _redraw(self):
        cv, p = self.cv, self.puzzle
        cv.delete("all")
        o = 10
        # cage backgrounds (4 alternating colours so that neighbours differ)
        colour = self._cage_colours()
        for i in range(81):
            r, c = divmod(i, 9)
            x, y = o + c * CELL, o + r * CELL
            fill = colour[p.cage_of[i]]
            if self.cur and self.cur[0] == i and not self.done:
                fill = CUR
            cv.create_rectangle(x, y, x + CELL, y + CELL, fill=fill, outline="#d0d0d0")
        # cage borders (dashed, inside the cells)
        for i in range(81):
            r, c = divmod(i, 9)
            x, y = o + c * CELL, o + r * CELL
            k = p.cage_of[i]
            d = 4
            if r == 0 or p.cage_of[i - 9] != k:
                cv.create_line(x + d, y + d, x + CELL - d, y + d, dash=(3, 2), fill=CAGE)
            if r == 8 or p.cage_of[i + 9] != k:
                cv.create_line(x + d, y + CELL - d, x + CELL - d, y + CELL - d, dash=(3, 2), fill=CAGE)
            if c == 0 or p.cage_of[i - 1] != k:
                cv.create_line(x + d, y + d, x + d, y + CELL - d, dash=(3, 2), fill=CAGE)
            if c == 8 or p.cage_of[i + 1] != k:
                cv.create_line(x + CELL - d, y + d, x + CELL - d, y + CELL - d, dash=(3, 2), fill=CAGE)
        # sums
        for cage in p.cages:
            i = min(cage.cells)
            r, c = divmod(i, 9)
            cv.create_text(o + c * CELL + 6, o + r * CELL + 5, text=str(cage.total), anchor="nw",
                           font=("Helvetica", 8, "bold"))
        # box lines
        for k in range(10):
            w = 3 if k % 3 == 0 else 0
            if w:
                cv.create_line(o, o + k * CELL, o + 9 * CELL, o + k * CELL, width=w)
                cv.create_line(o + k * CELL, o, o + k * CELL, o + 9 * CELL, width=w)
        # digits / candidates
        for i in range(81):
            r, c = divmod(i, 9)
            x, y = o + c * CELL, o + r * CELL
            v = self._cell_value(i)
            if v:
                col = ASSIGNED if (i in self.assigned or self.engine.method == "bt") else PROPAGATED
                if self.solution:
                    col = OK if i in self.assigned else PROPAGATED
                cv.create_text(x + CELL / 2, y + CELL / 2 + 3, text=str(v), fill=col,
                               font=("Helvetica", 22, "bold"))
            elif self.dom is not None and self.v_cand.get():
                for d in ks.DIGITS[self.dom[i]]:
                    dr, dc = divmod(d - 1, 3)
                    cv.create_text(x + 14 + dc * 14, y + 17 + dr * 13, text=str(d),
                                   fill="#6a6a6a", font=("Helvetica", 8))
        if self.failed is not None:
            r, c = divmod(self.failed[0], 9)
            x, y = o + c * CELL, o + r * CELL
            cv.create_rectangle(x + 2, y + 2, x + CELL - 2, y + CELL - 2, outline=FAIL, width=3)
            cv.create_text(x + CELL - 8, y + CELL - 8, text=str(self.failed[1]), fill=FAIL,
                           font=("Helvetica", 9, "bold"))

    def _cage_colours(self):
        """Greedy colouring of the cage adjacency graph."""
        p = self.puzzle
        if getattr(self, "_colour_for", None) is p:
            return self._colours
        n = len(p.cages)
        adj = [set() for _ in range(n)]
        for i in range(81):
            r, c = divmod(i, 9)
            for j in ((i + 1) if c < 8 else None, (i + 9) if r < 8 else None):
                if j is not None and p.cage_of[i] != p.cage_of[j]:
                    adj[p.cage_of[i]].add(p.cage_of[j])
                    adj[p.cage_of[j]].add(p.cage_of[i])
        col = [0] * n
        for k in range(n):
            used = {col[q] for q in adj[k] if q < k}
            col[k] = next(x for x in range(len(CAGE_COLORS)) if x not in used)
        self._colours = [CAGE_COLORS[x] for x in col]
        self._colour_for = p
        return self._colours

    def _stats(self):
        res = self.engine.res
        if self.dom is not None:
            fixed = sum(ks.POP[d] == 1 for d in self.dom)
            left = sum(ks.POP[d] for d in self.dom)
        elif self.engine.method == "bt":
            fixed = sum(1 for v in self.engine.grid if v)
            left = None
        else:
            fixed, left = 0, 729
        vals = {
            "Status": res.status if self.done else "running",
            "Method": f"{self._method()} - {METHOD_NAMES[self._method()]}",
            "Puzzle": f"{self.puzzle.name} ({len(self.puzzle.cages)} cages)",
            "Assignments (nodes)": f"{res.nodes:,}",
            "Backtracks": f"{res.backtracks:,}",
            "Depth": str(self.depth),
            "Cells fixed": f"{fixed} / 81",
            "Values left (of 729)": "-" if left is None else str(left),
            "Search time (s)": f"{self.t_search:.3f}",
        }
        for k, v in vals.items():
            self.stats[k].configure(text=v)

    # ------------------------------------------------------------ stepping
    def step(self):
        self.pause()
        self._advance(1, verbose=True)

    def next_assignment(self):
        self.pause()
        self._advance(10 ** 9, verbose=True, until="try")

    def toggle(self):
        if self.running:
            self.pause()
        else:
            self.running = True
            self.b_play.configure(text="Pause")
            self._tick()

    def run_to_end(self):
        self.pause()
        self.l_explain.configure(text="Running to the end ...", fg="black")
        self.root.update_idletasks()
        self._advance(10 ** 12, verbose=False)

    def pause(self):
        self.running = False
        if self.after_id is not None:
            self.root.after_cancel(self.after_id)
            self.after_id = None
        if hasattr(self, "b_play"):
            self.b_play.configure(text="Play")

    def _tick(self):
        if not self.running:
            return
        d, n = SPEEDS[self.v_speed.get()]
        self._advance(n, verbose=n <= VERBOSE_MAX)
        if self.running and not self.done:
            self.after_id = self.root.after(d, self._tick)
        else:
            self.pause()

    def _advance(self, n, verbose, until=None):
        if self.done or self.engine is None:
            return
        t0 = time.perf_counter()
        first = True
        for _ in range(n):
            try:
                ev = next(self.gen)
            except StopIteration:
                self.done = True
                break
            self._handle(ev, verbose)
            if self.done or (until and ev[0] == until and not first):
                break
            first = False
        self.t_search += time.perf_counter() - t0
        self._redraw()
        self._stats()

    def _handle(self, ev, verbose):
        kind = ev[0]
        name = ks.cell_name
        if kind == "init":
            self.dom = ev[1]
            if verbose:
                if self.dom is None:
                    self._log("Plain backtracking: no domains, every value 1..9 is tried in order.",
                              "info")
                else:
                    fixed = sum(ks.POP[d] == 1 for d in self.dom)
                    left = sum(ks.POP[d] for d in self.dom)
                    self._log(f"Initial consistency: {fixed} cells fixed, {left} values left "
                              f"(of 729).", "info")
                    self.l_explain.configure(
                        text=f"Before any assignment the cage combinations already leave {left} of "
                             f"729 values ({fixed} cells fixed).", fg="black")
        elif kind == "try":
            _, i, v, depth = ev
            self.cur, self.failed, self.depth = (i, v), None, depth
            if verbose:
                self._log(f"{'  ' * min(depth, 30)}try {name(i)} = {v}", "try")
                self.l_explain.configure(text=f"Assign {name(i)} = {v} (depth {depth}).", fg=ASSIGNED)
        elif kind == "ok":
            _, i, v, dom = ev
            self.assigned.add(i)
            if dom is not None:
                self.dom = dom
            if verbose and dom is not None:
                left = sum(ks.POP[d] for d in dom)
                self._log(f"{'  ' * min(self.depth, 30)}  ok: {left} values left", "ok")
        elif kind == "fail":
            _, i, v = ev
            self.failed = (i, v)
            if verbose:
                self._log(f"{'  ' * min(self.depth, 30)}  {name(i)} = {v} fails: some domain "
                          f"becomes empty", "fail")
                self.l_explain.configure(text=f"{name(i)} = {v} leaves some cell without values -> "
                                              f"try the next value.", fg=FAIL)
        elif kind == "backtrack":
            i = ev[1]
            self.assigned.discard(i)
            if verbose:
                self._log(f"{'  ' * min(self.depth, 30)}backtrack from {name(i)}", "back")
        elif kind == "solution":
            self.solution = ev[1]
        elif kind == "end":
            self.done = True
            self._finish()

    def _finish(self):
        res = self.engine.res
        self.b_save.configure(state="normal")
        self.cur = None
        if res.status == ks.FOUND:
            self.solution = res.grid
            errors = ks.validate_solution(self.puzzle, res.grid)
            msg = (f"SOLVED with {res.nodes:,} assignments and {res.backtracks:,} backtracks.  "
                   f"Check: {'all constraints satisfied' if not errors else errors}")
            self._log(msg, "goal")
            self.l_explain.configure(text=msg, fg=OK)
        elif res.status == ks.NO_SOLUTION:
            msg = "The search space is exhausted: this puzzle has NO solution."
            self._log(msg, "fail")
            self.l_explain.configure(text=msg, fg=FAIL)
        else:
            msg = f"Stopped: limit of {self.engine.max_nodes:,} assignments reached."
            self._log(msg, "fail")
            self.l_explain.configure(text=msg, fg=FAIL)

    def compare(self):
        self.pause()
        if self.puzzle is None:
            return
        try:
            max_n = min(int(self.v_max.get()), 200_000)
        except ValueError:
            max_n = 200_000
        self.tree.delete(*self.tree.get_children())
        self.l_explain.configure(text=f"Solving with every method (limit {max_n:,} assignments) ...",
                                 fg="black")
        self.root.update_idletasks()
        for m in ks.Solver.METHODS:
            r = ks.solve(self.puzzle, m, max_nodes=max_n)
            self.tree.insert("", "end", values=(m, r.status, f"{r.nodes:,}", f"{r.backtracks:,}",
                                                f"{r.seconds:.3f}"))
            self.root.update_idletasks()
        self.l_explain.configure(text="Comparison done: same puzzle, only the CSP technique changes.",
                                 fg="black")

    # ------------------------------------------------------------ misc
    def _log(self, line, tag):
        self.log.configure(state="normal")
        self.log.insert("end", line + "\n", tag)
        if int(self.log.index("end-1c").split(".")[0]) > 3000:
            self.log.delete("1.0", "500.0")
        self.log.see("end")
        self.log.configure(state="disabled")

    def save(self):
        out = io.StringIO()
        with redirect_stdout(out):
            ks.print_run(self.puzzle, self.engine.res)
        tag = ks.save_run(out.getvalue(), self.puzzle, self.engine.res)
        messagebox.showinfo("Saved", f"results/{tag}.txt")

    def close(self):
        self.pause()
        self.root.destroy()


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()
    if tk is None:
        print("tkinter is not installed (on Windows/macOS it comes with the python.org installer).")
        return 1
    root = tk.Tk()
    App(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
