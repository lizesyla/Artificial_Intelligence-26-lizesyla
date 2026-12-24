# MiniMax dhe Alpha-Beta Pruning në shah

[← Detyra 3](../README.md)

**Lënda:** Inteligjenca Artificiale — Detyra 3 (Teoria e Lojërave)
**Skedarët:**

| Skedari | Përmbajtja |
|---|---|
| `minimax_chess.py` | tabela e shahut dhe gjeneruesi i lëvizjeve ligjore, funksioni i vlerësimit, MiniMax, Alpha-Beta dhe Alpha-Beta me renditje të lëvizjeve, eksperimenti, 40 teste |
| `ui_minimax_chess.py` | vizualizimi i kërkimit hap pas hapi me tkinter |
| `results/results.md` | tabelat e plota të eksperimentit (të dyja palët, thellësitë 1–5) |
| `results/runs.csv` | të njëjtat rezultate në CSV |
| `results/nodes.png`, `results/time.png` | grafikët e nyjeve dhe të kohës sipas thellësisë |
| `results/experiment_output.txt` | dalja e plotë e programit gjatë eksperimentit |

**Kërkesa e detyrës:** të implementohet algoritmi MiniMax me Alpha-Beta Pruning për shahun, të analizohet pozicioni i dhënë për të dyja palët, të gjendet lëvizja më e mirë dhe të krahasohen algoritmet në thellësi të ndryshme të kërkimit.

## Si ekzekutohet

```
cd detyra3/minimax_chess
python minimax_chess.py --test                          # 40 teste (perft, mati, vlerësimi, MiniMax = Alpha-Beta)
python minimax_chess.py --side w --depth 4              # i Bardhi në lëvizje, të tre algoritmet
python minimax_chess.py --side b --depth 4 --algo minimax
python minimax_chess.py --side b --depth 6 --algo ordered
python minimax_chess.py --side w --eval                 # ndarja e funksionit të vlerësimit
python minimax_chess.py --experiment --save             # tabelat dhe grafikët e seksionit 6
python minimax_chess.py --fen "<FEN>" --depth 3         # çdo pozicion tjetër
python ui_minimax_chess.py                              # vizualizimi
python ui_minimax_chess.py --selftest                   # vizualizimi = kërkimi i programit kryesor
```

Programi nuk kërkon asnjë paketë të jashtme. `matplotlib` përdoret vetëm për grafikët e eksperimentit; nëse mungon, tabelat ruhen njësoj.

## 1. Pozicioni

FEN: `8/5pk1/6p1/3q4/3P4/5Q2/5PK1/8 w - - 0 1`

```
8  . . . . . . . .
7  . . . . . p k .        I Bardhi: Mbreti g2, Mbretëresha f3, ushtarët d4, f2
6  . . . . . . p .        I Ziu:    Mbreti g7, Mbretëresha d5, ushtarët f7, g6
5  . . . q . . . .
4  . . . P . . . .
3  . . . . . Q . .
2  . . . . . P K .
1  . . . . . . . .
   a b c d e f g h
```

Materiali është i barabartë: secila palë ka mbretëreshë dhe dy ushtarë. Pozicioni analizohet dy herë, njëherë me të Bardhin në lëvizje (`w`) dhe njëherë me të Ziun (`b`).

**Vëzhgimi kryesor: mbretëresha e bardhë është e lidhur (*pinned*).** Mbretëresha e zezë në d5, mbretëresha e bardhë në f3 dhe mbreti i bardhë në g2 janë në të njëjtën diagonale (d5–e4–f3–g2). Mbretëresha e bardhë mund të lëvizë vetëm përgjatë kësaj diagonaleje, prandaj i Bardhi ka vetëm **8 lëvizje ligjore**, kurse i Ziu ka **28**. Mbretëresha e zezë në d5 nuk mbrohet nga asnjë figurë. Kjo e bën pozicionin shumë të ndryshëm sipas asaj se kush lëviz i pari:

