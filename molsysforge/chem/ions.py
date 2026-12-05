"""Ions the website Membrane Builder offers, and the salt rows of a ``builder: web`` config.

CATALOG is the website's own ion list (``all_ions`` on the step-4 page,
recorded 2026-12-04): CHARMM residue name -> charge. Before step 4 is posted,
the live page's list is compared with it, so a changed catalogue stops the run
instead of being guessed.
"""

from math import gcd

CATALOG = {
    # Cations: alkali, alkaline earth, transition and other metals, ammonium.
    "LIT": 1, "SOD": 1, "POT": 1, "RUB": 1, "CES": 1,
    "BE2P": 2, "MG": 2, "CAL": 2, "SR2P": 2, "BAR": 2, "RA2P": 2,
    "AG1P": 1, "AG2P": 2, "AU1P": 1, "AU3P": 3, "CD2": 2, "CO3P": 3, "CR2P": 2, "CR3P": 3,
    "CU1P": 1, "CU2P": 2, "FE2P": 2, "FE3P": 3, "HG2P": 2, "MN2P": 2, "MN3P": 3, "NI2P": 2,
    "PD2P": 2, "PT2P": 2, "RH3P": 3, "SC3P": 3, "TI1P": 1, "TI3P": 3, "V2P": 2, "V3P": 3,
    "Y3P": 3, "ZN2": 2, "AL3P": 3, "GA3P": 3, "IN3P": 3, "SN2P": 2, "TL3P": 3, "PB2P": 2,
    "BI3P": 3, "LA3P": 3, "CE3P": 3, "PR3P": 3, "ND3P": 3, "PM3P": 3, "SM2P": 2, "SM3P": 3,
    "EU2P": 2, "EU3P": 3, "GD3P": 3, "TB3P": 3, "DY3P": 3, "HO3P": 3, "ER3P": 3, "TU3P": 3,
    "YB2P": 2, "YB3P": 3, "LU3P": 3, "U3P": 3, "PU3P": 3, "NH4": 1,
    # Anions.
    "CLA": -1, "ACET": -1, "ALF4": -1, "CO3": -2, "CO31": -1, "FORA": -1, "MES1": -1, "METO": -1,
    "OH": -1, "PO4": -3, "HPO4": -2, "H2PO4": -1, "SO4": -2, "HSO4": -1,
}

# The page's "Basic Ion Types" (default_ion_resname_map in ions_widget.js).
SIMPLE_SALTS = {"KCl": ("POT", "CLA"), "NaCl": ("SOD", "CLA"), "CaCl2": ("CAL", "CLA"), "MgCl2": ("MG", "CLA")}


def formula_values(cation, anion):
    """(posval, negval) as the website writes them in custom_ion_type[]: anions and
    cations per formula unit (CaCl2: posval 2, negval 1; Na3PO4: posval 1, negval 3)."""
    positive, negative = CATALOG[cation], -CATALOG[anion]
    multiple = positive * negative // gcd(positive, negative)
    return multiple // negative, multiple // positive


def salt_name(row):
    """KCl for a basic salt, otherwise CATION:ANION."""
    for name, pair in SIMPLE_SALTS.items():
        if pair == (row["cation"], row["anion"]):
            return name
    return f"{row['cation']}:{row['anion']}"


def salt_rows(ions):
    """The salt rows of a web ions config, including records written before ``salts`` existed."""
    if isinstance(ions.get("salts"), list):
        return ions["salts"]
    cation, anion = SIMPLE_SALTS[ions["type"]]
    return [{"cation": cation, "anion": anion, "concentration_M": ions["concentration_M"], "neutralizing": True}]


def submission_order(rows):
    """The rows as posted: the neutralizing salt first.

    The website neutralizes with the first row whatever neutral_index says
    (live runs of 2026-12-05: neutral_index 0 and 1 both gave CHARMM
    neutral_index 1), so the chosen salt is moved to the front instead.
    """
    return sorted(rows, key=lambda row: not row["neutralizing"])
