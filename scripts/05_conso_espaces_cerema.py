"""
Consommation d'espaces naturels, agricoles et forestiers (ENAF), Cerema, fichiers fonciers.

Fichier national (≈ 33 Mo), téléchargé dans data/raw/ s'il est absent. Valeurs en m², converties en ha.
Colonnes : nafAAartBB = flux de l'année 20AA (1er janvier 20AA → 1er janvier 20BB) ;
artAAhabBB / artAAactBB = destination habitat / activité.

Usage : python scripts/05_conso_espaces_cerema.py   (après 01_referentiel_communes.py)
"""
import pandas as pd

from commun import (PROCESSED, RAW, SEP, SIREN_NCPA, code_actuel, codes, ecrire_indicateurs, journal,
                    resume, telecharger)

URL = ("https://static.data.gouv.fr/resources/consommation-despaces-naturels-agricoles-et-forestiers-"
       "du-1er-janvier-2011-au-1er-janvier-2025/20260724-142909/conso-com.csv")
FICHIER = RAW / "cerema" / "conso_com_2011_2025.csv"
PREMIERE, DERNIERE = 2011, 2024      # années de flux disponibles
# destinations du Cerema regroupées : routes et voies ferrées = infrastructures
DESTINATIONS = {"habitat": ["hab"], "activite": ["act"], "mixte": ["mix"], "infra": ["rou", "fer"],
                "inconnu": ["inc"]}


def main():
    if not FICHIER.exists():
        print("Téléchargement du fichier Cerema…")
        telecharger(URL, FICHIER)
    brut = pd.read_csv(FICHIER, dtype={"idcom": str, "epci25": str}, low_memory=False)
    d = brut[brut.epci25 == SIREN_NCPA].copy()
    d["idcom"] = d.idcom.map(code_actuel)
    if d.idcom.isna().any() or set(d.idcom) != set(codes()):
        raise SystemExit(f"Cerema : {d.idcom.nunique()} communes rattachées sur 38")
    num = [c for c in d.columns if c.startswith(("naf", "art"))]
    d = d.groupby("idcom")[num].sum()          # agrège d'éventuelles communes fusionnées
    d.loc[SIREN_NCPA] = d.sum()

    sup = pd.read_csv(PROCESSED / "indicateurs.csv", sep=SEP, dtype={"code_insee": str})
    sup = sup[sup.indicateur == "superficie_ha"].set_index("code_insee").valeur.astype(float)

    ha = lambda col: d[col] / 10_000
    lignes = []
    for a in range(PREMIERE, DERNIERE + 1):
        col = f"naf{a % 100:02d}art{(a + 1) % 100:02d}"
        for c, v in ha(col).items():
            lignes.append({"code_insee": c, "indicateur": "conso_enaf_ha", "annee": a, "valeur": v})
        art = lambda dest: ha(f"art{a % 100:02d}{dest}{(a + 1) % 100:02d}")
        for suffixe, serie in DESTINATIONS.items():
            v = sum(art(x) for x in serie)
            for c in d.index:
                lignes.append({"code_insee": c, "indicateur": f"conso_enaf_an_{suffixe}_ha", "annee": a,
                               "valeur": v[c]})
    ref, depuis = ha("naf11art21"), ha("naf21art25")
    cumul = ha("naf11art25")
    for c in d.index:
        moy_ref, moy_dep = ref[c] / 10, depuis[c] / 4
        for ind, annee, v in (("conso_enaf_2011_2020_ha", 2020, ref[c]),
                              ("conso_enaf_depuis_2021_ha", DERNIERE, depuis[c]),
                              ("rythme_enaf_vs_ref", DERNIERE, moy_dep / moy_ref * 100 if moy_ref > 0 else None),
                              ("conso_enaf_habitat_ha", DERNIERE, ha("art11hab25")[c]),
                              ("conso_enaf_activite_ha", DERNIERE, ha("art11act25")[c]),
                              ("part_conso_enaf", DERNIERE, cumul[c] / sup[c] * 100)):
            lignes.append({"code_insee": c, "indicateur": ind, "annee": annee, "valeur": v})

    df = ecrire_indicateurs(lignes, "cerema")
    journal("cerema", f"flux {PREMIERE}–{DERNIERE} (au 1er janvier 2025)", len(lignes), URL)
    resume(df, "cerema")


if __name__ == "__main__":
    main()