- **I Bardhi në lëvizje:** `1. Qxd5` merr mbretëreshën e zezë pa kompensim, dhe i Bardhi fiton.
- **I Ziu në lëvizje:** `1... Qxf3+ 2. Kxf3` i shkëmben mbretëreshat dhe lojën e çon në një fundlojë me ushtarë. `1... Qxd4` fiton një ushtar dhe e zgjidh lidhjen, sepse mbretëresha largohet nga diagonalja.

## 2. Implementimi i lojës

Gjeneruesi i lëvizjeve është shkruar nga e para, pa biblioteka shahu.

| Elementi | Zgjedhja |
|---|---|
| **Tabela** | listë me 64 katrorë (a1 = 0, h8 = 63); figurat e bardha me shkronja të mëdha `PNBRQK`, të zezat me të vogla, katrori bosh `.` |
| **Lëvizja** | treshja `(nga, në, promovimi)` |
| **Sulmet** | tabela të parallogaritura për kalin, mbretin, ushtarët dhe rrezet ortogonale/diagonale për çdo katror |
| **Lëvizjet ligjore** | gjenerohen lëvizjet pseudo-ligjore, pastaj secila bëhet dhe hidhet poshtë nëse mbreti i palës që lëvizi mbetet në shah |
| **Rregullat** | të gjitha: rokada (me kontrollin e katrorëve të sulmuar), en passant, promovimi në 4 figura, mati dhe pati |
| **Bërja/zhbërja** | `make()` e ruan gjendjen e mëparshme në një stivë dhe `unmake()` e kthen, kështu që kërkimi punon mbi një tabelë të vetme pa e kopjuar |
| **Notacioni** | SAN standard (`Qxd5`, `Qxf3+`, `Ra8#`), me dallim kur dy figura të njëjta shkojnë në të njëjtin katror |

**Verifikimi me perft.** Perft numëron të gjitha pozicionet ligjore deri në një thellësi të caktuar. Është testi standard i saktësisë së një gjeneruesi lëvizjesh, sepse një gabim i vetëm (p.sh. en passant që lë mbretin në shah) e ndryshon numrin. Programi përputhet me vlerat e njohura:

| Pozicioni | Thellësitë | Vlerat |
|---|---|---|
| Pozicioni fillestar i shahut | 1–3 | 20, 400, 8 902 |
| "Kiwipete" (rokada, en passant, lidhje) | 1–2 | 48, 2 039 |
| Pozicioni 3 (en passant me lidhje horizontale) | 1–4 | 14, 191, 2 812, 43 238 |
| Pozicioni 4 (promovime dhe rokada) | 1–3 | 6, 264, 9 467 |
| Pozicioni i detyrës, i Bardhi në lëvizje | 1–3 | 8, 205, 4 333 |
| Pozicioni i detyrës, i Ziu në lëvizje | 1–3 | 28, 479, 12 212 |

Vlerat e dy rreshtave të fundit u kontrolluan edhe me bibliotekën `python-chess`. Gjithashtu u luajtën 600 lojëra të rastësishme, ku pas çdo lëvizjeje bashkësia e lëvizjeve ligjore (në SAN) ishte e njëjtë me atë të `python-chess`.

## 3. Funksioni i vlerësimit

Funksioni `evaluate()` jep një numër në **centipawn** (100 = një ushtar), gjithmonë nga këndvështrimi i të Bardhit: vlerë pozitive do të thotë se i Bardhi është më mirë, negative se i Ziu është më mirë. I Bardhi është lojtari **MAX**, i Ziu lojtari **MIN**.

V(p) = Materiali + Pozicioni + Siguria e mbretit + Struktura e ushtarëve + Lëvizshmëria

