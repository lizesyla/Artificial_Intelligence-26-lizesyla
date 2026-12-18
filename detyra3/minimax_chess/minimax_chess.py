#!/usr/bin/env python3
"""
Detyra 3 — Teoria e Lojërave: MiniMax dhe Alpha-Beta Pruning në shah.

Programi përmban:
  * një gjenerues të plotë lëvizjesh ligjore për shahun (përfshirë rokadën,
    en passant dhe promovimin), i verifikuar me perft;
  * funksionin e vlerësimit (materiali, pozicioni i figurave, siguria e
    mbretit, struktura e ushtarëve dhe lëvizshmëria);
  * MiniMax-in e thjeshtë, Alpha-Beta Pruning dhe Alpha-Beta me renditje
    të lëvizjeve;
  * eksperimentin që krahason algoritmet në thellësi 1-4 (dhe 5) për të dyja
    palët, me tabela CSV/Markdown dhe grafikë.

Nuk nevojitet asnjë paketë e jashtme (matplotlib përdoret vetëm për grafikët,
nëse është i instaluar).

Shembuj:
    python minimax_chess.py --test
    python minimax_chess.py --side w --depth 4 --algo all
    python minimax_chess.py --side b --depth 5 --algo alphabeta
    python minimax_chess.py --experiment --save
    python minimax_chess.py --perft 4
"""

import argparse
import csv
import os
import sys
import time

START_FEN = "8/5pk1/6p1/3q4/3P4/5Q2/5PK1/8 w - - 0 1"

FILES = "abcdefgh"
RANKS = "12345678"
WHITE, BLACK = 0, 1

INF = 10 ** 9
MATE = 100000          # vlera e matit; matet më i shpejtë merr vlerë më të madhe
MATE_BOUND = MATE - 1000


def sq_name(s):
    return FILES[s & 7] + RANKS[s >> 3]


def parse_sq(name):
    return RANKS.index(name[1]) * 8 + FILES.index(name[0])


# ---------------------------------------------------------------------------
# Tabelat e parallogaritura të sulmeve (katrori a1 = 0, h8 = 63)
# ---------------------------------------------------------------------------

def _on_board(f, r):
    return 0 <= f < 8 and 0 <= r < 8


def _rays(dirs):
    table = []
    for s in range(64):
        f0, r0 = s & 7, s >> 3
        rays = []
        for df, dr in dirs:
            ray, f, r = [], f0 + df, r0 + dr
            while _on_board(f, r):
                ray.append(r * 8 + f)
                f, r = f + df, r + dr
            if ray:
                rays.append(ray)
        table.append(rays)
    return table


def _jumps(deltas):
    table = []
    for s in range(64):
        f0, r0 = s & 7, s >> 3
        table.append([(r0 + dr) * 8 + f0 + df for df, dr in deltas
                      if _on_board(f0 + df, r0 + dr)])
    return table


RAYS_ORTH = _rays([(0, 1), (0, -1), (1, 0), (-1, 0)])
RAYS_DIAG = _rays([(1, 1), (1, -1), (-1, 1), (-1, -1)])
KNIGHT = _jumps([(1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2)])
KING = _jumps([(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)])
# PAWN_ATT[c][s] = katroret që sulmon një ushtar i ngjyrës c i vendosur në s
PAWN_ATT = [_jumps([(-1, 1), (1, 1)]), _jumps([(-1, -1), (1, -1)])]

# të drejtat e rokadës: K=1, Q=2, k=4, q=8; maska që ruhet kur preket katrori
CASTLE_MASK = [15] * 64
CASTLE_MASK[parse_sq("a1")] = 15 & ~2
CASTLE_MASK[parse_sq("h1")] = 15 & ~1
CASTLE_MASK[parse_sq("e1")] = 15 & ~3
CASTLE_MASK[parse_sq("a8")] = 15 & ~8
CASTLE_MASK[parse_sq("h8")] = 15 & ~4
CASTLE_MASK[parse_sq("e8")] = 15 & ~12


# ---------------------------------------------------------------------------
# Tabela e shahut
# ---------------------------------------------------------------------------

