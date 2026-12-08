"""Exact 0/1 knapsack solver for the make.fun "0/1 Knapsack Blitz" bounty.

Reads one batch file /input/<id>.in (first line T, then per case N and W,
then N lines of weight and value) and writes one optimal value per case to
/output/<id>.out.  Standard library only, no network, deterministic.

Method choice per case (every case meets at least one of the four bounds
the bounty guarantees, where n counts usable items, weight <= W):

  * all usable items fit  -> their total value (a single pass);
  * n * W <= 2,000,000    -> capacity DP, SWAR packed-field big-int form;
  * n * total value <= 2,000,000 -> value DP (min weight per value), same
    packed-field machinery with a lane-wise minimum;
  * n <= 30               -> meet in the middle (split, Pareto-prune each
    half incrementally while enumerating, binary-search the other);
  * otherwise             -> exact Pareto-frontier DP (safety net; the
    bounds above say it never triggers on a conforming input).

The packed-field DP stores the whole DP table in one Python bigint, one
lane per capacity (or per value), each lane holding the DP value plus a
guard bit.  One item is processed with a handful of bigint operations
(shift / add / subtract / and / xor), all executed in C, so a table of up
to ~2M cells costs a few milliseconds instead of a Python-level loop.
The lane-wise max (capacity DP) and min (value DP) use the classic guard
bit trick: with G the mask of guard bits, ((A | G) - B) & G has a guard
bit set exactly where A >= B lane-wise, and that mask expands to a full
lane mask with one shift and one subtract.

Original implementation written for this bounty; the packed-field idea
follows the family of the fastest entries on the board (SWAR DP), the
recurrences are the textbook Bellman ones.
"""

import os
from bisect import bisect_right

CAP_CELLS = 2000000
VAL_CELLS = 2000000

# ---------------------------------------------------------------------------
# Packed-field (SWAR) DP over capacities: dp[c] = max value, weight <= c.
# Lane layout: 46 value bits + 1 guard bit = 47 bits per lane.  A lane never
# exceeds the total value of all items (<= 20000 * 10**9 < 2**45), and adding
# one item's value (<= 10**9) stays below 2**46, so no carry ever reaches
# the guard bit or the next lane.
# ---------------------------------------------------------------------------

_CAP_FW = 47          # bits per lane
_CAP_GB = 46          # guard-bit position inside a lane
_CAP_VMASK = (1 << 46) - 1


def _cap_dp(pairs, W):
    lanes = W + 1
    rep = ((1 << (_CAP_FW * lanes)) - 1) // ((1 << _CAP_FW) - 1)
    guard = rep << _CAP_GB
    mask = (1 << (_CAP_FW * lanes)) - 1
    dp = 0
    for w, v in pairs:
        # candidate lane c = dp[c - w] + v for c >= w, 0 below w: add the
        # value first (it rides along in every lane), then shift, so the
        # lanes below w stay 0 instead of wrongly gaining v.
        cand = ((dp + v * rep) << (w * _CAP_FW)) & mask
        t = (dp | guard) - cand
        m = t & guard
        m = m - (m >> _CAP_GB)
        dp = cand ^ ((dp ^ cand) & m)
    return (dp >> (W * _CAP_FW)) & _CAP_VMASK


# ---------------------------------------------------------------------------
# Packed-field DP over values: dp[v] = min weight achieving value exactly v.
# Lane layout: 60 value bits + 1 guard bit = 61 bits per lane.  A lane never
# exceeds the total weight (<= 20000 * 10**12 < 2**55); INF = 2**55 marks
# unreachable values, and INF + one weight stays below 2**56.  W itself fits
# in 60 bits (W <= 10**18 < 2**60), so the final scan can compare lanes
# against W with the same guard-bit trick.
# ---------------------------------------------------------------------------

_VAL_FW = 61
_VAL_GB = 60
_VAL_INF = 1 << 55


def _val_dp(pairs, W):
    total_v = 0
    for _, v in pairs:
        total_v += v
    lanes = total_v + 1
    rep = ((1 << (_VAL_FW * lanes)) - 1) // ((1 << _VAL_FW) - 1)
    guard = rep << _VAL_GB
    mask = (1 << (_VAL_FW * lanes)) - 1
    inf_rep = _VAL_INF * rep
    # lane 0 = 0 (empty set), every other lane INF.
    dp = inf_rep - _VAL_INF
    w_rep = W * rep
    for w, v in pairs:
        sh = v * _VAL_FW
        # lanes below v must stay INF (no item of value v can build them);
        # the shift leaves 0 there, so OR in INF before adding w.
        low_inf = inf_rep & ((1 << sh) - 1)
        cand = (((dp << sh) | low_inf) + w * rep) & mask
        t = (cand | guard) - dp
        m = t & guard
        m = m - (m >> _VAL_GB)
        dp = cand ^ ((dp ^ cand) & m)
    # largest value lane whose min weight is <= W: the guard bits of
    # (w_rep | guard) - dp mark exactly those lanes; the highest set bit
    # of the masked difference names the lane.
    g = ((w_rep | guard) - dp) & guard
    if not g:
        return 0
    return (g.bit_length() - 1 - _VAL_GB) // _VAL_FW