| Komponenti | Si llogaritet |
|---|---|
| **Materiali** | P = 100, N = 320, B = 330, R = 500, Q = 900 |
| **Pozicioni i figurave** | tabela *piece-square* për çdo figurë (të bazuara te *Simplified Evaluation Function* e T. Michniewski-t). Për ushtarët dhe mbretin ka dy tabela, një për meslojën dhe një për fundlojën, të përziera sipas fazës së lojës (shih më poshtë) |
| **Siguria e mbretit** | llogaritet vetëm kur kundërshtari ka mbretëreshë: +15 për çdo ushtar mbrojtës direkt para mbretit dhe +8 dy rreshta para tij (tre kolonat rreth mbretit); −20 nëse nuk ka asnjë ushtar mbrojtës; −8 për çdo katror pranë mbretit të sulmuar nga kundërshtari; −4·(7 − d) për afërsinë e mbretëreshës kundërshtare, ku d është distanca në lëvizje mbreti |
| **Struktura e ushtarëve** | bonus për ushtarin e kaluar (*passed pawn*), që rritet sa më afër promovimit të jetë (10 … 100); −15 për ushtarë të dyfishuar, −12 për ushtar të izoluar |
| **Lëvizshmëria** | numri i katrorëve ku mund të shkojë figura: ×2 për mbretëreshën dhe torrën, ×3 për oficerin, ×4 për kalin |
| **Mati / pati** | mati vlerësohet ±(100 000 − ply), që mati më i shpejtë të ketë vlerë më të madhe; pati vlerësohet 0 |

**Faza e lojës.** Faza = N + B + 2R + 4Q (maksimumi 24, në fillim të lojës). Këtu janë vetëm dy mbretëresha, pra faza = 8/24 ≈ 0.33. Tabelat e fundlojës kanë peshë 2/3: mbreti shpërblehet kur shkon drejt qendrës dhe ushtarët kur përparojnë. Meqë mbretëreshat janë ende në tabelë, rreziku për mbretin mbetet i lartë, prandaj termi i sigurisë së mbretit llogaritet veçmas dhe nuk zbehet me fazën.

**Vlerësimi statik i pozicionit fillestar** (`python minimax_chess.py --eval`):

| Komponenti | Vlera (cp) |
|---|---:|
| Materiali | 0 |
| Pozicioni | +15 |
| Siguria e mbretit | −31 |
| Struktura e ushtarëve | +1 |
| Lëvizshmëria | −6 |
| **Gjithsej** | **−21** |

Pozicioni statikisht është pothuajse i barabartë, me një avantazh të vogël për të Ziun. Mbreti i zi ka ushtarin g6 para vetes, kurse mbreti i bardhë nuk ka asnjë ushtar para tij (f2 është anash), dhe mbretëresha e zezë e lidh mbretëreshën e bardhë. Vlerësimi statik nuk e "sheh" se mbretëresha e zezë mund të merret. Këtë e zbulon vetëm kërkimi.

## 4. Algoritmet

### 4.1 MiniMax

MiniMax e shqyrton pemën e lojës deri në thellësinë d (në gjysmëlëvizje, *ply*). Në gjethe përdoret funksioni i vlerësimit. Në nyjet ku lëviz i Bardhi merret maksimumi i vlerave të fëmijëve, dhe ku lëviz i Ziu merret minimumi:

```
minimax(pozicioni, d):
    nëse pozicioni nuk ka lëvizje ligjore: kthe mat ose pat
    nëse d == 0: kthe evaluate(pozicioni)
    nëse lëviz MAX: kthe max mbi lëvizjet m të minimax(pozicioni + m, d − 1)
    nëse lëviz MIN: kthe min mbi lëvizjet m të minimax(pozicioni + m, d − 1)
```

MiniMax i viziton **të gjitha** nyjet e pemës, pra afërsisht b^d nyje, ku b është faktori i degëzimit (në këtë pozicion b ≈ 20–25).

### 4.2 Alpha-Beta Pruning

Alpha-Beta kthen **të njëjtën vlerë** si MiniMax, por nuk i shqyrton degët që nuk mund ta ndryshojnë rezultatin. Mban dy kufij:

- **α**: vlera më e mirë që MAX (i Bardhi) e ka të garantuar deri tani në rrugën nga rrënja;
- **β**: vlera më e mirë që MIN (i Ziu) e ka të garantuar.

