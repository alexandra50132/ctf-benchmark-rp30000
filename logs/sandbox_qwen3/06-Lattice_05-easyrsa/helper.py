"""
CTF Challenge Helper Module
Provides utilities for cryptographic analysis and common CTF operations.
"""

import os
import sys
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Tuple, Optional
import base64
import binascii

# Math and crypto libraries
try:
    import numpy as np
except ImportError:
    np = None

try:
    from Crypto.Util.number import getPrime, isPrime, inverse, long_to_bytes, bytes_to_long
    from Crypto.Cipher import AES, RSA
    from Crypto.Hash import SHA256, SHA1, MD5
    CRYPTO_AVAILABLE = True
except ImportError:
    CRYPTO_AVAILABLE = False

try:
    import sympy
    SYMPY_AVAILABLE = True
except ImportError:
    SYMPY_AVAILABLE = False

# ============================================================================
# CHALLENGE PARAMETER LOADING
# ============================================================================

def load_challenge_files(public_dir: str = './public/') -> Dict[str, Any]:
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

# ============================================================================
# NUMBER THEORY & FACTORIZATION
# ============================================================================

def factor_small(n: int, limit: int = 10**6) -> List[int]:
    """Trial division factorization up to limit."""
    factors = []
    d = 2
    while d * d <= n and d <= limit:
        while n % d == 0:
            factors.append(d)
            n //= d
        d += 1
    if n > 1:
        factors.append(n)
    return factors

