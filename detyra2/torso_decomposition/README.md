# Pjesa 4 — Torso Decompositions

[← Detyra 2](../README.md)

Zgjidhja e problemit Torso Decompositions (ESA SpOC-3) me algoritme metaheuristike: GRASP, Hill Climbing dhe Simulated Annealing, me dy fqinjësi (*rebuild* dhe *insert*).

📄 **Raporti:** [`report.md`](report.md)

```
python torso_decomposition.py --test
python torso_decomposition.py easy                    # SA + rebuild
python torso_decomposition.py hard --time 120 --save
python torso_decomposition.py --experiment --save     # tabelat e raportit
```

| Instanca | HV20 më i mirë (i normalizuar) | Dorëzimi |
|---|---|---|
| easy | 0.9723 | [`results/best_submission_easy.json`](results/best_submission_easy.json) |
| medium | 0.6772 | [`results/best_submission_medium.json`](results/best_submission_medium.json) |
| hard | 0.2413 | [`results/best_submission_hard.json`](results/best_submission_hard.json) |
