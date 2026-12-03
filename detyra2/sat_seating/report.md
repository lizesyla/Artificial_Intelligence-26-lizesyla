# Pjesa 2 — Vendosja e mysafirëve në tavolina si problem SAT

[← Detyra 2](../README.md)

**Lënda:** Inteligjenca Artificiale — Detyra 2
**Skedarët:**

| Skedari | Përmbajtja |
|---|---|
| `sat_seating.py` | ndërtimi i formulës CNF, shkrimi në DIMACS, zgjidhësi CDCL, kontrolli i zgjidhjes, 15 teste |
| `instances/` | `party_100.txt` (shembulli kryesor) dhe instancat e eksperimenteve |
| `results/` | rezultatet e ekzekutimeve reale dhe `runs.csv` |

**Kërkesa e detyrës:** në një aheng janë ftuar 100 mysafirë, që duhet të ulen në 10 tavolina me nga 10 karrige. Jepen çiftet e mysafirëve që **nuk mund** të ulen në të njëjtën tavolinë dhe çiftet që **duhet** të ulen në të njëjtën tavolinë. Në aspektin e gjinisë, dallimi në çdo tavolinë nuk mund të jetë më i madh se ±3. **Të definohet formula SAT** për zgjidhjen e problemit.

## Si ekzekutohet

```
cd detyra2/sat_seating
python sat_seating.py --test
python sat_seating.py instances/party_100.txt                     # zgjidh shembullin
python sat_seating.py instances/party_100.txt --dimacs party.cnf  # shkruan formulën në DIMACS
python sat_seating.py --generate --apart 600 --together 40 --seed 1 --save
python sat_seating.py instances/party_100.txt --no-symmetry --no-precheck
python sat_seating.py --experiment --save                         # tabelat e seksionit 7
```

**Formati i instancës** (`#` fillon një koment):

```
guests 100
tables 10
seats 10
max_diff 3
gender M1 M          # M = mashkull, F = femër
apart M1 M5          # M1 dhe M5 nuk mund të ulen bashkë
together M3 M8       # M3 dhe M8 duhet të ulen bashkë
```

Mysafirët quhen M1 … M100, si në tekstin e detyrës.

## 1. Variablat

Le të jenë G = 100 mysafirë, T = 10 tavolina, S = 10 karrige për tavolinë dhe D = 3 dallimi maksimal i gjinive.

**Variabla kryesore:**

x(g, t) = *true* ⇔ mysafiri g ulet në tavolinën t,  g = 1…G, t = 1…T.

Janë G · T = **1000 variabla**. Në DIMACS, x(g, t) ka numrin (g − 1) · T + t.

Shënojmë me **M** bashkësinë e meshkujve, me **F** atë të femrave, me **A** listën e çifteve *apart* dhe me **B** listën e çifteve *together*.

## 2. Formula SAT

Formula është konjunksion (∧) i shtatë grupeve të klauzolave. Të gjitha janë në formën CNF.

**(1) Çdo mysafir ulet në një tavolinë:**

⋀_g ( x(g,1) ∨ x(g,2) ∨ … ∨ x(g,T) )

**(2) Asnjë mysafir në dy tavolina** (*at most one*, kodim në çifte):

⋀_g ⋀_{t < u} ( ¬x(g,t) ∨ ¬x(g,u) )

**(3) Kapaciteti: në çdo tavolinë më së shumti S mysafirë:**

⋀_t AtMost_S { x(1,t), …, x(G,t) }

**(4) Çiftet që nuk mund të ulen bashkë,** për çdo (a, b) ∈ A:

⋀_t ( ¬x(a,t) ∨ ¬x(b,t) )

**(5) Çiftet që duhet të ulen bashkë,** për çdo (a, b) ∈ B, x(a,t) ⇔ x(b,t):

⋀_t ( ¬x(a,t) ∨ x(b,t) ) ∧ ( x(a,t) ∨ ¬x(b,t) )

**(6) Gjinia: |meshkuj(t) − femra(t)| ≤ D në çdo tavolinë.**

