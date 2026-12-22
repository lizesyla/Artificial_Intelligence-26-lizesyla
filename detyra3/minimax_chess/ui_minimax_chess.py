#!/usr/bin/env python3
"""
MiniMax dhe Alpha-Beta - vizualizimi i kërkimit (tkinter)
=========================================================

    python ui_minimax_chess.py              # hap dritaren
    python ui_minimax_chess.py --selftest   # kontrollon: kërkimi hap pas hapi == minimax_chess.search()
    python ui_minimax_chess.py --letters    # figurat si shkronja (nëse fonti nuk ka simbolet e shahut)

SteppingSearch ekzekuton saktësisht të njëjtin kërkim si minimax_chess.minimax()
dhe minimax_chess.alphabeta() (e njëjta renditje e lëvizjeve, i njëjti vlerësim,
të njëjtat krahasime), por ndalon pas çdo ngjarjeje. Testi i vetë-kontrollit
verifikon që të dy japin të njëjtën vlerë, të njëjtin variacion kryesor dhe
të njëjtin numër nyjesh, gjethesh dhe prerjesh.

Çfarë shihet
  * Tabela: pozicioni i nyjes që po shqyrtohet tani. Me të verdhë janë
    katroret e lëvizjes së fundit të rrugës, me të kuqe mbreti në shah.
  * Rruga aktuale: lëvizjet nga rrënja deri te nyja aktuale, me α dhe β
    në çdo nivel (vetëm te Alpha-Beta).
  * Lëvizjet e rrënjës: vlera e çdo lëvizjeje të parë. Te Alpha-Beta, "≤ v"
    ose "≥ v" do të thotë se vlera e saktë nuk u llogarit, sepse mjaftonte
    një kufi për ta hedhur poshtë lëvizjen.
  * Ditari: hyrja në nyje, vlerësimet e gjetheve dhe prerjet.
  * "Krahaso algoritmet" ekzekuton të tre algoritmet me minimax_chess.search()
    dhe mbush tabelën - eksperimenti i raportit, për çdo thellësi.
  * Pas përfundimit, butonat « ‹ › » luajnë variacionin kryesor në tabelë.
"""

from __future__ import annotations

import queue
import sys
import threading
import time

import minimax_chess as mc

try:
    import tkinter as tk
    from tkinter import ttk
except ImportError:
    tk = None


INF = mc.INF


# =============================================================================
# 1. KËRKIMI HAP PAS HAPI (të njëjtat rregulla si mc.minimax / mc.alphabeta)
# =============================================================================

