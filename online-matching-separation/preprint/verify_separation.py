#!/usr/bin/env python3
"""Exact verification for 'A Fractional-Integral Separation for Online
Bipartite Matching at Every Bounded Online Degree' (Yang Li, 2026).

Checks, all in exact rational arithmetic (fractions.Fraction):
 1. Finite bounds rho_{3,t}, t=2..6, against Table 1; t=3 fraction
    29499799/43046721; t=6 strict bound rho_{3,6} < 684224533391/10^12.
 2. d=2 limit 1 - sum_{i>=1} 2^{-(2^i+i-1)} = 0.71777153015...
 3. Charging identity sum_{i=1}^d (a^{i-1}/d)(1-i/d) = a^d, a=1-1/d.
 4. d=3, t=2 distribution: all 1944 draws admit the retiree perfect
    matching; the exact optimal online policy value (dynamic programming
    over information states, rejection allowed) equals 511/729.
 5. Lemma 7 / Theorem 6 numerics: shrinking-group loss M_b(q) against
    G(q)+R(q)/b, and d*(F(d)-rho_d) -> (3 log(3/2)-1)/(2e).
"""
from fractions import Fraction
from itertools import permutations
from functools import lru_cache
import math

F = Fraction

def rho(d, t):
    a = F(d-1, d)
    q = F(1)
    loss = F(0)
    for i in range(1, t+1):
        q = q - (1-(1-q)**d)/d
        loss += a**(i-1)*q/d
    return 1-loss

print("== 1. Table 1 finite bounds (d=3) ==")
table = {2:"0.700960219478738",3:"0.685297237854656",4:"0.684232163542639",
         5:"0.684224533979794",6:"0.684224533390439"}
for t in range(2,7):
    r = rho(3,t)
    print(f"t={t}: rho={float(r):.15f}  table={table[t]}  match={abs(float(r)-float(table[t]))<5e-16}")
print("t=3 fraction:", rho(3,3), "expected 29499799/43046721 ->", rho(3,3)==F(29499799,43046721))
print("t=6 < 684224533391/10^12:", rho(3,6) < F(684224533391,10**12))

print("\n== 2. d=2 limit ==")
s = sum(F(1,2)**(2**i+i-1) for i in range(1,7))
print("1 - sum 2^{-(2^i+i-1)} =", float(1-s), " (0.71777153015...)")

print("\n== 3. Charging identity ==")
for d in [2,3,4,5,10]:
    a = F(d-1,d)
    lhs = sum(a**(i-1)/d*(1-F(i,d)) for i in range(1,d+1))
    print(f"d={d}: identity holds: {lhs==a**d}")

print("\n== 4. d=3,t=2: 1944 draws, perfect matchings, optimal policy DP ==")
triples = [(0,1,2),(3,4,5),(6,7,8)]
draws = []  # (neighborhoods[9], retiree_assignment[9])
for p0 in permutations(triples[0]):
 for p1 in permutations(triples[1]):
  for p2 in permutations(triples[2]):
    ps = [p0,p1,p2]
    gA = tuple(sorted([ps[0][1],ps[1][1],ps[2][1]]))
    gB = tuple(sorted([ps[0][2],ps[1][2],ps[2][2]]))
    for rA in gA:
     for rB in gB:
        surv = sorted(set(range(9))-{ps[0][0],ps[1][0],ps[2][0],rA,rB})
        nbh = [triples[0],triples[1],triples[2],gA,gB]+[(v,) for v in surv]
        assign = [ps[0][0],ps[1][0],ps[2][0],rA,rB]+surv
        draws.append((nbh,assign))
print("draws:", len(draws), "expected 1944:", len(draws)==1944)
ok = all(sorted(a)==list(range(9)) and all(a[i] in nbh[i] for i in range(9)) for nbh,a in draws)
print("perfect-matching certificate valid on every draw:", ok)

N = len(draws)
NB = [[sum(1<<v for v in draws[k][0][i]) for i in range(9)] for k in range(N)]

@lru_cache(maxsize=None)
def V(i, occ, cand):
    """Optimal expected remaining matches from step i.
    cand: bitmask over draws consistent with all observations so far,
    already refined by the neighborhood observed at step i."""
    if i == 9:
        return F(0)
    k0 = (cand & -cand).bit_length()-1
    nb = NB[k0][i]
    free = nb & ~occ
    actions = [None] + [v for v in range(9) if free>>v & 1]
    best = None
    total = bin(cand).count("1")
    for a in actions:
        occ2 = occ if a is None else occ | (1<<a)
        gain = F(0 if a is None else 1)
        if i == 8:
            val = gain
        else:
            groups = {}
            c = cand
            while c:
                lsb = c & -c
                k = lsb.bit_length()-1
                groups[NB[k][i+1]] = groups.get(NB[k][i+1], 0) | lsb
                c ^= lsb
            val = gain + sum(F(bin(g).count("1"), total)*V(i+1, occ2, g) for g in groups.values())
        if best is None or val > best:
            best = val
    return best

groups0 = {}
for k in range(N):
    groups0[NB[k][0]] = groups0.get(NB[k][0], 0) | (1<<k)
opt = sum(F(bin(g).count("1"),N)*V(0,0,g) for g in groups0.values())
print("optimal policy expected matches:", opt, "= ratio", opt/9)
print("equals 511/729:", opt/9 == F(511,729))

print("\n== 5. Lemma 7 / Theorem 6 numerics ==")
def group_loss(b, q):
    E = [[0.0]*(b+1) for _ in range(b+1)]
    for m in range(2,b+1):
        for k in range(1,m+1):
            p=(k-1)/m
            E[m][k] = p + p*(E[m-1][k-2] if k>=2 else 0.0) + (1-p)*E[m-1][k-1]
    from math import comb
    return sum(comb(b,K)*q**K*(1-q)**(b-K)*E[b][K] for K in range(b+1))/b

q = math.log(1.5)
G = lambda x: x-1+math.exp(-x)
R = lambda x: math.exp(-x)*(1+x)-1
for b in [50,100,200,400]:
    Mb = group_loss(b,q)
    print(f"b={b}: M_b={Mb:.8f}  G+R/b={G(q)+R(q)/b:.8f}  diff={Mb-(G(q)+R(q)/b):+.2e}")
target = (3*math.log(1.5)-1)/(2*math.e)
print(f"Theorem 6 lower constant (3log(3/2)-1)/(2e) = {target:.8f}")
for d in [100,200,400,800]:
    a = 1-1/d; t = int((1-q)*d)
    qq=1.0; pl=0.0
    for i in range(1,t+1):
        qq = qq-(1-(1-qq)**d)/d
        pl += a**(i-1)*qq/d
    rho_d = 1-(pl + a**t*group_loss(d,qq))
    Fd = 1-a**d
    print(f"d={d}: d*(F-rho_d)={d*(Fd-rho_d):.6f}")
print("All checks done.")
