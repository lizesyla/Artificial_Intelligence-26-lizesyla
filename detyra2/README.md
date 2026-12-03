# Detyra 2 — A*, SAT, CSP dhe Metaheuristika

[← Faqja kryesore e repo-s](../README.md)

Përshkrimi i detyrës: [Detyra2.md](https://github.com/adrianymeri/Artificial-Intelligence-2026/blob/main/Detyra2.md) · Afati: **3 Dhjetor 2026**

| Pjesa | Problemi | Teknika | Dosja | Statusi |
|---|---|---|---|---|
| 1 | Blocked N-Queens | A* me pesë heuristika, përfshirë heuristikën e propozuar *admissible* h4 | [`blocked_queens/`](blocked_queens/) | ✅ gati |
| 2 | Vendosja e 100 mysafirëve në 10 tavolina | Formula SAT (CNF me sequential counter) + zgjidhës CDCL | [`sat_seating/`](sat_seating/) | ✅ gati |
| 3 | Killer Sudoku | Constraint Programming (CSP): forward checking, MRV, MAC me AC-3 dhe GAC për kafazet | [`killer_sudoku/`](killer_sudoku/) | ✅ gati |
| 4 | Torso Decompositions (ESA SpOC-3) | Metaheuristika: GRASP, Hill Climbing, Simulated Annealing | [`torso_decomposition/`](torso_decomposition/) | ✅ gati |

## Si ekzekutohet

Python 3.8 ose më i ri, pa paketa të jashtme. Komandat ekzekutohen nga dosja e secilës pjesë:

```bash
# Pjesa 1 — Blocked N-Queens
cd detyra2/blocked_queens
python blocked_queens.py --test
python blocked_queens.py --example

# Pjesa 2 — SAT
cd ../sat_seating
python sat_seating.py --test
python sat_seating.py instances/party_100.txt

# Pjesa 3 — Killer Sudoku
cd ../killer_sudoku
python killer_sudoku.py --test
python killer_sudoku.py puzzles/hard_1.txt

# Pjesa 4 — Torso Decompositions
cd ../torso_decomposition
python torso_decomposition.py --test
python torso_decomposition.py easy
```