Meqë G = T · S (100 = 10 · 10), nga (1)–(3) del që çdo tavolinë është **plot**. Atëherë meshkuj + femra = S, dhe kushti bëhet

|2 · meshkuj(t) − S| ≤ D  ⇔  ⌈(S − D)/2⌉ ≤ meshkuj(t) ≤ ⌊(S + D)/2⌋  ⇔  **4 ≤ meshkuj(t) ≤ 6**.

Kufiri i poshtëm për meshkujt është kufi i sipërm për femrat (femra = 10 − meshkuj ≤ 6). Kështu i gjithë kushti shprehet vetëm me *AtMost*:

⋀_t AtMost_6 { x(g,t) : g ∈ M } ∧ AtMost_6 { x(g,t) : g ∈ F }

*Vërejtje:* në një tavolinë të plotë me 10 vende, dallimi meshkuj − femra = 2 · meshkuj − 10 është gjithmonë numër çift. Prandaj "dallimi ≤ 3" është në praktikë "dallimi ≤ 2", d.m.th. 4–6, 5–5 ose 6–4. (Programi e trajton edhe rastin e përgjithshëm, kur tavolinat nuk janë plot. Atëherë përdoret një numërues unar dhe krahasohen dy numra.)

**(7) Thyerja e simetrisë (opsionale):**

⋀_{i ≤ T} ⋀_{t > i} ¬x(i, t)

Tavolinat janë të njëjta, prandaj çdo zgjidhje ka T! = 3 628 800 kopje që dallojnë vetëm nga numërimi i tavolinave. Kjo kufizim e lejon mysafirin i të ulet vetëm në tavolinat 1…i. Mysafiri 1 shkon në tavolinën 1, mysafiri 2 në tavolinën 1 ose 2, e kështu me radhë. Nuk humbet asnjë zgjidhje: në çdo zgjidhje, tavolinat mund të rinumërohen sipas mysafirit me numrin më të vogël që ulet aty. Atëherë mysafiri i ulet në një nga tavolinat 1…i. Testi `test_symmetry_breaking_is_safe` e kontrollon këtë me 25 instanca të vogla.

**Formula e plotë** është F = (1) ∧ (2) ∧ (3) ∧ (4) ∧ (5) ∧ (6) ∧ (7). Një vlerësim që e plotëson F është një vendosje e vlefshme: tavolina e mysafirit g është ajo t me x(g, t) = *true*.

## 3. Kodimi i AtMost_k me sequential counter

Kodimi naiv i AtMost_k { ℓ₁ … ℓₙ } ndalon çdo nënbashkësi me k + 1 literale. Për kapacitetin kjo do të ishte C(100, 11) ≈ 1.4 · 10¹⁴ klauzola për tavolinë, gjë e pamundur.

Përdorim **sequential counter** (Sinz, 2005). Variablat ndihmëse s(i, j) kanë kuptimin "të paktën j nga i literalet e para janë *true*" (j = 1…k):

```
ℓ₁ → s(1,1)                         ¬s(1,j)                për j > 1
ℓᵢ → s(i,1)                         s(i−1,1) → s(i,1)
ℓᵢ ∧ s(i−1,j−1) → s(i,j)            s(i−1,j) → s(i,j)      për 1 < j ≤ k
ℓᵢ → ¬s(i−1,k)                      (literali i k+1-të ndalohet)
```

Kodimi përdor k(n − 1) variabla ndihmëse dhe ≈ 2nk klauzola. Testi `test_at_most_k_exact` provon për çdo n ≤ 7 dhe çdo k që kodimi i pranon **saktësisht** vlerësimet me ≤ k literale *true*.

## 4. Madhësia e formulës (instanca me 300 apart dhe 40 together)

| Grupi | Klauzola |
|---|---|
| (1) çdo mysafir ka tavolinë | 100 |
| (2) më së shumti një tavolinë | 4 500 |
| (3) kapaciteti (10 × AtMost₁₀ mbi 100) | 20 690 |
| (4) 300 çifte apart × 10 tavolina | 3 000 |
| (5) 40 çifte together × 10 × 2 | 800 |
| (6) gjinia (20 × AtMost₆ mbi 50) | 12 620 |
| (7) thyerja e simetrisë | 45 |
| **Gjithsej** | **41 755 klauzola, 16 780 variabla** (1 000 kryesore + 15 780 ndihmëse) |

