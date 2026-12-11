import os
from itertools import compress


def K(cs, gs, C, F):
    # 0/1 knapsack over budget lanes 0..C held in one int (SWAR).  Lane c is
    # at bit (C-c)*F (reversed, so budget C is the lowest lane and a right
    # shift both moves lanes and drops the ones that fall off), F-1 bits of
    # best gain with cost <= c plus a guard bit on top.
    H = F - 1
    r = ((1 << F * (C + 1)) - 1) // ((1 << F) - 1)
    G = r << H
    D = 0
    for c, g in zip(cs, gs):
        if c <= C:
            x = (D + g * r) >> c * F
            t = (D | G) - x
            m = t & G
            D = x + (t & (m - (m >> H)))
    return D, G


def ub(ws, vs, W):
    # Dantzig bound: greedy by value density plus the fractional item
    s = 0
    for _, w, v in sorted(zip(map(float.__truediv__, map(float, ws), vs), ws, vs)):
        if w > W:
            return s + v * W // w + 2
        W -= w
        s += v
    return s


def mitm(ws, vs, W):
    from bisect import bisect_right
    from itertools import accumulate, chain, repeat
    from operator import add, gt
    k = sum(vs).bit_length() + 1
    M = (1 << k) - 1
    lim = W << k | M
    ps = [w << k | v for w, v in zip(ws, vs)]
    h = len(ps) >> 1

    def half(ps):
        # all subsets as packed weight<<k|value, kept sorted (Timsort merges
        # the two runs), Pareto-pruned while that keeps paying off
        L = [0]
        f = 32
        for p in ps:
            L += map(p.__add__, L[:bisect_right(L, lim - p)])
            L.sort()
            if len(L) > f:
                n = len(L)
                V = list(map(M.__and__, L))
                L = list(compress(L, map(gt, V, accumulate(chain((-1,), V), max))))
                # stop pruning once it barely removes anything
                f = 1 << 40 if 8 * len(L) > 7 * n else max(32, 3 * len(L) >> 1)
        return L

    A = half(ps[:h])
    B = half(ps[h:])
    Bv = [0]
    Bv += accumulate(map(M.__and__, B), max)
    return max(map(add, map(M.__and__, A),
                   map(Bv.__getitem__, map(bisect_right, repeat(B), map(lim.__sub__, A)))))


def pareto(ws, vs, W):
    f = [(0, 0)]
    for w, v in zip(ws, vs):
        g = sorted(f + [(a + w, b + v) for a, b in f if a + w <= W])
        f = []
        best = -1
        for a, b in g:
            if b > best:
                best = b
                f.append((a, b))
    return f[-1][1]


def reduce(ws, vs, W):
    # for each weight w only the W//w most valuable items can matter
    B = [[] for _ in range(W + 1)]
    for w, v in zip(ws, vs):
        B[w].append(v)
    a = []
    b = []
    for w in range(1, W + 1):
        x = B[w]
        if x:
            x.sort(reverse=True)
            del x[W // w:]
            a += [w] * len(x)
            b += x
    return a, b


def solve(wt, vt, W):
    n = len(wt)
    if n * 1000000000000 <= W:
        return sum(map(int, vt))
    if n > 30:
        # drop tokens too long to be a usable weight before converting
        L = len(str(W))
        if max(map(len, wt)) > L:
            s = list(map(L.__ge__, map(len, wt)))
            wt = compress(wt, s)
            vt = compress(vt, s)
    ws = list(map(int, wt))
    vs = list(map(int, vt))
    if not ws:
        return 0
    if max(ws) > W:
        s = list(map(W.__ge__, ws))
        ws = list(compress(ws, s))
        vs = list(compress(vs, s))
    if 0 in vs:
        ws = list(compress(ws, vs))
        vs = list(filter(None, vs))
    if not ws:
        return 0
    tw = sum(ws)
    tv = sum(vs)
    if tw <= W:
        return tv
    n = len(ws)
    cc = n * W <= 2000000
    if n * tv <= 2000000 and (not cc or tv * tw.bit_length() < W * tv.bit_length()):
        # complement form: remove items (cost = value, gain = weight);
        # h[u] = max weight removable with removed value <= u, answer is
        # tv - min{u : h[u] >= tw - W}; the budget is capped by a greedy
        # lower bound, so u <= U always has a lane that qualifies.
        lb = 0
        c = W
        for _, w, v in sorted(zip(map(float.__truediv__, map(float, ws), vs), ws, vs)):
            if w <= c:
                c -= w
                lb += v
        U = tv - lb
        F = tw.bit_length() + 1
        D, G = K(vs, ws, U, F)
        g = (D | G) - (tw - W) * (G >> F - 1) & G
        return tv - U + (g.bit_length() - F) // F
    if cc:
        if n > 4 * W:
            ws, vs = reduce(ws, vs, W)
        F = (ub(ws, vs, W) if n * W > 5000 else tv).bit_length() + 1
        D, G = K(ws, vs, W, F)
        return D & (1 << F - 1) - 1
    if n <= 30:
        return mitm(ws, vs, W)
    return pareto(ws, vs, W)


def main():
    nm = os.listdir("/input")[0]
    with open("/input/" + nm, "rb") as f:
        t = f.read().split()
    i = 1
    out = []
    for _ in range(int(t[0])):
        n = int(t[i])
        W = int(t[i + 1])
        i += 2
        e = i + 2 * n
        out.append(solve(t[i:e:2], t[i + 1:e:2], W))
        i = e
    fd = os.open("/output/" + nm[:-3] + ".out", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    b = ("\n".join(map(str, out)) + "\n").encode()
    while b:
        b = b[os.write(fd, b):]
    os.close(fd)
    os._exit(0)


main()
