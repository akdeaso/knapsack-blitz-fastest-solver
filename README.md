# 0/1 Knapsack Blitz: Fastest Solver Wins

[![make.fun bounty](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![rank](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/akdeaso/knapsack-blitz-fastest-solver/rank.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![reward](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/akdeaso/knapsack-blitz-fastest-solver/reward.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)

Exact 0/1 knapsack solver for the [make.fun bounty](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313): one Python 3.13 program (`main.py`, standard library only) that reads a batch of cases from `/input/<id>.in` and writes one optimal value per case to `/output/<id>.out`.

## How it works

Every case meets at least one of the bounty's four bounds, and the solver
picks the cheapest exact method per case:

- **Tiny cases** (N × W < 1000) go straight to the SWAR DP below; batches
  of many small cases convert every token to an integer in one pass.
- **All usable items fit** — the answer is their total value (detected
  early, before converting weights, when the capacity dwarfs every
  possible total weight).
- **Dembo–Hammer reduction** — before any DP or meet in the middle, the
  Dantzig critical item gives a Lagrangian multiplier; every item whose
  flip against its LP value provably cannot beat the greedy solution is
  fixed in or out using exact integer arithmetic, and only the remaining
  core (often a handful of items, with the leftover capacity) is solved
  by the methods below. The answer is the larger of the greedy value and
  the fixed items plus the core optimum.
- **n × total value ≤ 2,000,000** — complement-form SWAR DP: the whole
  table lives in one Python bigint, one reversed lane per removed-value
  budget (lane width from the actual total weight), and each item is a
  handful of C-level bigint operations with the guard-bit lane maximum.
  A greedy lower bound caps the budget that needs lanes.
- **n × W ≤ 2,000,000** — the same reversed-lane SWAR DP over capacity,
  with lane width from the Lagrangian upper bound instead of the total
  value, and a per-weight reduction (only the `W // w` most valuable
  items of each weight can matter, grouped on the raw weight tokens)
  when items vastly outnumber capacities.
- **n ≤ 30** — meet in the middle over packed `weight << k | value`
  subset keys kept sorted by Timsort merges, Pareto-pruned only while
  pruning keeps paying off.
- Otherwise, an exact Pareto-frontier DP safety net.

Imports are minimal and the rarely needed solvers (meet in the middle,
Pareto DP, per-weight grouping) are kept in a string compiled only when
a case needs them, because startup and compile time count toward the
timed runs; output is written with `os.write` and the process exits via
`os._exit` once it is flushed.

The program is deterministic: two runs write byte-identical outputs.
Verified locally against brute force on thousands of randomized cases
and against the kit's public examples before submission.

## License

MIT — see [LICENSE](LICENSE).