Formula ndërtohet për 0.01 s. Me `--dimacs` shkruhet në formatin standard DIMACS dhe mund të zgjidhet me çdo SAT solver (MiniSat, CaDiCaL, Kissat).

## 5. Zgjidhësi SAT

Për të mos varur nga paketa të jashtme, kemi shkruar zgjidhësin tonë **CDCL** (*Conflict-Driven Clause Learning*), me të njëjtat ide si MiniSat:

- **Unit propagation me dy literale të vëzhguara** (*two watched literals*): klauzola kontrollohet vetëm kur bie njëri nga dy literalet që vëzhgon.
- **Analiza e konfliktit te First UIP:** nga konflikti nxirret një klauzolë e re, që i shtohet formulës, dhe kërkimi kthehet disa nivele prapa (*backjumping*).
- **VSIDS:** variablat që marrin pjesë në konflikte bëhen më "aktive" dhe zgjidhen të parat. Aktiviteti fillestar është sa shpesh shfaqet variabla.
- **Phase saving:** variabla merr vlerën që kishte herën e fundit.
- **Restarte sipas serisë Luby.**

Kur zgjidhësi kthen SAT, vendosja dekodohet nga x(g, t) dhe **kontrollohet në mënyrë të pavarur** nga formula: kapaciteti, gjinitë, çiftet apart dhe together. Çdo zgjidhje në rezultate e ka kaluar këtë kontroll.

### 5.1 Kontrolli paraprak i numërimit

Disa instanca janë të pamundura për arsye numërimi, p.sh. me 61 meshkuj, kur 10 tavolina pranojnë më së shumti 60. Formula e kap këtë dhe del UNSAT, por një SAT solver mund ta provojë vetëm me një numër eksponencial hapash. Kjo është e njëjta arsye pse formula e *pigeonhole* (n + 1 pëllumba në n vrima) është e vështirë për rezolucionin (Haken, 1985). Prandaj para zgjidhësit bëhen katër kontrolle të thjeshta numërimi:

- mysafirët ≤ T · S;
- meshkujt ≤ T · 6 dhe femrat ≤ T · 6;
- asnjë grup *together* (komponent i lidhur i çifteve together) nuk ka më shumë se S anëtarë;
- asnjë çift apart nuk është brenda të njëjtit grup together.

Secili kontroll vetëm vërteton një pasojë të formulës, prandaj nuk mund të japë përgjigje të gabuar (testi `test_precheck_never_wrong`). Me `--no-precheck` kontrollet anashkalohen dhe formula i jepet zgjidhësit drejtpërdrejt.

## 6. Metodologjia e testimit

`python sat_seating.py --test` ekzekuton 15 teste:

- **Zgjidhësi:** formula të vogla SAT/UNSAT; pigeonhole 5 → 4 (UNSAT); 150 formula të rastësishme 3-SAT krahasohen me provimin e të gjitha vlerësimeve, dhe çdo model kontrollohet.
- **Kodimi:** AtMost_k është i saktë për çdo n ≤ 7 dhe çdo k; kushti i dallimit për tavolina jo të plota është i saktë; kufijtë e meshkujve (S = 10, D = 3 → 4…6); thyerja e simetrisë nuk e ndryshon përgjigjen; 40 instanca të vogla krahasohen me provimin e të gjitha vendosjeve.
- **Problemi:** leximi dhe shkrimi i instancave; gabimet në hyrje (gjinia mungon ose është e gabuar, mysafir i panjohur); kontrolli i vendosjes; instanca me 100 mysafirë zgjidhet dhe kalon kontrollin; rastet UNSAT (61 meshkuj, grup me 11 miq, çift që është njëkohësisht together dhe apart); kontrolli paraprak nuk gabon kurrë; formati DIMACS.

## 7. Rezultatet

