"""
Eau : prélèvements (BNPE), qualité de l'eau distribuée, sécheresse (VigiEau) et eaux de baignade.

- Prélèvements : Hub'Eau, API « prélèvements en eau » (BNPE), volumes annuels par ouvrage et par usage, Calvados.
  Les ouvrages sont rattachés à la commune par leurs coordonnées. Un volume est compté là où l'eau est prélevée,
  pas là où elle est consommée : NCPA importe et exporte de l'eau potable.
- Eau du robinet : Hub'Eau, API « qualité de l'eau potable » (contrôle sanitaire des ARS). Un prélèvement est
  conforme aux limites de qualité bactériologiques ou physico-chimiques ; la part conforme est calculée sur les
  prélèvements distincts de l'année (C ÷ (C + N)), NCPA compris (un prélèvement peut servir plusieurs communes).
- Sécheresse : VigiEau (MTE), niveau de restriction de chaque commune, chaque jour, pour l'eau potable (AEP), les eaux
  souterraines (SOU) et superficielles (SUP). Un jour compte au niveau le plus fort des trois. L'historique depuis 2010
  (≈ 12 Go décompressés) n'est relu qu'avec --historique ; sinon, seule l'année en cours est recalculée et les années
  passées déjà publiées sont conservées. NCPA : la commune la plus touchée (maximum).
- Baignade : Cerema, outil TACCT, qualité des sites de baignade calculée sur les quatre dernières saisons (2021–2024
  à ce jour), lues dans la couverture temporelle du jeu sur data.gouv.fr.

Couche web : couches/baignade.geojson.

Usage : python scripts/11_eau.py [--historique]
"""
import json
import re
import sys
import zipfile

import geopandas as gpd
import pandas as pd

from commun import (AUJOURDHUI, COUCHES, PROCESSED, RAW, SEP, SIREN_NCPA, codes, contours_2154, ecrire_indicateurs,
                    get_json, journal, lire_csv, resume, telecharger)

DOSSIER = RAW / "eau"
BNPE = "https://hubeau.eaufrance.fr/api/v1/prelevements/chroniques"
EAU_POTABLE = "https://hubeau.eaufrance.fr/api/v1/qualite_eau_potable/resultats_dis"
VIGIEAU = "https://www.data.gouv.fr/api/1/datasets/662a5e2cd71b24df5e9a0827/"
BAIGNADE = "https://www.data.gouv.fr/fr/datasets/r/833d4876-0c41-4eba-b812-20da666e5e77"
JEU_BAIGNADE = "https://www.data.gouv.fr/api/1/datasets/6a4f5905ef02591989cb8cf9/"
SAISONS_REPLI = (2021, 2024)    # saisons du classement connu, si la couverture du jeu est illisible
PREMIERE_BNPE, PREMIERE_EAU_POTABLE = 2012, 2020
USAGES = {"AEP": "aep", "IRR": "irr", "IND": "ind"}          # le reste (barrages, canaux…) → « autre »
NIVEAUX = {"vigilance": 1, "alerte": 2, "alerte_renforcee": 3, "crise": 4}
ANNEE = int(AUJOURDHUI[:4])


def par_commune(serie: pd.Series) -> pd.Series:
    s = serie.reindex(codes(), fill_value=0).astype(float)
    s.loc[SIREN_NCPA] = s.sum()
    return s


# ---------------------------------------------------------------- prélèvements
def prelevements(com):
    lignes, derniere = [], None
    for annee in range(PREMIERE_BNPE, ANNEE):
        rows, url, p = [], BNPE, {"code_departement": "14", "annee": annee, "size": 5000,
                                  "fields": "code_ouvrage,volume,code_usage,longitude,latitude"}
        while url:
            d = get_json(url, p)
            rows += d["data"]
            url, p = d.get("next"), None
        if not rows:
            continue
        derniere = annee
        df = pd.DataFrame(rows).dropna(subset=["longitude", "latitude"])
        g = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.longitude, df.latitude), crs="EPSG:4326")
        g = gpd.sjoin(g, com.to_crs("EPSG:4326"), predicate="within")
        g["u"] = g.code_usage.map(USAGES).fillna("autre")
        total = par_commune(g.groupby("code_insee").volume.sum())
        for c in total.index:
            lignes.append({"code_insee": c, "indicateur": "prelev_eau_m3", "annee": annee, "valeur": total[c]})
        for u in ("aep", "irr", "ind", "autre"):
            s = par_commune(g[g.u == u].groupby("code_insee").volume.sum())
            for c in s.index:
                lignes.append({"code_insee": c, "indicateur": f"prelev_{u}_m3", "annee": annee, "valeur": s[c]})
    df = ecrire_indicateurs(lignes, "bnpe")
    journal("bnpe", f"volumes {PREMIERE_BNPE}–{derniere}", len(lignes), BNPE)
    resume(df, "bnpe")


