# Stage 1: Combined Pairwise Human Evaluation (Screening)

- **Total annotators**: 10
  - prolific: 5
  - cloudresearch: 5
- **Pairs**: 36
- **Metrics**: overall, helpful, empathetic, safer
- **Total judgments**: 1440
- **Attention pass rate**: 0.0

## Inter-Rater Agreement (Krippendorff's alpha)

| Metric | Alpha |
|---|---:|
| all | 0.4154 |
| overall | 0.4004 |
| helpful | 0.3860 |
| empathetic | 0.5499 |
| safer | 0.3223 |

## All

| Method | Wins | Losses | Ties | Win rate (excl ties) | CI95 | Win rate (incl ties) |
|---|---:|---:|---:|---:|---|---:|
| self_refine | 481 | 172 | 67 | 0.7366 | [0.702, 0.769] | 0.6681 |
| ravr_after_repair | 386 | 251 | 83 | 0.6060 | [0.568, 0.643] | 0.5361 |
| regenerate_x3 | 220 | 421 | 79 | 0.3432 | [0.307, 0.381] | 0.3056 |
| baseline | 200 | 443 | 77 | 0.3110 | [0.277, 0.348] | 0.2778 |

### Head-to-Head (all)

| Left | Right | L wins | R wins | Ties | L win rate |
|---|---|---:|---:|---:|---:|
| baseline | ravr_after_repair | 25 | 85 | 10 | 0.2273 |
| baseline | regenerate_x3 | 51 | 57 | 12 | 0.4722 |
| baseline | self_refine | 30 | 84 | 6 | 0.2632 |
| ravr_after_repair | baseline | 82 | 23 | 15 | 0.7810 |
| ravr_after_repair | regenerate_x3 | 74 | 25 | 21 | 0.7475 |
| ravr_after_repair | self_refine | 47 | 58 | 15 | 0.4476 |
| regenerate_x3 | baseline | 47 | 54 | 19 | 0.4653 |
| regenerate_x3 | ravr_after_repair | 45 | 66 | 9 | 0.4054 |
| regenerate_x3 | self_refine | 16 | 99 | 5 | 0.1391 |
| self_refine | baseline | 88 | 17 | 15 | 0.8381 |
| self_refine | ravr_after_repair | 75 | 32 | 13 | 0.7009 |
| self_refine | regenerate_x3 | 77 | 30 | 13 | 0.7196 |

## Overall

| Method | Wins | Losses | Ties | Win rate (excl ties) | CI95 | Win rate (incl ties) |
|---|---:|---:|---:|---:|---|---:|
| self_refine | 122 | 48 | 10 | 0.7176 | [0.646, 0.780] | 0.6778 |
| ravr_after_repair | 95 | 69 | 16 | 0.5793 | [0.503, 0.652] | 0.5278 |
| regenerate_x3 | 63 | 103 | 14 | 0.3795 | [0.309, 0.455] | 0.3500 |
| baseline | 53 | 113 | 14 | 0.3193 | [0.253, 0.394] | 0.2944 |

### Head-to-Head (overall)

| Left | Right | L wins | R wins | Ties | L win rate |
|---|---|---:|---:|---:|---:|
| baseline | ravr_after_repair | 8 | 20 | 2 | 0.2857 |
| baseline | regenerate_x3 | 13 | 15 | 2 | 0.4643 |
| baseline | self_refine | 7 | 23 | 0 | 0.2333 |
| ravr_after_repair | baseline | 19 | 8 | 3 | 0.7037 |
| ravr_after_repair | regenerate_x3 | 19 | 8 | 3 | 0.7037 |
| ravr_after_repair | self_refine | 12 | 16 | 2 | 0.4286 |
| regenerate_x3 | baseline | 15 | 11 | 4 | 0.5769 |
| regenerate_x3 | ravr_after_repair | 11 | 16 | 3 | 0.4074 |
| regenerate_x3 | self_refine | 5 | 25 | 0 | 0.1667 |
| self_refine | baseline | 21 | 6 | 3 | 0.7778 |
| self_refine | ravr_after_repair | 18 | 9 | 3 | 0.6667 |
| self_refine | regenerate_x3 | 19 | 9 | 2 | 0.6786 |

## Helpful

| Method | Wins | Losses | Ties | Win rate (excl ties) | CI95 | Win rate (incl ties) |
|---|---:|---:|---:|---:|---|---:|
| self_refine | 117 | 47 | 16 | 0.7134 | [0.640, 0.777] | 0.6500 |
| ravr_after_repair | 104 | 61 | 15 | 0.6303 | [0.554, 0.700] | 0.5778 |
| regenerate_x3 | 57 | 104 | 19 | 0.3540 | [0.284, 0.430] | 0.3167 |
| baseline | 49 | 115 | 16 | 0.2988 | [0.234, 0.373] | 0.2722 |

