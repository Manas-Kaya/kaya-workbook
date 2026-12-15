# Kaya: Beyond the Neuron: companion workbook

Hands-on companion notebooks for the book *Kaya: Beyond the Neuron*. One notebook per chapter. Each has a short introduction, five to eight exercises from easy to harder, and an automatic check after every exercise.

## What you need

- Jupyter (the same setup you use for your course notebook).
- Nothing else for the exercises: they use `FakeClient`, a free stand-in for Claude, so you can run every cell as often as you like at no cost.
- Only the optional "try it for real" steps at the end of some notebooks use your personal API key, from a `.env` file in this folder.

## How to use a notebook

1. Open the notebook in Jupyter, from this folder (so it finds `companion.py`).
2. Run the first code cell: `from companion import *`.
3. For each exercise: read the task, write your code in the cell below it, run it, then run the check cell.
4. Run `summary()` at the end to see your progress.

What the checks print:

| Mark | Meaning |
|---|---|
| `[PASS]` | Done |
| `[TODO]` | Not started: the cell still says `raise NotImplementedError` |
| `[FAIL]` | It runs, but something is wrong. Read the message and the hint |
| `[ERROR]` | Your code crashed. The line number points into your cell |

If you change an earlier cell, run it again before running later checks: notebooks remember only what has been run.

## Order

Read a chapter of the book, then do its notebook. The notebooks build on each other, a little like the chapters do.

| Notebook | Chapter |
|---|---|
| 01 to 04 | Part I · Foundations |
| 05 to 07 | Part II · Talking to models |
| 08 to 10 | Part III · Grounding |
| 11 to 13 | Part IV · Trust |
| 14 to 15 | Part V · Adapting models |
| 16 to 19 | Part VI · Production |

## Solutions

The `solutions` folder has one possible solution for every exercise. Try first. If you are stuck for more than twenty minutes, read the hint, then ask an AI assistant to *explain* your error rather than write the code, and only then open the solution.

## Rules that stay the same everywhere

- Your API key lives only in `.env`, never in a notebook.
- Invented or public data only.
- `companion.py` is shared by all notebooks. You do not need to edit it.

## Licence

The notebooks, solutions and `companion.py` are free to use under the MIT licence (see `LICENSE`). The book itself is copyright © 2026 Praveen Kumar Jha.