class SteppingSearch:
    """Ngjarjet që jep steps():
        ("enter", ply, alpha, beta)              hyrja në një nyje
        ("move", ply, san)                       fillon shqyrtimi i një lëvizjeje
        ("leaf", ply, v)                         gjethe e vlerësuar
        ("terminal", ply, v)                     mat ose pat
        ("back", ply, san, v, best, bound)       vlera e fëmijës u kthye
        ("cutoff", ply, skipped)                 prerje alpha-beta
        ("end", result)                          kërkimi përfundoi"""

    def __init__(self, fen: str, depth: int, algo: str):
        if algo not in mc.ALGORITHMS:
            raise ValueError(algo)
        self.board = mc.Board(fen)
        self.fen, self.depth, self.algo = fen, depth, algo
        self.nodes = self.leaves = self.cutoffs = 0
        self.path: list[tuple[tuple, str]] = []       # (lëvizja, SAN) nga rrënja
        self.windows: list[tuple[int, int]] = []      # (α, β) në çdo nivel të rrugës
        self.root_values: list[list] = []             # [san, vlera, kufi]
        self.t0 = None

    # ---- kërkimi ----------------------------------------------------------
    def steps(self):
        self.t0 = time.perf_counter()
        ab = self.algo != "minimax"
        score, pv = yield from self._search(self.depth, -INF, INF, 0, ab)
        ms = (time.perf_counter() - self.t0) * 1000
        b = mc.Board(self.fen)
        yield ("end", {
            "score": score, "score_text": mc.score_text(score), "pv_moves": pv,
            "pv": b.line_san(pv), "best": b.san(pv[0]) if pv else "-",
            "nodes": self.nodes, "leaves": self.leaves, "cutoffs": self.cutoffs, "ms": ms,
        })

    def _search(self, depth, alpha, beta, ply, ab):
        b = self.board
        self.nodes += 1
        self.windows.append((alpha, beta))
        yield ("enter", ply, alpha, beta)
        try:
            if depth == 0:
                if not b.has_legal_move():
                    v = mc.terminal_score(b, ply)
                    yield ("terminal", ply, v)
                    return v, []
                self.leaves += 1
                v = mc.evaluate(b)
                yield ("leaf", ply, v)
                return v, []
            moves = b.legal_moves()
            if not moves:
                v = mc.terminal_score(b, ply)
                yield ("terminal", ply, v)
                return v, []
            if self.algo == "ordered":
                moves = mc.order_moves(b, moves)
            maximizing = b.turn == mc.WHITE
            best, best_pv = (-INF if maximizing else INF), []
            for i, m in enumerate(moves):
                san = b.san(m, moves)
                yield ("move", ply, san)
                a0, b0 = alpha, beta
                b.make(m)
                self.path.append((m, san))
                v, pv = yield from self._search(depth - 1, alpha, beta, ply + 1, ab)
                self.path.pop()
                b.unmake()
                if (v > best) if maximizing else (v < best):
                    best, best_pv = v, [m] + pv
                # kufi: me fail-soft, nëse v ra jashtë dritares, vlera e saktë është ≤ v ose ≥ v
                bound = ""
                if ab:
                    if v <= a0:
                        bound = "≤"
                    elif v >= b0:
                        bound = "≥"
                    if maximizing:
                        alpha = max(alpha, best)
                    else:
                        beta = min(beta, best)
                    self.windows[-1] = (alpha, beta)
                if ply == 0:
                    self.root_values.append([san, v, bound])
                yield ("back", ply, san, v, best, bound)
                if ab and alpha >= beta:
                    self.cutoffs += 1
                    yield ("cutoff", ply, len(moves) - i - 1)
                    break
            return best, best_pv
        finally:
            self.windows.pop()

    def run_all(self) -> dict:
        res = None
        for ev in self.steps():
            if ev[0] == "end":
                res = ev[1]
        return res


def selftest() -> int:
    """Kërkimi hap pas hapi duhet të japë saktësisht të njëjtat rezultate si mc.search()."""
    cases = [(side, d, algo) for side in "wb" for d in (1, 2, 3) for algo in mc.ALGORITHMS]
    cases += [(side, 4, algo) for side in "wb" for algo in ("alphabeta", "ordered")]
    fails = 0
    for side, d, algo in cases:
        fen = mc.fen_for_side(mc.START_FEN, side)
        ref = mc.search(mc.Board(fen), d, algo)
        got = SteppingSearch(fen, d, algo).run_all()
        same = all(got[k] == ref[k] for k in ("score", "pv_moves", "nodes", "leaves", "cutoffs"))
        fails += not same
        print("  %-4s %s d=%d %-22s nyje=%7d prerje=%6d vlera=%-7s %s" % (
            "ok" if same else "GABIM", side, d, mc.ALGORITHMS[algo], got["nodes"],
            got["cutoffs"], got["score_text"], got["best"]))
    # pas kërkimit tabela duhet të jetë e pandryshuar
    s = SteppingSearch(mc.START_FEN, 2, "alphabeta")
    s.run_all()
    if s.board.fen() != mc.START_FEN or s.path or s.windows:
        print("  GABIM tabela/rruga nuk u rikthye pas kërkimit")
        fails += 1
    print("\n%s: %d raste" % ("Të gjitha kaluan" if not fails else "%d DËSHTUAN" % fails, len(cases)))
    return 1 if fails else 0


# =============================================================================
# 2. DRITARJA
# =============================================================================