class Board:
    """Tabela me 64 katrorë. Figurat e bardha me shkronja të mëdha (PNBRQK),
    të zezat me të vogla, katrori bosh me '.'. Lëvizja është treshja
    (nga, në, promovimi) ku promovimi është '' ose shkronja e figurës së re."""

    def __init__(self, fen=START_FEN):
        self.set_fen(fen)

    # ---- FEN ---------------------------------------------------------------
    def set_fen(self, fen):
        parts = fen.split()
        while len(parts) < 6:
            parts.append(["w", "-", "-", "0", "1"][len(parts) - 1])
        self.sq = ["."] * 64
        rows = parts[0].split("/")
        if len(rows) != 8:
            raise ValueError("FEN i pavlefshëm: " + fen)
        for i, row in enumerate(rows):
            r, f = 7 - i, 0
            for ch in row:
                if ch.isdigit():
                    f += int(ch)
                else:
                    if ch not in "PNBRQKpnbrqk" or f > 7:
                        raise ValueError("FEN i pavlefshëm: " + fen)
                    self.sq[r * 8 + f] = ch
                    f += 1
            if f != 8:
                raise ValueError("FEN i pavlefshëm: " + fen)
        self.turn = WHITE if parts[1] == "w" else BLACK
        self.castling = 0
        for ch, bit in (("K", 1), ("Q", 2), ("k", 4), ("q", 8)):
            if ch in parts[2]:
                self.castling |= bit
        self.ep = -1 if parts[3] == "-" else parse_sq(parts[3])
        self.halfmove = int(parts[4])
        self.fullmove = int(parts[5])
        self.king = [self.sq.index("K"), self.sq.index("k")]
        self.stack = []

    def fen(self):
        rows = []
        for r in range(7, -1, -1):
            row, empty = "", 0
            for f in range(8):
                p = self.sq[r * 8 + f]
                if p == ".":
                    empty += 1
                else:
                    if empty:
                        row += str(empty)
                        empty = 0
                    row += p
            if empty:
                row += str(empty)
            rows.append(row)
        cas = "".join(ch for ch, bit in (("K", 1), ("Q", 2), ("k", 4), ("q", 8))
                      if self.castling & bit) or "-"
        ep = sq_name(self.ep) if self.ep >= 0 else "-"
        return "%s %s %s %s %d %d" % ("/".join(rows), "wb"[self.turn], cas, ep,
                                      self.halfmove, self.fullmove)

    def __str__(self):
        lines = []
        for r in range(7, -1, -1):
            lines.append(RANKS[r] + "  " + " ".join(self.sq[r * 8:r * 8 + 8]))
        lines.append("   " + " ".join(FILES))
        return "\n".join(lines)

    # ---- sulmet ------------------------------------------------------------
    def attacked(self, s, by):
        """A sulmohet katrori s nga ndonjë figurë e ngjyrës `by`?"""
        b = self.sq
        if by == WHITE:
            P, N, B, R, Q, K = "PNBRQK"
        else:
            P, N, B, R, Q, K = "pnbrqk"
        for t in PAWN_ATT[1 - by][s]:
            if b[t] == P:
                return True
        for t in KNIGHT[s]:
            if b[t] == N:
                return True
        for t in KING[s]:
            if b[t] == K:
                return True
        for ray in RAYS_ORTH[s]:
            for t in ray:
                q = b[t]
                if q != ".":
                    if q == R or q == Q:
                        return True
                    break
        for ray in RAYS_DIAG[s]:
            for t in ray:
                q = b[t]
                if q != ".":
                    if q == B or q == Q:
                        return True
                    break
        return False

    def in_check(self, color=None):
        c = self.turn if color is None else color
        return self.attacked(self.king[c], 1 - c)

    # ---- gjenerimi i lëvizjeve --------------------------------------------
    def pseudo_moves(self):
        b, us = self.sq, self.turn
        own = str.isupper if us == WHITE else str.islower
        moves = []
        for s in range(64):
            p = b[s]
            if p == "." or not own(p):
                continue
            t = p.upper()
            if t == "P":
                self._pawn_moves(s, us, moves)
            elif t == "N":
                for d in KNIGHT[s]:
                    if not own(b[d]):
                        moves.append((s, d, ""))
            elif t == "K":
                for d in KING[s]:
                    if not own(b[d]):
                        moves.append((s, d, ""))
                self._castling_moves(s, us, moves)
            else:
                rays = []
                if t in "RQ":
                    rays += RAYS_ORTH[s]
                if t in "BQ":
                    rays += RAYS_DIAG[s]
                for ray in rays:
                    for d in ray:
                        q = b[d]
                        if q == ".":
                            moves.append((s, d, ""))
                        else:
                            if not own(q):
                                moves.append((s, d, ""))
                            break
        return moves

    def _pawn_moves(self, s, us, moves):
        b = self.sq
        if us == WHITE:
            fwd, start, last, promos, enemy = 8, 1, 7, "QRBN", str.islower
        else:
            fwd, start, last, promos, enemy = -8, 6, 0, "qrbn", str.isupper
        t = s + fwd
        if b[t] == ".":
            self._add_pawn(s, t, last, promos, moves)
            if s >> 3 == start and b[t + fwd] == ".":
                moves.append((s, t + fwd, ""))
        for t in PAWN_ATT[us][s]:
            if enemy(b[t]) or t == self.ep:
                self._add_pawn(s, t, last, promos, moves)

    @staticmethod
    def _add_pawn(s, t, last, promos, moves):
        if t >> 3 == last:
            for c in promos:
                moves.append((s, t, c))
        else:
            moves.append((s, t, ""))

    def _castling_moves(self, s, us, moves):
        b, c = self.sq, self.castling
        if us == WHITE and s == 4 and c & 3:
            if (c & 1 and b[5] == "." and b[6] == "." and b[7] == "R"
                    and not self.attacked(4, BLACK) and not self.attacked(5, BLACK)):
                moves.append((4, 6, ""))
            if (c & 2 and b[3] == "." and b[2] == "." and b[1] == "." and b[0] == "R"
                    and not self.attacked(4, BLACK) and not self.attacked(3, BLACK)):
                moves.append((4, 2, ""))
        elif us == BLACK and s == 60 and c & 12:
            if (c & 4 and b[61] == "." and b[62] == "." and b[63] == "r"
                    and not self.attacked(60, WHITE) and not self.attacked(61, WHITE)):
                moves.append((60, 62, ""))
            if (c & 8 and b[59] == "." and b[58] == "." and b[57] == "." and b[56] == "r"
                    and not self.attacked(60, WHITE) and not self.attacked(59, WHITE)):
                moves.append((60, 58, ""))

    def legal_moves(self):
        us, res = self.turn, []
        for m in self.pseudo_moves():
            self.make(m)
            if not self.attacked(self.king[us], 1 - us):
                res.append(m)
            self.unmake()
        return res

    def has_legal_move(self):
        us = self.turn
        for m in self.pseudo_moves():
            self.make(m)
            ok = not self.attacked(self.king[us], 1 - us)
            self.unmake()
            if ok:
                return True
        return False

    # ---- bërja dhe zhbërja e lëvizjes -------------------------------------
    def make(self, m):
        fr, to, promo = m
        b = self.sq
        p = b[fr]
        cap_sq, cap = to, b[to]
        if (p == "P" or p == "p") and to == self.ep and cap == ".":
            cap_sq = to - 8 if p == "P" else to + 8
            cap = b[cap_sq]
            b[cap_sq] = "."
        rook_fr = rook_to = -1
        if (p == "K" or p == "k") and abs(to - fr) == 2:
            rook_fr, rook_to = (fr + 3, fr + 1) if to > fr else (fr - 4, fr - 1)
            b[rook_to], b[rook_fr] = b[rook_fr], "."
        self.stack.append((fr, to, p, cap, cap_sq, rook_fr, rook_to,
                           self.castling, self.ep, self.halfmove, self.fullmove))
        b[fr] = "."
        b[to] = promo if promo else p
        if p == "K":
            self.king[WHITE] = to
        elif p == "k":
            self.king[BLACK] = to
        self.castling &= CASTLE_MASK[fr] & CASTLE_MASK[to]
        is_pawn = p == "P" or p == "p"
        self.ep = (fr + to) // 2 if is_pawn and abs(to - fr) == 16 else -1
        self.halfmove = 0 if is_pawn or cap != "." else self.halfmove + 1
        if self.turn == BLACK:
            self.fullmove += 1
        self.turn ^= 1

    def unmake(self):
        (fr, to, p, cap, cap_sq, rook_fr, rook_to,
         self.castling, self.ep, self.halfmove, self.fullmove) = self.stack.pop()
        b = self.sq
        b[to] = "."
        b[cap_sq] = cap
        b[fr] = p
        if rook_fr >= 0:
            b[rook_fr], b[rook_to] = b[rook_to], "."
        if p == "K":
            self.king[WHITE] = fr
        elif p == "k":
            self.king[BLACK] = fr
        self.turn ^= 1

    # ---- notacioni ---------------------------------------------------------
    def san(self, m, legal=None):
        """Notacioni standard algjebrik (SAN), p.sh. Qxf7+, exd5, e8=Q#."""
        fr, to, promo = m
        p = self.sq[fr]
        t = p.upper()
        if t == "K" and abs(to - fr) == 2:
            s = "O-O" if to > fr else "O-O-O"
        else:
            cap = self.sq[to] != "." or (t == "P" and to == self.ep)
            if t == "P":
                s = (FILES[fr & 7] + "x" if cap else "") + sq_name(to)
                if promo:
                    s += "=" + promo.upper()
            else:
                legal = legal if legal is not None else self.legal_moves()
                others = [o[0] for o in legal
                          if o[1] == to and o[0] != fr and self.sq[o[0]] == p]
                dis = ""
                if others:
                    if all((o & 7) != (fr & 7) for o in others):
                        dis = FILES[fr & 7]
                    elif all((o >> 3) != (fr >> 3) for o in others):
                        dis = RANKS[fr >> 3]
                    else:
                        dis = sq_name(fr)
                s = t + dis + ("x" if cap else "") + sq_name(to)
        self.make(m)
        if self.in_check():
            s += "+" if self.has_legal_move() else "#"
        self.unmake()
        return s

    def line_san(self, moves):
        """Vargu i lëvizjeve si tekst me numra, p.sh. '1. Qf3-... 1... Kh7'."""
        out, made = [], 0
        for i, m in enumerate(moves):
            if self.turn == WHITE:
                out.append("%d. %s" % (self.fullmove, self.san(m)))
            elif i == 0:
                out.append("%d... %s" % (self.fullmove, self.san(m)))
            else:
                out.append(self.san(m))
            self.make(m)
            made += 1
        for _ in range(made):
            self.unmake()
        return " ".join(out)

    def parse_san(self, text):
        for m in self.legal_moves():
            if self.san(m).rstrip("+#") == text.rstrip("+#"):
                return m
        raise ValueError("Lëvizje e paligjshme: " + text)