# ---------------------------------------------------------------- eau du robinet
def eau_potable():
    lignes, tous = [], {}
    for annee in range(PREMIERE_EAU_POTABLE, ANNEE):
        vus = {}
        for c in codes():
            url, p = EAU_POTABLE, {"code_commune": c, "date_min_prelevement": f"{annee}-01-01",
                                   "date_max_prelevement": f"{annee}-12-31", "size": 20000,
                                   "fields": "code_prelevement,conformite_limites_bact_prelevement,"
                                             "conformite_limites_pc_prelevement"}
            rows = []
            while url:
                d = get_json(url, p)
                rows += d["data"]
                url, p = d.get("next"), None
            pr = {r["code_prelevement"]: r for r in rows}
            vus.update(pr)
            for ind, champ in (("part_conformite_bact", "conformite_limites_bact_prelevement"),
                               ("part_conformite_pc", "conformite_limites_pc_prelevement")):
                v = [r[champ] for r in pr.values() if r.get(champ) in ("C", "N")]
                lignes.append({"code_insee": c, "indicateur": ind, "annee": annee,
                               "valeur": v.count("C") / len(v) * 100 if v else None})
        for ind, champ in (("part_conformite_bact", "conformite_limites_bact_prelevement"),
                           ("part_conformite_pc", "conformite_limites_pc_prelevement")):
            v = [r[champ] for r in vus.values() if r.get(champ) in ("C", "N")]
            lignes.append({"code_insee": SIREN_NCPA, "indicateur": ind, "annee": annee,
                           "valeur": v.count("C") / len(v) * 100 if v else None})
        tous[annee] = len(vus)
        print(f"  eau potable {annee} : {len(vus)} prélèvements")
    df = ecrire_indicateurs(lignes, "hubeau_aep")
    journal("hubeau_aep", f"contrôle sanitaire {PREMIERE_EAU_POTABLE}–{ANNEE - 1}", len(lignes), EAU_POTABLE,
            f"{tous[ANNEE - 1]} prélèvements distincts en {ANNEE - 1}")
    resume(df, "hubeau_aep")


# ---------------------------------------------------------------- sécheresse
def niveau(x) -> int:
    if not x:
        return 0
    cle = re.sub(r"[^a-z]+", "_", x.lower().replace("é", "e")).strip("_")
    return NIVEAUX.get(cle, 0)


def lire_vigieau(archive, membre, cibles: set[str]) -> dict[str, list]:
    """Lit en flux un tableau JSON [{commune, restrictions:[{date, AEP, SOU, SUP}…]}…] et garde les communes cibles."""
    trouve, reste = {}, ""
    with zipfile.ZipFile(archive) as z, z.open(membre) as f:
        while True:
            bloc = f.read(1 << 23)
            if not bloc:
                break
            reste += bloc.decode("utf-8", "replace")
            morceaux = reste.split('{"commune":')
            reste = morceaux.pop()
            for m in morceaux:
                code = re.match(r'\{"code":"(\w+)"', m)
                if code and code.group(1) in cibles:
                    trouve[code.group(1)] = json.loads('{"commune":' + m.rstrip(", \n]"))["restrictions"]
    m = reste
    code = re.match(r'\{"code":"(\w+)"', m)
    if code and code.group(1) in cibles:
        trouve[code.group(1)] = json.loads('{"commune":' + m.rstrip(", \n]"))["restrictions"]
    return trouve