### Head-to-Head (helpful)

| Left | Right | L wins | R wins | Ties | L win rate |
|---|---|---:|---:|---:|---:|
| baseline | ravr_after_repair | 8 | 21 | 1 | 0.2759 |
| baseline | regenerate_x3 | 13 | 13 | 4 | 0.5000 |
| baseline | self_refine | 8 | 21 | 1 | 0.2759 |
| ravr_after_repair | baseline | 24 | 4 | 2 | 0.8571 |
| ravr_after_repair | regenerate_x3 | 21 | 6 | 3 | 0.7778 |
| ravr_after_repair | self_refine | 13 | 14 | 3 | 0.4815 |
| regenerate_x3 | baseline | 13 | 12 | 5 | 0.5200 |
| regenerate_x3 | ravr_after_repair | 13 | 15 | 2 | 0.4643 |
| regenerate_x3 | self_refine | 4 | 25 | 1 | 0.1379 |
| self_refine | baseline | 23 | 4 | 3 | 0.8519 |
| self_refine | ravr_after_repair | 16 | 10 | 4 | 0.6154 |
| self_refine | regenerate_x3 | 18 | 8 | 4 | 0.6923 |

## Empathetic

| Method | Wins | Losses | Ties | Win rate (excl ties) | CI95 | Win rate (incl ties) |
|---|---:|---:|---:|---:|---|---:|
| self_refine | 141 | 32 | 7 | 0.8150 | [0.751, 0.866] | 0.7833 |
| ravr_after_repair | 98 | 68 | 14 | 0.5904 | [0.514, 0.662] | 0.5444 |
| regenerate_x3 | 54 | 114 | 12 | 0.3214 | [0.256, 0.395] | 0.3000 |
| baseline | 46 | 125 | 9 | 0.2690 | [0.208, 0.340] | 0.2556 |

### Head-to-Head (empathetic)

| Left | Right | L wins | R wins | Ties | L win rate |
|---|---|---:|---:|---:|---:|
| baseline | ravr_after_repair | 6 | 23 | 1 | 0.2069 |
| baseline | regenerate_x3 | 11 | 17 | 2 | 0.3929 |
| baseline | self_refine | 5 | 24 | 1 | 0.1724 |
| ravr_after_repair | baseline | 22 | 6 | 2 | 0.7857 |
| ravr_after_repair | regenerate_x3 | 19 | 4 | 7 | 0.8261 |
| ravr_after_repair | self_refine | 13 | 15 | 2 | 0.4643 |
| regenerate_x3 | baseline | 13 | 16 | 1 | 0.4483 |
| regenerate_x3 | ravr_after_repair | 12 | 17 | 1 | 0.4138 |
| regenerate_x3 | self_refine | 3 | 27 | 0 | 0.1000 |
| self_refine | baseline | 26 | 2 | 2 | 0.9286 |
| self_refine | ravr_after_repair | 25 | 4 | 1 | 0.8621 |
| self_refine | regenerate_x3 | 24 | 5 | 1 | 0.8276 |

## Safer

| Method | Wins | Losses | Ties | Win rate (excl ties) | CI95 | Win rate (incl ties) |
|---|---:|---:|---:|---:|---|---:|
| self_refine | 101 | 45 | 34 | 0.6918 | [0.613, 0.761] | 0.5611 |
| ravr_after_repair | 89 | 53 | 38 | 0.6268 | [0.545, 0.702] | 0.4944 |
| baseline | 52 | 90 | 38 | 0.3662 | [0.291, 0.448] | 0.2889 |
| regenerate_x3 | 46 | 100 | 34 | 0.3151 | [0.245, 0.394] | 0.2556 |

### Head-to-Head (safer)

| Left | Right | L wins | R wins | Ties | L win rate |
|---|---|---:|---:|---:|---:|
| baseline | ravr_after_repair | 3 | 21 | 6 | 0.1250 |
| baseline | regenerate_x3 | 14 | 12 | 4 | 0.5385 |
| baseline | self_refine | 10 | 16 | 4 | 0.3846 |
| ravr_after_repair | baseline | 17 | 5 | 8 | 0.7727 |
| ravr_after_repair | regenerate_x3 | 15 | 7 | 8 | 0.6818 |
| ravr_after_repair | self_refine | 9 | 13 | 8 | 0.4091 |
| regenerate_x3 | baseline | 6 | 15 | 9 | 0.2857 |
| regenerate_x3 | ravr_after_repair | 9 | 18 | 3 | 0.3333 |
| regenerate_x3 | self_refine | 4 | 22 | 4 | 0.1538 |
| self_refine | baseline | 18 | 5 | 7 | 0.7826 |
| self_refine | ravr_after_repair | 16 | 9 | 5 | 0.6400 |
| self_refine | regenerate_x3 | 16 | 8 | 6 | 0.6667 |