def perft(board, depth):
    if depth == 0:
        return 1
    n = 0
    for m in board.legal_moves():
        board.make(m)
        n += perft(board, depth - 1)
        board.unmake()
    return n


# ---------------------------------------------------------------------------
# Funksioni i vlerësimit
# ---------------------------------------------------------------------------
# Vlera është gjithmonë nga këndvështrimi i të Bardhit, në centipawn
# (100 = një ushtar): pozitive = i Bardhi më mirë, negative = i Ziu më mirë.

PIECE_VALUE = {"P": 100, "N": 320, "B": 330, "R": 500, "Q": 900, "K": 0}
PHASE_WEIGHT = {"P": 0, "N": 1, "B": 1, "R": 2, "Q": 4, "K": 0}
PHASE_MAX = 24


def _table(rows):
    """Tabelat shkruhen siç duken nga i Bardhi (rreshti 8 lart);
    i kthejmë në indeksim a1 = 0."""
    flat = [v for row in rows for v in row]
    return [flat[(7 - (s >> 3)) * 8 + (s & 7)] for s in range(64)]


PST_MG = {
    "P": _table([
        [0, 0, 0, 0, 0, 0, 0, 0],
        [50, 50, 50, 50, 50, 50, 50, 50],
        [10, 10, 20, 30, 30, 20, 10, 10],
        [5, 5, 10, 25, 25, 10, 5, 5],
        [0, 0, 0, 20, 20, 0, 0, 0],
        [5, -5, -10, 0, 0, -10, -5, 5],
        [5, 10, 10, -20, -20, 10, 10, 5],
        [0, 0, 0, 0, 0, 0, 0, 0]]),
    "N": _table([
        [-50, -40, -30, -30, -30, -30, -40, -50],
        [-40, -20, 0, 0, 0, 0, -20, -40],
        [-30, 0, 10, 15, 15, 10, 0, -30],
        [-30, 5, 15, 20, 20, 15, 5, -30],
        [-30, 0, 15, 20, 20, 15, 0, -30],
        [-30, 5, 10, 15, 15, 10, 5, -30],
        [-40, -20, 0, 5, 5, 0, -20, -40],
        [-50, -40, -30, -30, -30, -30, -40, -50]]),
    "B": _table([
        [-20, -10, -10, -10, -10, -10, -10, -20],
        [-10, 0, 0, 0, 0, 0, 0, -10],
        [-10, 0, 5, 10, 10, 5, 0, -10],
        [-10, 5, 5, 10, 10, 5, 5, -10],
        [-10, 0, 10, 10, 10, 10, 0, -10],
        [-10, 10, 10, 10, 10, 10, 10, -10],
        [-10, 5, 0, 0, 0, 0, 5, -10],
        [-20, -10, -10, -10, -10, -10, -10, -20]]),
    "R": _table([
        [0, 0, 0, 0, 0, 0, 0, 0],
        [5, 10, 10, 10, 10, 10, 10, 5],
        [-5, 0, 0, 0, 0, 0, 0, -5],
        [-5, 0, 0, 0, 0, 0, 0, -5],
        [-5, 0, 0, 0, 0, 0, 0, -5],
        [-5, 0, 0, 0, 0, 0, 0, -5],
        [-5, 0, 0, 0, 0, 0, 0, -5],
        [0, 0, 0, 5, 5, 0, 0, 0]]),
    "Q": _table([
        [-20, -10, -10, -5, -5, -10, -10, -20],
        [-10, 0, 0, 0, 0, 0, 0, -10],
        [-10, 0, 5, 5, 5, 5, 0, -10],
        [-5, 0, 5, 5, 5, 5, 0, -5],
        [0, 0, 5, 5, 5, 5, 0, -5],
        [-10, 5, 5, 5, 5, 5, 0, -10],
        [-10, 0, 5, 0, 0, 0, 0, -10],
        [-20, -10, -10, -5, -5, -10, -10, -20]]),
    "K": _table([
        [-30, -40, -40, -50, -50, -40, -40, -30],
        [-30, -40, -40, -50, -50, -40, -40, -30],
        [-30, -40, -40, -50, -50, -40, -40, -30],
        [-30, -40, -40, -50, -50, -40, -40, -30],
        [-20, -30, -30, -40, -40, -30, -30, -20],
        [-10, -20, -20, -20, -20, -20, -20, -10],
        [20, 20, 0, 0, 0, 0, 20, 20],
        [20, 30, 10, 0, 0, 10, 30, 20]]),
}
PST_EG = dict(PST_MG)
PST_EG["P"] = _table([
    [0, 0, 0, 0, 0, 0, 0, 0],
    [80, 80, 80, 80, 80, 80, 80, 80],
    [50, 50, 50, 50, 50, 50, 50, 50],
    [30, 30, 30, 30, 30, 30, 30, 30],
    [15, 15, 15, 15, 15, 15, 15, 15],
    [5, 5, 5, 5, 5, 5, 5, 5],
    [0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0]])
