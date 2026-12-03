# Pjesa 1 — Blocked N-Queens me A*

[← Detyra 2](../README.md)

**Lënda:** Inteligjenca Artificiale — Detyra 2
**Problemi:** [Blocked N-Queens](https://dtai.cs.kuleuven.be/events/ASP-competition/Benchmarks/BlockedQueens.shtml) (ASP Competition)
**Skedarët:**

| Skedari | Përmbajtja |
|---|---|
| `blocked_queens.py` | modeli, leximi i instancave ASP, A*, pesë heuristikat, kontrolli i admissibility, 18 teste |
| `ui_blocked_queens.py` | vizualizimi i A* me tkinter |
| `instances/` | tabelat e përdorura në eksperimente, në formatin ASP (`num/1`, `block/2`) |
| `results/` | rezultatet e ekzekutimeve reale dhe `runs.csv` |

**Kërkesat e detyrës:**

1. Të aplikohet algoritmi A* për zgjidhjen e problemit.
2. Të definohen të paktën tri heuristika.
3. Të propozohet një heuristikë *admissible*, bazuar në rezultatet e heuristikave të pikës 2.

## Si ekzekutohet

```
cd detyra2/blocked_queens
python blocked_queens.py --test
python blocked_queens.py --example                          # shembulli 4 × 4 i detyrës
python blocked_queens.py instances/n8_b10_s0.lp             # instancë në formatin ASP
python blocked_queens.py --n 20 --density 0.1 --seed 2      # tabelë e rastësishme, heuristika h4
python blocked_queens.py --n 12 --seed 3 --all-heuristics   # të gjitha heuristikat në të njëjtën tabelë
python blocked_queens.py --admissibility                    # krahasimi me koston e vërtetë
python blocked_queens.py --experiment --save                # tabelat e seksionit 7
python ui_blocked_queens.py                                 # vizualizimi
python ui_blocked_queens.py --selftest                      # vizualizimi = A* i programit kryesor
```

Shtoni `--save` për ta ruajtur output-in në `results/`. Nuk nevojitet asnjë paketë e jashtme.

## 1. Problemi

Kemi një tabelë N × N dhe N mbretëresha. Disa katrorë janë **të bllokuar** dhe aty nuk mund të vendoset mbretëreshë. Duhet të vendosen të N mbretëreshat në katrorë të lirë, ashtu që asnjë çift të mos jetë në të njëjtin rresht, kolonë ose diagonale.

**Hyrja** është në formatin e garës ASP. Faktet `num(1). … num(N).` japin madhësinë, dhe `block(i,j).` tregon që katrori në rreshtin i dhe kolonën j është i bllokuar. **Dalja** janë faktet `queen(i,j).`, një për secilën mbretëreshë.

**Shembulli i detyrës:**

```
num(1). num(2). num(3). num(4).
block(1,1). block(2,2). block(4,3).
```

Programi ynë jep `queen(1,3). queen(2,1). queen(3,4). queen(4,2).`, që është e njëjta zgjidhje si në faqen e detyrës:

```
     1  2  3  4
  1  #  .  Q  .
  2  Q  #  .  .
  3  .  .  .  Q
  4  .  Q  #  .
```

## 2. Modelimi si problem kërkimi

| Elementi | Definicioni |
|---|---|
| **Gjendja** | mbretëreshat e vendosura në rreshtat 0 … k−1, si tuple i kolonave të tyre |
| **Gjendja fillestare** | tabela bosh (k = 0) |
| **Veprimi** | vendos një mbretëreshë në rreshtin k, në një katror të lirë që nuk sulmohet nga mbretëreshat ekzistuese |
| **Kostoja** | 1 për çdo mbretëreshë; çdo zgjidhje ka koston **N** |
| **Qëllimi** | k = N |

Vendosja rresht pas rreshti do të thotë që çdo zgjidhje ka saktësisht një mbretëreshë në çdo rresht, pa humbur asnjë zgjidhje. Veprimet që do të krijonin konflikt nuk gjenerohen fare (*forward checking* për rreshtin e radhës). Çdo gjendje arrihet nga një rrugë e vetme, prandaj pema e kërkimit nuk ka duplikate dhe nuk nevojitet listë CLOSED.

**Reprezentimi me bitmask.** Kolonat, diagonalet (r + c) dhe antidiagonalet (c − r + N − 1) e zëna ruhen si bitmask. Katrorët e sigurt të rreshtit r llogariten me disa operacione bitësh:

```
safe(r) = full & ~blocked[r] & ~cols & ~(d1 >> r) & ~((d2 << r) >> (N−1))
```

Testi `test_safe_mask_matches_definition` e krahason këtë me definicionin e drejtpërdrejtë në 200 gjendje të rastësishme.

## 3. Algoritmi A*

```
OPEN = { (f(s0), s0) }
përsërit:
    hiq nga OPEN nyjen me f = g + h më të vogël
        (barazimet: g më i madh së pari, pastaj çelësi i tie-break, pastaj FIFO)
    nëse k = N → zgjidhja
    për çdo kolonë të sigurt c të rreshtit k:
        fëmija = s + mbretëresha (k, c);  g' = g + 1;  h' = h(fëmija)
        nëse h' = ∞ → fëmija hidhet (pruned)
        përndryshe shto (g' + h', fëmija) në OPEN
nëse OPEN zbrazet → tabela NUK ka zgjidhje
```

- **Testi i qëllimit bëhet kur nyja hiqet nga OPEN** (jo kur gjenerohet). Kjo është kushti që A* me heuristikë admissible të gjejë zgjidhjen optimale.
- **Barazimet:** kur dy nyje kanë të njëjtin f, preferohet ajo më e thellë (g më i madh). Te ky problem, ku shumë nyje kanë të njëjtin f, kjo e afron kërkimin te qëllimi.
- **Limiti:** kërkimi ndalet pas një numri maksimal nyjesh të zgjeruara (parazgjedhja 200 000), dhe statusi raportohet si `LIMIT_REACHED`.

## 4. Heuristikat

h(s) vlerëson koston e mbetur, pra numrin e mbretëreshave që ende duhen vendosur.

**Kostoja e vërtetë** h\*(s) është shumë e thjeshtë: N − k nëse gjendja mund të plotësohet, dhe ∞ nëse jo. Kjo ka një pasojë të rëndësishme: **çdo heuristikë që jep vlerë më të madhe se N − k për një gjendje që mund të plotësohet është jo-admissible.** Heuristikat admissible mund të dallohen nga h₁ vetëm duke zbuluar gjendjet pa rrugëdalje (h = ∞).

| | Emri | Formula | Admissible? |
|---|---|---|---|
| h0 | zero | 0 (A* bëhet Uniform Cost Search) | po |
| h1 | queens left | N − k | po |
| h2 | attacked squares | (N − k) + (katrorët e lirë të sulmuar në rreshtat e mbetur) / N | **jo** |
| h3 | scarcity | Σ mbi rreshtat e mbetur N / avail(r); ∞ nëse avail(r) = 0 | **jo** |
| **h4** | **e propozuara** | N − k, ose ∞ kur provohet që gjendja nuk plotësohet; barazimet zgjidhen me h2 | **po** |
| h4a | h4 pa tie-break | si h4, me barazime FIFO (për ta matur efektin e tie-break) | po |

avail(r) është numri i katrorëve të sigurt në rreshtin r.

### 4.1 h1 — mbretëreshat e mbetura

Çdo rresht i mbetur kërkon një mbretëreshë me kosto 1, pra h1 ≤ h\*. h1 është edhe *consistent*: h1(s) = 1 + h1(fëmija). Por h1 është e njëjtë për të gjitha gjendjet në të njëjtin nivel, kështu që f = N për çdo nyje. A* me h1 nuk dallon fare gjendjet e mira nga të këqijat dhe sillet si DFS me barazimet.

### 4.2 h2 — katrorët e sulmuar

Ideja është *least constraining value*: preferohet vendosja që sulmon sa më pak katrorë të lirë në rreshtat e mbetur, sepse u lë më shumë mundësi mbretëreshave të tjera. Pjesëtimi me N e mban termin e dytë të vogël, por çdo katror i sulmuar e bën h2 > N − k. Pra h2 **mbivlerëson** pothuajse çdo herë dhe nuk është admissible.

### 4.3 h3 — mungesa e opsioneve

Një rresht me pak katrorë të sigurt është "i shtrenjtë" (N / avail), dhe një rresht pa asnjë katror të sigurt e bën gjendjen të pashpresë (∞). Ideja është *fail first* (*most constrained variable*). Një rresht me avail < N kushton më shumë se 1, prandaj h3 mbivlerëson dhe nuk është admissible.

### 4.4 h4 — heuristika e propozuar (admissible)

Rezultatet e h2 dhe h3 (seksioni 7) treguan dy gjëra:

- **Pjesa e dobishme e h3** ishte zbulimi i gjendjeve pa rrugëdalje (∞): ajo nuk mbivlerëson, sepse një rresht pa katror të sigurt do të thotë vërtet që nuk ka zgjidhje. Pjesa e dëmshme ishte vlera N / avail, që i rrit f-të e nyjeve të thella dhe e kthen A*-in në kërkim pothuajse sipas gjerësisë.
- **Pjesa e dobishme e h2** ishte renditja e nyjeve: ato me më pak katrorë të sulmuar janë më premtuese. Pjesa e dëmshme ishte që kjo renditje u fut në vlerën e h, dhe kështu h2 u bë jo-admissible.

**h4** i mban pjesët e dobishme dhe i heq ato të dëmshmet:

```
h4(s) = ∞      nëse (1) një rresht i mbetur nuk ka asnjë katror të sigurt, ose
               (2) rreshtat e mbetur së bashku shohin më pak se N − k kolona, ose
               (3) nuk ka çiftim të plotë (perfect matching) rreshta → kolona
        N − k  përndryshe
```

Barazimet e f zgjidhen me numrin e katrorëve të sulmuar, si te h2.

**Testi (3)** ndërton grafin bipartit me rreshtat e mbetur në njërën anë dhe kolonat në tjetrën, me brinjë për çdo katror të sigurt. Çdo plotësim i gjendjes i jep secilit rresht kolonën e vet, pra është një çiftim i plotë. Nëse çiftimi nuk ekziston (teorema e Hall-it), plotësimi nuk ekziston. Çiftimi gjendet me shtigje augmentuese (algoritmi i Kuhn-it), me rreshtat me më pak opsione së pari. Testi (3) është më i fortë se (1) dhe (2). Ata mbahen sepse janë më të lirë dhe shpesh e kapin rastin para se të ndërtohet çiftimi.

**Pse h4 është admissible.** Secili test kthen ∞ vetëm kur gjendja vërtet nuk ka plotësim, dhe ndryshe kthen N − k = h\*. Pra h4(s) ≤ h\*(s) për çdo s. Tie-break nuk e ndryshon vlerën e f, por vetëm renditjen e nyjeve me f të barabartë. Kështu nuk prek as admissibility, as optimalitetin.

**Pse h4 është consistent.** Për çdo dy nyje me vlerë të fundme, h4(s) = N − k = 1 + h4(fëmija). Testi `test_h4_is_consistent` e kontrollon këtë për çdo brinjë të pemës së kërkimit në 20 tabela.

## 5. Kontrolli i admissibility

`python blocked_queens.py --admissibility` llogarit koston e vërtetë h\* me DFS të plotë për **çdo gjendje** të arritshme në 40 tabela të vogla (N = 5…8, 15 % katrorë të bllokuar), dhe e krahason me secilën heuristikë:

| Heuristika | h > h\* | Gjendje të kontrolluara | Përfundimi |
|---|---|---|---|
| h0 zero | 0 | 11 393 | admissible |
| h1 queens left | 0 | 11 393 | admissible |
| h2 attacked squares | 1 949 | 11 393 | **jo admissible** |
| h3 scarcity | 1 988 | 11 393 | **jo admissible** |
| h4 e propozuara | 0 | 11 393 | admissible |

Mbivlerësimi i h2 dhe h3 shfaqet vetëm te gjendjet që mund të plotësohen, sepse te gjendjet pa rrugëdalje h\* = ∞. Prandaj numri është rreth 17 % dhe jo afër 100 %.

**Vërejtje për optimalitetin.** Te ky problem çdo zgjidhje ka të njëjtën kosto N, prandaj edhe h2 dhe h3 gjejnë zgjidhje "optimale" kur gjejnë ndonjë. Dallimi mes heuristikave nuk është cilësia e zgjidhjes, por **sa nyje zgjerohen** deri te ajo, dhe nëse kërkimi mund ta **provojë** që nuk ka zgjidhje.

## 6. Metodologjia e testimit

`python blocked_queens.py --test` ekzekuton 18 teste:

- **Modeli:** leximi i shembullit; zgjidhja e faqes së detyrës kalon validimin; validimi kap mbretëreshat në katror të bllokuar, në të njëjtën kolonë, në diagonale ose kur janë më pak se N; shkrim dhe lexim ASP pa humbje; `block` jashtë tabelës refuzohet; maska e katrorëve të sigurt = definicioni (200 raste).
- **A\*:** shembulli zgjidhet me çdo heuristikë dhe kosto 4; N-Queens klasik pa blloqe (N = 1, 4, 5, 6, 8); N = 2 dhe 3 nuk kanë zgjidhje; një rresht krejt i bllokuar zbulohet nga h4 pa zgjeruar asnjë nyje; në 40 tabela të rastësishme A* me çdo heuristikë jep të njëjtën përgjigje si DFS i plotë; limiti raportohet; h4a nuk zgjeron kurrë më shumë nyje se h1; tie-break nuk e ndryshon koston.
- **Heuristikat:** h0, h1, h4 dhe h4a nuk mbivlerësojnë kurrë; h2 dhe h3 mbivlerësojnë; çiftimi (raste të zgjedhura me dorë, përfshirë shkeljen e kushtit të Hall-it); h4 është consistent; h4 = ∞ ndodh vetëm te gjendjet që vërtet nuk plotësohen.

## 7. Rezultatet

Komanda: `python blocked_queens.py --experiment --save`. Për çdo N ∈ {8, 12, …, 32} dhe çdo dendësi të katrorëve të bllokuar (10 % dhe 20 %) janë gjeneruar 5 tabela të rastësishme (seed 0–4). Të gjitha heuristikat janë ekzekutuar në të njëjtat tabela, me limit 50 000 nyje të zgjeruara. Të gjitha 70 tabelat kanë zgjidhje. Rezultatet e plota janë te `results/experiment_*.txt`, dhe tabelat te `instances/`.

### 7.1 Sa tabela u zgjidhën brenda limitit (nga 5)

| N | blloqe | h0 | h1 | h2 | h3 | h4a | **h4** |
|---|---|---|---|---|---|---|---|
| 8 | 10 % | 5 | 5 | 5 | 5 | 5 | **5** |
| 8 | 20 % | 5 | 5 | 5 | 5 | 5 | **5** |
| 12 | 10 % | 0 | 5 | 5 | 5 | 5 | **5** |
| 12 | 20 % | 0 | 5 | 5 | 5 | 5 | **5** |
| 16 | 10 % | 0 | 5 | 5 | 0 | 5 | **5** |
| 16 | 20 % | 0 | 5 | 5 | 0 | 5 | **5** |
| 20 | 10 % | 0 | 1 | 0 | 0 | 5 | **5** |
| 20 | 20 % | 0 | 2 | 0 | 0 | 5 | **5** |
| 24 | 10 % | 0 | 0 | 0 | 0 | 4 | **5** |
| 24 | 20 % | 0 | 1 | 0 | 0 | 2 | **5** |
| 28 | 10 % | 0 | 0 | 0 | 0 | 1 | **5** |
| 28 | 20 % | 0 | 0 | 0 | 0 | 1 | **5** |
| 32 | 10 % | 0 | 0 | 0 | 0 | 0 | **5** |
| 32 | 20 % | 0 | 0 | 0 | 0 | 0 | **5** |

### 7.2 Nyje të zgjeruara mesatarisht

Kur kërkimi arrin limitin, numërohet si 50 000. Pra mesatarja e vërtetë e atyre rasteve është edhe më e madhe.

| N | blloqe | h0 | h1 | h2 | h3 | h4a | **h4** |
|---|---|---|---|---|---|---|---|
| 8 | 10 % | 1 138 | 132 | 59 | 134 | 47 | **27** |
| 8 | 20 % | 576 | 117 | 29 | 67 | 38 | **20** |
| 12 | 10 % | > 50 000 | 441 | 425 | 8 013 | 116 | **67** |
| 12 | 20 % | > 50 000 | 431 | 192 | 3 218 | **85** | 97 |
| 16 | 10 % | > 50 000 | 7 489 | 7 976 | > 50 000 | 1 635 | **79** |
| 16 | 20 % | > 50 000 | 3 771 | 4 914 | > 50 000 | 704 | **100** |
| 20 | 10 % | > 50 000 | 46 061 | > 50 000 | > 50 000 | 17 107 | **224** |
| 20 | 20 % | > 50 000 | 35 500 | > 50 000 | > 50 000 | 12 414 | **209** |
| 24 | 10 % | > 50 000 | > 50 000 | > 50 000 | > 50 000 | 26 735 | **825** |
| 24 | 20 % | > 50 000 | 45 559 | > 50 000 | > 50 000 | 39 690 | **864** |
| 28 | 10 % | > 50 000 | > 50 000 | > 50 000 | > 50 000 | 49 604 | **1 110** |
| 28 | 20 % | > 50 000 | > 50 000 | > 50 000 | > 50 000 | 46 161 | **1 203** |
| 32 | 10 % | > 50 000 | > 50 000 | > 50 000 | > 50 000 | > 50 000 | **3 357** |
| 32 | 20 % | > 50 000 | > 50 000 | > 50 000 | > 50 000 | > 50 000 | **1 415** |

**Koha mesatare me h4:** 0.001 s për N = 8, 0.03 s për N = 24, dhe 0.1–0.2 s për N = 32. h2 dhe h3 janë edhe më të ngadalshme për nyje, sepse në çdo fëmijë kalojnë nëpër të gjithë rreshtat e mbetur (17–19 s për 50 000 nyje në N = 32).

### 7.3 Tabela pa zgjidhje

Këtu A* duhet ta zbrazë OPEN për ta provuar që nuk ka zgjidhje. Komanda është po ajo, `--experiment`, dhe numrat tregojnë nyjet e zgjeruara:

| Tabela | h0 | h1 | h2 | h3 | h4a | h4 |
|---|---|---|---|---|---|---|
| n8_b30_s12 | 293 | 293 | 293 | 141 | 111 | 111 |
| n8_b35_s4 | 88 | 88 | 88 | 39 | 32 | 32 |
| n8_b40_s0 | 115 | 115 | 115 | 48 | 26 | 26 |
| n10_b40_s4 | 309 | 309 | 309 | 126 | 96 | 96 |

Pa zbulimin e gjendjeve pa rrugëdalje (h0, h1, h2), A* duhet të kalojë **të gjithë** pemën, dhe renditja nuk ndihmon fare. h3 i pret degët ku një rresht mbetet pa opsion, kurse h4 pret edhe më shumë falë testit të çiftimit. Këtu h4 dhe h4a janë të barabarta, sepse kur nuk ka zgjidhje duhet të vizitohen të gjitha nyjet e mbetura, në çfarëdo renditje.

### 7.4 Vizualizimi

`ui_blocked_queens.py` e tregon A*-in hap pas hapi në një tabelë. Katrorët e bllokuar janë të errët, dhe mbretëreshat e nyjes që zgjerohet shfaqen me ngjyrë blu. Në rreshtin që plotësohet, çdo fëmijë del me ngjyrë të gjelbër me vlerën e f-së kur hyn në OPEN, ose me X të kuqe kur pritet sepse h = ∞. Paneli anësor tregon f = g + h, madhësinë e OPEN dhe numëruesit. Butoni **Compare heuristics** ekzekuton A* me të gjitha heuristikat në tabelën aktuale. Tabela mund të jetë e rastësishme, shembulli i detyrës ose një skedar `.lp`.

Vizualizimi përdor saktësisht të njëjtin A* si programi kryesor, vetëm se ndalet pas çdo ngjarjeje. `python ui_blocked_queens.py --selftest` e krahason me `astar()` në 30 tabela × 6 heuristika: statusi, zgjidhja, nyjet e zgjeruara, të gjeneruara dhe të prera dalin të njëjta.

## 8. Diskutimi — si u arrit te h4

1. **h0 → h1:** vetëm të thuash "mbeten N − k mbretëresha" e kthen kërkimin nga sipas gjerësisë (UCS) në sipas thellësisë. Për N = 12 kjo do të thotë nga > 50 000 në ≈ 440 nyje.
2. **h2:** renditja sipas katrorëve të sulmuar ndihmon në tabela të vogla (N = 8: 59 kundrejt 132 nyjeve të h1), por meqë është futur te h, f-të e nyjeve në nivele të ndryshme bëhen të pakrahasueshme. Kërkimi kthehet shpesh lart në pemë, prandaj për N ≥ 16 është po aq i keq sa h1 ose më keq.
3. **h3:** zbulimi i rreshtave pa opsion pret degë (te tabelat pa zgjidhje përgjysmon nyjet), por vlera N / avail rritet me thellësinë. Kjo e shtyn A*-in të zgjerojë nyjet e cekëta së pari, dhe për N ≥ 16 nuk gjen asgjë brenda limitit.
4. **h4a:** vetëm pjesa e mirë e h3 (∞), e përforcuar me testin e çiftimit, dhe pa mbivlerësim. Është gjithmonë më e mirë se h1 dhe zgjidh të gjitha tabelat deri në N = 20.
5. **h4 = h4a + renditja e h2 si tie-break:** pjesa e mirë e h2 pa e prishur admissibility. Ky kombinim ishte vendimtar: zgjidh **të 70 tabelat**. Për N = 32 mjaftojnë mesatarisht 1 400–3 400 nyje, kurse të gjitha heuristikat e tjera e kalojnë limitin.

**Përfundimi:** te problemet ku të gjitha zgjidhjet kanë të njëjtën kosto, një heuristikë admissible nuk mund të jetë "më e informuar" në vlerë (asgjë nuk mund të jetë midis N − k dhe h\*). Fuqia e saj vjen nga dy burime: **zbulimi i saktë i gjendjeve pa rrugëdalje** (h = ∞) dhe **renditja e nyjeve me f të barabartë**. h4 i shfrytëzon të dyja, dhe mbetet admissible dhe consistent.

## 9. Kompleksiteti

| Hapi | Koha për një nyje |
|---|---|
| Gjenerimi i fëmijëve | O(N) me bitmask |
| h1 | O(1) |
| h2, h3 | O(N) rreshta × O(1) bitmask = O(N) |
| h4 | O(N) për testet (1)–(2), dhe O(N · E) në rastin më të keq për çiftimin, ku E ≤ N² janë katrorët e sigurt |

Në rastin më të keq numri i nyjeve mbetet eksponencial: problemi i plotësimit të N-Queens është NP-complete (Gent, Jefferson dhe Nightingale, 2017), dhe Blocked N-Queens e përmban si rast të veçantë. Heuristikat e mira e ulin numrin e nyjeve në praktikë, por nuk e ndryshojnë rastin më të keq.

## 10. Kufizimet

- Rreshtat plotësohen gjithmonë në rendin 1, 2, …, N. Zgjedhja dinamike e rreshtit me më pak opsione (*MRV*) do të ishte edhe më e fuqishme, por do ta ndryshonte modelin e kërkimit (gjendja nuk do të ishte më prefiks rreshtash).
- A* mban të gjithë OPEN në memorie. Për tabela shumë të mëdha (N ≫ 32), IDA* do të përdorte më pak memorie.
- Tabelat e eksperimenteve janë të rastësishme. Instancat zyrtare të garës ASP nuk publikohen në faqen e problemit, por programi i lexon drejtpërdrejt nëse jepen si skedar.

## Referenca

- G. Namasivayam, M. Truszczynski, *Blocked N-Queens*, ASP Competition, https://dtai.cs.kuleuven.be/events/ASP-competition/Benchmarks/BlockedQueens.shtml
- P. E. Hart, N. J. Nilsson, B. Raphael, *A Formal Basis for the Heuristic Determination of Minimum Cost Paths*, IEEE Trans. SSC 4(2), 1968.
- S. Russell, P. Norvig, *Artificial Intelligence: A Modern Approach*, kap. 3 (A\*, admissibility, consistency) dhe kap. 6 (forward checking, MRV, least constraining value).
- P. Hall, *On Representatives of Subsets*, J. London Math. Soc. 10, 1935.
- H. W. Kuhn, *The Hungarian Method for the Assignment Problem*, Naval Research Logistics Quarterly 2, 1955.
- I. P. Gent, C. Jefferson, P. Nightingale, *Complexity of n-Queens Completion*, Journal of Artificial Intelligence Research 59, 2017.
