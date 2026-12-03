# Pjesa 2 — SAT: vendosja e mysafirëve në tavolina

[← Detyra 2](../README.md)

Formula SAT për vendosjen e 100 mysafirëve në 10 tavolina me nga 10 karrige, me çiftet që nuk mund ose duhet të ulen bashkë dhe me dallimin e gjinive ≤ ±3 në çdo tavolinë. Formula ndërtohet në CNF (me *sequential counter* për kufizimet e numërimit), shkruhet në DIMACS dhe zgjidhet me zgjidhësin tonë CDCL.

📄 **Raporti me formulën e plotë:** [`report.md`](report.md)

```
python sat_seating.py --test
python sat_seating.py instances/party_100.txt
python sat_seating.py instances/party_100.txt --dimacs party.cnf
python sat_seating.py --experiment --save
```

**Variablat:** x(g, t) = mysafiri g ulet në tavolinën t (1000 variabla).

| Kushti | Klauzolat |
|---|---|
| çdo mysafir në një tavolinë | ⋁ₜ x(g,t) dhe ¬x(g,t) ∨ ¬x(g,u) |
| ≤ 10 në tavolinë | AtMost₁₀ { x(·,t) } |
| apart (a, b) | ¬x(a,t) ∨ ¬x(b,t) |
| together (a, b) | x(a,t) ⇔ x(b,t) |
| gjinia ±3 | AtMost₆ meshkuj dhe AtMost₆ femra në çdo tavolinë |
| simetria | mysafiri i vetëm në tavolinat 1…i |
