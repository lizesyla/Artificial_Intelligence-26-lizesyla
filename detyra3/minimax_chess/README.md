# MiniMax dhe Alpha-Beta Pruning në shah

[← Detyra 3](../README.md)

Raporti i plotë: [`report.md`](report.md)

```bash
python minimax_chess.py --test                          # 40 teste (perft, mati, vlerësimi, MiniMax = Alpha-Beta)
python minimax_chess.py --side w --depth 4              # i Bardhi në lëvizje, të tre algoritmet
python minimax_chess.py --side b --depth 4 --algo minimax
python minimax_chess.py --side b --depth 6 --algo ordered
python minimax_chess.py --side w --eval                 # ndarja e funksionit të vlerësimit
python minimax_chess.py --experiment --save             # rezultatet në results/
python minimax_chess.py --fen "<FEN>" --depth 3         # çdo pozicion tjetër
python minimax_chess.py --perft 4                       # numri i pozicioneve ligjore
python ui_minimax_chess.py                              # vizualizimi i kërkimit hap pas hapi
python ui_minimax_chess.py --selftest                   # vizualizimi = kërkimi i programit kryesor
python ui_minimax_chess.py --letters                    # figurat si shkronja, nëse fonti nuk ka simbolet e shahut
```

| Opsioni | Kuptimi |
|---|---|
| `--side w/b` | kush është në lëvizje (parazgjedhja: si në FEN) |
| `--depth N` | thellësia e kërkimit në gjysmëlëvizje (ply) |
| `--algo` | `minimax`, `alphabeta`, `ordered` (Alpha-Beta + renditje) ose `all` |
| `--experiment` | krahason algoritmet në thellësitë 1–4 (MiniMax) dhe 1–5 (Alpha-Beta) për të dyja palët |
| `--save` | ruan `results/results.md`, `runs.csv`, `nodes.png`, `time.png` |
