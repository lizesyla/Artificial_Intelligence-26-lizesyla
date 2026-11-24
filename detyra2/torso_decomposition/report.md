# Pjesa 4 — Torso Decompositions me metaheuristika (Local Search)

[← Detyra 2](../README.md)

**Lënda:** Inteligjenca Artificiale — Detyra 2
**Problemi:** ESA SpOC-3, Challenge 1 *Torso Decompositions* ([përshkrimi](https://optimise.esa.int/challenge/spoc-3-torso-decompositions/About), [të dhënat](https://github.com/esa/SpOC3))
**Skedarët:**

| Skedari | Përmbajtja |
|---|---|
| `torso_decomposition.py` | vlerësimi, ndërtimet greedy, GRASP, Hill Climbing, Simulated Annealing, arkivi, 18 teste |
| `data/` | tre grafet e sfidës: `easy.gr`, `medium.gr`, `hard.gr` |
| `results/` | rezultatet e ekzekutimeve reale, `runs.csv` dhe skedarët e dorëzimit (`best_submission_*.json`) |

**Kërkesa e detyrës:** të zgjidhet problemi Torso Decompositions duke aplikuar algoritme metaheuristike (*Local Search*).

## Si ekzekutohet

```
cd detyra2/torso_decomposition
python torso_decomposition.py --test
python torso_decomposition.py easy                          # Simulated Annealing + rebuild (parazgjedhja)
python torso_decomposition.py medium --algorithm hc --progress 500
python torso_decomposition.py hard --time 120 --save        # ruan output-in dhe dorëzimin në results/
python torso_decomposition.py easy --algorithm sa --neighbourhood insert
python torso_decomposition.py easy --algorithm greedy --start mindeg
python torso_decomposition.py easy --algorithm grasp --starts 50
python torso_decomposition.py easy --verify results/best_submission_easy.json
python torso_decomposition.py --experiment --save           # tabelat e seksionit 8
```

Nuk nevojitet asnjë paketë e jashtme (vetëm Python 3.8+).

## 1. Problemi

**Hyrja** është një graf i padrejtuar dhe i lidhur *G* me kulme 0, 1, …, n−1, i dhënë si listë brinjësh.

**Dalja** është një ose më shumë vektorë vendimi

x = [p₁, p₂, …, pₙ, t]

ku p₁…pₙ është një **permutacion** i kulmeve dhe t ∈ {0, …, n−1} është një **prag**.

**Orientimi dhe mbushja.** Permutacioni e orienton çdo brinjë {u, v} nga kulmi që del më herët te ai që del më vonë. Pastaj permutacioni skanohet nga e majta në të djathtë: kur takojmë kulmin u, të gjithë fqinjët e tij "dalës" (ata që vijnë pas tij) lidhen mes vete. Brinjët e reja quhen *fill edges* dhe orientohen sipas permutacionit.

**Torso** janë n − t kulmet e fundit të permutacionit. **Madhësia** e torsos është n − t. **Gjerësia** (*width*) është out-degree më i madh i një kulmi të torsos në grafin e mbushur.

**Shembulli i sfidës:** grafi me 10 kulme dhe x = [0, 1, 2, 4, 5, 3, 6, 8, 9, 7, 6] japin torso me madhësi 4 dhe gjerësi 2. Ky është testi `test_challenge_example`.

**Dy objektivat** janë në konflikt:

1. madhësia e torsos sa më e **madhe**, pra t sa më i **vogël**;
2. gjerësia e torsos sa më e **vogël**.

Torso më i madh zakonisht ka gjerësi më të madhe. Prandaj nuk ka një zgjidhje të vetme më të mirë, por një **frontë Pareto** me kompromise. Lejohen deri në **20 vektorë** për dorëzim, dhe cilësia e tyre matet me **hypervolume**. Gjerësitë mbi 500 llogariten si 501.

**Tri instancat:**

| Instanca | n (kulme) | m (brinjë) | Shkalla mesatare | Shkalla max |
|---|---|---|---|---|
| easy | 1 357 | 2 280 | 3.4 | 7 |
| medium | 1 399 | 13 799 | 19.7 | 92 |
| hard | 2 426 | 253 895 | 209.3 | 538 |

## 2. Modelimi

### 2.1 Reprezentimi

**Gjendja** (zgjidhja kandidate) është një **permutacion** i kulmeve. Pragu t nuk është pjesë e gjendjes: një permutacion jep njëkohësisht gjerësinë për **çdo** t.

Arsyeja: kur t rritet, torso humb kulmin e parë, kurse grafi i mbushur mbetet i njëjtë. Pra

width(t) = max { out[i] : i ≥ t },

ku out[i] është out-degree i kulmit në pozitën i. Ky është një **maksimum sufiksi**. Me një kalim nga fundi në fillim marrim të gjithë kurbën width(0), width(1), …, width(n−1). Kurba është jo-rritëse dhe width(n−1) = 0.

### 2.2 Hapësira e kërkimit (*landscape*)

Ka n! permutacione dhe n vlera të t. Për instancën easy kjo është 1357! ≈ 10³⁶³¹, pra kërkimi i plotë është i pamundur. Kjo është arsyeja pse përdorim metaheuristika.

Peizazhi ka **shumë pllaja**. Gjerësia është një maksimum, kështu që shumica e ndryshimeve të vogla në permutacion nuk e ndryshojnë fare. Kurba ndryshon vetëm kur ndryshon kulmi që e përcakton maksimumin (*bottleneck*). Kjo e shpjegon pse fqinjësia me lëvizje të vogla funksionon dobët (seksioni 9).

### 2.3 Funksioni objektiv

**Për dorëzimin** matim hypervolume të pikave (t, width), ku të dyja minimizohen. Pika referuese është (n, 501): t = n do të thotë torso bosh, dhe 501 është gjerësia "e dështuar". Për t'i krahasuar instancat, raportojmë vlerën e normalizuar HV / (n · 501) ∈ [0, 1]. Pikën referuese e kemi zgjedhur ne: platforma e sfidës mund ta normalizojë ndryshe, por të gjitha krahasimet në këtë raport bëhen me të njëjtën pikë.

**Gjatë kërkimit** maksimizojmë hypervolume e **të gjithë kurbës** së permutacionit aktual:

f(π) = Σₜ (501 − width_π(t)).

Meqë kurba është shkallë jo-rritëse, hypervolume i të gjitha pikave (t, width(t)) është saktësisht kjo shumë (testi `test_curve_area_equals_hypervolume`). Kjo është më e butë se HV i vetëm 20 pikave, sepse çdo përmirësim i kurbës kudo shpërblehet.

## 3. Vlerësimi i shpejtë

Vlerësimi ekzekutohet mijëra herë, ndaj shpejtësia e tij e përcakton sa larg arrin kërkimi. Përdorim *elimination game* me **bitset-e** (numra të plotë të Python-it), të indeksuara sipas **pozitës**:

```
hi[i] = bitset-i i pozitave > i që janë fqinje me pozitën i
për i = 0 … n−1:
    H = hi[i];  out[i] = popcount(H)
    m = biti më i ulët i H            # fqinji dalës më i hershëm
    hi[m] |= H pa m                    # m i trashëgon të gjithë fqinjët dalës
```

Nuk ka nevojë të shtojmë të gjitha brinjët e klikës së fqinjëve dalës. Mjafton t'ia japim ato fqinjit **më të hershëm** m: kur të vijë radha e m-së, ai do t'ua kalojë të tjerëve. Rezultati është saktësisht grafi i mbushur i sfidës. Testi `test_fast_equals_naive` e krahason me zbatimin fjalë për fjalë të përshkrimit në 60 grafe të rastësishme.

**Shpejtësia** e një vlerësimi: rreth 1 ms për easy, 3 ms për medium dhe 50 ms për hard.

**Një vëzhgim i rëndësishëm** (Rose, Tarjan dhe Lueker, 1976): out-degree i kulmit v në pozitën i është madhësia e **kufirit** të komponentit që përmban v në grafin e kulmeve 0…i. Pra out[i] = |N(Cᵢ)|. Kjo do të thotë që out-degree i vogël kërkon që rajoni i ndërtuar deri në atë pikë të ketë kufi të vogël. Mbi këtë ide bazohet ndërtimi *min-frontier*.

## 4. Ndërtimet greedy (zgjidhjet fillestare)

| Ndërtimi | Ideja |
|---|---|
| `random` | permutacion i rastësishëm (pika e krahasimit) |
| `degree` | kulmet me shkallë të vogël së pari, "bërthama" me shkallë të madhe në fund |
| `mindeg` | **min-degree elimination**: eliminohet gjithmonë kulmi me më pak fqinjë të mbetur, dhe fqinjët e tij bëhen klikë. Heuristika klasike për *treewidth*. |
| `frontier` | **min-frontier**: rritet një rajon dhe në çdo hap shtohet kulmi i kufirit që sjell **më pak kulme të reja** në kufi |

Ndërtimi `frontier` mban për çdo kulm v numrin newcnt[v] të fqinjëve që ende nuk janë prekur. Kur një kulm hyn në kufi, ky numër u ulet fqinjëve të tij. Kandidati më i mirë merret nga një *heap*. Kështu ndërtimi kushton O(m log n), dhe për hard zgjat 0.2 s.

Pse `frontier` është më i mirë se `mindeg`, edhe pse `mindeg` është heuristika standarde për treewidth: `mindeg` i lë kulmet me out-degree të madh në **fund** të permutacionit, pra brenda çdo torsoje. Kurba mbetet e sheshtë dhe bie vetëm afër fundit. `frontier` e rrit rajonin në mënyrë që kufiri të zvogëlohet me kalimin e kohës, prandaj kurba bie gradualisht dhe jep kompromise të vërteta (seksioni 8).

## 5. Metaheuristikat

### 5.1 GRASP — faza e ndërtimit

*Greedy Randomized Adaptive Search Procedure*: ndërtimi `frontier` përsëritet `starts` herë (parazgjedhja 10). Në çdo hap zgjidhet rastësisht një nga `rcl` kandidatët më të mirë (*restricted candidate list*, parazgjedhja 2). Ndërtimi i parë është krejt greedy (rcl = 1). Të gjitha ndërtimet shkojnë në arkiv, dhe ai me kurbën më të mirë bëhet pika e nisjes për kërkimin lokal.

### 5.2 Dy fqinjësi

| Fqinjësia | Lëvizja |
|---|---|
| `rebuild` (parazgjedhja) | **Ruin & recreate**: zgjidhet rastësisht një pozitë k; mbahet prefiksi π[0..k), dhe pjesa tjetër rindërtohet me `frontier` të rastësishëm (rcl = 2), duke vazhduar nga rajoni i prefiksit. Është fqinjësi e madhe (*large neighbourhood*). |
| `insert` | Lëvizje të vogla: 40 % lëvizje e *bottleneck*-ut (për një prag të rastësishëm c, kulmi që e përcakton gjerësinë e torsos zhvendoset para c, pra del nga torso, ose më djathtas); 35 % zhvendosje e një kulmi deri në 50 pozita; 25 % shkëmbim i dy kulmeve të afërta. |

### 5.3 Hill Climbing (`hc`)

Në çdo iteracion gjenerohet një fqinj. Ai pranohet nëse f nuk përkeqësohet. Pranojmë edhe fqinjët me vlerë **të barabartë**, që kërkimi të lëvizë nëpër pllaja.

### 5.4 Simulated Annealing (`sa`)

Fqinji më i keq pranohet me probabilitet e^(Δ/T), ku Δ < 0. Temperatura ulet gjeometrikisht nga T₀ te T₀ · 10⁻³, sipas pjesës së buxhetit që ka kaluar (iteracione ose kohë):

T(frac) = T₀ · (10⁻³)^frac.

**Temperatura fillestare** kalibrohet automatikisht. Para kërkimit vlerësohen 30 fqinjë të rastësishëm, dhe T₀ zgjidhet që përkeqësimi mesatar i tyre të pranohet me probabilitet 0.05:

T₀ = Δ̄ / ln(1/0.05).

### 5.5 Arkivi dhe zgjedhja e 20 pikave

Çdo fqinj i vlerësuar, i pranuar ose jo, i ofrohet **arkivit**. Arkivi mban për çdo t gjerësinë më të vogël të parë ndonjëherë, bashkë me permutacionin që e dha. Kështu edhe lëvizjet e refuzuara mund të kontribuojnë në frontë.

Në fund, nga pikat Pareto të arkivit zgjidhen **20 pikat me hypervolume maksimal**, me programim dinamik të saktë:

g[c][i] = max_{l > i} ( (t_l − t_i) · (501 − w_i) + g[c−1][l] ),
g[1][i] = (n − t_i) · (501 − w_i).

Këtu g[c][i] është sipërfaqja më e madhe kur pika i është më e majta e zgjedhur dhe përdoren c pika. Kompleksiteti është O(20 · P²), ku P është numri i pikave Pareto. Testi `test_dp_selection_is_optimal` e krahason me provimin e të gjitha nënbashkësive.

## 6. Kompleksiteti

| Hapi | Koha |
|---|---|
| Vlerësimi i një permutacioni | O(m + Σ fill · n/64): bitset-et me n bite e bëjnë bashkimin e fqinjëve një operacion të vetëm |
| Ndërtimi `frontier` | O(m log n) |
| Një iteracion `rebuild` | ndërtimi + vlerësimi: 3 ms (easy), 12 ms (medium), 0.35 s (hard) |
| Një iteracion `insert` | vlerësimi: 1 ms (easy), 2.5 ms (medium), 50 ms (hard) |
| Zgjedhja e 20 pikave | O(20 · P²), P ≤ 501 |

## 7. Metodologjia e testimit

`python torso_decomposition.py --test` ekzekuton 18 teste:

- **Vlerësimi:** shembulli i sfidës (madhësia 4, gjerësia 2); vlerësimi i shpejtë = zbatimi naiv në 60 grafe të rastësishme; graf i plotë; validimi i vektorëve të gabuar (gjatësia, përsëritjet, t jashtë kufijve); kufiri 501; forma e kurbës (jo-rritëse, width(n−1) = 0, width(t) ≤ n−1−t).
- **Hypervolume:** llogaritje me dorë; HV i kurbës = HV i të gjitha pikave; DP i 20 pikave = optimumi me provim të plotë.
- **Kërkimi:** të gjitha ndërtimet japin permutacione; `frontier` ruan prefiksin; `frontier` dhe `mindeg` janë më të mirë se `random`; lëvizjet kthehen saktë (*undo*); HC nuk përkeqësohet kurrë; **çdo pikë e arkivit riprodhohet** kur vektori i saj rivlerësohet; GRASP nuk është më i keq se greedy; ekzekutimi është i riprodhueshëm me të njëjtin seed; skedari i dorëzimit lexohet dhe rivlerësohet saktë.

## 8. Rezultatet

Të gjitha ekzekutimet janë bërë me `python torso_decomposition.py --experiment --save` (Python 3.13, një bërthamë). Çdo metodë është ekzekutuar me seed 0, 1 dhe 2. Kërkimi lokal ka të njëjtin buxhet iteracionesh për të gjitha metodat: 3000 për easy dhe medium, 300 për hard. HC dhe SA nisin nga GRASP me 10 ndërtime.

Kolonat: **w(t=0)** është gjerësia e gjithë permutacionit (torso = të gjitha kulmet); **HV20** është hypervolume i normalizuar i 20 pikave të dorëzimit.

### 8.1 Mesataret (3 seed-e)

| Metoda | easy HV20 | medium HV20 | hard HV20 | Koha për ekzekutim (easy / medium / hard) |
|---|---|---|---|---|
| greedy / random | 0.6453 | 0.1714 | 0.0988 | < 0.1 s |
| greedy / degree | 0.4299 | 0.4517 | 0.1017 | < 0.1 s |
| greedy / mindeg | 0.9558 | 0.4871 | 0.1017 | < 0.5 s |
| greedy / frontier | 0.9534 | 0.6338 | 0.1911 | < 0.3 s |
| GRASP (10 ndërtime) | 0.9626 | 0.6570 | 0.2320 | 0.1 / 0.1 / 3.5 s |
| HC + rebuild | 0.9689 | 0.6716 | 0.2323 | 10 / 39 / 108 s |
| **SA + rebuild** | **0.9693** | **0.6721** | 0.2323 | 10 / 39 / 117 s |
| SA + insert | 0.9669 | 0.6570 | **0.2395** | 3 / 7 / 18 s |
| **Të gjitha ekzekutimet bashkë** | **0.9723** | **0.6772** | **0.2413** | — |

Rreshti i fundit bashkon arkivat e të gjitha ekzekutimeve të një instance. Prej tij janë ndërtuar skedarët `results/best_submission_{easy,medium,hard}.json`.

### 8.2 Fronta më e mirë — easy

| t | Madhësia e torsos | Gjerësia |
|---|---|---|
| 0 | 1357 | 17 |
| 295 | 1062 | 16 |
| 861 | 496 | 15 |
| 1070 | 287 | 14 |
| 1099 | 258 | 10 |
| 1132 | 225 | 6 |
| 1277 | 80 | 4 |
| 1348 | 9 | 1 |

(Tabela e plotë me 18 pikat është te `results/experiment_easy_*.txt`.) Gjerësia e gjithë grafit ra nga 23 (`mindeg`) në **17**, dhe me heqjen e 295 kulmeve bie në 16.

### 8.3 Fronta më e mirë — medium

| t | Madhësia e torsos | Gjerësia |
|---|---|---|
| 0 | 1399 | 242 |
| 388 | 1011 | 236 |
| 498 | 901 | 218 |
| 608 | 791 | 188 |
| 696 | 703 | 154 |
| 797 | 602 | 115 |
| 834 | 565 | 108 |
| 1196 | 203 | 96 |
| 1275 | 124 | 61 |
| 1356 | 43 | 8 |

Këtu kompromisi është i qartë: gjysma e grafit (torso me 703 kulme) ka gjerësi 154, kurse i gjithë grafi ka 242. `mindeg` jep 284 për të gjithë grafin dhe kurbë të sheshtë deri afër fundit, prandaj HV i tij është vetëm 0.487.

### 8.4 Fronta më e mirë — hard

| t | Madhësia e torsos | Gjerësia |
|---|---|---|
| 39 | 2387 | 497 |
| 939 | 1487 | 489 |
| 1612 | 814 | 455 |
| 1714 | 712 | 353 |
| 1816 | 610 | 251 |
| 1918 | 508 | 149 |
| 2017 | 409 | 90 |
| 2142 | 284 | 53 |
| 2292 | 134 | 23 |
| 2374 | 52 | 11 |

Për torso më të madh se ≈ 820 kulme, gjerësia mbetet afër kufirit 500. Në zonën 500–800 kulme gjerësia bie pothuajse 1 për çdo kulm të hequr, që do të thotë se torso atje është pothuajse klikë.

## 9. Diskutimi

**Ndërtimi ka rëndësi më shumë se çdo gjë tjetër.** `random` dhe `degree` janë shumë larg. `mindeg` është i mirë për gjerësinë e gjithë grafit, por jep kurbë të sheshtë. `frontier` jep kurbë që bie gradualisht. Në medium, kalimi nga `mindeg` te `frontier` rrit HV nga 0.487 në 0.634; në hard pothuajse e dyfishon (0.102 → 0.191).

**Cila fqinjësi është më e mira varet nga instanca.** Me të njëjtin buxhet iteracionesh:

- Në **easy dhe medium** fiton `rebuild`: e përmirëson GRASP-in (medium: 0.657 → 0.672), kurse lëvizjet e vogla (`insert`) në medium nuk japin **asnjë** përmirësim. Arsyeja është peizazhi me pllaja (seksioni 2.2): gjerësia ndryshon vetëm kur ndryshon struktura e madhe e rajonit, jo kur zhvendoset një kulm. Në easy, SA + insert dha një herë rezultatin më të mirë individual (0.9705, seed 0). Kjo nuk erdhi nga kurba përfundimtare (0.966), por nga arkivi: SA lëviz shumë dhe arkivi mbledh pika të mira gjatë rrugës. Por të tre seed-et e tij janë shumë më të shpërndarë se ato të `rebuild`.
- Në **hard** fiton `insert` (0.2395 kundrejt 0.2323), dhe është edhe 6–7 herë më i shpejtë (18 s kundrejt 115 s). Në hard, GRASP me rcl = 2 e ka shfrytëzuar tashmë pothuajse gjithë fitimin që mund të japë rindërtimi me `frontier`. Me vetëm 300 iteracione, `rebuild` nuk gjen gjë të re. Lëvizjet e *bottleneck*-ut, përkundrazi, nxjerrin nga torso pikërisht kulmin që e përcakton gjerësinë, dhe kjo e ul gjerësinë në zonën ku torso është pothuajse klikë.

**SA kundrejt HC.** Me `rebuild`, SA është pak më i mirë se HC në mesatare (easy 0.9693 kundrejt 0.9689, medium 0.6721 kundrejt 0.6716), dhe ndryshimi është i vogël. Fqinjësia `rebuild` është vetë e rastësishme dhe e madhe, kështu që edhe HC del lehtë nga optimumet lokale.

**Hard ka strukturë bërthamë–periferi.** 1200 kulme formojnë një bërthamë të dendur (dendësia 0.35, shkallët 250–540), dhe 1226 kulme formojnë komponente të rralla periferike të lidhura me bërthamën në pak pika. Çdo torso që përmban shumë kulme të bërthamës bëhet klikë, pra gjerësia ≈ madhësia e torsos. Prandaj w(t=0) = 499 për të gjitha metodat, dhe fitimi vjen nga torsot me më pak se ≈ 820 kulme.

**Arkivi ndihmon shumë.** Bashkimi i arkivave të të gjitha ekzekutimeve është gjithmonë më i mirë se çdo ekzekutim i vetëm (easy 0.9723 kundrejt 0.9705, hard 0.2413 kundrejt 0.2408). Pikat e ndryshme të frontës vijnë nga permutacione të ndryshme.

## 10. Kufizimet dhe hapat e ardhshëm

- Python-i e kufizon numrin e iteracioneve, sidomos për hard (0.35 s për iteracion). Vlerësimi inkremental (rillogaritja vetëm nga pozita k, kur prefiksi nuk ndryshon) do të lejonte shumë më tepër iteracione.
- Kërkimi optimizon kurbën e një permutacioni, kurse dorëzimi është bashkësi permutacionesh. Një qasje me shumë objektiva (p.sh. kërkim i veçantë për çdo pikë të frontës) do ta shfrytëzonte më mirë limitin e 20 vektorëve.
- Për hard, një ndërtim që e njeh strukturën (zgjedh një nënbashkësi të vogël S të bërthamës dhe vetëm komponentet periferike që lidhen vetëm me S) mund ta përmirësojë shumë frontën.
- Pika referuese e hypervolume është zgjedhja jonë; vlerat absolute mund të ndryshojnë nga ato të platformës.

## Referenca

- ESA Advanced Concepts Team, *SpOC-3: Torso Decompositions*, https://optimise.esa.int/challenge/spoc-3-torso-decompositions/About dhe https://github.com/esa/SpOC3
- D. J. Rose, R. E. Tarjan, G. S. Lueker, *Algorithmic aspects of vertex elimination on graphs*, SIAM J. Computing 5(2), 1976.
- T. A. Feo, M. G. C. Resende, *Greedy Randomized Adaptive Search Procedures*, Journal of Global Optimization 6, 1995.
- S. Kirkpatrick, C. D. Gelatt, M. P. Vecchi, *Optimization by Simulated Annealing*, Science 220, 1983.
- G. Schrimpf, J. Schneider, H. Stamm-Wilbrandt, G. Dueck, *Record Breaking Optimization Results Using the Ruin and Recreate Principle*, Journal of Computational Physics 159, 2000.
- E. Zitzler, L. Thiele, *Multiobjective Optimization Using Evolutionary Algorithms — A Comparative Case Study* (hypervolume), PPSN V, 1998.
- S. Russell, P. Norvig, *Artificial Intelligence: A Modern Approach*, kap. 4 (Local Search).
