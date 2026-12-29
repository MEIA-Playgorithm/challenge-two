# Experiments of 14 December 2026

These scripts and results back the numbers that [docs/SPEC.md](../../docs/SPEC.md) marks as measured on 14 December. They are exploration code, not app code.

| Folder or file | What it tests | Results |
|---|---|---|
| `prep.py` | Builds the cached tables from `data/csv/` that the other scripts read | none |
| `check2021.py` | The blank team ids of 2021-22 | prints to the screen |
| `win/` | Features of the win model | `win/RESULTS.md` |
| `player/` | Features of the player stat and minutes models | `player/RESULTS.md` |
| `avail/` | Features of the availability model and the injury report cutoff | `avail/RESULTS.md` |
| `pbp/` | Play-by-play: stints, fatigue, player ratings, substitution patterns | `pbp/RESULTS.md` |
| `ga/` | The genetic algorithm against the exact optimum | `ga/RESULTS.md` |

## Before you run a script

The scripts were written in a temporary folder and read their cache with paths from that folder. Change the paths at the top of each script. You need Python with numpy, pandas, scikit-learn, scipy, pyarrow and LightGBM.
