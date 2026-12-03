# Pjesa 4 — Torso Decompositions

[← Detyra 2](../README.md)

Zgjidhja e problemit Torso Decompositions (ESA SpOC-3) me algoritme metaheuristike: GRASP, Hill Climbing dhe Simulated Annealing, me dy fqinjësi (*rebuild* dhe *insert*). Score-i llogaritet si në vlerësuesin zyrtar të ESA-s: −hypervolume ndaj pikës referuese (n, n), sa më negativ aq më mirë.

📄 **Raporti:** [`report.md`](report.md)

```
python torso_decomposition.py --test
python torso_decomposition.py easy                    # SA + rebuild
python torso_decomposition.py hard -n insert --time 600 --save
python torso_decomposition.py hard --verify results/best_submission_hard.json
python torso_decomposition.py --experiment --save     # tabelat e raportit
```

| Instanca | Score-i ynë | Vendi i 1-rë në leaderboard | Dorëzimi |
|---|---|---|---|
| easy (small-graph) | −1,822,584 | −1,829,919 | [`results/best_submission_easy.json`](results/best_submission_easy.json) |
| medium (medium-graph) | −1,730,979 | −1,745,122 | [`results/best_submission_medium.json`](results/best_submission_medium.json) |
| hard (large-graph) | −4,962,898 | −5,493,062 | [`results/best_submission_hard.json`](results/best_submission_hard.json) |