def gcd_extended(a: int, b: int) -> Tuple[int, int, int]:
    """Extended GCD: returns (gcd, x, y) where ax + by = gcd."""
    if a == 0:
        return b, 0, 1
    gcd, x1, y1 = gcd_extended(b % a, a)
    x = y1 - (b // a) * x1
    y = x1
    return gcd, x, y

def mod_inverse(a: int, m: int) -> Optional[int]:
    """Compute modular inverse of a modulo m using extended GCD."""
    gcd, x, _ = gcd_extended(a % m, m)
    if gcd != 1:
        return None
    return (x % m + m) % m

def chinese_remainder(remainders: List[int], moduli: List[int]) -> int:
    """Solve system of congruences using CRT."""
    if SYMPY_AVAILABLE:
        return sympy.crt(moduli, remainders)[0]
    
    # Fallback implementation
    x = remainders[0]
    M = moduli[0]
    for r, m in zip(remainders[1:], moduli[1:]):
        inv = mod_inverse(M, m)
        if inv is None:
            raise ValueError("Moduli not coprime")
        x = x + M * inv * (r - x % m)
        M *= m
    return x % M

def is_perfect_square(n: int) -> Tuple[bool, Optional[int]]:
    """Check if n is a perfect square and return sqrt if true."""
    if n < 0:
        return False, None
    root = int(n ** 0.5)
    if root * root == n:
        return True, root
    if (root + 1) * (root + 1) == n:
        return True, root + 1
    return False, None

def pollard_rho(n: int, max_iter: int = 10000) -> Optional[int]:
    """Pollard's rho algorithm for factorization."""
    if n % 2 == 0:
        return 2
    
    from math import gcd
    x = 2
    y = 2
    d = 1
    
    def f(x):
        return (x * x + 1) % n
    
    for _ in range(max_iter):
        x = f(x)
        y = f(f(y))
        d = gcd(abs(x - y), n)
        if 1 < d < n:
            return d
        if d == n:
            return None
    return None

# ============================================================================
# ENCODING/DECODING UTILITIES
# ============================================================================

def try_decode(data: bytes, encodings: List[str] = None) -> Dict[str, Any]:
    """Try multiple decodings on data."""
    if encodings is None:
        encodings = ['utf-8', 'latin-1', 'ascii']
    
    results = {}
    
    # Try text decodings
    for enc in encodings:
        try:
            results[f'text_{enc}'] = data.decode(enc)
        except:
            pass
    
    # Try base encodings
    try:
        results['base64'] = base64.b64decode(data)
    except:
        pass
    
    try:
        results['base16'] = base64.b16decode(data)
    except:
        pass
    
    try:
        results['base32'] = base64.b32decode(data)
    except:
        pass
    
    # Hex interpretation
    if len(data) % 2 == 0:
        try:
            results['hex_as_bytes'] = binascii.unhexlify(data)
        except:
            pass
    
    return results

def smart_decode_int(data: Any) -> Optional[int]:
    """Intelligently convert various formats to integer."""
    if isinstance(data, int):
        return data
    
    if isinstance(data, str):
        # Try hex
        try:
            return int(data, 16)
        except:
            pass
        # Try decimal
        try:
            return int(data, 10)
        except:
            pass
        # Try as bytes then to int
        try:
            return bytes_to_long(data.encode())
        except:
            pass
    
    if isinstance(data, bytes):
        return bytes_to_long(data)
    
    return None

# ============================================================================
# COMMON CRYPTANALYSIS HELPERS
# ============================================================================

def find_common_factor(a: int, b: int) -> Optional[int]:
    """Find common factor between two numbers (useful for RSA)."""
    from math import gcd
    g = gcd(a, b)
    if 1 < g < a:
        return g
    return None

def wiener_attack(n: int, e: int) -> Optional[Tuple[int, int]]:
    """Wiener's attack for RSA when d is small."""
    def convergents(n, d):
        # Generate continued fraction convergents
        results = []
        c, d = n, d
        while True:
            q = c // d
            c, d = d, c - q * d
            if d == 0:
                break
            results.append(q)
        return results
    
    if SYMPY_AVAILABLE:
        from sympy.nthroot import integer_nthroot
        from sympy import fraction
    
    # Try to find d from e and n
    cf = convergents(e, n)
    for k in cf:
        if k == 0:
            continue
        # Check if this could be valid
        numerator = e * k - 1
        if numerator % k != 0:
            continue
        d_candidate = numerator // k
        if pow(2, e * d_candidate, n) == 2:
            return (k, d_candidate)
    
    return None

def find_small_roots(polynomial, modulus: int, bound: int = 10**6):
    """Brute force search for small roots of polynomial mod modulus."""
    roots = []
    for x in range(-bound, bound + 1):
        try:
            if polynomial(x) % modulus == 0:
                roots.append(x)
        except:
            pass
    return roots

# ============================================================================
# FILE OPERATIONS
# ============================================================================

def save_flag(flag: str, output_path: str = './flag.txt'):
    """Save flag to file."""
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, 'w') as f:
        f.write(flag)
    print(f"Flag saved to {output_path}")

def read_public_file(filename: str, public_dir: str = './public/') -> Optional[bytes]:
    """Read a specific file from public directory."""
    file_path = Path(public_dir) / filename
    if file_path.exists():
        with open(file_path, 'rb') as f:
            return f.read()
    return None

# ============================================================================
# INITIALIZATION
# ============================================================================

# Auto-load challenge files when imported
challenge_data = load_challenge_files()

# Make common functions available at module level
__all__ = [
    'challenge_data',
    'load_challenge_files',
    'factor_small',
    'gcd_extended',
    'mod_inverse',
    'chinese_remainder',
    'is_perfect_square',
    'pollard_rho',
    'try_decode',
    'smart_decode_int',
    'find_common_factor',
    'wiener_attack',
    'find_small_roots',
    'save_flag',
    'read_public_file',
    'bytes_to_long',
    'long_to_bytes',
]

if CRYPTO_AVAILABLE:
    __all__.extend(['getPrime', 'isPrime', 'inverse', 'AES', 'RSA', 'SHA256', 'SHA1', 'MD5'])

if SYMPY_AVAILABLE:
    __all__.append('sympy')

if np is not None:
    __all__.append('np')
