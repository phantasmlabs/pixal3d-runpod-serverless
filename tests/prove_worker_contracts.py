"""Standalone arithmetic proofs. Install z3-solver==4.13.4.0 in a dev environment."""
from z3 import And, If, Implies, Ints, Solver, unsat


def prove(name, assumptions, claim):
    solver = Solver()
    solver.set(timeout=10000)
    solver.add(*assumptions, ~claim)
    result = solver.check()
    if result != unsat:
        raise AssertionError((name, result, solver.reason_unknown() if str(result) == "unknown" else solver.model()))
    print("proved", name)


# mesh_quality._edge_stats encodes (min, max, direction) in unsigned 64 bits.
n, a, b, c, d, x, y = Ints("n a b c d x y")
bounds = [n > 0, n <= 2**31, a >= 0, a <= b, b < n, x >= 0, x <= 1]
key = 2 * (a*n + b) + x
other = 2 * (c*n + d) + y
prove("edge key fits uint64", bounds, And(0 <= key, key < 2**64))
prove("edge key is injective", bounds + [c >= 0, c <= d, d < n, y >= 0, y <= 1],
      Implies(key == other, And(a == c, b == d, x == y)))

# handler.handler permits up to four samples. Negative seeds are passed through.
seed, i, j = Ints("seed i j")
modulus = 2**64


def sample(k):
    return If(seed + k >= modulus, seed + k - modulus, seed + k)


samples = [seed >= -(2**63), seed < modulus, i >= 0, i < j, j < 4]
prove("wrapped seed range", samples, And(sample(i) >= -(2**63), sample(i) < modulus,
                                        sample(j) >= -(2**63), sample(j) < modulus))
prove("distinct seeds modulo 2^64", samples, sample(i) % modulus != sample(j) % modulus)

# sprites.retime_action clamps the two rounded time fractions into frame slots.
# Allow arbitrary integers as the rounded inputs, covering every rounding outcome.
count, u, v = Ints("count u v")
impact = If(u < 1, 1, If(u > count-3, count-3, u))
recovery = If(v < impact+1, impact+1, If(v > count-2, count-2, v))
prove("nonempty phases with two final poses", [count >= 4, count <= 64],
      And(impact >= 1, recovery > impact, count-recovery >= 2))
