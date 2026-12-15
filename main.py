"""Sum of all positive divisors sigma(X) for up to 128 integers X < 2^62.

Reads the single /input/<id>.in file (MAKEFUN_INPUT_DIR overrides the
directory for local grading) and writes /output/<id>.out, one sigma
value per line in input order.  Python 3.13, standard library only.

Method, cheapest test first:
- one gcd against the primorial of the primes below 1000 finds every
  small prime factor at once (the common case has none);
- perfect squares (prime squares are rho's slow case) via isqrt;
- primality by Miller-Rabin bases deterministic below 2^64, so strong
  pseudoprimes and Carmichael numbers are judged correctly;
- hard composites split by Pollard's rho with Brent's cycle search, a
  batched gcd every 128 steps, inner loop unrolled by eight, and a
  deterministic constant sequence, so both graded runs agree byte for
  byte.
"""

import os
from math import gcd, isqrt


def _sieve(limit):
    flags = bytearray(b"\x01") * limit
    flags[0:2] = b"\x00\x00"
    for i in range(2, isqrt(limit) + 1):
        if flags[i]:
            flags[i * i:limit:i] = b"\x00" * len(range(i * i, limit, i))
    return [i for i in range(limit) if flags[i]]


SMALL_PRIMES = _sieve(1000)
PRIMORIAL = 1
for _p in SMALL_PRIMES:
    PRIMORIAL *= _p


def is_prime(n):
    """Deterministic Miller-Rabin for n < 2^64 (n has no factor < 1000
    on every call path here, but small n is handled too)."""
    if n < 2:
        return False
    for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if n % p == 0:
            return n == p
    d = n - 1
    s = (d & -d).bit_length() - 1
    d >>= s
    # Bases 2, 7, 61 decide n < 2^32; the seven bases decide n < 2^64.
    bases = (2, 7, 61) if n < 4294967296 else (
        2, 325, 9375, 28178, 450775, 9780504, 1795265022)
    for a in bases:
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def rho(n):
    """One nontrivial factor of composite n, by Brent's Pollard rho.

    Deterministic: start 2, constants c = 1, 2, 3, ... until a split
    succeeds (some n close the cycle without a factor for c = 1).
    """
    if n % 2 == 0:
        return 2
    c = 1
    while True:
        y = 2
        r = 1
        q = 1
        g = 1
        ys = y
        x = y
        while g == 1:
            x = y
            for _ in range(r):
                y = (y * y + c) % n
            k = 0
            while k < r and g == 1:
                ys = y
                steps = r - k
                if steps > 128:
                    steps = 128
                # Batched gcd: fold x - y into q (reduced once per
                # unrolled block of eight), one gcd per batch of 128.
                full, rem = divmod(steps, 8)
                for _ in range(full):
                    y = (y * y + c) % n
                    q *= x - y
                    y = (y * y + c) % n
                    q *= x - y
                    y = (y * y + c) % n
                    q *= x - y
                    y = (y * y + c) % n
                    q *= x - y
                    y = (y * y + c) % n
                    q *= x - y
                    y = (y * y + c) % n
                    q *= x - y
                    y = (y * y + c) % n
                    q *= x - y
                    y = (y * y + c) % n
                    q *= x - y
                    q %= n
                for _ in range(rem):
                    y = (y * y + c) % n
                    q = q * (x - y) % n
                g = gcd(q, n)
                k += 128
            r <<= 1
        if g == n:
            # The batch product vanished mod n; replay it step by step.
            g = 1
            while g == 1:
                ys = (ys * ys + c) % n
                g = gcd(x - ys, n)
            if g == n:
                c += 1
                continue
        return g


def factor(n, out):
    """Append the prime factors of n (with multiplicity) to out.

    n > 1 and has no prime factor below 1000.
    """
    root = isqrt(n)
    if root * root == n:
        factor(root, out)
        factor(root, out)
        return
    if is_prime(n):
        out.append(n)
        return
    d = rho(n)
    factor(d, out)
    factor(n // d, out)


_cache = {}


def sigma(n):
    """Sum of all positive divisors of n, 1 and n included."""
    hit = _cache.get(n)
    if hit is not None:
        return hit
    m = n
    fac = []
    g = gcd(m, PRIMORIAL)
    if g > 1:
        # g is the squarefree product of n's distinct prime factors
        # below 1000; divide each out of m with its full multiplicity.
        for p in SMALL_PRIMES:
            if p * p > g:
                break
            if g % p == 0:
                while m % p == 0:
                    fac.append(p)
                    m //= p
                while g % p == 0:
                    g //= p
        if g > 1:
            # One prime factor below 1000 remains in g itself.
            while m % g == 0:
                fac.append(g)
                m //= g
    if m > 1:
        factor(m, fac)
    counts = {}
    for p in fac:
        counts[p] = counts.get(p, 0) + 1
    total = 1
    for p, e in counts.items():
        total *= (p ** (e + 1) - 1) // (p - 1)
    _cache[n] = total
    return total


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    name = next(f for f in os.listdir(in_dir) if f.endswith(".in"))
    with open(os.path.join(in_dir, name), "rb") as fh:
        nums = list(map(int, fh.read().split()))
    xs = nums[1:1 + nums[0]]
    text = "\n".join(str(sigma(x)) for x in xs) + "\n"
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, name[:-3] + ".out"), "w") as fh:
        fh.write(text)


if __name__ == "__main__":
    main()
