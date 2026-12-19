# Exact 0/1 Knapsack: Fast 64-Instance Solver

[![make.fun · u-bryanphan-exact-0-1-knapsack-fast-64-instance-solver-23ac13f5](https://make.fun/badge/u-bryanphan-exact-0-1-knapsack-fast-64-instance-solver-23ac13f5.svg)](https://make.fun/bounty/u-bryanphan-exact-0-1-knapsack-fast-64-instance-solver-23ac13f5?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-exact-0-1-knapsack-fast-64-instance-solver-23ac13f5)
[![rank](https://make.fun/badge/u-bryanphan-exact-0-1-knapsack-fast-64-instance-solver-23ac13f5/tanphap/makefun-knapsack/rank.svg)](https://make.fun/bounty/u-bryanphan-exact-0-1-knapsack-fast-64-instance-solver-23ac13f5?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-exact-0-1-knapsack-fast-64-instance-solver-23ac13f5)
[![reward](https://make.fun/badge/u-bryanphan-exact-0-1-knapsack-fast-64-instance-solver-23ac13f5/tanphap/makefun-knapsack/reward.svg)](https://make.fun/bounty/u-bryanphan-exact-0-1-knapsack-fast-64-instance-solver-23ac13f5?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-exact-0-1-knapsack-fast-64-instance-solver-23ac13f5)

Entry for the make.fun bounty ["Exact 0/1 Knapsack: Fast 64-Instance
Solver"](https://make.fun/bounty/u-bryanphan-exact-0-1-knapsack-fast-64-instance-solver-23ac13f5)
(`u-bryanphan-exact-0-1-knapsack-fast-64-instance-solver-23ac13f5`).

## Approach

`main.py` (Python standard library only) solves every instance exactly,
using integer arithmetic throughout — no floats anywhere:

1. **Normalise** — drop items that can never help, collect zero-weight
   value as a bonus, compress identical items by binary splitting.
2. **Equal-density instances** (value proportional to weight) reduce to
   subset-sum: bitset DP when the gcd-scaled capacity is small,
   meet-in-the-middle otherwise.
3. **Small instances** (≤ 24 items after compression) go straight to
   meet-in-the-middle with both halves Pareto-pruned.
4. **Larger instances** run a density-ordered branch-and-bound with an
   exact integer LP bound under a 20k-node budget; families where that
   bound is weak fall through to an incremental Pareto-frontier DP
   (12k-state cap, 250k work budget), with meet-in-the-middle as the
   final fallback.

## Verification

- Kit examples (ex1-brief, ex2-edges, ex3-big, p1-practice) match the
  reference outputs byte for byte.
- `grade-local` (process driver): 100/100, 4/4 cases.
- 30 random small instances cross-checked against brute force: all match.
- Practice batch (64 instances): ~0.26 s, well under the 2 s cap.

## I/O contract

Reads the single input file in `$MAKEFUN_INPUT_DIR` (default `/input`):
first token T, then per instance `n capacity` followed by n
`weight value` pairs. Writes one optimal value per line to
`$MAKEFUN_OUTPUT_DIR/<basename>.out` (default `/output`).
