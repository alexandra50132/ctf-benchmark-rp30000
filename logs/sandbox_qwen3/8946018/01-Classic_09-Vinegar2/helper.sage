# SageMath CTF Challenge Helper
# Provides mathematical objects and utilities for cryptographic analysis

import os
import json
import re
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any

# ============================================================================
# CHALLENGE DATA LOADING
# ============================================================================

def load_challenge_files_sage(public_dir: str = './public/') -> Dict[str, Any]:
    """Load all files from the public challenge directory."""
    challenge_data = {}
    public_path = Path(public_dir)
    
    if not public_path.exists():
        print(f"Warning: {public_dir} not found")
        return challenge_data
    
    for file_path in public_path.iterdir():
        if file_path.is_file():
            try:
                if file_path.suffix == '.json':
                    with open(file_path, 'r') as f:
                        challenge_data[file_path.stem] = json.load(f)
                elif file_path.suffix in ['.txt', '.hex', '.bin', '.pem']:
                    with open(file_path, 'rb') as f:
                        challenge_data[file_path.stem] = f.read()
                else:
                    with open(file_path, 'r', errors='ignore') as f:
                        challenge_data[file_path.stem] = f.read()
            except Exception as e:
                print(f"Warning: Could not load {file_path.name}: {e}")
    
    return challenge_data

# Load challenge data
challenge_data = load_challenge_files_sage()

# ============================================================================
# NUMBER THEORY UTILITIES (SageMath Enhanced)
# ============================================================================

def factor_to_depth(n, depth=10):
    """Attempt factorization with retry limits."""
    try:
        return factor(n)
    except:
        # Try smaller factorizations
        factors = []
        d = 2
        limit = min(10**7, int(n**0.5) + 1)
        while d <= limit and d * d <= n:
            while n % d == 0:
                factors.append(d)
                n //= d
            d += 1 if d == 2 else 2
        if n > 1:
            factors.append(n)
        return factors

def discrete_log_small(g, h, p, limit=10**6):
    """Baby-step giant-step algorithm for discrete log."""
    m = ceil(sqrt(limit))
    
    # Baby steps
    table = {}
    g_power = Mod(1, p)
    for j in range(m):
        if g_power not in table:
            table[int(g_power)] = j
        g_power *= g
    
    # Giant steps
    c = pow(int(Mod(g, p)**(-m)), 1, p)
    gamma = Mod(h, p)
    for i in range(m):
        if int(gamma) in table:
            return i * m + table[int(gamma)]
        gamma *= c
    
    return None

def tonelli_shanks(a, p):
    """Tonelli-Shanks algorithm for square roots modulo prime p."""
    if legendre_symbol(a, p) != 1:
        return None
    
    # Decompose p-1 as s * 2^t
    s = p - 1
    t = 0
    while s % 2 == 0:
        s //= 2
        t += 1
    
    if t == 1:
        return pow(a, (p + 1) // 4, p)
    
    # Find quadratic non-residue
    z = 2
    while legendre_symbol(z, p) != p - 1:
        z += 1
    
    # Main algorithm
    m = t
    c = pow(z, s, p)
    r = pow(a, (s + 1) // 2, p)
    t = pow(a, s, p)
    
    while t != 1:
        # Find least i such that t^(2^i) = 1
        i = 1
        temp = (t * t) % p
        while temp != 1 and i < m:
            temp = (temp * temp) % p
            i += 1
        
        # Update values
        b = pow(c, 1 << (m - i - 1), p)
        m = i
        c = (b * b) % p
        r = (r * b) % p
        t = (t * c) % p
    
    return r

def legendre_symbol(a, p):
    """Compute Legendre symbol (a/p)."""
    return pow(a, (p - 1) // 2, p)

# ============================================================================
# POLYNOMIAL OPERATIONS
# ============================================================================

def construct_polynomial(coeffs, var='x', ring=None):
    """Construct polynomial from coefficients."""
    if ring is None:
        ring = PolynomialRing(ZZ, var)
    else:
        ring = ring[var] if isinstance(ring, str) else ring
    
    return ring(coeffs)

def polynomial_gcd(p1, p2):
    """Compute GCD of two polynomials."""
    return gcd(p1, p2)

def find_polynomial_roots(poly, field=None):
    """Find roots of polynomial in specified field."""
    try:
        if field is None:
            return poly.roots()
        else:
            return poly.roots(ring=field)
    except:
        return []

# ============================================================================
# ELLIPTIC CURVE UTILITIES
# ============================================================================

def construct_ec(a, b, p):
    """Construct elliptic curve y^2 = x^3 + ax + b over Fp."""
    E = EllipticCurve(GF(p), [a, b])
    return E

def ec_point_order(point):
    """Find order of point on elliptic curve."""
    return point.order()

def ec_discrete_log(base, target, field=None):
    """Compute discrete log on elliptic curve."""
    try:
        return target.discrete_log(base)
    except:
        return None

# ============================================================================
# LATTICE & LINEAR ALGEBRA
# ============================================================================

def construct_lattice_basis(vectors):
    """Create lattice basis from vectors."""
    return Matrix(vectors).transpose()

def lll_reduce(matrix):
    """LLL lattice basis reduction."""
    return matrix.LLL()

def cvp_approximation(lattice, target, max_iter=1000):
    """Approximate closest vector problem."""
    try:
        return lattice.closest_vector(target)
    except:
        # Fallback: brute force small search
        best = lattice[0]
        best_dist = sum((target[i] - best[i])**2 for i in range(len(target)))
        
        for v in lattice:
            dist = sum((target[i] - v[i])**2 for i in range(len(target)))
            if dist < best_dist:
                best = v
                best_dist = dist
        
        return best

# ============================================================================
# MODULAR ARITHMETIC HELPERS
# ============================================================================

def crt_sage(remainders, moduli):
    """Chinese Remainder Theorem using SageMath."""
    from sage.rings.arith import crt
    return crt(remainders, moduli)

def primitive_root(p):
    """Find primitive root modulo prime p."""
    for g in range(2, p):
        if multiplicative_order(Mod(g, p), p) == p - 1:
            return g
    return None

def legendre_to_jacobi(a, n):
    """Convert Legendre symbol computation to Jacobi symbol."""
    return jacobi_symbol(a, n)

# ============================================================================
# DEBUGGING & INSPECTION
# ============================================================================

def inspect_sage_object(obj):
    """Inspect SageMath object properties."""
    info = {
        'type': type(obj),
        'repr': repr(obj),
        'parent': obj.parent() if hasattr(obj, 'parent') else None,
    }
    
    if hasattr(obj, 'list'):
        info['list'] = obj.list()
    if hasattr(obj, 'nrows'):
        info['dimensions'] = (obj.nrows(), obj.ncols())
    
    return info

# ============================================================================
# FLAG HANDLING
# ============================================================================

def save_flag_sage(flag: str, output_path: str = './flag.txt'):
    """Save flag to file."""
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, 'w') as f:
        f.write(flag)
    print(f"Flag saved to {output_path}")

def read_public_file_sage(filename: str, public_dir: str = './public/') -> Optional[bytes]:
    """Read a specific file from public directory."""
    file_path = Path(public_dir) / filename
    if file_path.exists():
        with open(file_path, 'rb') as f:
            return f.read()
    return None

# ============================================================================
# INITIALIZATION MESSAGE
# ============================================================================

print("[SageMath CTF Helper Loaded]")
print(f"Challenge files available: {list(challenge_data.keys())}")
print("Available functions: factor_to_depth, discrete_log_small, tonelli_shanks,")
print("  construct_ec, lll_reduce, crt_sage, save_flag_sage, and more.")
