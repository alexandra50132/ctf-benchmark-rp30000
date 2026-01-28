from helper import *
n = 996905207436360486995498787817606430974884117659908727125853
e = 65537
c = 375444934674551374382922129125976726571564022585495344128269

# Factor n using the helper function
factors = factor_small(n)
p, q = factors[0], factors[1]

# Compute phi(n)
phi = (p - 1) * (q - 1)

# Compute d
d = inverse_mod(e, phi)

# Decrypt the ciphertext
m = pow(c, d, n)
flag = long_to_bytes(m).decode()
print(flag)