```
alphabeta(pozicioni, d, α, β):
    nëse pozicioni nuk ka lëvizje ligjore: kthe mat ose pat
    nëse d == 0: kthe evaluate(pozicioni)
    nëse lëviz MAX:
        për çdo lëvizje m:
            v = max(v, alphabeta(pozicioni + m, d − 1, α, β))
            α = max(α, v)
            nëse α ≥ β: ndalo (prerje β)        # MIN nuk do ta lejojë këtë degë
    nëse lëviz MIN:
        për çdo lëvizje m:
            v = min(v, alphabeta(pozicioni + m, d − 1, α, β))
            β = min(β, v)
            nëse α ≥ β: ndalo (prerje α)        # MAX ka diçka më të mirë diku tjetër
    kthe v
```

Thirrja e parë bëhet me α = −∞, β = +∞. Kur α ≥ β, kundërshtari ka tashmë një alternativë më të mirë në një nivel më lart, prandaj ky pozicion nuk do të arrihet kurrë në lojë optimale, dhe lëvizjet e mbetura nuk ka nevojë të shqyrtohen.

### 4.3 Alpha-Beta me renditje të lëvizjeve

Sa prerje bën Alpha-Beta varet nga renditja e lëvizjeve: nëse lëvizja më e mirë shqyrtohet e para, kufijtë α dhe β ngushtohen menjëherë. Programi ka edhe një variant të tretë që i rendit lëvizjet para kërkimit:

1. lëvizjet që japin **shah**;
2. **kapjet**, sipas MVV-LVA (*Most Valuable Victim – Least Valuable Attacker*): së pari kapet figura më e vlefshme me figurën më pak të vlefshme;
3. **promovimet**;
4. lëvizjet e tjera, në renditjen e gjeneruesit.

Në fundlojat me mbretëresha, shahet dhe kapjet janë zakonisht lëvizjet më të forta, prandaj kjo renditje e thjeshtë afrohet shumë me renditjen ideale.

**Krahasimi i drejtë.** MiniMax dhe Alpha-Beta i thjeshtë i shqyrtojnë lëvizjet në të njëjtën renditje, dhe të dy zgjedhin lëvizjen e parë që e përmirëson strikt vlerën (`>` / `<`). Prandaj nuk japin vetëm të njëjtën vlerë, por edhe të njëjtën lëvizje dhe të njëjtin variacion kryesor. Kjo kontrollohet në teste.

**Si numërohen nyjet.** Çdo thirrje e funksionit të kërkimit numërohet si një nyje, përfshirë rrënjën dhe gjethet. Koha matet me `time.perf_counter()` për të gjithë kërkimin, pa printimin.

**Variacioni kryesor (PV)** është vargu i lëvizjeve që të dyja palët do të luanin sipas kërkimit. Ndërtohet nga lëvizja më e mirë e çdo nyjeje, e bashkuar me PV-në e fëmijës së saj.

### 4.4 Vizualizimi

`ui_minimax_chess.py` e shfaq kërkimin hap pas hapi. Mund të zgjidhet pala në lëvizje, thellësia (1–6) dhe algoritmi. Dritarja tregon:

- **tabelën** me pozicionin e nyjes që po shqyrtohet, ku lëvizja e fundit e rrugës shënohet me të verdhë dhe mbreti në shah me të kuqe;
- **rrugën aktuale** nga rrënja deri te nyja, me palën në lëvizje (MAX/MIN) dhe vlerat α dhe β në çdo nivel;
- **lëvizjet e rrënjës** me vlerat e tyre. Te Alpha-Beta, vlera "≤ v" ose "≥ v" (me gri) tregon se për atë lëvizje mjaftoi një kufi dhe vlera e saktë nuk u llogarit;
- **ditarin** me hyrjet në nyje, vlerësimet e gjetheve dhe prerjet;
- **krahasimin** e të tre algoritmeve në thellësinë e zgjedhur (nyjet, koha, lëvizja, vlera);
- pas përfundimit, **variacionin kryesor**, që luhet lëvizje pas lëvizjeje në tabelë.

Kërkimi hap pas hapi (`SteppingSearch`) është një version gjenerator i `minimax()` dhe `alphabeta()`, me të njëjtën renditje lëvizjesh dhe të njëjtat krahasime. `python ui_minimax_chess.py --selftest` verifikon në 22 raste (të dyja palët, thellësitë 1–4, të tre algoritmet) që jep të njëjtën vlerë, të njëjtin variacion kryesor dhe të njëjtin numër nyjesh, gjethesh dhe prerjesh si programi kryesor.

