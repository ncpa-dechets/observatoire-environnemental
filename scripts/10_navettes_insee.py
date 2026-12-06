"""
Déplacements domicile-travail (recensement de la population, INSEE), via l'API Melodi.

Jeu DS_RP_NAVETTES_PRINC (« dossier complet ») : actifs occupés de 15 ans ou plus selon le moyen de transport
principal (TRANS) et le lieu de travail (WORK_AREA), pour les recensements 2012, 2017 et 2023 (ou suivants).
Codes TRANS : 1 pas de transport, 2 marche, 3 vélo, 4 deux-roues motorisé, 5 voiture, 6 transports en commun ;
en 2012, vélo et deux-roues motorisé sont réunis (3T4) : la part du vélo n'est publiée qu'à partir de 2017.
WORK_AREA 10 = dans la commune de résidence.

Les parts NCPA sont recalculées sur les effectifs sommés, jamais moyennées. Les effectifs des petites communes
sont des estimations du recensement : à lire avec prudence sous quelques centaines d'actifs.

Usage : python scripts/10_navettes_insee.py
"""
import pandas as pd

from commun import SIREN_NCPA, codes, ecrire_indicateurs, get_json, journal, resume

API = "https://api.insee.fr/melodi/data/DS_RP_NAVETTES_PRINC"
PARTS = {"part_navettes_voiture": ("TRANS", "5"), "part_navettes_tc": ("TRANS", "6"),
         "part_navettes_velo": ("TRANS", "3"), "part_navettes_marche": ("TRANS", "2"),
         "part_travail_commune": ("WORK_AREA", "10")}


def observations() -> pd.DataFrame:
    obs, url, params = [], API, {"GEO": [f"COM-{c}" for c in codes()], "maxResult": 5000}
    while url:
        d = get_json(url, params, pause=2.1)          # l'API publique limite à 30 requêtes par minute
        obs += d.get("observations", [])
        suivant = (d.get("paging") or {}).get("next")
        url, params = (suivant, None) if suivant and suivant != url else (None, None)
    rows = [{**o["dimensions"], "v": o["measures"]["OBS_VALUE_NIVEAU"]["value"]} for o in obs]
    df = pd.DataFrame(rows)
    df = df[(df.EMPSTA_ENQ == "1") & (df.AGE == "Y_GE15") & (df.RP_MEASURE == "POP")]
    df["code_insee"] = df.GEO.str.split("-").str[-1]
    return df


def main():
    df = observations()
    if set(df.code_insee) != set(codes()):
        raise SystemExit(f"Melodi : {df.code_insee.nunique()} communes sur {len(codes())}")
    total = df[(df.TRANS == "_T") & (df.WORK_AREA == "_T")].pivot_table(index="code_insee", columns="TIME_PERIOD",
                                                                          values="v", aggfunc="sum")
    total.loc[SIREN_NCPA] = total.sum()
    lignes = []
    for ind, (dim, code) in PARTS.items():
        autre = "WORK_AREA" if dim == "TRANS" else "TRANS"
        s = df[(df[dim] == code) & (df[autre] == "_T")]
        if s.empty:
            continue
        num = s.pivot_table(index="code_insee", columns="TIME_PERIOD", values="v", aggfunc="sum")
        num.loc[SIREN_NCPA] = num.sum()
        for annee in num.columns:
            for c in num.index:
                t = total.loc[c, annee]
                lignes.append({"code_insee": c, "indicateur": ind, "annee": int(annee),
                               "valeur": num.loc[c, annee] / t * 100 if t else None})
    out = ecrire_indicateurs(lignes, "insee_rp")
    annees = sorted(df.TIME_PERIOD.unique())
    journal("insee_rp", f"recensements {', '.join(annees)}", len(lignes), API,
            f"{total.loc[SIREN_NCPA, annees[-1]]:.0f} actifs occupés résidant dans NCPA en {annees[-1]}")
    resume(out, "insee_rp")


if __name__ == "__main__":
    main()
