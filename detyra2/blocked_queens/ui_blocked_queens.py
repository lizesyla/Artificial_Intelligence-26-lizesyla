#!/usr/bin/env python3
"""
Blocked N-Queens - visualizer for A* (tkinter)
==============================================

    python ui_blocked_queens.py              # open the window
    python ui_blocked_queens.py --selftest   # check: visual search == blocked_queens.astar()

SteppingAStar runs exactly the same A* as blocked_queens.astar() (same OPEN
ordering, same tie-breaking, same heuristics) but pauses after every event.
The self test checks that both give the same answer and the same numbers of
expanded, generated and pruned nodes.

What you see
  * Board: dark = blocked square, blue Q = queens of the node being expanded,
    yellow row = the row A* fills now.  In that row, green = a child that goes
    into OPEN (its f is written on it), red X = a child pruned because h = inf.
  * Search state: f, g, h of the expanded node, OPEN size and the counters.
  * "Compare heuristics" runs A* with every heuristic on the same board and
    fills the table - the experiment of the report, on any board you like.
"""

from __future__ import annotations

import heapq
import itertools
import math
import os
import random
import sys
import time

import blocked_queens as bq

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
except ImportError:
    tk = None


# =============================================================================
# 1. STEP-BY-STEP A* (same rules as bq.astar)
# =============================================================================

class SteppingAStar:
    """Events:
        ("expand", state, f, g, h, open_size)
        ("child", state, column, f_child)      f_child = inf -> pruned
        ("goal", state)
        ("limit",)
        ("end", Result)"""

    def __init__(self, inst: bq.Instance, heuristic: str = "h4", max_expanded: int = 200_000):
        self.inst, self.heuristic, self.max_expanded = inst, heuristic, max_expanded
        self.res = bq.Result(bq.NO_SOLUTION, heuristic=heuristic)

    def steps(self):
        inst = self.inst
        h = bq.HEURISTICS[self.heuristic]
        tb = bq.TIE_BREAK.get(self.heuristic)
        t0 = time.perf_counter()
        res = self.res
        tie = itertools.count()
        start = bq.initial_state()
        h_start = h(inst, start)
        if h_start == bq.INF:
            res.seconds = time.perf_counter() - t0
            yield ("end", res)
            return
        open_list = [(h_start, 0, 0, next(tie), start)]
        while open_list:
            f, neg_g, _, _, s = heapq.heappop(open_list)
            g = -neg_g
            if s.k == inst.n:
                res.status, res.queens, res.cost = bq.FOUND, s.queens, g
                yield ("goal", s)
                break
            if res.expanded >= self.max_expanded:
                res.status = bq.LIMIT_REACHED
                yield ("limit",)
                break
            res.expanded += 1
            yield ("expand", s, f, g, f - g, len(open_list))
            for c in bq.bits(bq.safe_mask(inst, s, s.k)):
                child = s.child(inst, c)
                res.generated += 1
                hc = h(inst, child)
                if hc == bq.INF:
                    res.pruned += 1
                    yield ("child", s, c, bq.INF)
                    continue
                key = tb(inst, child) if tb else 0
                heapq.heappush(open_list, (g + 1 + hc, -(g + 1), key, next(tie), child))
                yield ("child", s, c, g + 1 + hc)
            if len(open_list) > res.max_open:
                res.max_open = len(open_list)
        res.seconds = time.perf_counter() - t0
        yield ("end", res)

    def run_all(self) -> bq.Result:
        for _ in self.steps():
            pass
        return self.res


def selftest() -> int:
    cases = [bq.parse_asp(bq.EXAMPLE_TEXT, "example4"), bq.Instance(2), bq.Instance(3),
             bq.Instance(6), bq.Instance(5, {(2, c) for c in range(5)})]
    rng = random.Random(1)
    for _ in range(25):
        cases.append(bq.random_instance(rng.randint(4, 14), rng.choice([0.1, 0.2, 0.3]),
                                        rng.randint(0, 999)))
    ok = True
    count = 0
    for inst in cases:
        for h in bq.HEURISTICS:
            ref = bq.astar(inst, h, max_expanded=20_000)
            vis = SteppingAStar(inst, h, max_expanded=20_000).run_all()
            a = (ref.status, ref.queens, ref.cost, ref.expanded, ref.generated, ref.pruned, ref.max_open)
            b = (vis.status, vis.queens, vis.cost, vis.expanded, vis.generated, vis.pruned, vis.max_open)
            count += 1
            if a != b:
                ok = False
                print("FAIL", inst.name, h, a, b)
    print(f"{count} runs compared ({len(cases)} boards x {len(bq.HEURISTICS)} heuristics).  "
          f"SELFTEST", "PASSED" if ok else "FAILED")
    return 0 if ok else 1