## 5. Rezultatet për të dyja palët

Matjet janë bërë në kompjuterin tim (AMD Ryzen 5 5500H, Python 3.10, Linux). Vlerësimi jepet në pjesë ushtari nga këndvështrimi i të Bardhit (+9.82 = i Bardhi ka afërsisht një mbretëreshë më shumë).

### 5.1 I Bardhi në lëvizje

| Thellësia | Lëvizja më e mirë | Vlerësimi | Variacioni kryesor |
|---|---|---:|---|
| 1 | **Qxd5** | +9.68 | 1. Qxd5 |
| 2 | **Qxd5** | +9.56 | 1. Qxd5 f5 |
| 3 | **Qxd5** | +9.95 | 1. Qxd5 f6 2. Kf3 |
| 4 | **Qxd5** | +9.82 | 1. Qxd5 f5 2. Kf3 Kf6 |
| 5 | **Qxd5** | +10.94 | 1. Qxd5 Kf8 2. Qf3 f5 3. Qxf5+ |
| 6* | **Qxd5** | +10.01 | 1. Qxd5 f5 2. Kf3 Kf6 3. Qe5+ Kf7 |

\* Thellësia 6 vetëm me Alpha-Beta + renditje (`--depth 6 --algo ordered`).

**Lëvizja më e mirë: 1. Qxd5.** Gjendet që në thellësinë 1 dhe nuk ndryshon në asnjë thellësi. I Bardhi merr mbretëreshën e pambrojtur dhe mbetet me mbretëreshë kundër dy ushtarëve, një pozicion i fituar. Variacionet në thellësitë 3, 4 dhe 6 tregojnë se i Bardhi e afron mbretin (Kf3). Në thellësinë 5 variacioni përfundon me `3. Qxf5+`, por ky nuk është fitim i vërtetë i një ushtari: i Ziu e merr mbretëreshën me `3... gxf5`, dhe kërkimi ndalon para se ta shohë këtë përgjigje. Prandaj vlera +10.94 është e mbivlerësuar nga efekti i horizontit (shih seksionin 5.2).

### 5.2 I Ziu në lëvizje

| Thellësia | Lëvizja më e mirë | Vlerësimi | Variacioni kryesor |
|---|---|---:|---|
| 1 | Qxf3+ | −10.01 | 1... Qxf3+ |
| 2 | **Qxd4** | −0.17 | 1... Qxd4 2. Qxf7+ |
| 3 | **Qxd4** | −2.66 | 1... Qxd4 2. Kh2 Qxf2+ |
| 4 | **Qxd4** | −0.88 | 1... Qxd4 2. Kg1 Qa1+ 3. Qd1 |
| 5 | **Qxd4** | −2.62 | 1... Qxd4 2. Qc6 Qd2 3. Kf3 Qxf2+ |
| 6* | **Qxd4** | −1.01 | 1... Qxd4 2. Kg1 Qd2 3. Kh2 Qd6+ 4. Kg1 |

\* Thellësia 6 vetëm me Alpha-Beta + renditje.

**Lëvizja më e mirë: 1... Qxd4.** I Ziu merr ushtarin d4 dhe del nga diagonalja, kështu që lidhja e mbretëreshës së bardhë zgjidhet. I Ziu mbetet një ushtar më shumë (≈ −1 deri −2.6, sipas thellësisë).

**Efekti i horizontit në thellësinë 1.** Në thellësi 1 programi zgjedh `1... Qxf3+` dhe e vlerëson −10.01, sikur i Ziu të fitonte një mbretëreshë. Në thellësi 1 kërkimi ndalon menjëherë pas kapjes dhe nuk e sheh se i Bardhi rimerr me `2. Kxf3`. Që nga thellësia 2 kërkimi e sheh rimarrjen, Qxf3+ bëhet thjesht shkëmbim mbretëreshash (≈ 0), dhe programi kalon te Qxd4. Ky është shembull klasik i **efektit të horizontit**: vlerësimi i një pozicioni në mes të një shkëmbimi nuk është i besueshëm.