Komanda: `python sat_seating.py --experiment --save`. Të gjitha instancat kanë 100 mysafirë, 10 tavolina me 10 karrige dhe dallim të gjinive ≤ 3. Çiftet apart dhe together janë gjeneruar rastësisht: grupet together kanë më së shumti 4 veta, dhe asnjë çift apart nuk bie brenda një grupi together. Rezultatet e plota janë te `results/experiment_*.txt`, kurse instancat te `instances/`. **Çdo përgjigje SAT është kontrolluar në mënyrë të pavarur** nga formula.

### 7.1 Sa më shumë çifte apart (50 meshkuj, 40 çifte together, limit 120 s)

| Çifte apart | Klauzola | seed 0 | seed 1 |
|---|---|---|---|
| 0 | 38 755 | SAT, 3.1 s | SAT, 0.1 s |
| 200 | 40 755 | SAT, 0.1 s | SAT, 0.1 s |
| 400 | 42 755 | SAT, 0.1 s | SAT, 0.1 s |
| 600 | 44 755 | SAT, 0.1 s | SAT, 0.1 s |
| 800 | 46 755 | SAT, 0.2 s | SAT, 1.7 s |
| 900 | 47 755 | SAT, 10.4 s | SAT, 0.1 s |
| 1000 | 48 755 | **e pazgjidhur** brenda 120 s | UNSAT, 73 s |
| 1100 | 49 755 | **e pazgjidhur** brenda 120 s | UNSAT, 1.8 s |
| 1200 | 50 755 | UNSAT, 13 s | UNSAT, 1.0 s |
| 1400 | 52 755 | UNSAT, 53 s | UNSAT, 0.9 s |

Me pak kufizime, zgjidhja gjendet pothuajse pa konflikte (1–30). Rreth 900–1100 çifteve apart, zgjidhësi bën dhjetëra mijëra konflikte. Mbi 1200 çifte, instancat janë UNSAT dhe kjo zakonisht provohet shpejt.

### 7.2 Numri i meshkujve (300 apart, 40 together)

Me 10 tavolina dhe 4–6 meshkuj për tavolinë, numri i meshkujve duhet të jetë 40–60.

| Meshkuj | Përgjigja | Koha | Pa kontrollin paraprak |
|---|---|---|---|
| 40 | SAT | 0.3 s | — |
| 50 | SAT | 0.1 s | — |
| 55 | SAT | 0.1 s | — |
| 60 | SAT | 0.3 s | — |
| 61 | UNSAT (kontrolli paraprak) | 0.00 s | **e pazgjidhur** brenda 60 s (20 500 konflikte) |
| 70 | UNSAT (kontrolli paraprak) | 0.00 s | **e pazgjidhur** brenda 60 s (19 200 konflikte) |

### 7.3 Kontradikta të qëllimshme

| Instanca | Me kontroll paraprak | Vetëm SAT solver |
|---|---|---|
| një çift është edhe together edhe apart | UNSAT, 0.00 s | UNSAT, 14 konflikte, 0.05 s |
| 11 miq që duhet të ulen bashkë (10 karrige) | UNSAT, 0.00 s | UNSAT, 0 konflikte, 0.04 s |

### 7.4 Thyerja e simetrisë

Instanca SAT (800 apart, seed 0–2):

| seed | Me thyerje (konflikte / koha) | Pa thyerje |
|---|---|---|
| 0 | 26 / 0.13 s | 135 / 0.21 s |
| 1 | 241 / 1.05 s | 0 / 0.06 s |
| 2 | 38 / 0.19 s | 1 168 / 4.13 s |

Instanca UNSAT:

| Instanca | Me thyerje | Pa thyerje (limit 120 s) |
|---|---|---|
| 1100 apart, seed 1 | UNSAT, 1 960 konflikte, 1.8 s | **e pazgjidhur** (27 700 konflikte) |
| 1200 apart, seed 1 | UNSAT, 1 124 konflikte, 0.9 s | **e pazgjidhur** (27 900 konflikte) |
| 1200 apart, seed 0 | UNSAT, 7 416 konflikte, 16.5 s | **e pazgjidhur** (31 900 konflikte) |

## 8. Diskutimi

