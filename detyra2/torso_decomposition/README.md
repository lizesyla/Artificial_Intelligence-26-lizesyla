# Pjesa 4 — Torso Decompositions

[← Detyra 2](../README.md)

Zgjidhja e problemit Torso Decompositions (ESA SpOC-3) me algoritme metaheuristike: GRASP, Hill Climbing, Simulated Annealing (me fqinjësitë *rebuild* dhe *insert*, me vlerësim inkremental) dhe neuro-evolucion. Score-i llogaritet si në vlerësuesin zyrtar të ESA-s: −hypervolume ndaj pikës referuese (n, n), sa më negativ aq më mirë.

📄 **Raporti:** [`report.md`](report.md)

```
python torso_decomposition.py --test
python torso_decomposition.py easy                        # SA + rebuild
python torso_decomposition.py hard -n insert --time 120   # SA + lëvizje të vogla
python torso_decomposition.py easy -a ne --time 120       # GRASP -> neuro-evolucion -> SA
python torso_decomposition.py hard --long 120 --workers 4 # 2 orë, 4 kërkime paralele
python torso_decomposition.py hard --verify results/best_submission_hard.json
```

| Instanca | Score-i ynë | Vendi i 1-rë në leaderboard | Vendi ynë | Dorëzimi |
|---|---|---|---|---|
| easy (small-graph) | −1,827,073 | −1,829,919 | 7 | [`results/best_submission_easy.json`](results/best_submission_easy.json) |
| medium (medium-graph) | −1,730,997 | −1,745,122 | 5 | [`results/best_submission_medium.json`](results/best_submission_medium.json) |
| hard (large-graph) | −5,475,006 | −5,493,062 | 4 | [`results/best_submission_hard.json`](results/best_submission_hard.json) |
