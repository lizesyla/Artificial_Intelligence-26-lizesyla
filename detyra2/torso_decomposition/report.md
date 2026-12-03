# Pjesa 4 — Torso Decompositions me metaheuristika (Local Search)

[← Detyra 2](../README.md)

**Lënda:** Inteligjenca Artificiale — Detyra 2
**Problemi:** ESA SpOC-3, Challenge 1 *Torso Decompositions* ([përshkrimi](https://optimise.esa.int/challenge/spoc-3-torso-decompositions/About), [të dhënat](https://github.com/esa/SpOC3))
**Skedarët:**

| Skedari | Përmbajtja |
|---|---|
| `torso_decomposition.py` | vlerësimi (i plotë dhe inkremental), ndërtimet greedy, GRASP, Hill Climbing, Simulated Annealing, neuro-evolucioni, ekzekutimet e gjata paralele, arkivi, 23 teste |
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
python torso_decomposition.py easy --algorithm ne --time 120 # GRASP -> neuro-evolucion -> SA
python torso_decomposition.py easy --verify results/best_submission_easy.json
python torso_decomposition.py --experiment --save           # tabela 8.1 (i njëjti numër iteracionesh)
python torso_decomposition.py --experiment-timed --seconds 60 --save   # tabela 8.2 (e njëjta kohë)
python torso_decomposition.py hard --long 120 --workers 4    # 2 orë, 4 kërkime paralele
```

**Ekzekutimi i gjatë** (`--long MINUTA`): programi nis shumë kërkime me nga `--run-minutes` minuta (parazgjedhja 10), `--workers` njëkohësisht (parazgjedhja: numri i bërthamave të CPU-së). Metodat alternohen: SA dhe HC me lëvizje të vogla, neuro-evolucioni dhe SA me rebuild. Gjysma e kërkimeve HC/SA nisin nga një permutacion i frontës më të mirë deri atëherë. Frontët bashkohen, dhe `results/best_submission_<instanca>.json` rishkruhet sa herë përmirësohet score-i. Nëse ekzekutimi ndalet, nuk humbet asgjë. Ditari ruhet te `results/long_*.txt`.

**Në Kaggle:** dosja `torso_decomposition/` (kodi dhe `data/`) ngarkohet si *dataset*. Në një notebook me CPU kopjohet në `/kaggle/working` dhe ekzekutohet, p.sh. `!cd /kaggle/working/torso_decomposition && python torso_decomposition.py hard --long 600 --workers 4`. Kaggle lejon deri në 12 orë për sesion. Nuk nevojitet asnjë paketë.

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

Torso më i madh zakonisht ka gjerësi më të madhe. Prandaj nuk ka një zgjidhje të vetme më të mirë, por një **frontë Pareto** me kompromise. Lejohen deri në **20 vektorë** për dorëzim, dhe cilësia e tyre matet me **hypervolume** (seksioni 2.3). Nëse ndonjë hap eliminimi, edhe para t, ka out-degree mbi 500, vektori llogaritet me gjerësi 501.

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

**Score-i zyrtar.** Programi e llogarit score-in njësoj si vlerësuesi zyrtar i ESA-s (`graph_torso_udp` dhe `pygmo`):

- Çdo vektor jep pikën (t, width), dhe të dyja vlerat minimizohen.
- Hypervolume matet ndaj pikës referuese **(n, n)**. Një pikë llogaritet nëse t < n dhe width < n.
- Kufiri prej 500 vlen për **çdo hap** eliminimi, edhe para t. Nëse ndonjë hap ka out-degree mbi 500, vektori merr gjerësinë 501. Kjo pikë llogaritet prapë, nëse 501 < n.
- **Score = −hypervolume**, pra sa më negativ, aq më mirë. Kështu shfaqet në leaderboard-in e sfidës, ku vlerat janë rreth −1.8 milion për small/medium dhe rreth −5 milion për large.

Për t'i krahasuar instancat raportojmë edhe hypervolume të normalizuar, HV / n² ∈ [0, 1].

Testet `test_simple_hypervolume` dhe `test_width_cap` e kontrollojnë këtë rregull: një pikë me gjerësi 501 llogaritet, dhe një hap mbi 500 kudo në permutacion e bën gjerësinë 501 për çdo t.

**Gjatë kërkimit** maksimizojmë hypervolume e **të gjithë kurbës** së permutacionit aktual:

f(π) = Σₜ (n − width_π(t)).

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

**Shpejtësia** e një vlerësimi nga e para: rreth 1 ms për easy, 3 ms për medium dhe 40 ms për hard. Te hard, pjesa më e shtrenjtë është ndërtimi i bitset-eve nga lista e 254 000 brinjëve.

### 3.1 Vlerësimi inkremental për lëvizjet e vogla

Për lëvizjet e vogla (`insert`), bitset-et nuk ndërtohen nga e para. Mbahet A[i], bitset-i i pozitave të **të gjithë** fqinjëve të kulmit në pozitën i (klasa `PositionAdjacency`):

- **Zhvendosja** e një kulmi nga pozita i te j ndryshon vetëm numërimin e pozitave brenda dritares [min(i, j), max(i, j)]. Në çdo maskë, bitet e dritares zhvendosen me një vend, dhe biti i kulmit që lëviz kalon në vendin e ri: disa operacione shift, pa prekur listën e brinjëve.
- **Shkëmbimi** i dy kulmeve prek vetëm maskat e fqinjëve të tyre, sepse vetëm ato kanë bitet i ose j.
- **Out-degree-t** llogariten nga A me të njëjtin *elimination game*.

Te hard, një lëvizje plus vlerësimi zgjat **≈ 2 ms në vend të 40 ms**. Kështu SA bën ≈ 50 000 iteracione në 2 minuta, në vend të ≈ 2 500. Testi `test_incremental_evaluation` kontrollon pas çdo lëvizjeje të rastësishme që A është i njëjtë me atë të ndërtuar nga e para, dhe që out-degree-t janë të njëjta.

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
| `insert` | Lëvizje të vogla, me vlerësim inkremental (3.1). **50 % lëvizje e *bottleneck*-ut**: për një prag të rastësishëm c merret kulmi që e përcakton gjerësinë e torsos dhe nxirret nga torso. Në 45 % të rasteve shkon **kudo para c**, në 35 % pak para c, dhe në 20 % pak më djathtas. 30 % zhvendosje e një kulmi deri në 50 pozita; 20 % shkëmbim i dy kulmeve të afërta. |

**Objektivi i kërkimit dhe kufiri 500.** Nëse një lëvizje e çon ndonjë hap mbi 500, zyrtarisht gjerësia bëhet 501 për çdo t, pra kurba bëhet e sheshtë. Në këtë pllajë të gjitha lëvizjet kanë të njëjtën vlerë, dhe SA do të endej pa drejtim. Prandaj për permutacionet e tilla objektivi është vlera e kurbës së sheshtë **minus sa shkojnë hapat mbi 500** (`search_value`). Kështu kërkimi tërhiqet prapë drejt permutacioneve të vlefshme. Arkivi dhe score-i përdorin gjithmonë vlerësimin zyrtar.

### 5.3 Hill Climbing (`hc`)

Në çdo iteracion gjenerohet një fqinj. Ai pranohet nëse f nuk përkeqësohet. Pranojmë edhe fqinjët me vlerë **të barabartë**, që kërkimi të lëvizë nëpër pllaja.

### 5.4 Simulated Annealing (`sa`)

Fqinji më i keq pranohet me probabilitet e^(Δ/T), ku Δ < 0. Temperatura ulet gjeometrikisht nga T₀ te T₀ · 10⁻³, sipas pjesës së buxhetit që ka kaluar (iteracione ose kohë):

T(frac) = T₀ · (10⁻³)^frac.

**Temperatura fillestare** kalibrohet automatikisht. Para kërkimit vlerësohen 60 fqinjë të rastësishëm, dhe T₀ zgjidhet që **mediana** e përkeqësimeve të pranohet me probabilitet 0.05:

T₀ = mediana(Δ) / ln(1/0.05).

Në llogaritje nuk hyjnë lëvizjet që e kalojnë kufirin 500. Ato japin përkeqësime qindra herë më të mëdha dhe do ta bënin T₀ aq të lartë sa SA të pranonte pothuajse çdo lëvizje.

### 5.5 Neuro-evolucioni (`ne`)

Lëvizjet lokale ndryshojnë pak kulme njëherësh. Neuro-evolucioni kërkon në një hapësirë tjetër: në vend të permutacionit evoluon **peshat e një rrjeti të vogël** që i rendit kulmet (klasa `VertexRanker`).

- **Tiparet e kulmit** (5, të standardizuara): log i shkallës, numri *k-core*, pozita dhe out-degree në renditjen më të mirë të GRASP-it, dhe log i shkallës mesatare të fqinjëve.
- **Rrjeti:** score(v) = rangu_bazë(v) + Σ_h o_h · tanh(x_v · W_h + x̄_{N(v)} · U_h + b_h), me 6 neurone. x̄_{N(v)} është mesatarja e tipareve të fqinjëve, pra informacioni kalon **përgjatë brinjëve**. Rrjeti ka gjithsej 72 pesha.
- **Permutacioni:** kulmet renditen sipas score-it. Me të gjitha peshat 0, rrjeti jep pikërisht renditjen e GRASP-it (testi `test_ranker_zero_weights_is_base_order`). Pra evolucioni nis nga zgjidhja më e mirë e ndërtimit.
- **Evolution Strategy:** në çdo gjeneratë merren 6 drejtime të rastësishme ε, dhe vlerësohen θ ± σε (σ = 0.05). Fitnesi është objektivi i kërkimit (`search_value`). Fitneset kthehen në rangje të centruara, dhe θ lëviz me hapin 0.03 drejt drejtimeve më të mira. Objektivi nuk është i diferencueshëm, prandaj peshat nuk mund të trajnohen me gradient.
- **`ne` = GRASP → neuro-evolucion (gjysma e kohës) → SA me lëvizje të vogla** nga permutacioni më i mirë i rrjetit. Çdo permutacion i rrjetit i ofrohet arkivit.

### 5.6 Arkivi dhe zgjedhja e 20 pikave

Çdo fqinj i vlerësuar, i pranuar ose jo, i ofrohet **arkivit**. Arkivi mban për çdo t gjerësinë më të vogël të parë ndonjëherë, bashkë me permutacionin që e dha. Kështu edhe lëvizjet e refuzuara mund të kontribuojnë në frontë.

Në fund, nga pikat Pareto të arkivit zgjidhen **20 pikat me hypervolume maksimal**, me programim dinamik të saktë:

g[c][i] = max_{l > i} ( (t_l − t_i) · (n − w_i) + g[c−1][l] ),
g[1][i] = (n − t_i) · (n − w_i).

Këtu g[c][i] është sipërfaqja më e madhe kur pika i është më e majta e zgjedhur dhe përdoren c pika. Kompleksiteti është O(20 · P²), ku P është numri i pikave Pareto. Testi `test_dp_selection_is_optimal` e krahason me provimin e të gjitha nënbashkësive.

## 6. Kompleksiteti

| Hapi | Koha |
|---|---|
| Vlerësimi i një permutacioni | O(m + Σ fill · n/64): bitset-et me n bite e bëjnë bashkimin e fqinjëve një operacion të vetëm |
| Ndërtimi `frontier` | O(m log n) |
| Një iteracion `rebuild` | ndërtimi + vlerësimi: 3 ms (easy), 12 ms (medium), 0.35 s (hard) |
| Një iteracion `insert` (inkremental) | ≈ 0.6 ms (easy), 1.2 ms (medium), 2.3 ms (hard) |
| Një gjeneratë e neuro-evolucionit | 12 permutacione: renditja O(n · 72) + vlerësimi i plotë |
| Zgjedhja e 20 pikave | O(20 · P²), P ≤ 502 |

## 7. Metodologjia e testimit

`python torso_decomposition.py --test` ekzekuton 23 teste:

- **Vlerësimi:** shembulli i sfidës (madhësia 4, gjerësia 2); vlerësimi i shpejtë = zbatimi naiv në 60 grafe të rastësishme; graf i plotë; validimi i vektorëve të gabuar (gjatësia, përsëritjet, t jashtë kufijve); kufiri 501 (një hap mbi 500 kudo në permutacion → gjerësia 501 për çdo t); forma e kurbës (jo-rritëse, width(n−1) = 0, width(t) ≤ n−1−t).
- **Hypervolume:** llogaritje me dorë me pikën referuese (n, n), përfshirë një pikë me gjerësi 501; HV i kurbës = HV i të gjitha pikave; DP i 20 pikave = optimumi me provim të plotë.
- **Kërkimi:** të gjitha ndërtimet japin permutacione; `frontier` ruan prefiksin; `frontier` dhe `mindeg` janë më të mirë se `random`; lëvizjet kthehen saktë (*undo*); HC nuk përkeqësohet kurrë; **çdo pikë e arkivit riprodhohet** kur vektori i saj rivlerësohet; GRASP nuk është më i keq se greedy; ekzekutimi është i riprodhueshëm me të njëjtin seed; skedari i dorëzimit lexohet dhe rivlerësohet saktë; **vlerësimi inkremental** = vlerësimi nga e para pas çdo lëvizjeje; objektivi i kërkimit i bën permutacionet mbi kufirin më të këqija se çdo permutacion i vlefshëm; numrat *k-core*; rrjeti me peshat 0 jep renditjen bazë; neuro-evolucioni ekzekutohet dhe pikat e arkivit të tij riprodhohen.

## 8. Rezultatet

Të gjitha ekzekutimet janë bërë me Python 3.13. Çdo metodë është ekzekutuar me seed 0, 1 dhe 2, dhe HC, SA e `ne` nisin nga GRASP me 10 ndërtime. **Score** është score-i zyrtar i 20 pikave të dorëzimit: −hypervolume ndaj (n, n), sa më negativ aq më mirë. Rezultatet e plota janë te `results/experiment_*.txt`, `results/experiment_timed_*.txt` dhe `results/long_*.txt`.

### 8.1 I njëjti numër iteracionesh (`--experiment`)

3000 iteracione për easy dhe medium, 300 për hard. Mesatarja e 3 seed-eve:

| Metoda | easy | medium | hard | Koha për ekzekutim (easy / medium / hard) |
|---|---|---|---|---|
| greedy / random | −1,600,315 | −1,256,302 | −4,670,050 | < 0.1 s |
| greedy / degree | −1,453,885 | −1,572,883 | −4,793,652 | < 0.1 s |
| greedy / mindeg | −1,811,400 | −1,597,714 | −4,793,652 | < 0.5 s |
| greedy / frontier | −1,809,760 | −1,700,561 | −4,902,305 | < 0.3 s |
| GRASP (10 ndërtime) | −1,816,047 | −1,716,776 | −4,951,971 | 0.1 / 0.1 / 3.2 s |
| HC + rebuild | −1,820,328 | −1,727,015 | −4,952,414 | 9 / 38 / 104 s |
| **SA + rebuild** | **−1,820,487** | **−1,727,100** | −4,952,440 | 10 / 39 / 129 s |
| SA + insert | −1,818,688 | −1,716,806 | **−4,982,425** | 2.5 / 3.5 / 4.3 s |

**Vërejtje për hard:** një permutacion i rastësishëm ka hapa me out-degree mbi 500, prandaj merr gjerësinë 501 për çdo t. Pika e vetme (0, 501) jep tashmë 2426 · (2426 − 501) = 4,670,050, prandaj greedy / random merr −4,670,050. Puna e vërtetë është ajo që shtohet mbi këtë vlerë: frontier shton ≈ 232 000 dhe GRASP ≈ 282 000.

Me të njëjtin numër iteracionesh, `insert` duket i dobët te easy dhe medium. Por një iteracion `insert` kushton 10–30 herë më pak kohë (2.5–4.3 s kundrejt 10–129 s), prandaj krahasimi i drejtë është me të njëjtën kohë.

### 8.2 E njëjta kohë: 60 s për çdo ekzekutim (`--experiment-timed`)

| Metoda | easy | medium | hard | Iteracione në 60 s (hard) |
|---|---|---|---|---|
| SA + rebuild | −1,820,909 | **−1,727,378** | −4,952,423 | ≈ 175 |
| HC + insert | −1,821,753 | −1,717,415 | −5,355,243 | ≈ 24 500 |
| SA + insert | −1,818,876 | −1,717,637 | **−5,364,945** | ≈ 24 500 |
| neuro-evolucion + SA | **−1,823,329** | −1,718,029 | −5,309,171 | ≈ 11 100 (SA) + ≈ 48 gjenerata (≈ 580 rrjete) |
| *më i miri i 12 ekzekutimeve* | *−1,824,628* (ne) | *−1,728,398* (SA + rebuild) | *−5,392,026* (SA + insert) | |

### 8.3 Ekzekutimet e gjata (`--long`)

Komanda: `python torso_decomposition.py <instanca> --long MINUTA --workers K`. Çdo ekzekutim i gjatë nis nga skedari më i mirë deri atëherë dhe i shton frontës atë që gjen:

| Grafi | Kohëzgjatja | Score para | Score pas | Ekzekutimi që solli përmirësimin më të madh |
|---|---|---|---|---|
| easy | 15 + 12 min, 1 bërthamë | −1,825,932 | **−1,827,073** | HC + insert nga fronta më e mirë |
| medium | 12 min, 1 bërthamë | −1,730,930 | **−1,730,997** | neuro-evolucion + SA |
| hard | 25 min, 2 bërthama | −5,402,779 | **−5,475,006** | SA + rebuild nga fronta më e mirë (−5,470,745) |

Te hard, kur SA + rebuild nis nga **një permutacion i frontës më të mirë**, jep −5.47 milion. I nisur nga GRASP ngec te −4.95 milion. Kjo do të thotë që të dy fqinjësitë plotësojnë njëra-tjetrën: lëvizjet e vogla gjejnë strukturën (nxjerrin bërthamën nga torso), dhe rebuild-i pastaj e rirendit pjesën tjetër.

### 8.4 Krahasimi me leaderboard-in e ESA-s

Score-et e leaderboard-it zyrtar të sfidës (gjendja e publikuar, 13.10.2026), krahasuar me skedarët tanë përfundimtarë `results/best_submission_*.json`:

| Grafi | Score-i ynë | Vendi i 1-rë | Vendi para nesh | Vendi pas nesh | Vendi ynë |
|---|---|---|---|---|---|
| small-graph (easy) | **−1,827,073** | −1,829,919 | 6: −1,827,568 | 7: −1,821,747 | **7** |
| medium-graph (medium) | **−1,730,997** | −1,745,122 | 4: −1,732,287 | 5: −1,725,223 | **5** |
| large-graph (hard) | **−5,475,006** | −5,493,062 | 3: −5,479,264 | 4: −5,433,672 | **4** |

Te hard, rezultati ynë është vetëm 0.3 % më larg se vendi i parë.

### 8.5 Fronta përfundimtare — easy

(Tabelat e plota janë te `--verify`.)

| t | Madhësia e torsos | Gjerësia |
|---|---|---|
| 0 | 1357 | 16 |
| 331 | 1026 | 15 |
| 455 | 902 | 14 |
| 683 | 674 | 13 |
| 856 | 501 | 11 |
| 941 | 416 | 8 |
| 998 | 359 | 6 |
| 1056 | 301 | 3 |
| 1105 | 252 | 1 |
| 1356 | 1 | 0 |

Gjerësia e gjithë grafit ra nga 23 (`mindeg`) në **16**.

### 8.6 Fronta përfundimtare — medium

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
| 1273 | 126 | 61 |
| 1356 | 43 | 8 |

Këtu kompromisi është i qartë: gjysma e grafit (torso me 703 kulme) ka gjerësi 154, kurse i gjithë grafi ka 242. `mindeg` jep 284 për të gjithë grafin dhe kurbë të sheshtë deri afër fundit.

### 8.7 Fronta përfundimtare — hard

| t | Madhësia e torsos | Gjerësia |
|---|---|---|
| 0 | 2426 | 499 |
| 50 | 2376 | 449 |
| 100 | 2326 | 399 |
| 232 | 2194 | 333 |
| 380 | 2046 | 276 |
| 544 | 1882 | 230 |
| 730 | 1696 | 186 |
| 1105 | 1321 | 148 |
| 1610 | 816 | 99 |
| 2101 | 325 | 49 |
| 2303 | 123 | 17 |

Krahasuar me versionin e parë (torso me 1487 kulme kishte gjerësi 489), fronta është shumë më e mirë. Duke nxjerrë vetëm 100 kulme, gjerësia bie nga 499 në 399. Me 730 kulme jashtë torsos, bie në 186.

## 9. Diskutimi

**Ndërtimi ka rëndësi të madhe.** `random` dhe `degree` janë shumë larg. `mindeg` është i mirë për gjerësinë e gjithë grafit, por jep kurbë të sheshtë. `frontier` jep kurbë që bie gradualisht. Në medium, kalimi nga `mindeg` te `frontier` e përmirëson score-in nga −1,597,714 në −1,700,561. Në hard e rrit pjesën mbi pikën e lirë (0, 501) nga ≈ 124 000 në ≈ 232 000.

**Shpejtësia e vlerësimit e ndryshoi fituesin te hard.** Me vlerësimin nga e para, një lëvizje e vogël në hard kushtonte 40 ms, dhe SA bënte vetëm disa qindra iteracione. Me vlerësimin inkremental (3.1) kushton 2 ms, pra 17 herë më pak. Në 60 s, SA + insert bën ≈ 24 500 iteracione dhe arrin −5.36 milion, kurse SA + rebuild, me ≈ 175 iteracione, mbetet te −4.95 milion. Kjo është pjesa më e madhe e përmirësimit krahasuar me versionin e parë (−4,962,898).

**Lëvizja e bottleneck-ut pa kufi është vendimtare te hard.** Gjerësia e torsos përcaktohet nga një kulm i vetëm. Kur ai çohet **kudo** para pragut, e jo vetëm 50 pozita, kërkimi mund ta nxjerrë nga torso një kulm të bërthamës së dendur dhe ta zëvendësojë me kulme periferike. Kështu u arrit torso me 2 326 kulme dhe gjerësi rreth 400, kurse më parë gjerësia mbetej 489–499 për çdo torso mbi 1 487 kulme (seksioni 8.7).

**Cila fqinjësi fiton varet nga instanca:**

- **Medium:** fiton `rebuild`. Struktura e medium kërkon ndryshime të mëdha të rajonit, që i bën ruin & recreate, kurse lëvizjet e vogla nuk e përmirësojnë frontën e GRASP-it.
- **Easy:** metodat janë shumë afër njëra-tjetrës. Neuro-evolucioni + SA ka mesataren më të mirë.
- **Hard:** fitojnë lëvizjet e vogla me vlerësim inkremental.

**Neuro-evolucioni** ndihmon te easy (mesatarja më e mirë, −1,823,329), por te hard është pak më i dobët se SA + insert. Gjysmën e kohës e harxhon për rrjetin, dhe çdo vlerësim i rrjetit kërkon një vlerësim të plotë (40 ms), kurse SA përdor vlerësimin inkremental (2 ms). Vlera e tij kryesore është që kërkon në një hapësirë tjetër: ndryshon peshat dhe kështu i rirendit shumë kulme njëherësh. Kjo e bën të dobishëm si burim diversiteti te ekzekutimet e gjata (`--long`), ku alternohet me metodat e tjera.

**SA kundrejt HC.** Diferenca është e vogël. Me `insert` te hard, SA është pak më i mirë (−5,364,945 kundrejt −5,355,243). T₀ është i ulët, sepse llogaritet nga lëvizjet që nuk e kalojnë kufirin, prandaj SA sillet afër HC-së dhe vetëm pak herë pranon lëvizje më të këqija.

**Hard ka strukturë bërthamë–periferi.** 1200 kulme formojnë një bërthamë të dendur (dendësia 0.35, shkallët 250–540), dhe 1226 kulme formojnë komponente të rralla periferike, të lidhura me bërthamën në pak pika. Çdo torso që përmban shumë kulme të bërthamës bëhet pothuajse klikë. Prandaj pika (0, 499) mbetet e njëjtë, dhe fitimi vjen nga torsot ku një pjesë e bërthamës del jashtë.

**Arkivi ndihmon shumë.** Bashkimi i arkivave të të gjitha ekzekutimeve është gjithmonë më i mirë se çdo ekzekutim i vetëm, sepse pikat e ndryshme të frontës vijnë nga permutacione të ndryshme.

## 10. Kufizimet dhe hapat e ardhshëm

- Python-i e kufizon shpejtësinë. Edhe me vlerësimin inkremental, një implementim në C++ do të ishte 50–100 herë më i shpejtë. Ekipet e para në leaderboard kanë përdorur kohë llogaritjeje shumë më të gjatë.
- Kërkimi optimizon kurbën e një permutacioni, kurse dorëzimi është bashkësi permutacionesh. Një qasje me shumë objektiva (p.sh. kërkim i veçantë për çdo pikë të frontës) do ta shfrytëzonte më mirë limitin e 20 vektorëve.
- Neuro-evolucioni përdor vlerësimin e plotë. Rrjeti mund të vlerësohej edhe inkrementalisht, duke rillogaritur vetëm pjesën e permutacionit që ndryshon.
- Rezultatet e `--long` mund të përmirësohen duke e lënë programin të punojë më gjatë, p.sh. 6–12 orë në Kaggle me 4 bërthama.

## Referenca

- ESA Advanced Concepts Team, *SpOC-3: Torso Decompositions*, https://optimise.esa.int/challenge/spoc-3-torso-decompositions/About dhe https://github.com/esa/SpOC3
- D. J. Rose, R. E. Tarjan, G. S. Lueker, *Algorithmic aspects of vertex elimination on graphs*, SIAM J. Computing 5(2), 1976.
- T. A. Feo, M. G. C. Resende, *Greedy Randomized Adaptive Search Procedures*, Journal of Global Optimization 6, 1995.
- S. Kirkpatrick, C. D. Gelatt, M. P. Vecchi, *Optimization by Simulated Annealing*, Science 220, 1983.
- G. Schrimpf, J. Schneider, H. Stamm-Wilbrandt, G. Dueck, *Record Breaking Optimization Results Using the Ruin and Recreate Principle*, Journal of Computational Physics 159, 2000.
- ESA Advanced Concepts Team, leaderboard dhe kodi i vlerësimit (`graph_torso_udp`), https://optimise.esa.int/challenge/spoc-3-torso-decompositions/About
- E. Zitzler, L. Thiele, *Multiobjective Optimization Using Evolutionary Algorithms — A Comparative Case Study* (hypervolume), PPSN V, 1998.
- S. Russell, P. Norvig, *Artificial Intelligence: A Modern Approach*, kap. 4 (Local Search).