**Formula është e vogël dhe ndërtohet menjëherë.** Edhe me 1400 çifte apart ka vetëm ≈ 53 000 klauzola dhe ndërtohet për 0.01 s. Pjesa më e madhe e klauzolave vjen nga kufizimet e numërimit (kapaciteti dhe gjinia: 63–86 %, sipas numrit të çifteve), jo nga çiftet. Pa *sequential counter* formula nuk do të mund të shkruhej fare.

**Sa më shumë çifte apart, aq më e vështirë, deri në një pikë.** Instancat me pak kufizime janë të lehta, sepse ka shumë zgjidhje. Ato me shumë kufizime janë të lehta për të provuar UNSAT, sepse konfliktet dalin shpejt. Më të vështirat janë ato në mes (≈ 1000 çifte apart), ku nuk është e qartë nëse ka zgjidhje. Ky është fenomeni i njohur i **phase transition** te problemet SAT të rastësishme (Mitchell, Selman dhe Levesque, 1992).

**Simetria ka rëndësi kryesisht për UNSAT.** Për instancat SAT efekti i thyerjes së simetrisë është i përzier: zgjidhësi gjen një nga shumë zgjidhjet dhe nuk ka rëndësi cilën kopje gjen. Por për t'i provuar UNSAT, zgjidhësi duhet ta përjashtojë çdo vendosje. Pa thyerje, ai duhet t'i përjashtojë veç e veç të 10! numërimet e tavolinave të së njëjtës vendosje. Me thyerje, të tri instancat UNSAT u provuan për 1–17 s, kurse pa të asnjëra brenda 120 s.

**Disa gjëra të thjeshta janë të vështira për SAT.** "61 meshkuj nuk zënë në 60 vende" është e qartë për njeriun, por zgjidhësi nuk e provoi as për 60 s. Kjo nuk është gabim i formulës: rezolucioni, mbi të cilin bazohet CDCL, nuk di të numërojë, dhe këto prova kërkojnë numër eksponencial hapash (Haken, 1985). Zgjidhja praktike është e njëjta që përdorin zgjidhësit industrialë: një kontroll i shpejtë i numërimit para kërkimit (*preprocessing*). Kontradiktat lokale, si një çift që është njëkohësisht together dhe apart, ose 11 miq për 10 karrige, i kap vetë formula për më pak se 0.1 s.

## 9. Kufizimet

- Zgjidhësi ynë është në Python dhe bën ≈ 300 konflikte në sekondë, qindra herë më pak se MiniSat ose Kissat. Instancat te kufiri SAT/UNSAT (≈ 1000 çifte apart) do të zgjidheshin shumë më shpejt me një zgjidhës industrial. Prandaj programi e shkruan formulën edhe në DIMACS.
- Vendet brenda tavolinës nuk modelohen (detyra kërkon vetëm tavolinën). Nëse do të kërkohej p.sh. që dy persona të mos ulen pranë njëri-tjetrit, do të nevojitej variabla x(g, t, k) për karrigen k.
- Kushti i gjinisë është interpretuar për **çdo tavolinë**, që është kuptimi i zakonshëm i tekstit të detyrës.

## Referenca

- C. Sinz, *Towards an Optimal CNF Encoding of Boolean Cardinality Constraints*, CP 2005.
- N. Eén, N. Sörensson, *An Extensible SAT-solver* (MiniSat), SAT 2003.
- J. P. Marques-Silva, K. A. Sakallah, *GRASP: A Search Algorithm for Propositional Satisfiability*, IEEE Trans. Computers 48(5), 1999.
- M. Moskewicz et al., *Chaff: Engineering an Efficient SAT Solver* (watched literals, VSIDS), DAC 2001.
- M. Luby, A. Sinclair, D. Zuckerman, *Optimal Speedup of Las Vegas Algorithms*, Information Processing Letters 47, 1993.
- A. Haken, *The Intractability of Resolution*, Theoretical Computer Science 39, 1985.
- D. Mitchell, B. Selman, H. Levesque, *Hard and Easy Distributions of SAT Problems*, AAAI 1992.
- S. Russell, P. Norvig, *Artificial Intelligence: A Modern Approach*, kap. 7 (logjika propozicionale, DPLL, CNF).
