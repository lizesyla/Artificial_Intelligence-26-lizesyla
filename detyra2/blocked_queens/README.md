# Pjesa 1 — Blocked N-Queens

[← Detyra 2](../README.md)

Zgjidhja e problemit Blocked N-Queens me algoritmin **A\***, me pesë heuristika (h0–h4) dhe heuristikën e propozuar *admissible* **h4**: zbulim i gjendjeve pa rrugëdalje me forward checking dhe perfect matching, plus tie-break sipas katrorëve të sulmuar.

📄 **Raporti:** [`report.md`](report.md)

```
python blocked_queens.py --test
python blocked_queens.py --example
python blocked_queens.py --n 20 --density 0.1 --seed 2
python blocked_queens.py --experiment --save
python ui_blocked_queens.py              # vizualizimi i A* (tkinter)
```

| Heuristika | Admissible | Tabela të zgjidhura (nga 70, N = 8…32, limit 50 000 nyje) |
|---|---|---|
| h0 zero | po | 10 |
| h1 queens left | po | 34 |
| h2 attacked squares | jo | 30 |
| h3 scarcity | jo | 20 |
| h4a pa tie-break | po | 48 |
| **h4 e propozuara** | **po** | **70** |
