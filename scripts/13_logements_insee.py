"""
Logements (recensement de la population, INSEE), via l'API Melodi.

Jeu DS_RP_LOGEMENT_PRINC (« dossier complet »), recensements 2012, 2017 et 2023 (ou suivants). Mesure DWELLINGS.
Dimensions utilisées, toutes les autres à « _T » (ensemble) :
- OCS : DW_MAIN résidences principales, DW_SEC_DW_OCC résidences secondaires et logements occasionnels, DW_VAC vacants ;
- NRG_SRC (résidences principales) : combustible principal, OIL = fioul ;
- CARS (résidences principales = ménages) : C0 = aucune voiture ;
- BUILD_END (résidences principales) : période d'achèvement. Les périodes détaillées (avant 1919, 1919-1945, 1946-1970,
  1971-1990, 1991-2005, 2006 et après) ne sont publiées qu'à partir de 2017 : la part d'avant 1971 commence en 2017.

Les parts NCPA sont recalculées sur les effectifs sommés, jamais moyennées. Source distincte de `insee_rp` (navettes) :
chaque script remplace toutes les lignes de sa source.

Usage : python scripts/13_logements_insee.py
"""
import pandas as pd

from commun import SIREN_NCPA, codes, ecrire_indicateurs, get_json, journal, resume

API = "https://api.insee.fr/melodi/data/DS_RP_LOGEMENT_PRINC"
DIMS = ["OCS", "NRG_SRC", "CARS", "BUILD_END", "TDW", "TSH", "CARPARK", "NOR", "L_STAY"]
AVANT_1971 = ["Y_LT1919", "Y1919T1945", "Y1946T1970"]
PERIODES = AVANT_1971 + ["Y1971T1990", "Y1991T2005", "Y2006TAAAA"]


def observations() -> pd.DataFrame:
    """Par lots de 10 communes (≈ 2 900 observations) : au-delà de maxResult, l'API ne donne pas de page suivante."""
    obs, tous, maxi = [], codes(), 5000
    for i in range(0, len(tous), 10):
        d = get_json(API, {"GEO": [f"COM-{c}" for c in tous[i:i + 10]], "maxResult": maxi},
                     pause=2.1)                   # l'API publique limite à 30 requêtes par minute
        lot = d.get("observations", [])
        if len(lot) >= maxi:
            raise SystemExit(f"Melodi : lot tronqué à {maxi} observations, réduire la taille des lots")
        obs += lot
    df = pd.DataFrame([{**o["dimensions"], "v": o["measures"]["OBS_VALUE_NIVEAU"]["value"]} for o in obs])
    df = df[df.RP_MEASURE == "DWELLINGS"].copy()
    for d in DIMS:
        if d not in df:
            df[d] = "_T"
    df["code_insee"] = df.GEO.str.split("-").str[-1]
    return df


def effectif(df: pd.DataFrame, **dims) -> pd.DataFrame:
    """Logements par commune (lignes) et année (colonnes) pour les modalités demandées, le reste à l'ensemble ;
    une liste de modalités est sommée. Ligne NCPA = somme des communes."""
    m = pd.Series(True, index=df.index)
    for d in DIMS:
        v = dims.get(d, "_T")
        m &= df[d].isin(v) if isinstance(v, list) else df[d] == v
    t = df[m].pivot_table(index="code_insee", columns="TIME_PERIOD", values="v", aggfunc="sum")
    if isinstance(dims.get("BUILD_END"), list):     # une période absente une année (2012) : pas de total partiel
        n = df[m].pivot_table(index="code_insee", columns="TIME_PERIOD", values="BUILD_END", aggfunc="nunique")
        t = t.where(n == len(dims["BUILD_END"]))
    t.loc[SIREN_NCPA] = t.sum(min_count=len(t))
    return t


def main():
    df = observations()
    if set(df.code_insee) != set(codes()):
        raise SystemExit(f"Melodi : {df.code_insee.nunique()} communes sur {len(codes())}")
    rp = effectif(df, OCS="DW_MAIN")
    tot = effectif(df)
    series = {
        "nb_logements": (tot, None),
        "part_res_secondaires": (effectif(df, OCS="DW_SEC_DW_OCC"), tot),
        "part_logements_vacants": (effectif(df, OCS="DW_VAC"), tot),
        "part_rp_fioul": (effectif(df, OCS="DW_MAIN", NRG_SRC="OIL"), rp),
        "part_menages_sans_voiture": (effectif(df, OCS="DW_MAIN", CARS="C0"), rp),
        "part_rp_avant_1971": (effectif(df, OCS="DW_MAIN", BUILD_END=AVANT_1971),
                               effectif(df, OCS="DW_MAIN", BUILD_END=PERIODES)),
    }
    lignes = []
    for ind, (num, den) in series.items():
        for annee in num.columns:
            for c in num.index:
                n = num.loc[c, annee]
                if den is None:
                    v = n
                else:
                    d = den.loc[c, annee] if annee in den.columns else None
                    v = n / d * 100 if pd.notna(n) and pd.notna(d) and d else None
                if pd.isna(v):
                    continue                     # année non publiée pour cet indicateur
                lignes.append({"code_insee": c, "indicateur": ind, "annee": int(annee), "valeur": v})
    out = ecrire_indicateurs(lignes, "insee_logement")
    annees = sorted(df.TIME_PERIOD.unique())
    journal("insee_logement", f"recensements {', '.join(annees)}", len(lignes), API,
            f"{tot.loc[SIREN_NCPA, annees[-1]]:.0f} logements dans NCPA en {annees[-1]}")
    resume(out, "insee_logement")


if __name__ == "__main__":
    main()