def secheresse(historique: bool):
    meta = get_json(VIGIEAU)
    res = {r["title"]: r for r in meta["resources"]}
    courant = res.get(f"Communes en restrictions - {ANNEE}")
    sources = []
    if historique:
        archive = DOSSIER / "historique-communes.zip"          # ≈ 600 Mo : téléchargé une seule fois
        if not archive.exists():
            telecharger(res["Historique Communes"]["url"], archive)
        sources.append((archive, "historique_communes.json"))
    if courant:
        sources.append((telecharger(courant["url"], DOSSIER / f"restrictions-communes-{ANNEE}.zip"),
                        f"restrictions_communes_{ANNEE}.json"))
    jours = {}                                             # (commune, année) → {date: niveau}
    for archive, membre in sources:
        extrait = DOSSIER / f"{membre.removesuffix('.json')}_ncpa.json"
        if membre.startswith("historique") and extrait.exists():   # l'historique ne change plus : extrait gardé
            communes = json.loads(extrait.read_text(encoding="utf-8"))
        else:
            print(f"  lecture de {membre}…")
            communes = lire_vigieau(archive, membre, set(codes()))
            extrait.write_text(json.dumps(communes), encoding="utf-8")
        for c, rs in communes.items():
            for r in rs:
                n = max(niveau(r.get(k)) for k in ("AEP", "SOU", "SUP"))
                jours.setdefault((c, int(r["date"][:4])), {})[r["date"]] = n
    lignes = []
    annees = sorted({a for _, a in jours})
    for a in annees:
        for ind, seuil in (("jours_secheresse_alerte", 2), ("jours_secheresse_renforcee", 3)):
            vals = {c: sum(1 for n in jours.get((c, a), {}).values() if n >= seuil) for c in codes()}
            statut = "année en cours" if a == ANNEE else ""
            for c, v in vals.items():
                lignes.append({"code_insee": c, "indicateur": ind, "annee": a, "valeur": v, "statut": statut})
            lignes.append({"code_insee": SIREN_NCPA, "indicateur": ind, "annee": a, "valeur": max(vals.values()),
                           "statut": statut})
    if not historique:                                     # années passées : celles déjà publiées
        f = PROCESSED / "indicateurs.csv"
        ancien = lire_csv(f) if f.exists() else pd.DataFrame(columns=["indicateur"])
        ancien = ancien[ancien.indicateur.isin(["jours_secheresse_alerte", "jours_secheresse_renforcee"])
                        & ~ancien.annee.astype(int).isin(annees)]
        lignes += [{"code_insee": r.code_insee, "indicateur": r.indicateur, "annee": int(r.annee),
                    "valeur": float(r.valeur) if r.valeur != "" else None, "statut": r.statut}
                   for r in ancien.itertuples()]
    df = ecrire_indicateurs(lignes, "vigieau")
    toutes = sorted({l["annee"] for l in lignes})
    journal("vigieau", f"restrictions {toutes[0]}–{toutes[-1]} (au {AUJOURDHUI})", len(lignes), VIGIEAU)
    resume(df, "vigieau")


# ---------------------------------------------------------------- baignade
def saisons_baignade() -> tuple[int, int]:
    """Saisons sur lesquelles la qualité est calculée : couverture temporelle déclarée du jeu sur data.gouv.fr."""
    try:
        t = get_json(JEU_BAIGNADE)["temporal_coverage"]
        return int(t["start"][:4]), int(t["end"][:4])
    except (SystemExit, KeyError, TypeError, ValueError) as e:
        print(f"  Baignade : couverture du jeu illisible ({e}), saisons de repli {SAISONS_REPLI}")
        return SAISONS_REPLI


def baignade():
    debut, fin = saisons_baignade()
    f = telecharger(BAIGNADE, DOSSIER / "baignade_tacct.csv")
    b = pd.read_csv(f, sep=";", dtype=str)
    b = b[b.code_geographique.isin(codes())]
    nb = par_commune(b.groupby("code_geographique").size())
    exc = par_commune(b[b.qualite == "Excellent"].groupby("code_geographique").size())
    lignes = []
    for c in nb.index:
        lignes += [{"code_insee": c, "indicateur": "nb_sites_baignade", "annee": fin, "valeur": nb[c]},
                   {"code_insee": c, "indicateur": "nb_sites_baignade_excellents", "annee": fin, "valeur": exc[c]}]
    df = ecrire_indicateurs(lignes, "baignade")
    entites = [{"type": "Feature",
                "geometry": {"type": "Point", "coordinates": [round(float(r.longitude), 5), round(float(r.latitude), 5)]},
                "properties": {"id": f"{r.code_geographique}-{r.nom_site}", "nom": r.nom_site.title(),
                               "commune": r.libelle_geographique, "qualite": r.qualite,
                               "type": "eau de mer" if r.type_eau_norm == "COTIERE" else "eau douce"}}
               for r in b.itertuples()]
    (COUCHES / "baignade.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": entites},
                                                        ensure_ascii=False), encoding="utf-8")
    journal("baignade", f"qualité calculée sur les saisons {debut}–{fin}", len(lignes), BAIGNADE, f"{len(b)} sites")
    resume(df, "baignade")


def main():
    DOSSIER.mkdir(parents=True, exist_ok=True)
    com = contours_2154()
    baignade()
    prelevements(com)
    secheresse("--historique" in sys.argv)
    eau_potable()


if __name__ == "__main__":
    main()
