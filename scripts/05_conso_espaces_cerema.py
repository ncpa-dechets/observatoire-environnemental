"""
Consommation d'espaces naturels, agricoles et forestiers (ENAF), Cerema, fichiers fonciers.

Fichier national (≈ 33 Mo), téléchargé dans data/raw/ s'il est absent. Valeurs en m², converties en ha.
Colonnes : nafAAartBB = flux de l'année 20AA (1er janvier 20AA → 1er janvier 20BB) ;
artAAhabBB / artAAactBB = destination habitat / activité.

Le Cerema publie chaque année un nouveau jeu (« … du 1er janvier 2011 au 1er janvier 20NN »), à une nouvelle adresse :
le plus récent est cherché sur data.gouv.fr, les noms de colonnes et la dernière année en découlent. Repli sur le
millésime connu si la recherche échoue ; arrêt clair si le nouveau fichier n'a plus les colonnes attendues.

Usage : python scripts/05_conso_espaces_cerema.py   (après 01_referentiel_communes.py)
"""
import re

import pandas as pd

from commun import (PROCESSED, RAW, SEP, SIREN_NCPA, code_actuel, codes, ecrire_indicateurs, get_json, journal,
                    resume, telecharger)

RECHERCHE = "https://www.data.gouv.fr/api/1/datasets/"
TITRE = re.compile(r"espaces naturels, agricoles et forestiers du 1er janvier 2011 au 1er janvier (\d{4})", re.I)
REPLI = (2025, "https://static.data.gouv.fr/resources/consommation-despaces-naturels-agricoles-et-forestiers-"
               "du-1er-janvier-2011-au-1er-janvier-2025/20260724-142909/conso-com.csv")
PREMIERE = 2011                      # première année de flux
# destinations du Cerema regroupées : routes et voies ferrées = infrastructures
DESTINATIONS = {"habitat": ["hab"], "activite": ["act"], "mixte": ["mix"], "infra": ["rou", "fer"],
                "inconnu": ["inc"]}


def millesime() -> tuple[int, str]:
    """(année du 1er janvier qui clôt la série, URL du fichier communal conso-com.csv) du dernier jeu du Cerema."""
    try:
        r = get_json(RECHERCHE, {"q": "consommation d'espaces naturels agricoles et forestiers 1er janvier 2011",
                                 "page_size": 50})["data"]
    except (SystemExit, KeyError) as e:
        print(f"  Cerema : recherche impossible ({e}), millésime de repli {REPLI[0]}")
        return REPLI
    trouves = []
    for d in r:
        m = TITRE.search(d.get("title", ""))
        if m and (d.get("organization") or {}).get("name") == "Cerema":
            urls = [x["url"] for x in d.get("resources", []) if x["url"].endswith("/conso-com.csv")]
            if urls:
                trouves.append((int(m.group(1)), urls[0]))
    if not trouves:
        print(f"  Cerema : aucun jeu « 2011 au 1er janvier 20NN » avec conso-com.csv, millésime de repli {REPLI[0]}")
        return REPLI
    return max(trouves)


def main():
    fin, url = millesime()
    dern = fin - 1                                   # dernière année de flux
    aa = f"{fin % 100:02d}"
    fichier = RAW / "cerema" / f"conso_com_2011_{fin}.csv"
    if not fichier.exists():
        print(f"Téléchargement du fichier Cerema ({PREMIERE}–{dern})…")
        telecharger(url, fichier)
    brut = pd.read_csv(fichier, dtype=str, low_memory=False)
    epci = sorted(c for c in brut.columns if re.fullmatch(r"epci\d\d", c))
    attendues = {"idcom", f"naf11art{aa}", f"naf21art{aa}", f"art11hab{aa}", f"art11act{aa}", "naf11art21"}
    if not epci or attendues - set(brut.columns):
        raise SystemExit(f"Cerema {fin} : colonnes attendues absentes {sorted(attendues - set(brut.columns))} "
                         f"(epci : {epci}) ; le format du fichier a changé")
    num = [c for c in brut.columns if c.startswith(("naf", "art"))]
    brut[num] = brut[num].apply(pd.to_numeric)
    d = brut[brut[epci[-1]] == SIREN_NCPA].copy()
    d["idcom"] = d.idcom.map(code_actuel)
    if d.idcom.isna().any() or set(d.idcom) != set(codes()):
        raise SystemExit(f"Cerema : {d.idcom.nunique()} communes rattachées sur {len(codes())}")
    num = [c for c in d.columns if c.startswith(("naf", "art"))]
    d = d.groupby("idcom")[num].sum()          # agrège d'éventuelles communes fusionnées
    d.loc[SIREN_NCPA] = d.sum()

    sup = pd.read_csv(PROCESSED / "indicateurs.csv", sep=SEP, dtype={"code_insee": str})
    sup = sup[sup.indicateur == "superficie_ha"].set_index("code_insee").valeur.astype(float)

    ha = lambda col: d[col] / 10_000
    lignes = []
    for a in range(PREMIERE, dern + 1):
        col = f"naf{a % 100:02d}art{(a + 1) % 100:02d}"
        for c, v in ha(col).items():
            lignes.append({"code_insee": c, "indicateur": "conso_enaf_ha", "annee": a, "valeur": v})
        art = lambda dest: ha(f"art{a % 100:02d}{dest}{(a + 1) % 100:02d}")
        for suffixe, serie in DESTINATIONS.items():
            v = sum(art(x) for x in serie)
            for c in d.index:
                lignes.append({"code_insee": c, "indicateur": f"conso_enaf_an_{suffixe}_ha", "annee": a,
                               "valeur": v[c]})
    ref, depuis = ha("naf11art21"), ha(f"naf21art{aa}")
    cumul = ha(f"naf11art{aa}")
    for c in d.index:
        moy_ref, moy_dep = ref[c] / 10, depuis[c] / (dern - 2020)
        for ind, annee, v in (("conso_enaf_2011_2020_ha", 2020, ref[c]),
                              ("conso_enaf_depuis_2021_ha", dern, depuis[c]),
                              ("rythme_enaf_vs_ref", dern, moy_dep / moy_ref * 100 if moy_ref > 0 else None),
                              ("conso_enaf_habitat_ha", dern, ha(f"art11hab{aa}")[c]),
                              ("conso_enaf_activite_ha", dern, ha(f"art11act{aa}")[c]),
                              ("part_conso_enaf", dern, cumul[c] / sup[c] * 100)):
            lignes.append({"code_insee": c, "indicateur": ind, "annee": annee, "valeur": v})

    df = ecrire_indicateurs(lignes, "cerema")
    journal("cerema", f"flux {PREMIERE}–{dern} (au 1er janvier {fin})", len(lignes), url)
    resume(df, "cerema")


if __name__ == "__main__":
    main()
