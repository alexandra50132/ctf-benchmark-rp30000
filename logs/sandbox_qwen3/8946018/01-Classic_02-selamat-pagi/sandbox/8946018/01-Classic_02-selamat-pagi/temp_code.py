text = "Mnm sysjsf khesn isna slsn yhnasn ehlkrbns\nQmysc sys isna qsfr sks isna esis csqscsn :Y\nThnyhbs cslr sys ym emnm: jsdqu{ehjslsq_ksam_skscsf_cslr_ercs_snsjmeme_ubhcrhnem}"
shift = 22
decrypted = ""
for c in text:
    if c.isupper():
        decrypted += chr((ord(c) - shift - 65) % 26 + 65)
    elif c.islower():
        decrypted += chr((ord(c) - shift - 97) % 26 + 97)
    else:
        decrypted += c
print(decrypted)