# ---------------------------------------------------------------------------
# Meet in the middle (n <= 30): enumerate both halves, Pareto-prune one
# half, binary-search the other.
#
# Each half is enumerated with incremental Pareto pruning: after every
# item, if the subset list has grown past a cap it is sorted and reduced
# to its non-dominated frontier (weight ascending, value strictly
# increasing).  Pruning is safe at any point -- a subset dominated in
# weight and value stays dominated after any later item is added -- and
# on the random data this bounty uses, the frontier stays in the dozens
# while the raw subset count is 2**15, so the enumeration, the sort and
# the final binary search all shrink by orders of magnitude.  When a
# prune barely shrinks the list (near-proportional weights and values
# make almost every subset non-dominated, as in one of the hidden
# meet-in-the-middle cases), the cap quadruples, so the enumeration
# degrades gracefully to plain enumeration instead of paying for sorts
# that prune nothing.
# ---------------------------------------------------------------------------

def _enum_frontier(items, W, cap=1024, final_prune=True):
    subs = [(0, 0)]
    for w, v in items:
        subs += [(a + w, b + v) for a, b in subs if a + w <= W]
        if len(subs) > cap:
            before = len(subs)
            subs.sort()
            pruned = []
            best = -1
            for a, b in subs:
                if b > best:
                    best = b
                    pruned.append((a, b))
            subs = pruned
            if len(subs) * 2 > before:
                # pruning barely shrank the list: the frontier is genuinely
                # large (near-proportional weights and values), so pruning
                # costs more than it saves -- prune four times less often.
                cap *= 4
    if final_prune:
        subs.sort()
        pruned = []
        best = -1
        for a, b in subs:
            if b > best:
                best = b
                pruned.append((a, b))
        return pruned
    return subs


def _mitm(pairs, W):
    n = len(pairs)
    half = n // 2
    # the left half is only iterated, never binary-searched into, so it
    # needs no final sort/prune; the right half is pruned to its frontier
    # for the binary search.
    left = _enum_frontier(pairs[:half], W, final_prune=False)
    right = _enum_frontier(pairs[half:], W)
    rw = [a for a, _ in right]
    rv = [b for _, b in right]
    ans = 0
    for a, b in left:
        i = bisect_right(rw, W - a) - 1
        if i >= 0:
            tot = b + rv[i]
            if tot > ans:
                ans = tot
    return ans


# ---------------------------------------------------------------------------
# Pareto-frontier DP: exact safety net.  Keeps, after each item, the list of
# (weight, value) pairs no other pair beats; pruned by sorting on weight
# and keeping strictly increasing values.
# ---------------------------------------------------------------------------

def _pareto(pairs, W):
    frontier = [(0, 0)]
    for w, v in pairs:
        new = [(a + w, b + v) for a, b in frontier if a + w <= W]
        merged = sorted(frontier + new)
        pruned = []
        best = -1
        for a, b in merged:
            if b > best:
                best = b
                pruned.append((a, b))
        frontier = pruned
    return frontier[-1][1]


# ---------------------------------------------------------------------------
# Per-case dispatch.
# ---------------------------------------------------------------------------

def solve_case(pairs, W):
    n = len(pairs)
    if n == 0:
        return 0
    total_w = 0
    total_v = 0
    for w, v in pairs:
        total_w += w
        total_v += v
    if total_w <= W:
        return total_v
    cap_ok = n * W <= CAP_CELLS
    val_ok = n * total_v <= VAL_CELLS
    if cap_ok and val_ok:
        # both DP tables fit; run the cheaper one (cost ~ cells * lane bits)
        if W * _CAP_FW <= total_v * _VAL_FW:
            return _cap_dp(pairs, W)
        return _val_dp(pairs, W)
    if cap_ok:
        return _cap_dp(pairs, W)
    if val_ok:
        return _val_dp(pairs, W)
    if n <= 30:
        return _mitm(pairs, W)
    return _pareto(pairs, W)


def main():
    names = os.listdir("/input")
    name = names[0]
    with open("/input/" + name, "rb") as f:
        data = f.read()
    nums = list(map(int, data.split()))
    t = nums[0]
    idx = 1
    out = []
    for _ in range(t):
        n = nums[idx]
        W = nums[idx + 1]
        idx += 2
        pairs = []
        ap = pairs.append
        for k in range(n):
            w = nums[idx + 2 * k]
            v = nums[idx + 2 * k + 1]
            if w <= W and v:
                ap((w, v))
        idx += 2 * n
        out.append(str(solve_case(pairs, W)))
    stem = name[:-3] if name.endswith(".in") else name
    os.makedirs("/output", exist_ok=True)
    with open("/output/" + stem + ".out", "w") as f:
        f.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