# =============================================================================
# 2. WINDOW
# =============================================================================

SPEEDS = [(900, 1), (450, 1), (220, 1), (110, 1), (50, 1), (15, 1), (15, 10),
          (15, 100), (10, 2_000), (5, 30_000)]
VERBOSE_MAX = 10                 # events per tick that are still written to the log
BLOCK, LIGHT, DARK, ROW, QUEEN = "#3a3a3a", "#f3ead7", "#cdb892", "#fff2a8", "#1f5fbf"
OPENED, PRUNED, GOAL = "#2e9e44", "#d00000", "#1a7f37"


class App:
    def __init__(self, root):
        self.root = root
        root.title("Blocked N-Queens - A* (visualizer)")
        root.geometry("1280x860")
        root.minsize(1050, 700)
        self.after_id = None
        self.running = False
        self.engine = None
        self.inst = None
        self._controls()
        self._body()
        self.new_board()
        root.protocol("WM_DELETE_WINDOW", self.close)

    # ------------------------------------------------------------ layout
    def _controls(self):
        bar = ttk.Frame(self.root, padding=(8, 6))
        bar.pack(fill="x")
        r0 = ttk.Frame(bar)
        r0.pack(fill="x")
        self.v_n = tk.IntVar(value=8)
        self.v_dens = tk.DoubleVar(value=0.15)
        self.v_seed = tk.IntVar(value=0)
        self.v_h = tk.StringVar(value="h4")
        self.v_max = tk.StringVar(value="200000")
        ttk.Label(r0, text="N =").pack(side="left")
        ttk.Spinbox(r0, from_=1, to=40, textvariable=self.v_n, width=4).pack(side="left", padx=4)
        ttk.Label(r0, text="Blocked share:").pack(side="left", padx=(8, 2))
        ttk.Spinbox(r0, from_=0.0, to=0.6, increment=0.05, textvariable=self.v_dens,
                    width=5).pack(side="left")
        ttk.Label(r0, text="Seed:").pack(side="left", padx=(8, 2))
        ttk.Spinbox(r0, from_=0, to=9999, textvariable=self.v_seed, width=5).pack(side="left")
        ttk.Button(r0, text="New random board", command=self.new_board).pack(side="left", padx=8)
        ttk.Button(r0, text="Task example (4x4)", command=self.example).pack(side="left")
        ttk.Button(r0, text="Open .lp file...", command=self.open_file).pack(side="left", padx=4)

        r1 = ttk.Frame(bar)
        r1.pack(fill="x", pady=(6, 0))
        ttk.Label(r1, text="Heuristic:").pack(side="left")
        names = [f"{k} - {bq.HEURISTIC_NAMES[k]}" for k in bq.HEURISTICS]
        self.cb_h = ttk.Combobox(r1, values=names, width=42, state="readonly")
        self.cb_h.current(list(bq.HEURISTICS).index("h4"))
        self.cb_h.bind("<<ComboboxSelected>>", lambda e: self.reset())
        self.cb_h.pack(side="left", padx=4)
        ttk.Label(r1, text="Max expanded:").pack(side="left", padx=(12, 2))
        ttk.Entry(r1, textvariable=self.v_max, width=9).pack(side="left")
        ttk.Button(r1, text="Compare heuristics", command=self.compare).pack(side="left", padx=12)

        r2 = ttk.Frame(bar)
        r2.pack(fill="x", pady=(6, 0))
        ttk.Button(r2, text="Step", width=8, command=self.step).pack(side="left")
        self.b_play = ttk.Button(r2, text="Play", width=8, command=self.toggle)
        self.b_play.pack(side="left", padx=4)
        ttk.Button(r2, text="Next expansion", command=self.next_expansion).pack(side="left")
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
        bf = ttk.LabelFrame(body, text="Board (node being expanded)")
        bf.grid(row=0, column=0, sticky="nw")
        self.cv = tk.Canvas(bf, width=520, height=520, bg="white", highlightthickness=0)
        self.cv.pack(padx=6, pady=6)
        self.l_board = ttk.Label(bf, text="", wraplength=510)
        self.l_board.pack(fill="x", padx=6, pady=(0, 6))

        mid = ttk.Frame(body)
        mid.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        st = ttk.LabelFrame(mid, text="Search state", padding=6)
        st.pack(fill="x")
        self.stats = {}
        for name in ("Status", "Heuristic", "Admissible", "Expanded node f = g + h",
                     "Queens placed (g)", "Nodes expanded", "Nodes generated",
                     "Pruned (h = inf)", "OPEN size", "Max OPEN", "Search time (s)"):
            row = ttk.Frame(st)
            row.pack(fill="x")
            ttk.Label(row, text=name + ":", width=24).pack(side="left")
            lab = ttk.Label(row, text="-", font=("Helvetica", 10, "bold"))
            lab.pack(side="left")
            self.stats[name] = lab
        tf = ttk.LabelFrame(mid, text="Compare heuristics on this board")
        tf.pack(fill="x", pady=(8, 0))
        cols = ("h", "name", "adm", "status", "exp", "gen", "pruned", "sec")
        self.tree = ttk.Treeview(tf, columns=cols, show="headings", height=7)
        for c, t, w in zip(cols, ("h", "heuristic", "admissible", "status", "expanded",
                                  "generated", "pruned", "seconds"),
                           (40, 220, 80, 110, 80, 80, 70, 70)):
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor="w" if c in ("h", "name", "status") else "e")
        self.tree.pack(fill="x", padx=6, pady=6)

        bottom = ttk.Frame(body)
        bottom.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(8, 0))
        bottom.columnconfigure(0, weight=1)
        bottom.rowconfigure(1, weight=1)
        self.l_explain = tk.Label(bottom, text="", anchor="w", justify="left",
                                  font=("Helvetica", 12, "bold"), wraplength=1220)
        self.l_explain.grid(row=0, column=0, sticky="ew")
        lf = ttk.LabelFrame(bottom, text="Log")
        lf.grid(row=1, column=0, sticky="nsew")
        lf.columnconfigure(0, weight=1)
        lf.rowconfigure(0, weight=1)
        self.log = tk.Text(lf, height=8, font=("Courier", 10), state="disabled", wrap="word")
        sb = ttk.Scrollbar(lf, command=self.log.yview)
        self.log.configure(yscrollcommand=sb.set)
        self.log.grid(row=0, column=0, sticky="nsew")
        sb.grid(row=0, column=1, sticky="ns")
        for tag, col in (("expand", QUEEN), ("open", OPENED), ("prune", PRUNED),
                         ("goal", GOAL), ("info", "#000080")):
            self.log.tag_configure(tag, foreground=col)

    def _speed_label(self):
        d, n = SPEEDS[self.v_speed.get()]
        self.l_speed.configure(text=f"{n:,} step(s) every {d} ms")

    # ------------------------------------------------------------ boards
    def new_board(self):
        try:
            n = int(self.v_n.get())
            dens = float(self.v_dens.get())
            seed = int(self.v_seed.get())
            if not 1 <= n <= 40 or not 0 <= dens < 1:
                raise ValueError
        except (ValueError, tk.TclError):
            messagebox.showerror("Input", "N must be 1..40 and the blocked share 0..0.99")
            return
        self.inst = bq.random_instance(n, dens, seed)
        self.reset()

    def example(self):
        self.inst = bq.parse_asp(bq.EXAMPLE_TEXT, "example4")
        self.reset()

    def open_file(self):
        path = filedialog.askopenfilename(
            initialdir=os.path.join(os.path.dirname(os.path.abspath(__file__)), "instances"),
            filetypes=[("ASP instance", "*.lp *.txt"), ("All files", "*.*")])
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                self.inst = bq.parse_asp(f.read(), os.path.splitext(os.path.basename(path))[0])
        except (OSError, ValueError) as e:
            messagebox.showerror("File", str(e))
            return
        self.reset()

    def _heuristic(self) -> str:
        return self.cb_h.get().split(" ")[0]

    def reset(self):
        self.pause()
        if self.inst is None:
            return
        try:
            max_e = int(self.v_max.get())
        except ValueError:
            max_e = 200_000
        self.engine = SteppingAStar(self.inst, self._heuristic(), max_e)
        self.gen = self.engine.steps()
        self.current = bq.initial_state()
        self.children = {}               # column -> f (inf = pruned)
        self.f = self.g = self.h = None
        self.open_size = 1
        self.done = False
        self.t_search = 0.0
        self.b_save.configure(state="disabled")
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")
        h = self._heuristic()
        self._log(f"Board {self.inst.name}: N = {self.inst.n}, {len(self.inst.blocked)} blocked "
                  f"squares.  Heuristic {h} ({bq.HEURISTIC_NAMES[h]}).", "info")
        self.l_explain.configure(text="Press Step / Play.  A* expands the node with the smallest "
                                      "f = g + h; ties: deeper node first.", fg="black")
        self._redraw()
        self._stats()

    # ------------------------------------------------------------ drawing
    def _redraw(self):
        cv, inst = self.cv, self.inst
        cv.delete("all")
        n = inst.n
        size = min(500 // max(n, 1), 60)
        off = (520 - size * n) // 2
        font = ("Helvetica", max(7, int(size * 0.55)), "bold")
        small = ("Helvetica", max(6, int(size * 0.28)))
        row_now = self.current.k if not self.done else None
        for r in range(n):
            for c in range(n):
                x, y = off + c * size, off + r * size
                if (r, c) in inst.blocked:
                    fill = BLOCK
                elif r == row_now:
                    fill = ROW
                else:
                    fill = LIGHT if (r + c) % 2 == 0 else DARK
                cv.create_rectangle(x, y, x + size, y + size, fill=fill, outline="#888")
        for r, c in enumerate(self.current.queens):
            x, y = off + c * size + size / 2, off + r * size + size / 2
            col = GOAL if self.done and self.engine.res.status == bq.FOUND else QUEEN
            cv.create_text(x, y, text="Q", fill=col, font=font)
        if row_now is not None and row_now < n:
            for c, fc in self.children.items():
                x, y = off + c * size, off + row_now * size
                if fc == bq.INF:
                    cv.create_line(x + 4, y + 4, x + size - 4, y + size - 4, fill=PRUNED, width=2)
                    cv.create_line(x + 4, y + size - 4, x + size - 4, y + 4, fill=PRUNED, width=2)
                else:
                    cv.create_rectangle(x + 2, y + 2, x + size - 2, y + size - 2,
                                        outline=OPENED, width=3)
                    if size >= 22:
                        txt = f"{fc:.1f}" if isinstance(fc, float) and fc != int(fc) else str(int(fc))
                        cv.create_text(x + size / 2, y + size / 2, text=txt, fill=OPENED, font=small)
        for i in range(n):
            cv.create_text(off - 10, off + i * size + size / 2, text=str(i + 1), font=("Helvetica", 8))
            cv.create_text(off + i * size + size / 2, off - 10, text=str(i + 1), font=("Helvetica", 8))
        q = " ".join(f"queen({r + 1},{c + 1})." for r, c in enumerate(self.current.queens))
        self.l_board.configure(text=q or "(empty board)")

    def _stats(self):
        res = self.engine.res
        h = self._heuristic()
        status = res.status if self.done else "running"
        vals = {
            "Status": status,
            "Heuristic": f"{h} - {bq.HEURISTIC_NAMES[h]}",
            "Admissible": "yes" if bq.ADMISSIBLE[h] else "no",
            "Expanded node f = g + h": "-" if self.f is None else
            f"{self.f:.2f} = {self.g} + {self.h:.2f}",
            "Queens placed (g)": f"{self.current.k} / {self.inst.n}",
            "Nodes expanded": f"{res.expanded:,}",
            "Nodes generated": f"{res.generated:,}",
            "Pruned (h = inf)": f"{res.pruned:,}",
            "OPEN size": f"{self.open_size:,}",
            "Max OPEN": f"{res.max_open:,}",
            "Search time (s)": f"{self.t_search:.3f}",
        }
        for k, v in vals.items():
            self.stats[k].configure(text=v)

    # ------------------------------------------------------------ stepping
    def step(self):
        self.pause()
        self._advance(1, verbose=True)

    def next_expansion(self):
        self.pause()
        self._advance(10 ** 9, verbose=True, until_expand=True)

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

    def _advance(self, n, verbose, until_expand=False):
        if self.done or self.engine is None:
            return
        t0 = time.perf_counter()
        seen_expand = False
        for _ in range(n):
            try:
                ev = next(self.gen)
            except StopIteration:
                self.done = True
                break
            if until_expand and ev[0] == "expand" and seen_expand:
                self._handle(ev, verbose)
                break
            if ev[0] == "expand":
                seen_expand = True
            self._handle(ev, verbose)
            if self.done:
                break
        self.t_search += time.perf_counter() - t0
        self._redraw()
        self._stats()

    def _handle(self, ev, verbose):
        kind = ev[0]
        if kind == "expand":
            _, s, f, g, h, open_size = ev
            self.current, self.f, self.g, self.h = s, f, g, h
            self.open_size = open_size
            self.children = {}
            if verbose:
                self._log(f"expand  g={g}  h={h:.2f}  f={f:.2f}  queens="
                          f"{[c + 1 for c in s.queens]}", "expand")
                self.l_explain.configure(
                    text=f"Expanding a node with {g} queens (f = {f:.2f}).  Its children are the "
                         f"safe squares of row {g + 1}.", fg=QUEEN)
        elif kind == "child":
            _, s, c, fc = ev
            self.children[c] = fc
            if fc == bq.INF:
                if verbose:
                    self._log(f"   child row {s.k + 1} col {c + 1}: h = inf -> pruned "
                              f"(this board can no longer be completed)", "prune")
            else:
                self.open_size += 1
                if verbose:
                    self._log(f"   child row {s.k + 1} col {c + 1}: f = {fc:.2f} -> OPEN", "open")
        elif kind == "goal":
            self.current = ev[1]
            self.f = self.g = len(ev[1].queens)
            self.h = 0
            self.children = {}
        elif kind == "limit":
            self._log("Limit of expanded nodes reached.", "prune")
        elif kind == "end":
            self.done = True
            self._finish()

    def _finish(self):
        res = self.engine.res
        self.b_save.configure(state="normal")
        if res.status == bq.FOUND:
            errors = bq.validate_solution(self.inst, res.queens)
            msg = (f"SOLUTION found: cost {res.cost}, {res.expanded:,} nodes expanded.  "
                   f"Check: {'all constraints satisfied' if not errors else errors}")
            self._log(msg, "goal")
            self.l_explain.configure(text=msg, fg=GOAL)
        elif res.status == bq.NO_SOLUTION:
            msg = (f"OPEN is empty after {res.expanded:,} expansions: this board has NO solution.")
            self._log(msg, "prune")
            self.l_explain.configure(text=msg, fg=PRUNED)
        else:
            msg = f"Stopped: limit of {self.engine.max_expanded:,} expanded nodes reached."
            self._log(msg, "prune")
            self.l_explain.configure(text=msg, fg=PRUNED)

    def compare(self):
        self.pause()
        if self.inst is None:
            return
        try:
            max_e = int(self.v_max.get())
        except ValueError:
            max_e = 200_000
        self.tree.delete(*self.tree.get_children())
        self.l_explain.configure(text="Running A* with every heuristic ...", fg="black")
        self.root.update_idletasks()
        for h in bq.HEURISTICS:
            r = bq.astar(self.inst, h, max_e)
            self.tree.insert("", "end", values=(
                h, bq.HEURISTIC_NAMES[h], "yes" if bq.ADMISSIBLE[h] else "no", r.status,
                f"{r.expanded:,}", f"{r.generated:,}", f"{r.pruned:,}", f"{r.seconds:.3f}"))
            self.root.update_idletasks()
        self.l_explain.configure(text="Comparison done: same board, same A*, only h changes.",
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
        res = self.engine.res
        import io
        from contextlib import redirect_stdout
        out = io.StringIO()
        with redirect_stdout(out):
            bq.print_run(self.inst, res)
        tag = bq.save_run(out.getvalue(), self.inst, res)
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