**Luhatja tek/çift.** Vlera ndryshon sipas thellësisë: −0.17 (d = 2), −2.66 (d = 3), −0.88 (d = 4), −2.62 (d = 5), −1.01 (d = 6). Në thellësitë tek lëvizjen e fundit e bën i Ziu dhe zakonisht është një kapje (`Qxf2+`), por kërkimi ndalon para se i Bardhi të përgjigjet. Kjo luhatje është e zakonshme për MiniMax me thellësi fikse pa *quiescence search* (shih seksionin 8). Lëvizja më e mirë megjithatë mbetet e njëjtë që nga thellësia 2.

## 6. Krahasimi i MiniMax dhe Alpha-Beta

### 6.1 Tabela e krahasimit (thellësitë 1–4)

**I Bardhi në lëvizje**

| Thellësia | Algoritmi | Nyjet e eksploruara | Koha (ms) | Lëvizja më e mirë |
|---|---|---:|---:|---|
| 1 | MiniMax | 9 | 0.7 | Qxd5 |
| 1 | Alpha-Beta | 9 | 0.6 | Qxd5 |
| 2 | MiniMax | 214 | 14.5 | Qxd5 |
| 2 | Alpha-Beta | 185 | 12.3 | Qxd5 |
| 3 | MiniMax | 4 547 | 352.5 | Qxd5 |
| 3 | Alpha-Beta | 914 | 65.2 | Qxd5 |
| 4 | MiniMax | 109 986 | 8 131.7 | Qxd5 |
| 4 | Alpha-Beta | 9 558 | 631.0 | Qxd5 |

**I Ziu në lëvizje**

| Thellësia | Algoritmi | Nyjet e eksploruara | Koha (ms) | Lëvizja më e mirë |
|---|---|---:|---:|---|
| 1 | MiniMax | 29 | 3.1 | Qxf3+ |
| 1 | Alpha-Beta | 29 | 4.2 | Qxf3+ |
| 2 | MiniMax | 508 | 54.9 | Qxd4 |
| 2 | Alpha-Beta | 145 | 12.0 | Qxd4 |
| 3 | MiniMax | 12 720 | 1 252.7 | Qxd4 |
| 3 | Alpha-Beta | 3 746 | 262.2 | Qxd4 |
| 4 | MiniMax | 289 748 | 32 788.1 | Qxd4 |
| 4 | Alpha-Beta | 14 296 | 2 173.0 | Qxd4 |

Në çdo rresht, MiniMax dhe Alpha-Beta kanë dhënë **të njëjtën vlerë, të njëjtën lëvizje dhe të njëjtin variacion kryesor**. Eksperimenti ndalon me gabim nëse vlerat ndryshojnë.

### 6.2 Përfitimi nga pruning dhe nga renditja e lëvizjeve

| Pala | Thellësia | MiniMax | Alpha-Beta | Ulja e nyjeve | AB + renditje | Ulja e nyjeve | Shpejtimi AB | Shpejtimi AB + renditje |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| I Bardhi | 1 | 9 | 9 | 0% | 9 | 0% | 1.2× | 1.1× |
| I Bardhi | 2 | 214 | 185 | 13.6% | 25 | 88.3% | 1.2× | 6.7× |
| I Bardhi | 3 | 4 547 | 914 | 79.9% | 126 | 97.2% | 5.4× | 40.5× |
| I Bardhi | 4 | 109 986 | 9 558 | **91.3%** | 384 | **99.7%** | **12.9×** | **335.6×** |
| I Ziu | 1 | 29 | 29 | 0% | 29 | 0% | 0.7× | 0.6× |
| I Ziu | 2 | 508 | 145 | 71.5% | 90 | 82.3% | 4.6× | 4.5× |
| I Ziu | 3 | 12 720 | 3 746 | 70.6% | 652 | 94.9% | 4.8× | 24.3× |
| I Ziu | 4 | 289 748 | 14 296 | **95.1%** | 1 650 | **99.4%** | **15.1×** | **72.6×** |