PST_EG["K"] = _table([
    [-50, -40, -30, -20, -20, -30, -40, -50],
    [-30, -20, -10, 0, 0, -10, -20, -30],
    [-30, -10, 20, 30, 30, 20, -10, -30],
    [-30, -10, 30, 40, 40, 30, -10, -30],
    [-30, -10, 30, 40, 40, 30, -10, -30],
    [-30, -10, 20, 30, 30, 20, -10, -30],
    [-30, -30, 0, 0, 0, 0, -30, -30],
    [-50, -30, -30, -30, -30, -30, -30, -50]])

PASSED_BONUS = [0, 10, 15, 25, 40, 65, 100, 0]   # sipas rreshtit relativ 0..7
DOUBLED_PENALTY = 15
ISOLATED_PENALTY = 12
SHIELD_NEAR, SHIELD_FAR = 15, 8                  # ushtarët para mbretit
KING_ZONE_ATTACK = 8                             # për çdo katror pranë mbretit të sulmuar
QUEEN_TROPISM = 4                                # afërsia e mbretëreshës kundërshtare
OPEN_KING_PENALTY = 20                           # mbret pa asnjë ushtar mbrojtës
MOBILITY = {"N": 4, "B": 3, "R": 2, "Q": 2}


def evaluate(board, detail=False):
    """Vlerësimi statik nga këndvështrimi i të Bardhit (centipawn).
    Me detail=True kthen edhe ndarjen sipas komponentëve."""
    b = board.sq
    phase = 0
    pawns_file = [[0] * 8, [0] * 8]
    pawns = ([], [])
    queens = [0, 0]
    for s in range(64):
        p = b[s]
        if p == ".":
            continue
        t = p.upper()
        c = WHITE if p.isupper() else BLACK
        phase += PHASE_WEIGHT[t]
        if t == "P":
            pawns_file[c][s & 7] += 1
            pawns[c].append(s)
        elif t == "Q":
            queens[c] += 1
    phase = min(phase, PHASE_MAX)
    mg_w = phase / PHASE_MAX            # 1 = mesloja, 0 = fundloja

    comp = {"material": 0, "position": 0, "king_safety": 0,
            "pawn_structure": 0, "mobility": 0}

    for s in range(64):
        p = b[s]
        if p == ".":
            continue
        t = p.upper()
        white = p.isupper()
        sign = 1 if white else -1
        idx = s if white else s ^ 56            # pasqyrimi vertikal për të Ziun
        comp["material"] += sign * PIECE_VALUE[t]
        comp["position"] += sign * round(mg_w * PST_MG[t][idx] + (1 - mg_w) * PST_EG[t][idx])
        if t in MOBILITY:
            comp["mobility"] += sign * MOBILITY[t] * _mobility(b, s, t, white)

    # struktura e ushtarëve: ushtarë të kaluar, të dyfishuar, të izoluar
    for c in (WHITE, BLACK):
        sign = 1 if c == WHITE else -1
        enemy = pawns[1 - c]
        score = 0
        for f in range(8):
            if pawns_file[c][f] > 1:
                score -= DOUBLED_PENALTY * (pawns_file[c][f] - 1)
        for s in pawns[c]:
            f, r = s & 7, s >> 3
            left = pawns_file[c][f - 1] if f > 0 else 0
            right = pawns_file[c][f + 1] if f < 7 else 0
            if left == 0 and right == 0:
                score -= ISOLATED_PENALTY
            rel = r if c == WHITE else 7 - r
            passed = True
            for e in enemy:
                ef, er = e & 7, e >> 3
                if abs(ef - f) <= 1 and ((c == WHITE and er > r) or (c == BLACK and er < r)):
                    passed = False
                    break
            if passed:
                score += PASSED_BONUS[rel]
        comp["pawn_structure"] += sign * score

    # siguria e mbretit: ka rëndësi vetëm kur kundërshtari ka mbretëreshë
    for c in (WHITE, BLACK):
        if not queens[1 - c]:
            continue
        sign = 1 if c == WHITE else -1
        k = board.king[c]
        kf, kr = k & 7, k >> 3
        step = 1 if c == WHITE else -1
        own_p = "P" if c == WHITE else "p"
        score, shield = 0, 0
        for df in (-1, 0, 1):
            f = kf + df
            if not 0 <= f < 8:
                continue
            for dist, bonus in ((1, SHIELD_NEAR), (2, SHIELD_FAR)):
                r = kr + step * dist
                if 0 <= r < 8 and b[r * 8 + f] == own_p:
                    score += bonus
                    shield += 1
                    break
        if shield == 0:
            score -= OPEN_KING_PENALTY
        for z in KING[k]:
            if board.attacked(z, 1 - c):
                score -= KING_ZONE_ATTACK
        enemy_q = "q" if c == WHITE else "Q"
        for s in range(64):
            if b[s] == enemy_q:
                d = max(abs((s & 7) - kf), abs((s >> 3) - kr))
                score -= QUEEN_TROPISM * (7 - d)
        comp["king_safety"] += sign * score

    total = sum(comp.values())
    if detail:
        comp["total"] = total
        comp["phase_mg"] = round(mg_w, 3)
        return total, comp
    return total


