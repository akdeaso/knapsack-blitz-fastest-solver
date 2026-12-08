# 0/1 Knapsack Blitz: Fastest Solver Wins

[![make.fun bounty](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![rank](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/akdeaso/knapsack-blitz-fastest-solver/rank.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![reward](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/akdeaso/knapsack-blitz-fastest-solver/reward.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)

Exact 0/1 knapsack solver for the [make.fun bounty](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313): one Python 3.13 program (`main.py`, standard library only) that reads a batch of cases from `/input/<id>.in` and writes one optimal value per case to `/output/<id>.out`.

## How it works

Every case meets at least one of the bounty's four bounds, and the solver
picks the cheapest exact method per case:

- **All usable items fit** — the answer is their total value.
- **n × W ≤ 2,000,000** — capacity DP, in SWAR packed-field form: the
  whole DP table lives in one Python bigint, one lane per capacity, and
  each item is processed with a handful of C-level bigint operations
  (shift / add / subtract / and / xor) using the guard-bit trick for the
  lane-wise maximum.
- **n × total value ≤ 2,000,000** — value DP (minimum weight per value),
  the same packed-field machinery with a lane-wise minimum.
- **n ≤ 30** — meet in the middle with incremental Pareto pruning of
  each half (the cap adapts when the frontier is genuinely large, so
  near-proportional weights and values degrade to plain enumeration
  instead of paying for sorts that prune nothing).
- Otherwise, an exact Pareto-frontier DP safety net.

The program is deterministic: two runs write byte-identical outputs.

## License

MIT — see [LICENSE](LICENSE).
