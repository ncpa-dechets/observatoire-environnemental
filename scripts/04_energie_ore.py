"""
Énergie : consommations d'électricité et de gaz par commune (Agence ORE) et installations de
production d'électricité (registre national, ODRÉ).

- Une valeur dont une maille est secrétisée est marquée « partiel » (jamais complétée par 0).
- Une commune sans réseau de gaz n'a pas de valeur de gaz.
- La couverture renouvelable rapporte la production injectée à la dernière consommation publiée.

Usage : python scripts/04_energie_ore.py   (après 01_referentiel_communes.py)
"""
import json
import re

import pandas as pd

from commun import (AUJOURDHUI, PROCESSED, RAW, SEP, SIREN_NCPA, code_actuel, codes, ecrire_indicateurs, get_json,
                    journal, resume)

ORE = ("https://opendata.agenceore.fr/data-fair/api/v1/datasets/"
       "consommation-annuelle-d-electricite-et-gaz-par-commune/lines")
# registre national au 31 décembre, un jeu ODRÉ par année (…-agrege-3112AA) : le plus récent est lu dans le catalogue
CATALOGUE_ODRE = "https://odre.opendatasoft.com/api/explore/v2.1/catalog/datasets"
PREFIXE_REGISTRE = "registre-national-installation-production-stockage-electricite-agrege"
REGISTRE_REPLI = 2025           # millésime connu, si le catalogue ne répond pas
FILIERES_ENR = {"SOLAI", "EOLIE", "HYDLQ", "BIOEN", "MARIN", "GEOTH"}
SECTEURS = {"RESIDENTIEL": "residentiel", "TERTIAIRE": "tertiaire", "INDUSTRIE": "industrie",
            "AGRICULTURE": "agriculture", "INCONNU": "non_affecte"}   # code_grand_secteur → suffixe


def consommations() -> pd.DataFrame:
    lignes, params = [], {"code_epci_eq": SIREN_NCPA, "size": 5000,
                          "select": "annee,code_commune,filiere,code_grand_secteur,conso_totale_mwh,"
                                    "nombre_de_mailles_secretisees,operateur"}
    url = ORE
    while url:
        r = get_json(url, params)
        lignes += r["results"]
        url, params = r.get("next"), None
    d = pd.DataFrame(lignes)
    (RAW / "ore").mkdir(parents=True, exist_ok=True)
    d.to_csv(RAW / "ore" / f"{AUJOURDHUI}.csv", sep=SEP, index=False)
    d["code_commune"] = d.code_commune.map(code_actuel)       # anciens codes → commune actuelle
    if d.code_commune.isna().any():
        raise SystemExit("Agence ORE : communes hors référentiel")
    d["annee"] = d.annee.astype(int)
    d["secret"] = d.nombre_de_mailles_secretisees.fillna(0).astype(float) > 0
    return d


def millesime_registre() -> int:
    """Dernière année du registre au 31 décembre publiée sur ODRÉ."""
    try:
        r = get_json(CATALOGUE_ODRE, {"where": f'startswith(dataset_id, "{PREFIXE_REGISTRE}-3112")',
                                      "select": "dataset_id", "limit": 100})
        annees = [2000 + int(m.group(1)) for d in r["results"]
                  if (m := re.fullmatch(rf"{PREFIXE_REGISTRE}-3112(\d\d)", d["dataset_id"]))]
    except (SystemExit, KeyError) as e:
        print(f"  ODRÉ : catalogue illisible ({e}), registre de repli {REGISTRE_REPLI}")
        return REGISTRE_REPLI
    if not annees:
        print(f"  ODRÉ : aucun registre au 31 décembre dans le catalogue, repli {REGISTRE_REPLI}")
        return REGISTRE_REPLI
    return max(annees)


def url_registre(annee: int) -> str:
    return f"{CATALOGUE_ODRE}/{PREFIXE_REGISTRE}-3112{annee % 100:02d}/records"


def registre(annee: int) -> pd.DataFrame:
    lignes, debut = [], 0
    while True:
        r = get_json(url_registre(annee), {"where": f'codeepci="{SIREN_NCPA}"', "limit": 100, "offset": debut})
        lignes += r["results"]
        debut += 100
        if debut >= r["total_count"]:
            break
    (RAW / "odre").mkdir(parents=True, exist_ok=True)
    (RAW / "odre" / f"{AUJOURDHUI}.json").write_text(json.dumps(lignes, ensure_ascii=False), encoding="utf-8")
    return pd.DataFrame(lignes)