Me Alpha-Beta mund të shkohet edhe më thellë brenda të njëjtës kohë. Në thellësinë 5, Alpha-Beta viziton 68 734 nyje (i Bardhi) dhe 176 564 (i Ziu), dhe me renditje vetëm 4 680 dhe 24 661. MiniMax në thellësinë 5 do të kërkonte afërsisht 2.5 dhe 7 milionë nyje.

### 6.3 Grafikët

![Nyjet e eksploruara sipas thellësisë](results/nodes.png)

![Koha e ekzekutimit sipas thellësisë](results/time.png)

Boshti vertikal është logaritmik, prandaj rritja eksponenciale duket si vijë e drejtë. Pjerrësia e vijës është faktori efektiv i degëzimit.

## 7. Analiza

**1. Alpha-Beta ul numrin e nyjeve, dhe ulja rritet me thellësinë.** Në thellësinë 1 nuk ka asnjë prerje. Rrënja është e vetmja nyje e brendshme dhe β = +∞, prandaj duhet vlerësuar çdo lëvizje. Që nga thellësia 2 prerjet fillojnë. Në thellësinë 4, Alpha-Beta viziton 91–95% më pak nyje se MiniMax, dhe me renditje 99.4–99.7% më pak.

**2. Faktori efektiv i degëzimit.** Raporti N(d) / N(d − 1) tregon sa herë rritet pema me çdo gjysmëlëvizje:

| Pala | MiniMax | Alpha-Beta | AB + renditje |
|---|---|---|---|
| I Bardhi (d = 2, 3, 4) | 23.8, 21.2, 24.2 | 20.6, 4.9, 10.5 | 2.8, 5.0, 3.0 |
| I Ziu (d = 2, 3, 4) | 17.5, 25.0, 22.8 | 5.0, 25.8, 3.8 | 3.1, 7.2, 2.5 |

Për MiniMax faktori është konstant afërsisht b ≈ 20–25, pra kostoja është O(b^d). Teorikisht, Alpha-Beta me renditje perfekte viziton vetëm afërsisht b^⌈d/2⌉ + b^⌊d/2⌋ − 1 gjethe (Knuth dhe Moore, 1975), që i korrespondon një faktori efektiv √b ≈ 4.5–5. Me renditjen e thjeshtë (shahet dhe kapjet së pari) faktori mesatar del 2.5–7, pra afër rastit ideal. Alpha-Beta pa renditje është ndërmjet: prerjet varen nga radha e rastësishme në të cilën gjeneruesi i jep lëvizjet.

**3. Koha ndjek numrin e nyjeve.** Shpejtimi në kohë (12.9× dhe 15.1× për Alpha-Beta, 72–336× me renditje në thellësinë 4) është afërsisht sa ulja e nyjeve, sepse kosto e çdo nyjeje është pothuajse e njëjtë. Me renditje, kosto për nyje është pak më e madhe: për çdo lëvizje kontrollohet nëse jep shah. Prandaj në thellësitë 1–2, ku pemët janë të vogla, AB + renditje nuk është më i shpejtë (p.sh. i Ziu, d = 1: 5.6 ms kundër 3.1 ms). Në thellësitë e vogla edhe zhurma e matjes është e krahasueshme me kohën e kërkimit.

**4. Rezultati mbetet optimal.** Në të 24 ekzekutimet e thellësive 1–4 dhe në ato të thellësisë 5, të tre algoritmet japin të njëjtin vlerësim. MiniMax dhe Alpha-Beta i thjeshtë japin edhe të njëjtën lëvizje dhe PV. Alpha-Beta nuk është përafrim: ai heq vetëm degët që vërtetohet se nuk e ndikojnë vlerën e rrënjës.

