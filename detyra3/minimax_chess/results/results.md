# Rezultatet e eksperimentit

Pozicioni: `8/5pk1/6p1/3q4/3P4/5Q2/5PK1/8 w - - 0 1`

Python 3.10.12, linux

## I Bardhi në lëvizje

| Thellësia | Algoritmi | Nyjet e eksploruara | Koha (ms) | Lëvizja më e mirë | Vlerësimi | Variacioni kryesor (PV) |
|---|---|---:|---:|---|---:|---|
| 1 | MiniMax | 9 | 0.7 | Qxd5 | +9.68 | 1. Qxd5 |
| 1 | Alpha-Beta | 9 | 0.6 | Qxd5 | +9.68 | 1. Qxd5 |
| 1 | Alpha-Beta + renditje | 9 | 0.6 | Qxd5 | +9.68 | 1. Qxd5 |
| 2 | MiniMax | 214 | 14.5 | Qxd5 | +9.56 | 1. Qxd5 f5 |
| 2 | Alpha-Beta | 185 | 12.3 | Qxd5 | +9.56 | 1. Qxd5 f5 |
| 2 | Alpha-Beta + renditje | 25 | 2.2 | Qxd5 | +9.56 | 1. Qxd5 f5 |
| 3 | MiniMax | 4,547 | 352.5 | Qxd5 | +9.95 | 1. Qxd5 f6 2. Kf3 |
| 3 | Alpha-Beta | 914 | 65.2 | Qxd5 | +9.95 | 1. Qxd5 f6 2. Kf3 |
| 3 | Alpha-Beta + renditje | 126 | 8.7 | Qxd5 | +9.95 | 1. Qxd5 f6 2. Kf3 |
| 4 | MiniMax | 109,986 | 8,131.7 | Qxd5 | +9.82 | 1. Qxd5 f5 2. Kf3 Kf6 |
| 4 | Alpha-Beta | 9,558 | 631.0 | Qxd5 | +9.82 | 1. Qxd5 f5 2. Kf3 Kf6 |
| 4 | Alpha-Beta + renditje | 384 | 24.2 | Qxd5 | +9.82 | 1. Qxd5 f5 2. Kf3 Kf6 |
| 5 | Alpha-Beta | 68,734 | 6,565.6 | Qxd5 | +10.94 | 1. Qxd5 Kf8 2. Qf3 f5 3. Qxf5+ |
| 5 | Alpha-Beta + renditje | 4,680 | 339.9 | Qxd5 | +10.94 | 1. Qxd5 Kf8 2. Qf3 f5 3. Qxf5+ |

### Përfitimi nga Alpha-Beta

| Thellësia | Nyjet MiniMax | Nyjet Alpha-Beta | Ulja | Nyjet AB + renditje | Ulja | Shpejtimi (AB) | Shpejtimi (AB + renditje) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 9 | 9 | 0.0% | 9 | 0.0% | 1.2× | 1.1× |
| 2 | 214 | 185 | 13.6% | 25 | 88.3% | 1.2× | 6.7× |
| 3 | 4,547 | 914 | 79.9% | 126 | 97.2% | 5.4× | 40.5× |
| 4 | 109,986 | 9,558 | 91.3% | 384 | 99.7% | 12.9× | 335.6× |
| 5 | — | 68,734 | — | 4,680 | — | — | — |

## I Ziu në lëvizje

| Thellësia | Algoritmi | Nyjet e eksploruara | Koha (ms) | Lëvizja më e mirë | Vlerësimi | Variacioni kryesor (PV) |
|---|---|---:|---:|---|---:|---|
| 1 | MiniMax | 29 | 3.1 | Qxf3+ | -10.01 | 1... Qxf3+ |
| 1 | Alpha-Beta | 29 | 4.2 | Qxf3+ | -10.01 | 1... Qxf3+ |
| 1 | Alpha-Beta + renditje | 29 | 5.6 | Qxf3+ | -10.01 | 1... Qxf3+ |
| 2 | MiniMax | 508 | 54.9 | Qxd4 | -0.17 | 1... Qxd4 2. Qxf7+ |
| 2 | Alpha-Beta | 145 | 12.0 | Qxd4 | -0.17 | 1... Qxd4 2. Qxf7+ |
| 2 | Alpha-Beta + renditje | 90 | 12.2 | Qxd4 | -0.17 | 1... Qxd4 2. Qxf7+ |
| 3 | MiniMax | 12,720 | 1,252.7 | Qxd4 | -2.66 | 1... Qxd4 2. Kh2 Qxf2+ |
| 3 | Alpha-Beta | 3,746 | 262.2 | Qxd4 | -2.66 | 1... Qxd4 2. Kh2 Qxf2+ |
| 3 | Alpha-Beta + renditje | 652 | 51.5 | Qxd4 | -2.66 | 1... Qxd4 2. Kh2 Qxf2+ |
| 4 | MiniMax | 289,748 | 32,788.1 | Qxd4 | -0.88 | 1... Qxd4 2. Kg1 Qa1+ 3. Qd1 |
| 4 | Alpha-Beta | 14,296 | 2,173.0 | Qxd4 | -0.88 | 1... Qxd4 2. Kg1 Qa1+ 3. Qd1 |
| 4 | Alpha-Beta + renditje | 1,650 | 451.9 | Qxd4 | -0.88 | 1... Qxd4 2. Kg1 Qa1+ 3. Qd1 |
| 5 | Alpha-Beta | 176,564 | 14,557.7 | Qxd4 | -2.62 | 1... Qxd4 2. Qc6 Qd2 3. Kf3 Qxf2+ |
| 5 | Alpha-Beta + renditje | 24,661 | 1,820.2 | Qxd4 | -2.62 | 1... Qxd4 2. Qc6 Qd2 3. Kf3 Qxf2+ |

### Përfitimi nga Alpha-Beta

| Thellësia | Nyjet MiniMax | Nyjet Alpha-Beta | Ulja | Nyjet AB + renditje | Ulja | Shpejtimi (AB) | Shpejtimi (AB + renditje) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 29 | 29 | 0.0% | 29 | 0.0% | 0.7× | 0.6× |
| 2 | 508 | 145 | 71.5% | 90 | 82.3% | 4.6× | 4.5× |
| 3 | 12,720 | 3,746 | 70.6% | 652 | 94.9% | 4.8× | 24.3× |
| 4 | 289,748 | 14,296 | 95.1% | 1,650 | 99.4% | 15.1× | 72.6× |
| 5 | — | 176,564 | — | 24,661 | — | — | — |
