# Pjesa 3 — Killer Sudoku me CSP

[← Detyra 2](../README.md)

Zgjidhja e Killer Sudoku-së si problem CSP: 81 variabla, domenet 1–9, AllDifferent për rreshtat, kolonat dhe kutitë, dhe për çdo kafaz kufizimi AllDifferent + Sum. Pesë zgjidhës (backtracking, forward checking, MRV, MAC, MAC + LCV), me AC-3 për kufizimet ≠ dhe GAC për kafazet.

📄 **Raporti:** [`report.md`](report.md)

```
python killer_sudoku.py --test
python killer_sudoku.py puzzles/hard_1.txt
python killer_sudoku.py puzzles/expert_1.txt --all-methods
python killer_sudoku.py --generate hard --seed 4
python killer_sudoku.py --experiment --save
python ui_killer_sudoku.py               # vizualizimi (tkinter)
```

| Metoda | Enigma të zgjidhura (nga 12, limit 200 000 caktime) |
|---|---|
| bt | 4 |
| fc | 9 |
| mrv | 8 |
| **mac** | **12** |
| mac_lcv | 12 |