GLYPH = {"K": "♔", "Q": "♕", "R": "♖", "B": "♗", "N": "♘", "P": "♙",
         "k": "♚", "q": "♛", "r": "♜", "b": "♝", "n": "♞", "p": "♟"}
LIGHT, DARK = "#f0d9b5", "#b58863"
HL_LIGHT, HL_DARK = "#f6f17a", "#dccb4a"
CHECK = "#e0605a"
SQ = 50
PIECE_FONT = "Segoe UI Symbol" if sys.platform.startswith("win") else "DejaVu Sans"
USE_LETTERS = "--letters" in sys.argv
MARGIN = 22
SPEEDS = [(1, 600), (1, 250), (1, 80), (3, 30), (20, 15), (200, 10), (2000, 5)]  # (ngjarje për hap, ms)


def fmt(v):
    if v >= INF:
        return "+∞"
    if v <= -INF:
        return "−∞"
    return mc.score_text(v)


class App:
    def __init__(self, root):
        self.root = root
        root.title("Detyra 3 — MiniMax dhe Alpha-Beta në shah")
        self.search = None
        self.gen = None
        self.running = False
        self.result = None
        self.pv_index = 0
        self.events = 0
        self.compare_q: queue.Queue = queue.Queue()
        self.compare_thread = None

        self.side = tk.StringVar(value="w")
        self.depth = tk.IntVar(value=2)
        self.algo = tk.StringVar(value=mc.ALGORITHMS["alphabeta"])
        self.speed = tk.IntVar(value=2)
        self.status = tk.StringVar()

        self._controls()
        self._body()
        self.reset()
        root.protocol("WM_DELETE_WINDOW", self.close)

    # ---- ndërtimi i dritares ------------------------------------------------
    def _controls(self):
        bar = ttk.Frame(self.root, padding=(8, 6))
        bar.pack(side=tk.TOP, fill=tk.X)
        ttk.Label(bar, text="Në lëvizje:").pack(side=tk.LEFT)
        for val, txt in (("w", "i Bardhi"), ("b", "i Ziu")):
            ttk.Radiobutton(bar, text=txt, value=val, variable=self.side,
                            command=self.reset).pack(side=tk.LEFT, padx=2)
        ttk.Label(bar, text="   Thellësia:").pack(side=tk.LEFT)
        sp = ttk.Spinbox(bar, from_=1, to=6, width=3, textvariable=self.depth, command=self.reset)
        sp.pack(side=tk.LEFT)
        sp.bind("<Return>", lambda e: self.reset())
        ttk.Label(bar, text="   Algoritmi:").pack(side=tk.LEFT)
        cb = ttk.Combobox(bar, state="readonly", width=21, textvariable=self.algo,
                          values=list(mc.ALGORITHMS.values()))
        cb.pack(side=tk.LEFT)
        cb.bind("<<ComboboxSelected>>", lambda e: self.reset())

        bar2 = ttk.Frame(self.root, padding=(8, 0, 8, 6))
        bar2.pack(side=tk.TOP, fill=tk.X)
        self.btn_step = ttk.Button(bar2, text="Hapi", command=self.step)
        self.btn_step.pack(side=tk.LEFT)
        self.btn_play = ttk.Button(bar2, text="Luaj", command=self.toggle)
        self.btn_play.pack(side=tk.LEFT, padx=4)
        ttk.Button(bar2, text="Deri në fund", command=self.run_to_end).pack(side=tk.LEFT)
        ttk.Button(bar2, text="Rifillo", command=self.reset).pack(side=tk.LEFT, padx=4)
        ttk.Label(bar2, text="   Shpejtësia:").pack(side=tk.LEFT)
        ttk.Scale(bar2, from_=0, to=len(SPEEDS) - 1, orient=tk.HORIZONTAL, length=120,
                  command=lambda v: self.speed.set(round(float(v)))).pack(side=tk.LEFT)
        ttk.Button(bar2, text="Krahaso algoritmet", command=self.compare).pack(side=tk.RIGHT)

    def _body(self):
        body = ttk.Frame(self.root, padding=(8, 0, 8, 8))
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        left = self.left = ttk.Frame(body)
        left.pack(side=tk.LEFT, fill=tk.Y)
        size = 8 * SQ + 2 * MARGIN
        self.canvas = tk.Canvas(left, width=size, height=size, highlightthickness=0, bg="#2b2b2b")
        self.canvas.pack()
        self.board_caption = ttk.Label(left, text="", anchor=tk.W, wraplength=size)
        self.board_caption.pack(fill=tk.X, pady=(4, 0))

        pvbar = ttk.LabelFrame(left, text="Variacioni kryesor", padding=6)
        pvbar.pack(fill=tk.X, pady=(6, 0))
        nav = ttk.Frame(pvbar)
        nav.pack(fill=tk.X)
        for txt, cmd in (("«", lambda: self.pv_goto(0)), ("‹", lambda: self.pv_goto(self.pv_index - 1)),
                         ("›", lambda: self.pv_goto(self.pv_index + 1)),
                         ("»", lambda: self.pv_goto(len(self.result["pv_moves"]) if self.result else 0))):
            ttk.Button(nav, text=txt, width=3, command=cmd).pack(side=tk.LEFT, padx=1)
        self.pv_label = ttk.Label(pvbar, text="(shfaqet pas përfundimit të kërkimit)", wraplength=size - 20)
        self.pv_label.pack(fill=tk.X, pady=(4, 0))

        right = ttk.Frame(body)
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(10, 0))

        st = ttk.LabelFrame(right, text="Gjendja e kërkimit", padding=6)
        st.pack(fill=tk.X)
        self.stats_label = ttk.Label(st, text="", font=("TkFixedFont", 10), justify=tk.LEFT)
        self.stats_label.pack(fill=tk.X)

        pathf = ttk.LabelFrame(right, text="Rruga aktuale (rrënja → nyja)", padding=6)
        pathf.pack(fill=tk.X, pady=(6, 0))
        self.path_tree = ttk.Treeview(pathf, columns=("ply", "move", "turn", "alpha", "beta"),
                                      show="headings", height=5)
        for col, txt, w in (("ply", "Ply", 40), ("move", "Lëvizja", 80), ("turn", "Pala", 100),
                            ("alpha", "α", 80), ("beta", "β", 80)):
            self.path_tree.heading(col, text=txt)
            self.path_tree.column(col, width=w, anchor=tk.CENTER)
        self.path_tree.pack(fill=tk.X)

        rootf = ttk.LabelFrame(right, text="Lëvizjet e rrënjës", padding=6)
        rootf.pack(fill=tk.BOTH, expand=True, pady=(6, 0))
        self.root_tree = ttk.Treeview(rootf, columns=("n", "move", "value"), show="headings", height=6)
        for col, txt, w in (("n", "#", 40), ("move", "Lëvizja", 100), ("value", "Vlera", 120)):
            self.root_tree.heading(col, text=txt)
            self.root_tree.column(col, width=w, anchor=tk.CENTER)
        self.root_tree.tag_configure("best", background="#c9f0c9")
        self.root_tree.tag_configure("bound", foreground="#888888")
        self.root_tree.pack(fill=tk.BOTH, expand=True)

        logf = ttk.LabelFrame(right, text="Ditari", padding=6)
        logf.pack(fill=tk.BOTH, expand=True, pady=(6, 0))
        self.log = tk.Text(logf, height=6, width=58, font=("TkFixedFont", 9), wrap=tk.NONE)
        self.log.pack(fill=tk.BOTH, expand=True)
        self.log.tag_configure("cut", foreground="#c0392b")
        self.log.tag_configure("leaf", foreground="#555555")
        self.log.tag_configure("end", foreground="#1e7d32", font=("TkFixedFont", 9, "bold"))

        cmpf = ttk.LabelFrame(self.left, text="Krahasimi i algoritmeve (minimax_chess.search)", padding=6)
        cmpf.pack(fill=tk.X, pady=(6, 0))
        self.cmp_tree = ttk.Treeview(cmpf, columns=("algo", "nodes", "ms", "best", "score"),
                                     show="headings", height=3)
        for col, txt, w in (("algo", "Algoritmi", 150), ("nodes", "Nyjet", 80), ("ms", "Koha (ms)", 80),
                            ("best", "Lëvizja", 60), ("score", "Vlera", 60)):
            self.cmp_tree.heading(col, text=txt)
            self.cmp_tree.column(col, width=w, anchor=tk.CENTER)
        self.cmp_tree.pack(fill=tk.X)

        ttk.Label(self.root, textvariable=self.status, anchor=tk.W, padding=(8, 2)).pack(side=tk.BOTTOM, fill=tk.X)

    # ---- gjendja ------------------------------------------------------------
    def _fen(self):
        return mc.fen_for_side(mc.START_FEN, self.side.get())

    def _algo(self):
        for k, v in mc.ALGORITHMS.items():
            if v == self.algo.get():
                return k
        return "alphabeta"

    def _depth(self):
        try:
            d = int(self.depth.get())
        except (tk.TclError, ValueError):
            d = 2
        d = max(1, min(6, d))
        self.depth.set(d)
        return d

    def reset(self):
        self.pause()
        self.search = SteppingSearch(self._fen(), self._depth(), self._algo())
        self.gen = self.search.steps()
        self.result = None
        self.pv_index = 0
        self.events = 0
        self.log.delete("1.0", tk.END)
        self.pv_label.config(text="(shfaqet pas përfundimit të kërkimit)")
        for t in (self.path_tree, self.root_tree):
            t.delete(*t.get_children())
        self._log("%s, thellësia %d, %s në lëvizje" % (
            mc.ALGORITHMS[self.search.algo], self.search.depth,
            "i Bardhi" if self.side.get() == "w" else "i Ziu"), "end")
        if self.search.algo == "minimax" and self.search.depth >= 4:
            self.status.set("Kujdes: MiniMax në thellësinë %d viziton qindra mijëra nyje; "
                            "\"Deri në fund\" zgjat disa minuta." % self.search.depth)
        else:
            self.status.set("Gati. \"Hapi\" e çon kërkimin një ngjarje përpara.")
        self._redraw()

    # ---- vizatimi -------------------------------------------------------------
    def _draw_board(self, board, last=None):
        c = self.canvas
        c.delete("all")
        check_sq = board.king[board.turn] if board.in_check() else -1
        for r in range(8):
            for f in range(8):
                s = r * 8 + f
                x, y = MARGIN + f * SQ, MARGIN + (7 - r) * SQ
                light = (r + f) % 2 == 1
                color = LIGHT if light else DARK
                if last and s in last:
                    color = HL_LIGHT if light else HL_DARK
                if s == check_sq:
                    color = CHECK
                c.create_rectangle(x, y, x + SQ, y + SQ, fill=color, outline="")
                p = board.sq[s]
                if p != "." and USE_LETTERS:
                    white = p.isupper()
                    c.create_oval(x + 9, y + 9, x + SQ - 9, y + SQ - 9,
                                  fill="#fafafa" if white else "#222222", outline="#111111", width=2)
                    c.create_text(x + SQ / 2, y + SQ / 2, text=p.upper(),
                                  font=("TkDefaultFont", int(SQ * 0.3), "bold"),
                                  fill="#111111" if white else "#fafafa")
                elif p != ".":
                    c.create_text(x + SQ / 2, y + SQ / 2 + 2, text=GLYPH[p],
                                  font=(PIECE_FONT, int(SQ * 0.55)), fill="#111111")
        for i in range(8):
            c.create_text(MARGIN + i * SQ + SQ / 2, MARGIN + 8 * SQ + 11, text=mc.FILES[i],
                          fill="#dddddd", font=("TkDefaultFont", 9))
            c.create_text(11, MARGIN + (7 - i) * SQ + SQ / 2, text=mc.RANKS[i],
                          fill="#dddddd", font=("TkDefaultFont", 9))

    def _redraw(self):
        s = self.search
        if self.result is not None:
            self._show_pv()
        else:
            last = None
            if s.path:
                m = s.path[-1][0]
                last = (m[0], m[1])
            self._draw_board(s.board, last)
            line = " ".join(san for _, san in s.path) or "(rrënja)"
            self.board_caption.config(text="Nyja aktuale: " + line)
        self._stats()
        self._path()
        self._roots()

    def _stats(self):
        s = self.search
        ms = (time.perf_counter() - s.t0) * 1000 if s.t0 and self.result is None else (
            self.result["ms"] if self.result else 0)
        lines = ["Nyjet e vizituara: %8s" % "{:,}".format(s.nodes),
                 "Gjethet:           %8s" % "{:,}".format(s.leaves),
                 "Prerjet α-β:       %8s" % "{:,}".format(s.cutoffs),
                 "Ngjarjet:          %8s" % "{:,}".format(self.events)]
        if self.result:
            r = self.result
            lines += ["",
                      "Lëvizja më e mirë: %s" % r["best"],
                      "Vlerësimi:         %s  (%d cp)" % (r["score_text"], r["score"]),
                      "Koha e kërkimit:   %.0f ms (me animacion)" % ms]
        self.stats_label.config(text="\n".join(lines))

    def _path(self):
        t = self.path_tree
        t.delete(*t.get_children())
        s = self.search
        ab = s.algo != "minimax"
        root_turn = 0 if self.side.get() == "w" else 1
        for i, (a, b) in enumerate(s.windows):
            mv = "(rrënja)" if i == 0 else s.path[i - 1][1]
            turn = (root_turn + i) % 2
            who = ("MAX (i Bardhi)" if turn == 0 else "MIN (i Ziu)")
            t.insert("", tk.END, values=(i, mv, who, fmt(a) if ab else "—", fmt(b) if ab else "—"))

    def _roots(self):
        t = self.root_tree
        t.delete(*t.get_children())
        s = self.search
        best_san = self.result["best"] if self.result else None
        for i, (san, v, bound) in enumerate(s.root_values):
            val = (bound + " " if bound else "") + fmt(v)
            tags = ("best",) if san == best_san else (("bound",) if bound else ())
            t.insert("", tk.END, values=(i + 1, san, val), tags=tags)

    def _log(self, line, tag=None):
        self.log.insert(tk.END, line + "\n", tag or ())
        if int(self.log.index("end-1c").split(".")[0]) > 3000:
            self.log.delete("1.0", "500.0")
        self.log.see(tk.END)

    # ---- ecuria e kërkimit ---------------------------------------------------
    def _advance(self, n, verbose):
        for _ in range(n):
            try:
                ev = next(self.gen)
            except StopIteration:
                return False
            self.events += 1
            self._handle(ev, verbose)
            if ev[0] == "end":
                return False
        return True

    def _handle(self, ev, verbose):
        kind = ev[0]
        if kind == "end":
            self.result = ev[1]
            self.running = False
            self.btn_play.config(text="Luaj")
            r = self.result
            self._log("Fund: %s, vlera %s, %s nyje, %s prerje" % (
                r["best"], r["score_text"], "{:,}".format(r["nodes"]), "{:,}".format(r["cutoffs"])), "end")
            self._log("PV: " + r["pv"], "end")
            self.pv_index = 0
            self.status.set("Kërkimi përfundoi. Me ‹ › luhet variacioni kryesor.")
            self._redraw()
            return
        if not verbose:
            return
        ply = ev[1]
        ind = "  " * ply
        if kind == "enter":
            if self.search.algo != "minimax":
                self._log("%s+ nyje (ply %d)  α=%s β=%s" % (ind, ply, fmt(ev[2]), fmt(ev[3])))
        elif kind == "move":
            self._log("%s%s" % (ind, ev[2]))
        elif kind == "leaf":
            self._log("%s  gjethe: eval = %s" % (ind, fmt(ev[2])), "leaf")
        elif kind == "terminal":
            self._log("%s  %s" % (ind, "MAT" if ev[2] else "PAT"), "leaf")
        elif kind == "back":
            self._log("%s← %s = %s%s   (më e mira: %s)" % (
                ind, ev[2], (ev[5] + " ") if ev[5] else "", fmt(ev[3]), fmt(ev[4])))
        elif kind == "cutoff":
            self._log("%s>> PRERJE: %d lëvizje të tjera nuk shqyrtohen" % (ind, ev[2]), "cut")

    def step(self):
        if self.result is None:
            self.pause()
            self._advance(1, True)
            self._redraw()

    def toggle(self):
        if self.running:
            self.pause()
        elif self.result is None:
            self.running = True
            self.btn_play.config(text="Ndalo")
            self._tick()

    def pause(self):
        self.running = False
        if hasattr(self, "btn_play"):
            self.btn_play.config(text="Luaj")

    def _tick(self):
        if not self.running:
            return
        n, delay = SPEEDS[self.speed.get()]
        more = self._advance(n, n <= 20)
        self._redraw()
        if more and self.running:
            self.root.after(delay, self._tick)

    def run_to_end(self):
        if self.result is not None:
            return
        self.pause()
        self.running = True
        self.status.set("Kërkimi po ekzekutohet deri në fund ...")

        def chunk():
            if not self.running:
                return
            t_end = time.perf_counter() + 0.08
            more = True
            while more and time.perf_counter() < t_end:
                more = self._advance(500, False)
            self._stats()
            if more and self.running:
                self.root.after(1, chunk)
            else:
                self._redraw()
        chunk()

    # ---- variacioni kryesor -------------------------------------------------
    def pv_goto(self, k):
        if not self.result:
            return
        self.pv_index = max(0, min(len(self.result["pv_moves"]), k))
        self._show_pv()

    def _show_pv(self):
        b = mc.Board(self.search.fen)
        moves = self.result["pv_moves"]
        last = None
        sans = []
        for i, m in enumerate(moves):
            sans.append(b.san(m))
            if i < self.pv_index:
                b.make(m)
                last = (m[0], m[1])
        self._draw_board(b, last)
        shown = " ".join(("[%s]" % s) if i == self.pv_index - 1 else s for i, s in enumerate(sans))
        self.pv_label.config(text="%s   (lëvizja %d nga %d)" % (shown, self.pv_index, len(moves)))
        self.board_caption.config(text="Variacioni kryesor pas %d lëvizjesh · vlerësimi statik i këtij pozicioni: %s"
                                  % (self.pv_index, fmt(mc.evaluate(b))))

    # ---- krahasimi ------------------------------------------------------------
    def compare(self):
        if self.compare_thread and self.compare_thread.is_alive():
            return
        fen, d = self._fen(), self._depth()
        self.cmp_tree.delete(*self.cmp_tree.get_children())
        algos = list(mc.ALGORITHMS)
        if d >= 5:
            algos.remove("minimax")
        self.status.set("Krahasimi në thellësinë %d po ekzekutohet ..." % d)

        def work():
            for algo in algos:
                self.compare_q.put(mc.search(mc.Board(fen), d, algo))
            self.compare_q.put(None)
        self.compare_thread = threading.Thread(target=work, daemon=True)
        self.compare_thread.start()
        self._poll_compare()

    def _poll_compare(self):
        try:
            while True:
                r = self.compare_q.get_nowait()
                if r is None:
                    self.status.set("Krahasimi përfundoi: e njëjta vlerë, më pak nyje me Alpha-Beta.")
                    return
                self.cmp_tree.insert("", tk.END, values=(
                    mc.ALGORITHMS[r["algo"]], "{:,}".format(r["nodes"]), "{:,.1f}".format(r["ms"]),
                    r["best"], r["score_text"]))
        except queue.Empty:
            pass
        self.root.after(100, self._poll_compare)

    def close(self):
        self.running = False
        self.root.destroy()


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()
    if tk is None:
        print("tkinter nuk është i instaluar. Provo: python ui_minimax_chess.py --selftest")
        return 1
    root = tk.Tk()
    try:
        ttk.Style().theme_use("clam")
    except tk.TclError:
        pass
    App(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