def _mobility(b, s, t, white):
    own = str.isupper if white else str.islower
    n = 0
    if t == "N":
        for d in KNIGHT[s]:
            if not own(b[d]):
                n += 1
        return n
    rays = []
    if t in "RQ":
        rays += RAYS_ORTH[s]
    if t in "BQ":
        rays += RAYS_DIAG[s]
    for ray in rays:
        for d in ray:
            q = b[d]
            if q == ".":
                n += 1
            else:
                if not own(q):
                    n += 1
                break
    return n


def terminal_score(board, ply):
    """Vlera kur pala në lëvizje nuk ka lëvizje ligjore: mat ose pat."""
    if board.in_check():
        return -(MATE - ply) if board.turn == WHITE else (MATE - ply)
    return 0


# ---------------------------------------------------------------------------
# Algoritmet e kërkimit
# ---------------------------------------------------------------------------

class Stats:
    def __init__(self):
        self.nodes = 0          # nyjet e vizituara (çdo thirrje e kërkimit)
        self.leaves = 0         # nyjet e vlerësuara me funksionin statik
        self.cutoffs = 0        # prerjet alpha-beta


def minimax(board, depth, ply, st):
    """MiniMax i thjeshtë: i Bardhi maksimizon, i Ziu minimizon.
    Kthen (vlera, variacioni_kryesor)."""
    st.nodes += 1
    if depth == 0:
        if not board.has_legal_move():
            return terminal_score(board, ply), []
        st.leaves += 1
        return evaluate(board), []
    moves = board.legal_moves()
    if not moves:
        return terminal_score(board, ply), []
    maximizing = board.turn == WHITE
    best, best_pv = (-INF if maximizing else INF), []
    for m in moves:
        board.make(m)
        v, pv = minimax(board, depth - 1, ply + 1, st)
        board.unmake()
        if (v > best) if maximizing else (v < best):
            best, best_pv = v, [m] + pv
    return best, best_pv


