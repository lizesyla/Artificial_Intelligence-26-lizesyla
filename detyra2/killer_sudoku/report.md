# Pjesa 3 — Killer Sudoku me Constraint Programming (CSP)

[← Detyra 2](../README.md)

**Lënda:** Inteligjenca Artificiale — Detyra 2
**Skedarët:**

| Skedari | Përmbajtja |
|---|---|
| `killer_sudoku.py` | modeli CSP, pesë zgjidhës (BT, FC, MRV, MAC, MAC+LCV), propagimi AC-3 dhe GAC për kafazet, gjeneratori i enigmave, 13 teste |
| `ui_killer_sudoku.py` | vizualizimi i zgjidhësve me tkinter |
| `puzzles/` | 12 enigma me zgjidhje unike, nga 3 për secilin nivel (easy, medium, hard, expert) |
| `results/` | rezultatet e ekzekutimeve reale dhe `runs.csv` |

**Kërkesa e detyrës:** të zgjidhet problemi Killer Sudoku ([sudoku.com/killer](https://sudoku.com/killer)) duke aplikuar Constraint Programming (CSP).

## Si ekzekutohet

```
cd detyra2/killer_sudoku
python killer_sudoku.py --test
python killer_sudoku.py puzzles/hard_1.txt                  # zgjidh me MAC (parazgjedhja)
python killer_sudoku.py puzzles/medium_3.txt --method fc
python killer_sudoku.py puzzles/expert_1.txt --all-methods  # krahason të pesë zgjidhësit
python killer_sudoku.py puzzles/expert_2.txt --count        # kontrollon nëse zgjidhja është unike
python killer_sudoku.py --generate hard --seed 4            # enigmë e re me zgjidhje unike
python killer_sudoku.py --experiment --save                 # tabelat e seksionit 7
python ui_killer_sudoku.py                                  # vizualizimi
python ui_killer_sudoku.py --selftest                       # vizualizimi = zgjidhësi i programit kryesor
```

**Formati i enigmës:** 9 rreshta me shkronjën e kafazit për çdo qelizë, pastaj një rresht `<kafazi> <shuma>` për secilin kafaz:

```
level: expert
AAA QJY BBX
VAA JJS SBB
...
A 24
B 22
...
```

## 1. Problemi

Killer Sudoku luhet në një rrjetë 9 × 9 **pa asnjë shifër të dhënë**. Rrjeta ndahet në **kafaze** (grupe qelizash të shënuara me vija), dhe çdo kafaz ka një shumë. Duhet të shkruhen shifrat 1–9 ashtu që:

1. çdo rresht, kolonë dhe kuti 3 × 3 të përmbajë secilën shifër saktësisht një herë (rregullat e Sudoku-së);
2. shifrat e çdo kafazi të japin shumën e tij;
3. asnjë shifër të mos përsëritet brenda kafazit.

Meqë çdo rresht ka shumën 45, shumat e të gjithë kafazeve japin gjithmonë 9 · 45 = 405. Programi e kontrollon këtë kur lexon enigmën.

## 2. Modeli CSP

| Elementi | Definicioni |
|---|---|
| **Variablat** | 81 qelizat X₁ … X₈₁ |
| **Domenet** | D(Xᵢ) = {1, …, 9}, të ruajtura si bitmask me 9 bite |
| **Kufizimet e Sudoku-së** | AllDifferent për 27 njësitë (9 rreshta, 9 kolona, 9 kuti), të shprehura si kufizime binare Xᵢ ≠ Xⱼ për çdo çift "fqinjësh". Çdo qelizë ka 20 fqinjë, gjithsej 810 kufizime binare. |
| **Kufizimet e kafazeve** | për çdo kafaz K me shumë s: AllDifferent(K) ∧ Σ_{i∈K} Xᵢ = s, si **një kufizim n-ar** |

**Kombinimet e kafazit.** Kufizimi i kafazit trajtohet përmes kombinimeve të vlefshme të shifrave. Për shembull, një kafaz me 3 qeliza dhe shumë 10 lejon vetëm {1,2,7}, {1,3,6}, {1,4,5} dhe {2,3,5}. Kafazi me shumë 3 dhe 2 qeliza ka vetëm {1,2}. Kombinimet llogariten një herë për çdo kafaz (testi `test_combinations`).

## 3. Propagimi i kufizimeve

### 3.1 AC-3 për kufizimet Xᵢ ≠ Xⱼ

Një arc Xᵢ → Xⱼ i kufizimit ≠ heq vlerë nga D(Xᵢ) vetëm kur D(Xⱼ) ka **një vlerë të vetme** v: atëherë v hiqet nga D(Xᵢ). AC-3 mban një radhë qelizash që u ndryshuan. Kur një qelizë mbetet me një vlerë, vlera hiqet nga 20 fqinjët, dhe fqinjët që ndryshojnë hyjnë në radhë.

### 3.2 GAC për kafazet

Për kufizimin n-ar të kafazit përdorim **Generalized Arc Consistency**: vlera v mbetet në D(Xᵢ) vetëm nëse ekziston një plotësim i gjithë kafazit që:

- e përdor v për Xᵢ;
- i merr vlerat e qelizave të tjera nga domenet e tyre;
- ka shifra të ndryshme;
- jep shumën e saktë.

Algoritmi, për çdo kombinim të vlefshëm C të kafazit:

1. Kufizo çdo domen në C. Nëse një domen mbetet bosh, ose nëse një shifër e C nuk mund të shkojë në asnjë qelizë, kombinimi hidhet.
2. Përndryshe numëro me DFS të gjitha caktimet një-me-një qeliza → shifrat e C (më së shumti 5! = 120 për kafazet tona) dhe shëno çdo vlerë që del në ndonjë caktim.

Rezultati ruhet në cache sipas domeneve të kafazit, sepse të njëjtat domene përsëriten shumë herë gjatë kërkimit. Testi `test_cage_gac_exact` e krahason me provimin e plotë në 300 kafaze me domene të rastësishme.

**Shembull:** kafazi {r1c1, r1c2} me shumë 3 i redukton të dyja qelizat në {1, 2} pa asnjë kërkim. Pastaj AC-3 i heq 1 dhe 2 nga të gjitha qelizat e tjera të rreshtit 1 dhe të kutisë së parë.

## 4. Zgjidhësit

Të pesë zgjidhësit janë **kërkim me backtracking** dhe janë **të plotë**: e gjejnë zgjidhjen, ose provojnë që nuk ekziston.

| Metoda | Renditja e variablave | Pas çdo caktimi |
|---|---|---|
| `bt` | e fiksuar (r1c1, r1c2, …) | vetëm kontrolli i konsistencës me qelizat e caktuara (fqinjët, kafazi me kufijtë e shumës) |
| `fc` | e fiksuar | **forward checking**: vlera hiqet nga domenet e fqinjëve dhe të kafazit; shifrat e kafazit kufizohen me shumën që mbetet |
| `mrv` | **MRV**: qeliza me domenin më të vogël; barazimet zgjidhen me *degree* (më shumë fqinjë të pacaktuar) | forward checking |
| `mac` | MRV + degree | **MAC** (*Maintaining Arc Consistency*): AC-3 për ≠ dhe GAC për kafazet, deri në pikën fikse |
| `mac_lcv` | MRV + degree | MAC, plus vlerat renditen me **LCV**: së pari vlera që heq më pak vlera nga domenet e fqinjëve |

Te `mac`, propagimi bëhet edhe para kërkimit (konsistenca fillestare). Nëse ndonjë domen mbetet bosh, enigma nuk ka zgjidhje, dhe kjo dihet pa asnjë caktim. Forward checking-u i kafazit te `fc` dhe `mrv` përdor kufijtë: për çdo vlerë d të një qelize të lirë, shuma që mbetet minus d duhet të arrihet me shifrat e lira më të vogla dhe më të mëdha.

Numri i **caktimeve** (nyjet e pemës së kërkimit) është masa kryesore e punës. Kërkimi ndalet pas një limiti caktimesh (parazgjedhja 2 000 000).

## 5. Gjeneratori i enigmave

Faqja sudoku.com i krijon enigmat dinamikisht dhe nuk i publikon si skedarë. Prandaj enigmat e testimit i gjeneron programi vetë, me të njëjtat rregulla:

1. Ndërtohet një rrjetë e plotë Sudoku e rastësishme (backtracking me MRV dhe renditje të rastësishme të vlerave).
2. Rrjeta ndahet në kafaze të lidhura. Çdo kafaz rritet nga një qelizë e rastësishme drejt fqinjëve majtas, djathtas, lart ose poshtë, pa përsëritur shifër, deri në madhësinë e zgjedhur për nivelin.
3. Shuma e çdo kafazi merret nga rrjeta.
4. **Zgjidhja duhet të jetë unike:** zgjidhësi MAC kërkon deri në dy zgjidhje. Nëse gjen më shumë se një, ndarja në kafaze hidhet dhe provohet një tjetër.

| Niveli | Madhësitë e kafazeve | Kafaze në enigmat tona |
|---|---|---|
| easy | 1–3 | 40–41 |
| medium | 2–4 | 31–35 |
| hard | 2–5 | 28–32 |
| expert | 3–6 (në praktikë deri 5) | 22–27 |

Sa më të mëdhenj kafazet, aq më pak informacion jep secila shumë, dhe aq më e vështirë bëhet enigma. Te `expert` gjeneratori duhet të provojë shumë ndarje para se të gjejë një me zgjidhje unike (≈ 1 minutë për enigmë).

## 6. Metodologjia e testimit

`python killer_sudoku.py --test` ekzekuton 13 teste:

- **Modeli:** kombinimet e kafazeve (p.sh. shuma 10 në 3 qeliza); çdo qelizë ka 20 fqinjë; shkrim dhe lexim i enigmës pa humbje; gabimet në hyrje (rrjetë e shkurtër, shumë e pamundur ose që nuk jep 405); kontrolli i zgjidhjes.
- **Propagimi:** GAC i kafazit = provimi i plotë (300 raste); propagimi nuk e heq kurrë vlerën e zgjidhjes së vërtetë.
- **Zgjidhësit:** të pesë zgjidhësit gjejnë të njëjtën zgjidhje unike; në enigma me kafaze të vegjël të gjithë japin rrjetë të vlefshme; MAC e kontrollon unicitetin; enigma e ndryshuar (shuma e një kafazi me një qelizë ndryshon) jep NO_SOLUTION ose një zgjidhje të vlefshme, kurrë diçka të gabuar; limiti raportohet; gjeneratori jep enigma të vlefshme për çdo nivel.

## 7. Rezultatet

Komanda: `python killer_sudoku.py --experiment --save`. Të pesë metodat janë ekzekutuar në 12 enigmat e `puzzles/`, me limit 200 000 caktime. Rezultatet e plota janë te `results/experiment_*.txt`, dhe çdo zgjidhje ka kaluar kontrollin e pavarur.

### 7.1 Caktime (nyje) për çdo enigmë

| Enigma | Kafaze | bt | fc | mrv | mac | mac_lcv |
|---|---|---|---|---|---|---|
| easy_1 | 41 | 96 749 | 4 065 | 146 | **0** | **0** |
| easy_2 | 41 | 24 797 | 5 076 | 219 | **7** | 8 |
| easy_3 | 40 | 14 020 | 751 | 113 | **2** | 5 |
| medium_1 | 35 | > 200 000 | 60 364 | 1 491 | **10** | 28 |
| medium_2 | 34 | 16 631 | 3 580 | 625 | 7 | **4** |
| medium_3 | 31 | > 200 000 | 55 293 | 37 910 | 225 | **29** |
| hard_1 | 32 | > 200 000 | 128 698 | 3 044 | **24** | 27 |
| hard_2 | 28 | > 200 000 | 173 540 | > 200 000 | 153 | **92** |
| hard_3 | 29 | > 200 000 | 117 222 | 19 650 | **12** | 173 |
| expert_1 | 27 | > 200 000 | > 200 000 | > 200 000 | 3 004 | **333** |
| expert_2 | 22 | > 200 000 | > 200 000 | > 200 000 | 25 214 | **25 157** |
| expert_3 | 24 | > 200 000 | > 200 000 | > 200 000 | 453 | **444** |

### 7.2 Mesataret sipas nivelit

| Niveli | bt | fc | mrv | **mac** | mac_lcv |
|---|---|---|---|---|---|
| easy | 3/3, 45 189 nyje | 3/3, 3 297 | 3/3, 159 | **3/3, 3 nyje, 0.003 s** | 3/3, 4 |
| medium | 1/3 | 3/3, 39 746 | 3/3, 13 342 | **3/3, 81 nyje, 0.01 s** | 3/3, 20 |
| hard | 0/3 | 3/3, 139 820 | 2/3 | **3/3, 63 nyje, 0.02 s** | 3/3, 97 |
| expert | 0/3 | 0/3 | 0/3 | **3/3, 9 557 nyje, 1.0 s** | 3/3, 8 645 |

(x/3 = enigma të zgjidhura brenda limitit.)

### 7.3 Vetëm propagimi, pa kërkim

Sa qeliza fikson vetëm konsistenca fillestare (AC-3 + GAC i kafazeve), para caktimit të parë:

| Enigma | Qeliza të fiksuara | Vlera të mbetura (nga 729) |
|---|---|---|
| easy_1 | **81 / 81** (zgjidhet pa kërkim) | 81 |
| easy_2, easy_3 | 16 | 240–252 |
| medium_1–3 | 4–13 | 356–518 |
| hard_1–3 | 4–13 | 356–538 |
| expert_1–3 | 3–8 | 495–597 |

### 7.4 Vizualizimi

`ui_killer_sudoku.py` e tregon kërkimin hap pas hapi në rrjetë. Kafazet vizatohen me vija të ndërprera dhe me shumën në këndin e sipërm majtas. Shifrat e vendosura nga kërkimi janë blu, kurse ato të fiksuara nga propagimi janë gri. Qeliza që po caktohet është e verdhë, dhe vlera që sapo dështoi ka kornizë të kuqe. Me opsionin **Show candidates**, çdo qelizë e hapur tregon domenin e saj me shifra të vogla. Kështu shihet si MAC i redukton domenet pas çdo caktimi, dhe sa vlera i mbeten enigmës para kërkimit. Enigma zgjidhet nga `puzzles/`, nga një skedar ose gjenerohet e re. Butoni **Compare methods** e zgjidh me të pesë metodat.

Vizualizimi përdor të njëjtat funksione si `Solver`: zgjedhjen e variablës, renditjen e vlerave, forward checking dhe propagimin. `python ui_killer_sudoku.py --selftest` e krahason me `solve()` në 14 enigma × 5 metoda: statusi, rrjeta, caktimet dhe backtrack-et dalin të njëjta.

## 8. Diskutimi

**Çdo shtresë propagimi ul numrin e nyjeve me një rend madhësie.**

- **bt:** pa domene, zbulon gabimin vetëm kur arrin te qeliza problematike, dhe nuk e zgjidh asnjë enigmë hard.
- **fc:** forward checking i zbulon konfliktet një hap më herët dhe zgjidh të gjitha enigmat deri në hard.
- **mac:** MAC i zgjidh **të 12 enigmat**. Për easy deri hard i mjaftojnë 0–225 caktime, dhe 0.003–0.05 s. Për easy_1 propagimi fillestar mjafton vetë për ta zgjidhur të gjithë rrjetën.

**GAC i kafazeve është pjesa vendimtare.** Kafazet e vegjël me shuma ekstreme japin shumë informacion. Një kafaz me 2 qeliza dhe shumë 3 i fikson të dyja në {1, 2}. Një me shumë 17 i fikson në {8, 9}. AC-3 vetëm mbi kufizimet ≠ nuk heq asgjë në një rrjetë pa shifra të dhëna, sepse heq vlera vetëm kur një domen ka një vlerë të vetme. Prandaj pa GAC-in e kafazeve, propagimi nuk do të niste fare.

**MRV nuk ndihmon gjithmonë pa propagim të fortë.** Në 10 nga 12 enigmat MRV ul shumë nyjet krahasuar me fc (p.sh. hard_1: 128 698 → 3 044). Në hard_2 kalon limitin, kurse renditja e fiksuar e fc e zgjidh. Me forward checking të dobët, domenet e vogla që zgjedh MRV nuk janë gjithmonë qelizat më kritike. MRV është edhe më i ngadaltë për nyje, sepse në çdo hap kalon të gjitha 81 qelizat dhe llogarit *degree*-n. Me MAC domenet janë shumë më të sakta, dhe MRV funksionon mirë.

**LCV ndihmon pak, në mesatare.** Te medium dhe expert, LCV ul nyjet (expert_1: 3 004 → 333), te hard_3 i rrit (12 → 173). Kur enigma ka zgjidhje unike, LCV ndihmon vetëm nëse vlera e saktë del më herët në renditje. Kjo nuk ndodh gjithmonë, sepse LCV heq më pak vlera, jo domosdoshmërisht vlerën e duhur.

**Expert_2 është më e vështira:** 22 kafaze, vetëm 3 qeliza të fiksuara nga propagimi dhe 597 vlera të mbetura. Edhe MAC kërkon 25 000 caktime (2.6 s). Kjo përputhet me idenë që vështirësia e Killer Sudoku-së varet nga sa informacion japin kafazet: më pak kafaze të mëdhenj do të thotë më shumë kombinime për secilin.

## 9. Kompleksiteti

| Hapi | Kosto |
|---|---|
| Revizioni i një qelize në AC-3 | O(20): heqja nga fqinjët me bitmask |
| GAC i një kafazi me k qeliza | O(C · k!), C = kombinimet e vlefshme (≤ 12 për k ≤ 5, k! ≤ 120); me cache, shumica e thirrjeve janë O(1) |
| Kërkimi | në rastin më të keq eksponencial: zgjidhja e Sudoku-së së përgjithësuar n² × n² është NP-complete (Yato dhe Seta, 2003), dhe Killer Sudoku po ashtu |

## 10. Kufizimet

- AC-3 mbi kufizimet binare ≠ është më i dobët se GAC i plotë për AllDifferent (algoritmi i Régin-it me çiftime), që do të kapte p.sh. *naked pairs* dhe *hidden singles*. Me të, edhe enigmat expert do të kërkonin më pak nyje.
- Nuk përdoren rregullat speciale të Killer Sudoku-së që përdorin lojtarët, si "rregulli i 45": shuma e kafazeve brenda një rreshti/kutie krahasohet me 45 për të nxjerrë qelizat që dalin jashtë. Këto mund të shtohen si kufizime të nxjerra (*redundant constraints*).
- Enigmat janë të gjeneruara nga programi; zgjidhësi lexon edhe çdo enigmë tjetër (p.sh. nga sudoku.com), nëse shkruhet në formatin e mësipërm.

## Referenca

- S. Russell, P. Norvig, *Artificial Intelligence: A Modern Approach*, kap. 6 (CSP, AC-3, forward checking, MAC, MRV, degree, LCV).
- A. K. Mackworth, *Consistency in Networks of Relations*, Artificial Intelligence 8, 1977 (AC-3).
- R. Dechter, *Constraint Processing*, Morgan Kaufmann, 2003 (GAC, kufizime n-are).
- J.-C. Régin, *A Filtering Algorithm for Constraints of Difference in CSPs*, AAAI 1994.
- T. Yato, T. Seta, *Complexity and Completeness of Finding Another Solution and Its Application to Puzzles*, IEICE Trans. Fundamentals E86-A(5), 2003.
- Rregullat e lojës: https://sudoku.com/killer
