# Detyra 2 — A*, SAT, CSP dhe Metaheuristika

[← Faqja kryesore e repo-s](../README.md)

Përshkrimi i detyrës: [Detyra2.md](https://github.com/adrianymeri/Artificial-Intelligence-2026/blob/main/Detyra2.md) · Afati: **3 Dhjetor 2026**

| Pjesa | Problemi | Teknika | Dosja | Statusi |
|---|---|---|---|---|
| 1 | Blocked N-Queens | A* me pesë heuristika, përfshirë heuristikën e propozuar *admissible* h4 | [`blocked_queens/`](blocked_queens/) | ✅ gati |
| 2 | Vendosja e 100 mysafirëve në 10 tavolina | Formula SAT (CNF me sequential counter) + zgjidhës CDCL | [`sat_seating/`](sat_seating/) | ✅ gati |
| 3 | Killer Sudoku | Constraint Programming (CSP): forward checking, MRV, MAC me AC-3 dhe GAC për kafazet | [`killer_sudoku/`](killer_sudoku/) | ✅ gati |
| 4 | Torso Decompositions (ESA SpOC-3) | Metaheuristika: GRASP, Hill Climbing, Simulated Annealing, neuro-evolucion | [`torso_decomposition/`](torso_decomposition/) | ✅ gati |

Secila pjesë ka raportin e vet në shqip (`report.md`), testet automatike (`--test`) dhe rezultatet e ekzekutimeve reale (`results/`).

## Rezultatet kryesore

| Pjesa | Rezultati |
|---|---|
| 1 — Blocked N-Queens | Heuristika e propozuar h4 (admissible dhe consistent) zgjidh **70 nga 70** tabela me N = 8…32; h1 zgjidh 34, h2 30, h3 20 (limit 50 000 nyje). Raporti: [`blocked_queens/report.md`](blocked_queens/report.md) |
| 2 — SAT | Formula me 1000 variabla kryesore dhe ≈ 42 000 klauzola; shembulli me 100 mysafirë zgjidhet për < 1 s. Thyerja e simetrisë i bën instancat UNSAT të provueshme (1–17 s, kundrejt > 120 s pa të). Raporti: [`sat_seating/report.md`](sat_seating/report.md) |
| 3 — Killer Sudoku | MAC me GAC për kafazet zgjidh **12 nga 12** enigma (easy–expert); forward checking 9, backtracking i thjeshtë 4. Raporti: [`killer_sudoku/report.md`](killer_sudoku/report.md) |
| 4 — Torso Decompositions | Score-i zyrtar (−hypervolume, si në leaderboard-in e ESA-s): easy −1,827,073, medium −1,730,997, hard −5,475,006 (afërsisht vendi 7, 5 dhe 4 në leaderboard). Raporti: [`torso_decomposition/report.md`](torso_decomposition/report.md) |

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