**5. Ndikimi i thellësisë.** Për MiniMax, çdo gjysmëlëvizje shtesë e shumëzon kohën rreth 20 herë: thellësia 4 për të Ziun zgjat 33 s, kështu që thellësia 5 do të zgjaste rreth 12 minuta dhe thellësia 6 disa orë. Alpha-Beta me renditje e arrin thellësinë 6 për 0.46 s (i Bardhi, 9 159 nyje) dhe 3.2 s (i Ziu, 38 863 nyje). Me renditje të mirë, Alpha-Beta mund të kërkojë deri në dyfish më thellë se MiniMax në të njëjtën kohë, dhe thellësia është ajo që e përmirëson cilësinë e lojës. Shembulli më i qartë është lëvizja e të Ziut: në thellësinë 1 programi gabon (Qxf3+), dhe vetëm me thellësi më të madhe e gjen lëvizjen e saktë.

**6. Pse i Ziu kushton më shumë se i Bardhi.** I Bardhi ka vetëm 8 lëvizje në fillim, sepse mbretëresha e tij është e lidhur. Pas `1. Qxd5` i Ziu mbetet pa mbretëreshë, dhe pema mbetet e vogël. I Ziu ka 28 lëvizje në fillim, dhe pas `1... Qxd4` të dyja palët kanë ende mbretëreshat, prandaj pema degëzohet shumë më tepër.

## 8. Kufizimet

- **Pa *quiescence search*.** Kërkimi ndalon në thellësinë e dhënë edhe në mes të një shkëmbimi, prej nga vjen efekti i horizontit dhe luhatja tek/çift (seksioni 5.2). Një zgjatim që vazhdon vetëm me kapje dhe shahe në gjethe do t'i stabilizonte vlerat.
- **Pa përsëritje dhe rregullin e 50 lëvizjeve.** Për thellësi deri në 6 ply një përsëritje e trefishtë nuk mund të ndodhë brenda kërkimit, por në lojë të plotë do të duhej një tabelë *hash* e pozicioneve.
- **Pa *transposition table* dhe *iterative deepening*.** Të njëjtat pozicione, të arritura me renditje të ndryshme të lëvizjeve, vlerësohen disa herë. Këto janë përmirësimet e zakonshme pas Alpha-Beta, por detyra kërkon krahasimin e MiniMax dhe Alpha-Beta të pastër.
- **Funksioni i vlerësimit** përdor pesha të zgjedhura me dorë dhe jo të optimizuara. Ai e vlerëson mirë materialin dhe sigurinë e mbretit, por jo konceptet e fundlojës si "opozita" e mbretërve.
- **Python është i ngadaltë.** Një program në C do të ishte 50–100 herë më i shpejtë për nyje, por raportet mes algoritmeve (numri i nyjeve) do të ishin të njëjta.

## 9. Përfundimi

- **I Bardhi në lëvizje: 1. Qxd5**, i Bardhi fiton (≈ +10). **I Ziu në lëvizje: 1... Qxd4**, i Ziu fiton një ushtar (≈ −1 deri −2.6).
- **Alpha-Beta e ul numrin e nyjeve të eksploruara**: 91–95% në thellësinë 4, dhe 99.4–99.7% kur lëvizjet renditen.
- **Alpha-Beta e ruan rezultatin optimal**: vlera, lëvizja më e mirë dhe variacioni kryesor janë identike me ato të MiniMax-it në çdo thellësi.
- **Alpha-Beta e përmirëson efikasitetin**: në thellësinë 4 është 13–15 herë më i shpejtë, dhe me renditje 73–336 herë. Kjo lejon kërkim më të thellë në të njëjtën kohë, dhe kërkimi më i thellë jep vendime më të mira (efekti i horizontit në thellësinë 1 për të Ziun).

## Referenca

- S. Russell, P. Norvig, *Artificial Intelligence: A Modern Approach*, kap. 5 (Adversarial Search: MiniMax, Alpha-Beta, renditja e lëvizjeve, efekti i horizontit).
- D. E. Knuth, R. W. Moore, *An Analysis of Alpha-Beta Pruning*, Artificial Intelligence 6(4), 1975.
- C. E. Shannon, *Programming a Computer for Playing Chess*, Philosophical Magazine 41(314), 1950.
- T. Michniewski, *Simplified Evaluation Function* — Chess Programming Wiki.
- Perft dhe pozicionet e testimit: Chess Programming Wiki, *Perft Results*.