def alphabeta(board, depth, alpha, beta, ply, st, order=False):
    """Alpha-Beta Pruning. alpha = vlera më e mirë e garantuar për MAX
    (të Bardhin), beta = për MIN (të Ziun). Kur alpha >= beta, lëvizjet e
    mbetura nuk mund ta ndryshojnë rezultatin dhe priten."""
    st.nodes += 1
    if depth == 0:
        if not board.has_legal_move():
            return terminal_score(board, ply), []
        st.leaves += 1
        return evaluate(board), []
    moves = board.legal_moves()
    if not moves:
        return terminal_score(board, ply), []
    if order:
        moves = order_moves(board, moves)
    best_pv = []
    if board.turn == WHITE:
        best = -INF
        for m in moves:
            board.make(m)
            v, pv = alphabeta(board, depth - 1, alpha, beta, ply + 1, st, order)
            board.unmake()
            if v > best:
                best, best_pv = v, [m] + pv
            if best > alpha:
                alpha = best
            if alpha >= beta:
                st.cutoffs += 1
                break
    else:
        best = INF
        for m in moves:
            board.make(m)
            v, pv = alphabeta(board, depth - 1, alpha, beta, ply + 1, st, order)
            board.unmake()
            if v < best:
                best, best_pv = v, [m] + pv
            if best < beta:
                beta = best
            if alpha >= beta:
                st.cutoffs += 1
                break
    return best, best_pv


def order_moves(board, moves):
    """Renditja e lëvizjeve: shahet, kapjet (MVV-LVA) dhe promovimet së pari.
    Sa më herët të shqyrtohet lëvizja më e mirë, aq më shumë prerje."""
    b = board.sq
    scored = []
    for i, m in enumerate(moves):
        fr, to, promo = m
        key = 0
        victim = b[to]
        if victim != ".":
            key += 10000 + 10 * PIECE_VALUE[victim.upper()] - PIECE_VALUE[b[fr].upper()] // 10
        elif b[fr] in "Pp" and to == board.ep:
            key += 10000 + 1000 - 10
        if promo:
            key += 9000 + PIECE_VALUE[promo.upper()]
        board.make(m)
        if board.in_check():
            key += 20000
        board.unmake()
        scored.append((-key, i, m))
    scored.sort()
    return [m for _, _, m in scored]


ALGORITHMS = {
    "minimax": "MiniMax",
    "alphabeta": "Alpha-Beta",
    "ordered": "Alpha-Beta + renditje",
}


def search(board, depth, algo):
    """Ekzekuton një algoritëm dhe kthen një fjalor me rezultatet."""
    st = Stats()
    t0 = time.perf_counter()
    if algo == "minimax":
        score, pv = minimax(board, depth, 0, st)
    elif algo == "alphabeta":
        score, pv = alphabeta(board, depth, -INF, INF, 0, st, order=False)
    elif algo == "ordered":
        score, pv = alphabeta(board, depth, -INF, INF, 0, st, order=True)
    else:
        raise ValueError(algo)
    ms = (time.perf_counter() - t0) * 1000
    return {
        "algo": algo,
        "depth": depth,
        "side": "wb"[board.turn],
        "score": score,
        "score_text": score_text(score),
        "best": board.san(pv[0]) if pv else "-",
        "pv": board.line_san(pv),
        "pv_moves": pv,
        "nodes": st.nodes,
        "leaves": st.leaves,
        "cutoffs": st.cutoffs,
        "ms": ms,
    }


def score_text(score):
    if abs(score) >= MATE_BOUND:
        plies = MATE - abs(score)
        moves = (plies + 1) // 2
        return ("+M%d" if score > 0 else "-M%d") % moves
    return "%+.2f" % (score / 100)


# ---------------------------------------------------------------------------
# Eksperimenti
# ---------------------------------------------------------------------------

def fen_for_side(fen, side):
    parts = fen.split()
    parts[1] = side
    return " ".join(parts)


def mirror_fen(fen):
    """Pozicioni i pasqyruar: rreshtat e përmbysur dhe ngjyrat e ndërruara."""
    parts = fen.split()
    parts[0] = "/".join(reversed(parts[0].split("/"))).swapcase()
    parts[1] = "b" if parts[1] == "w" else "w"
    return " ".join(parts[:2] + ["-", "-"] + parts[4:])


def run_experiment(fen, max_depth, extra_depth, out_dir=None, verbose=True):
    rows = []
    for side in ("w", "b"):
        board = Board(fen_for_side(fen, side))
        if verbose:
            print("\n=== %s në lëvizje ===  FEN: %s" % ("I Bardhi" if side == "w" else "I Ziu", board.fen()))
        for depth in range(1, extra_depth + 1):
            algos = ["minimax", "alphabeta", "ordered"] if depth <= max_depth else ["alphabeta", "ordered"]
            ref = None
            for algo in algos:
                r = search(board, depth, algo)
                rows.append(r)
                if ref is None:
                    ref = r
                same = r["score"] == ref["score"]
                if verbose:
                    print("d=%d %-22s nyje=%9d  koha=%10.1f ms  lëvizja=%-7s vlera=%-7s %s"
                          % (depth, ALGORITHMS[algo], r["nodes"], r["ms"], r["best"], r["score_text"],
                             "" if same else "  <-- VLERË E NDRYSHME!"))
                if not same:
                    raise AssertionError("Alpha-Beta dha vlerë tjetër nga MiniMax")
            if verbose:
                print("      PV: %s" % rows[-len(algos)]["pv"])
    if out_dir:
        save_results(rows, out_dir, fen)
    return rows