def main():
    pop = pd.read_csv(PROCESSED / "indicateurs.csv", sep=SEP, dtype={"code_insee": str})
    pop = pop[pop.indicateur == "population"].sort_values("annee").groupby("code_insee").valeur.last().astype(float)
    tous = codes()

    # ---------- consommations ----------
    d = consommations()
    lignes = []
    for (fil, ind) in (("Electricité", "conso_elec_mwh"), ("Gaz", "conso_gaz_mwh")):
        s = d[d.filiere == fil]
        g = s.groupby(["code_commune", "annee"]).agg(v=("conso_totale_mwh", "sum"), secret=("secret", "any"))
        for (c, a), r in g.iterrows():
            lignes.append({"code_insee": c, "indicateur": ind, "annee": a, "valeur": r.v,
                           "statut": "partiel" if r.secret else ""})
        for a, ga in g.groupby(level="annee"):
            manque = set(tous) - set(ga.index.get_level_values(0))
            partiel = ga.secret.any() or (fil == "Electricité" and bool(manque))
            lignes.append({"code_insee": SIREN_NCPA, "indicateur": ind, "annee": a, "valeur": ga.v.sum(),
                           "statut": "partiel" if partiel else ""})

    # électricité + gaz : total et détail par grand secteur (mêmes lignes, donc somme des secteurs = total)
    communes_elec = {a: set(g.code_commune) for a, g in d[d.filiere == "Electricité"].groupby("annee")}
    totaux = [("conso_elec_gaz_mwh", d)] + [(f"conso_{s}_mwh", d[d.code_grand_secteur == k])
                                           for k, s in SECTEURS.items()]
    for ind, s in totaux:
        g = s.groupby(["code_commune", "annee"]).agg(v=("conso_totale_mwh", "sum"), secret=("secret", "any"))
        for (c, a), r in g.iterrows():
            lignes.append({"code_insee": c, "indicateur": ind, "annee": a, "valeur": r.v,
                           "statut": "partiel" if r.secret else ""})
        for a, ga in g.groupby(level="annee"):
            partiel = ga.secret.any() or bool(set(tous) - communes_elec.get(a, set()))
            lignes.append({"code_insee": SIREN_NCPA, "indicateur": ind, "annee": a, "valeur": ga.v.sum(),
                           "statut": "partiel" if partiel else ""})

    derniere = int(d.annee.max())
    dd = d[d.annee == derniere]
    tot = dd.groupby("code_commune").conso_totale_mwh.sum()
    res = dd[dd.code_grand_secteur == "RESIDENTIEL"].groupby("code_commune").conso_totale_mwh.sum()
    sec = dd.groupby("code_commune").secret.any()
    for c in tous + [SIREN_NCPA]:
        t = tot.sum() if c == SIREN_NCPA else tot.get(c)
        r = res.sum() if c == SIREN_NCPA else res.get(c)
        p = pop.get(c)
        statut = "partiel" if (sec.any() if c == SIREN_NCPA else sec.get(c, False)) else ""
        lignes.append({"code_insee": c, "indicateur": "conso_elec_gaz_mwh_hab", "annee": derniere,
                       "valeur": t / p if t is not None and p else None, "statut": statut})
        lignes.append({"code_insee": c, "indicateur": "part_conso_residentiel", "annee": derniere,
                       "valeur": r / t * 100 if t and r is not None else None, "statut": statut})
    df = ecrire_indicateurs(lignes, "ore")
    journal("ore", f"2011–{derniere}", len(lignes), ORE)
    resume(df, "ore")

    # ---------- production ----------
    an_reg = millesime_registre()
    reg = registre(an_reg)
    enr = reg[reg.codefiliere.isin(FILIERES_ENR)].copy()
    sans_commune = enr.codeinseecommune.isna().sum()
    enr["codeinseecommune"] = enr.codeinseecommune.fillna(SIREN_NCPA)   # rattachées au seul total NCPA
    enr["codeinseecommune"] = enr.codeinseecommune.map(lambda c: c if c == SIREN_NCPA else code_actuel(c))
    if enr.codeinseecommune.isna().any():
        raise SystemExit("Registre : communes hors référentiel")
    pv = enr[enr.codefiliere == "SOLAI"]
    conso_elec = d[(d.filiere == "Electricité") & (d.annee == derniere)].groupby("code_commune").conso_totale_mwh.sum()

    lignes = []
    for c in tous + [SIREN_NCPA]:
        sel = (lambda x: x) if c == SIREN_NCPA else (lambda x, c=c: x[x.codeinseecommune == c])
        e, p = sel(enr), sel(pv)
        prod = e.energieannuelleglissanteinjectee.fillna(0).sum() / 1000
        conso = conso_elec.sum() if c == SIREN_NCPA else conso_elec.get(c)
        for ind, v in {"puissance_pv_kw": p.puismaxinstallee.fillna(0).sum(),
                       "nb_installations_pv": p.nbinstallations.fillna(0).sum(),
                       "puissance_enr_kw": e.puismaxinstallee.fillna(0).sum(),
                       "prod_enr_mwh": prod,
                       "taux_couverture_enr": prod / conso * 100 if conso else None}.items():
            statut = ("dont non localisées" if c == SIREN_NCPA and sans_commune and ind != "taux_couverture_enr"
                      else "")
            lignes.append({"code_insee": c, "indicateur": ind, "annee": an_reg, "valeur": v,
                           "statut": statut})
    df = ecrire_indicateurs(lignes, "odre")
    journal("odre", f"31/12/{an_reg}", len(lignes), url_registre(an_reg),
            f"{len(enr)} lignes renouvelables, {sans_commune} sans commune (rattachées au total NCPA)")
    resume(df, "odre")


if __name__ == "__main__":
    main()
