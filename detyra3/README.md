# Detyra 3 — Teoria e Lojërave: MiniMax me Alpha-Beta Pruning

[← Faqja kryesore e repo-s](../README.md)

Përshkrimi i detyrës: [Detyra3.md](https://github.com/adrianymeri/Artificial-Intelligence-2026/blob/main/Detyra3.md) · Afati: **24 Dhjetor 2026**

| Problemi | Teknika | Dosja | Statusi |
|---|---|---|---|
| Analiza e fundlojës `8/5pk1/6p1/3q4/3P4/5Q2/5PK1/8` për të dyja palët | MiniMax, Alpha-Beta Pruning, Alpha-Beta me renditje të lëvizjeve; gjenerues i plotë lëvizjesh i verifikuar me perft; vizualizim me tkinter | [`minimax_chess/`](minimax_chess/) | ✅ gati |

Raporti në shqip: [`minimax_chess/report.md`](minimax_chess/report.md) · Rezultatet e plota: [`minimax_chess/results/results.md`](minimax_chess/results/results.md)

## Rezultatet kryesore

| | I Bardhi në lëvizje | I Ziu në lëvizje |
|---|---|---|
| **Lëvizja më e mirë** | **1. Qxd5**, merr mbretëreshën e pambrojtur | **1... Qxd4**, fiton ushtarin dhe zgjidh lidhjen |
| **Vlerësimi (d = 4)** | +9.82 | −0.88 |
| **Variacioni kryesor (d = 4)** | 1. Qxd5 f5 2. Kf3 Kf6 | 1... Qxd4 2. Kg1 Qa1+ 3. Qd1 |
| **Nyjet në d = 4: MiniMax → Alpha-Beta** | 109 986 → 9 558 (−91.3%) | 289 748 → 14 296 (−95.1%) |
| **Koha në d = 4: MiniMax → Alpha-Beta** | 8.1 s → 0.63 s (12.9×) | 32.8 s → 2.2 s (15.1×) |
| **Alpha-Beta + renditje, d = 4** | 384 nyje, 24 ms | 1 650 nyje, 0.45 s |

Në çdo thellësi, MiniMax dhe Alpha-Beta japin të njëjtin vlerësim, të njëjtën lëvizje dhe të njëjtin variacion kryesor.

## Si ekzekutohet

Python 3.8 ose më i ri, pa paketa të jashtme (`matplotlib` vetëm për grafikët).

```bash
cd detyra3/minimax_chess
python minimax_chess.py --test                  # 40 teste
python minimax_chess.py --side w --depth 4      # i Bardhi në lëvizje
python minimax_chess.py --side b --depth 4      # i Ziu në lëvizje
python minimax_chess.py --experiment --save     # tabelat dhe grafikët
python ui_minimax_chess.py                      # vizualizimi (tkinter)
```