def save_results(rows, out_dir, fen):
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "runs.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["side", "depth", "algorithm", "nodes", "leaves", "cutoffs", "time_ms",
                    "best_move", "score_cp", "score", "principal_variation"])
        for r in rows:
            w.writerow([r["side"], r["depth"], r["algo"], r["nodes"], r["leaves"], r["cutoffs"],
                        "%.1f" % r["ms"], r["best"], r["score"], r["score_text"], r["pv"]])

    lines = ["# Rezultatet e eksperimentit", "",
             "Pozicioni: `%s`" % fen, "",
             "Python %s, %s" % (sys.version.split()[0], sys.platform), ""]
    for side, title in (("w", "I Bardhi në lëvizje"), ("b", "I Ziu në lëvizje")):
        lines += ["## " + title, "",
                  "| Thellësia | Algoritmi | Nyjet e eksploruara | Koha (ms) | Lëvizja më e mirë | Vlerësimi | Variacioni kryesor (PV) |",
                  "|---|---|---:|---:|---|---:|---|"]
        for r in rows:
            if r["side"] == side:
                lines.append("| %d | %s | %s | %s | %s | %s | %s |" % (
                    r["depth"], ALGORITHMS[r["algo"]], "{:,}".format(r["nodes"]),
                    "{:,.1f}".format(r["ms"]), r["best"], r["score_text"], r["pv"]))
        lines.append("")
        lines += ["### Përfitimi nga Alpha-Beta", "",
                  "| Thellësia | Nyjet MiniMax | Nyjet Alpha-Beta | Ulja | Nyjet AB + renditje | Ulja | Shpejtimi (AB) | Shpejtimi (AB + renditje) |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|"]
        by = {(r["depth"], r["algo"]): r for r in rows if r["side"] == side}
        for d in sorted({r["depth"] for r in rows if r["side"] == side}):
            mm, ab, ob = by.get((d, "minimax")), by[(d, "alphabeta")], by[(d, "ordered")]
            if mm:
                lines.append("| %d | %s | %s | %.1f%% | %s | %.1f%% | %.1f× | %.1f× |" % (
                    d, "{:,}".format(mm["nodes"]), "{:,}".format(ab["nodes"]),
                    100 * (1 - ab["nodes"] / mm["nodes"]), "{:,}".format(ob["nodes"]),
                    100 * (1 - ob["nodes"] / mm["nodes"]), mm["ms"] / ab["ms"], mm["ms"] / ob["ms"]))
            else:
                lines.append("| %d | — | %s | — | %s | — | — | — |" % (
                    d, "{:,}".format(ab["nodes"]), "{:,}".format(ob["nodes"])))
        lines.append("")
    with open(os.path.join(out_dir, "results.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    make_charts(rows, out_dir)
    print("\nRezultatet u ruajtën në", out_dir)


def make_charts(rows, out_dir):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib nuk është i instaluar; grafikët nuk u krijuan.")
        return
    colors = {"minimax": "#2a6fdb", "alphabeta": "#e8743b", "ordered": "#19a979"}
    for metric, ylabel, fname in (("nodes", "Nyjet e eksploruara (shkallë log)", "nodes.png"),
                                  ("ms", "Koha e ekzekutimit në ms (shkallë log)", "time.png")):
        fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
        for ax, side, title in ((axes[0], "w", "I Bardhi në lëvizje"), (axes[1], "b", "I Ziu në lëvizje")):
            for algo in ("minimax", "alphabeta", "ordered"):
                pts = sorted((r["depth"], r[metric]) for r in rows if r["side"] == side and r["algo"] == algo)
                if pts:
                    ax.plot([p[0] for p in pts], [p[1] for p in pts], marker="o", linewidth=2,
                            color=colors[algo], label=ALGORITHMS[algo])
            ax.set_yscale("log")
            ax.set_title(title)
            ax.set_xlabel("Thellësia e kërkimit")
            ax.set_xticks(sorted({r["depth"] for r in rows}))
            ax.grid(True, which="major", alpha=0.3)
            for spine in ("top", "right"):
                ax.spines[spine].set_visible(False)
        axes[0].set_ylabel(ylabel)
        axes[0].legend(frameon=False)
        fig.tight_layout()
        fig.savefig(os.path.join(out_dir, fname), dpi=130)
        plt.close(fig)


# ---------------------------------------------------------------------------
# Testet
# ---------------------------------------------------------------------------

def run_tests():
    passed = 0

    def check(name, cond):
        nonlocal passed
        if not cond:
            raise AssertionError("TESTI DËSHTOI: " + name)
        passed += 1
        print("  ok  " + name)

    print("Perft (numri i pozicioneve ligjore, krahasuar me vlerat e njohura):")
    perft_cases = [
        ("pozicioni fillestar", "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", [20, 400, 8902]),
        ("Kiwipete (rokada, en passant)", "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", [48, 2039]),
        ("pozicioni 3 (en passant me pin)", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", [14, 191, 2812, 43238]),
        ("pozicioni 4 (promovime)", "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", [6, 264, 9467]),
        ("pozicioni i detyrës, i Bardhi", START_FEN, [8, 205, 4333]),
        ("pozicioni i detyrës, i Ziu", fen_for_side(START_FEN, "b"), [28, 479, 12212]),
    ]
    for name, fen, counts in perft_cases:
        b = Board(fen)
        got = [perft(b, d) for d in range(1, len(counts) + 1)]
        check("perft %s %s" % (name, counts), got == counts)
        check("tabela e pandryshuar pas perft (%s)" % name, b.fen() == Board(fen).fen())

    print("FEN dhe SAN:")
    b = Board(START_FEN)
    check("FEN lexohet dhe shkruhet njësoj", b.fen() == START_FEN)
    check("figurat e detyrës", b.sq[parse_sq("g2")] == "K" and b.sq[parse_sq("f3")] == "Q"
          and b.sq[parse_sq("d5")] == "q" and b.sq[parse_sq("g7")] == "k")
    check("SAN: Qxd5 është lëvizje e ligjshme", "Qxd5" in [b.san(m) for m in b.legal_moves()])

    print("Mati dhe pati:")
    mate1 = Board("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")
    for algo in ("minimax", "alphabeta", "ordered"):
        r = search(mate1, 1, algo)
        check("%s gjen Ra8# (mat në 1)" % algo, r["best"] == "Ra8#" and r["score"] == MATE - 1)
    mate2 = Board("k7/8/1K6/8/8/8/8/7Q w - - 0 1")
    r = search(mate2, 3, "alphabeta")
    check("Alpha-Beta gjen mat në 2 (thellësia 3)", r["score_text"] == "+M1" or r["score_text"] == "+M2")
    stale = Board("k7/2Q5/1K6/8/8/8/8/8 b - - 0 1")
    check("pat = 0", not stale.has_legal_move() and terminal_score(stale, 0) == 0)

    print("Vlerësimi:")
    sym = Board("4k3/pppppppp/8/8/8/8/PPPPPPPP/4K3 w - - 0 1")
    check("pozicioni simetrik vlerësohet 0", evaluate(sym) == 0)
    flipped = Board("8/5pk1/6p1/3q4/3P4/5Q2/5PK1/8 w - - 0 1")
    mirror = Board(mirror_fen(START_FEN))
    check("vlerësimi është antisimetrik (pozicioni i pasqyruar)", evaluate(flipped) == -evaluate(mirror))

    print("MiniMax = Alpha-Beta (vlera dhe lëvizja):")
    for side in "wb":
        b = Board(fen_for_side(START_FEN, side))
        for d in (1, 2, 3):
            mm, ab, ob = (search(b, d, a) for a in ("minimax", "alphabeta", "ordered"))
            check("%s d=%d: vlera e njëjtë (%s)" % (side, d, mm["score_text"]),
                  mm["score"] == ab["score"] == ob["score"])
            check("%s d=%d: e njëjta lëvizje dhe PV për MiniMax dhe Alpha-Beta" % (side, d),
                  mm["pv"] == ab["pv"])
            check("%s d=%d: Alpha-Beta viziton më pak nyje" % (side, d),
                  ob["nodes"] <= ab["nodes"] <= mm["nodes"])
    print("\nTë gjitha %d testet kaluan." % passed)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description="MiniMax dhe Alpha-Beta Pruning në shah (Detyra 3)")
    ap.add_argument("--fen", default=START_FEN, help="pozicioni në FEN (parazgjedhja: pozicioni i detyrës)")
    ap.add_argument("--side", choices=["w", "b"], help="kush është në lëvizje (mbishkruan FEN-in)")
    ap.add_argument("--depth", type=int, default=4, help="thellësia e kërkimit në gjysmëlëvizje (ply)")
    ap.add_argument("--algo", default="all", choices=["minimax", "alphabeta", "ordered", "all"])
    ap.add_argument("--eval", action="store_true", help="shfaq ndarjen e funksionit të vlerësimit")
    ap.add_argument("--experiment", action="store_true", help="krahasimi në thellësi 1..--max-depth për të dyja palët")
    ap.add_argument("--max-depth", type=int, default=4, help="thellësia maksimale për MiniMax në eksperiment")
    ap.add_argument("--extra-depth", type=int, default=5, help="thellësia maksimale për Alpha-Beta në eksperiment")
    ap.add_argument("--save", action="store_true", help="ruaj rezultatet e eksperimentit në results/")
    ap.add_argument("--perft", type=int, metavar="N", help="numëro pozicionet deri në thellësinë N")
    ap.add_argument("--test", action="store_true", help="ekzekuto testet")
    args = ap.parse_args()

    if args.test:
        run_tests()
        return
    fen = fen_for_side(args.fen, args.side) if args.side else args.fen
    if args.experiment:
        out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results") if args.save else None
        run_experiment(fen, args.max_depth, max(args.extra_depth, args.max_depth), out)
        return
    board = Board(fen)
    print(board)
    print("FEN:", board.fen())
    print("Në lëvizje:", "i Bardhi" if board.turn == WHITE else "i Ziu")
    if args.perft:
        for d in range(1, args.perft + 1):
            t0 = time.perf_counter()
            n = perft(board, d)
            print("perft(%d) = %d   (%.2f s)" % (d, n, time.perf_counter() - t0))
        return
    if args.eval:
        _, comp = evaluate(board, detail=True)
        print("\nVlerësimi statik (centipawn, nga këndvështrimi i të Bardhit):")
        for k, v in comp.items():
            print("  %-15s %s" % (k, v))
        return
    algos = ["minimax", "alphabeta", "ordered"] if args.algo == "all" else [args.algo]
    print()
    for algo in algos:
        r = search(board, args.depth, algo)
        print("%-22s d=%d" % (ALGORITHMS[algo], args.depth))
        print("  Lëvizja më e mirë:   %s" % r["best"])
        print("  Vlerësimi:           %s  (%d cp, nga këndvështrimi i të Bardhit)" % (r["score_text"], r["score"]))
        print("  Nyjet e eksploruara: %s   (gjethe: %s, prerje: %s)" % (
            "{:,}".format(r["nodes"]), "{:,}".format(r["leaves"]), "{:,}".format(r["cutoffs"])))
        print("  Koha:                %.1f ms" % r["ms"])
        print("  Variacioni kryesor:  %s\n" % r["pv"])


if __name__ == "__main__":
    main()
