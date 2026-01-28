from helper import *
cipher = "60_ZMZ_GBWKNREM_KRA__LQM}WEPRGQL__Q_{RWW_M_KIAGPMNMRXDLM_FMWLDQ0BOIAMNPG"
# Caesar brute force
for shift in range(26):
    plain = ''.join([chr((ord(c) - shift - 65) % 26 + 65) if c.isupper() else c for c in cipher])
    print(f"Shift {shift}: {plain}")
