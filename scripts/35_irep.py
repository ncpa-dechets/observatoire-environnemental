"""
Rejets polluants des établissements industriels : registre français des émissions polluantes (IREP), Géorisques.

Une archive par année de déclaration (https://files.georisques.fr/irep/<année>.zip, 2003 à l'an dernier), chacune avec
huit fichiers CSV nationaux : établissements, émissions (air, eau directe ou indirecte, sol), rejets d'eau,
prélèvements, production et traitement de déchets dangereux et non dangereux. On garde les établissements des 38
communes (code INSEE déclaré).

Ce que le registre dit, et ce qu'il ne dit pas :
- Seuls les établissements soumis à déclaration y figurent, et seules les quantités au-delà d'un seuil par polluant
  sont chiffrées. Depuis 2021, les polluants déclarés sous le seuil apparaissent avec la mention « < seuil » : ils
  sont comptés à part (nombre de déclarations sous le seuil), jamais comme zéro. Une commune sans établissement
  déclarant a 0 : aucune quantité déclarée, ce qui ne veut pas dire aucun rejet.
- CO₂ : celui d'origine non biomasse (fossile), comparable aux inventaires de GES. En 2003–2005, seul le total
  (biomasse comprise) est déclaré : il est repris avec le statut « estimée ».
- Particules : poussières totales, à défaut PM10 (jamais les deux pour un même établissement et une même année).
- Métaux lourds : arsenic, cadmium, chrome, cuivre, mercure, nickel, plomb, zinc, antimoine, cobalt, manganèse,
  thallium, vanadium, tous milieux, en kg (le chrome hexavalent, compris dans le chrome, n'est pas ajouté).
- Part des principaux établissements dans les émissions du territoire, à périmètre comparable : CO₂ fossile déclaré
  ÷ GES de l'industrie d'ORECAN (29_orecan.py), NOx et SO₂ déclarés ÷ émissions de NCPA estimées par Atmo Normandie
  (24_climat_air_ges.py), mêmes années, valeurs pour NCPA seulement.

Couche web : couches/irep.geojson (établissements, quantités de la dernière année, historiques des principaux
polluants et des déchets dangereux, polluants déclarés sous le seuil).

Les archives sont gardées dans data/raw/irep/ ; seules les deux dernières années sont retéléchargées (Géorisques
complète les déclarations récentes, deux mises à jour par an).

Usage : python scripts/35_irep.py [--tout]   (--tout : retélécharge toutes les années)
"""
import io
import re
import sys
import zipfile

import pandas as pd
from pyproj import Transformer

from commun import (AUJOURDHUI, PROCESSED, RAW, SEP, SIREN_NCPA, codes, ecrire_couche, ecrire_indicateurs, journal,
                    point, resume, telecharger)

URL = "https://files.georisques.fr/irep/{}.zip"
PREMIERE = 2003
DOSSIER = RAW / "irep"
SOUS_SEUIL = "< seuil"

CO2_FOSSILE = "Dioxyde de carbone (CO2) d'origine non biomasse"
CO2_TOTAL = "Dioxyde de carbone (CO2) total (d'origine biomasse et non biomasse)"
POLLUANTS = {"Oxydes d'azote (NOx/NO2)": "nox_irep_t", "Oxydes de soufre (SOx/SO2)": "so2_irep_t",
             "Composés organiques volatils non méthaniques (COVNM)": "covnm_irep_t", "Ammoniac (NH3)": "nh3_irep_t"}
POUSSIERES, PM10 = "Poussières totales", "Particules (PM10)"
METAL = re.compile(r"\(exprimés en tant que (?:As|Cd|Cr|Cu|Hg|Ni|Pb|Zn|Sb|Co|Mn)\)|^Thallium|^Vanadium")
MILIEUX = {"Air": "rejets_air_irep_t", "Eau (direct)": "rejets_eau_irep_t", "Eau (indirect)": "rejets_eau_irep_t"}
DECHETS = {"prod_dechets_dangereux.csv": "dechets_dangereux_irep_t",
           "prod_dechets_non_dangereux.csv": "dechets_non_dangereux_irep_t"}
COMPARAISONS = {"part_co2_irep_ges_industrie": ("co2_irep_t", "ges_orecan_industrie"),
                "part_nox_irep_territoire": ("nox_irep_t", "emissions_nox_t"),
                "part_so2_irep_territoire": ("so2_irep_t", "emissions_so2_t")}
EN_TONNES = ["co2_irep_t", *POLLUANTS.values(), "particules_irep_t", "rejets_air_irep_t", "rejets_eau_irep_t"]


def archives(tout: bool) -> dict[int, zipfile.ZipFile]:
    """Archives annuelles disponibles ; l'année en cours n'est jamais publiée."""
    derniere = int(AUJOURDHUI[:4]) - 1
    z = {}
    for a in range(PREMIERE, derniere + 1):
        f = DOSSIER / f"{a}.zip"
        if tout or not f.exists() or a >= derniere - 1:
            try:
                telecharger(URL.format(a), f)
            except SystemExit as e:
                if a == derniere:                    # dernière année pas encore publiée : on s'arrête à la précédente
                    print(f"  IREP {a} non publiée ({e})")
                    continue
                raise
        z[a] = zipfile.ZipFile(f)
    return z


def lire(z: zipfile.ZipFile, fin: str) -> pd.DataFrame | None:
    """Fichier CSV de l'archive dont le nom finit par `fin` (casse ignorée), lignes des 38 communes."""
    noms = [n for n in z.namelist() if n.lower().endswith(fin)]
    if not noms:
        return None
    brut = z.read(noms[0])
    try:
        texte = brut.decode("utf-8")
    except UnicodeDecodeError:
        texte = brut.decode("latin-1")
    t = pd.read_csv(io.StringIO(texte), sep=";", dtype=str)
    return t[t.code_insee.isin(codes())]


def quantite(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s.str.replace(",", ".").str.strip(), errors="coerce")


def collecte(z: dict[int, zipfile.ZipFile]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    etab, emis, dech = [], [], []
    for a, x in z.items():
        s = lire(x, "etablissements.csv")
        if s is None:
            raise SystemExit(f"IREP {a} : fichier des établissements introuvable ({x.namelist()})")
        etab.append(s.assign(annee=a))
        e = lire(x, "emissions.csv")
        if e is not None:
            u = set(e.unite.dropna()) - {"kg/an"}
            if u:
                raise SystemExit(f"IREP {a} : unités d'émission inattendues {sorted(u)}")
            emis.append(e.assign(annee=a))
        for fin in DECHETS:
            d = lire(x, fin)
            if d is not None and len(d):
                u = set(d.unite.dropna()) - {"t/an", "tonnes/an"}
                if u:
                    raise SystemExit(f"IREP {a} : unités de déchets inattendues {sorted(u)}")
                dech.append(d.assign(annee=a, ind=DECHETS[fin]))
    e = pd.concat(emis, ignore_index=True)
    if (e.annee_emission.astype(int) != e.annee).any():
        raise SystemExit("IREP : année d'émission différente de l'année de l'archive")
    e["q"] = quantite(e.quantite)
    inconnu = e[e.q.isna() & (e.quantite.str.strip() != SOUS_SEUIL)]
    if len(inconnu):
        raise SystemExit(f"IREP : quantités illisibles {sorted(set(inconnu.quantite))[:5]}")
    d = pd.concat(dech, ignore_index=True)
    d["q"] = quantite(d.quantite)
    return pd.concat(etab, ignore_index=True), e, d


def valeurs_etablissement(e: pd.DataFrame, d: pd.DataFrame) -> pd.DataFrame:
    """Quantités par établissement × année × indicateur (t, ou kg pour les métaux), statut « estimée » éventuel."""
    chiffre = e[e.q.notna()]
    lignes = []
    for (i, a), g in chiffre.groupby(["identifiant", "annee"]):
        par = g.groupby("polluant").q.sum()
        if CO2_FOSSILE in par:
            lignes.append((i, a, "co2_irep_t", par[CO2_FOSSILE] / 1000, ""))
        elif CO2_TOTAL in par:
            lignes.append((i, a, "co2_irep_t", par[CO2_TOTAL] / 1000, "estimée"))
        for p, ind in POLLUANTS.items():
            if p in par:
                lignes.append((i, a, ind, par[p] / 1000, ""))
        if POUSSIERES in par or PM10 in par:
            lignes.append((i, a, "particules_irep_t", par.get(POUSSIERES, par.get(PM10)) / 1000, ""))
        m = g[g.polluant.str.contains(METAL)]
        if len(m):
            lignes.append((i, a, "metaux_irep_kg", m.q.sum(), ""))
        hors_co2 = g[~g.polluant.str.startswith("Dioxyde de carbone")]
        for mil, ind in MILIEUX.items():
            q = hors_co2[hors_co2.milieu == mil].q.sum()
            if q:
                lignes.append((i, a, ind, q / 1000, ""))
    for (i, a, ind), g in d[d.q.notna()].groupby(["identifiant", "annee", "ind"]):
        lignes.append((i, a, ind, g.q.sum(), ""))
    for (i, a), g in e[e.q.isna()].groupby(["identifiant", "annee"]):
        lignes.append((i, a, "nb_declarations_sous_seuil_irep", len(g), ""))
    v = pd.DataFrame(lignes, columns=["identifiant", "annee", "indicateur", "valeur", "statut"])
    # deux milieux d'eau (direct, indirect) dans un même indicateur
    return v.groupby(["identifiant", "annee", "indicateur"], as_index=False).agg(valeur=("valeur", "sum"),
                                                                                  statut=("statut", "max"))


def par_commune(v: pd.DataFrame, etab: pd.DataFrame, annees: list[int]) -> list[dict]:
    """Sommes par commune (0 sans établissement déclarant) et pour NCPA, chaque année d'archive."""
    commune = etab.drop_duplicates(["identifiant", "annee"]).set_index(["identifiant", "annee"]).code_insee
    v = v.assign(code_insee=[commune[(i, a)] for i, a in zip(v.identifiant, v.annee)])
    inds = ["nb_etablissements_irep", *EN_TONNES, "metaux_irep_kg", "dechets_dangereux_irep_t",
            "dechets_non_dangereux_irep_t", "nb_declarations_sous_seuil_irep"]
    nb = etab.groupby(["annee", "code_insee"]).identifiant.nunique()
    lignes = []
    for a in annees:
        va = v[v.annee == a]
        for ind in inds:
            if ind == "nb_etablissements_irep":
                s, statut = nb.loc[a] if a in nb.index.get_level_values(0) else pd.Series(dtype=float), ""
            else:
                x = va[va.indicateur == ind]
                s, statut = x.groupby("code_insee").valeur.sum(), "estimée" if (x.statut == "estimée").any() else ""
            for c in codes():
                lignes.append({"code_insee": c, "indicateur": ind, "annee": a, "valeur": float(s.get(c, 0)),
                               "statut": statut if c in s.index else ""})
            lignes.append({"code_insee": SIREN_NCPA, "indicateur": ind, "annee": a, "valeur": float(s.sum()),
                           "statut": statut})
        # détail par milieu : total hors CO₂ (parent)
        x = va[va.indicateur.isin(["rejets_air_irep_t", "rejets_eau_irep_t"])].groupby("code_insee").valeur.sum()
        lignes += [{"code_insee": c, "indicateur": "rejets_irep_hors_co2_t", "annee": a, "valeur": float(x.get(c, 0))}
                   for c in codes()]
        lignes.append({"code_insee": SIREN_NCPA, "indicateur": "rejets_irep_hors_co2_t", "annee": a,
                       "valeur": float(x.sum())})
    return lignes


def comparaisons(lignes: list[dict]) -> list[dict]:
    """Parts des émissions déclarées dans celles du territoire (ORECAN, Atmo Normandie), années communes."""
    f = PROCESSED / "indicateurs.csv"
    ref = pd.read_csv(f, sep=SEP, dtype={"code_insee": str}) if f.exists() else pd.DataFrame()
    irep = pd.DataFrame([l for l in lignes if l["code_insee"] == SIREN_NCPA]).set_index(["indicateur", "annee"]).valeur
    out = []
    for ind, (num, den) in COMPARAISONS.items():
        r = ref[(ref.indicateur == den) & (ref.code_insee == SIREN_NCPA)] if len(ref) else ref
        if r is None or not len(r):
            print(f"  {ind} : {den} absent de indicateurs.csv, part non calculée", file=sys.stderr)
            continue
        for a, d in r.dropna(subset=["valeur"]).set_index("annee").valeur.items():
            if (num, int(a)) in irep.index and d > 0:
                out.append({"code_insee": SIREN_NCPA, "indicateur": ind, "annee": int(a),
                            "valeur": irep[(num, int(a))] / d * 100})
    return out


def couche(etab: pd.DataFrame, e: pd.DataFrame, v: pd.DataFrame) -> list[dict]:
    """Un point par établissement : fiche de la dernière année déclarée et historiques."""
    vers_wgs84 = {epsg: Transformer.from_crs(int(epsg), 4326, always_xy=True) for epsg in etab.code_epsg.dropna().unique()
                  if epsg != "4326"}
    entites = []
    for i, g in etab.sort_values("annee").groupby("identifiant"):
        r = g.iloc[-1]
        x, y = float(r.coordonnees_x), float(r.coordonnees_y)
        if r.code_epsg != "4326":
            x, y = vers_wgs84[r.code_epsg].transform(x, y)
        der = int(r.annee)
        vi = v[v.identifiant == i]
        vi = vi[vi.statut != "estimée"]                # courbe du CO₂ fossile : sans les totaux de 2003–2005
        hist = lambda ind: [[int(a), round(float(q), 1)] for a, q in vi[vi.indicateur == ind].sort_values("annee")
                            [["annee", "valeur"]].values]
        ei = e[(e.identifiant == i) & (e.annee == der)]
        entites.append(point(x, y, {
            "id": i, "nom": r.nom_etablissement, "commune": r.commune.title(), "ape": r.libelle_ape,
            "eprtr": r.libelle_eprtr if isinstance(r.libelle_eprtr, str) else None,
            "cat": "actif" if der >= etab.annee.max() - 1 else "ancien",
            "premiere": int(g.annee.min()), "derniere": der,
            "polluants": [[m, p, round(float(q), 1)] for m, p, q in
                          ei[ei.q.notna()].sort_values("q", ascending=False)[["milieu", "polluant", "q"]].values],
            "sous_seuil": sorted({f"{p} ({m.lower()})" for m, p in ei[ei.q.isna()][["milieu", "polluant"]].values}),
            "hist_co2": hist("co2_irep_t"), "hist_nox": hist("nox_irep_t"), "hist_so2": hist("so2_irep_t"),
            "hist_dd": hist("dechets_dangereux_irep_t")}))
    return entites


def main():
    z = archives("--tout" in sys.argv)
    etab, e, d = collecte(z)
    v = valeurs_etablissement(e, d)
    annees = sorted(z)
    lignes = par_commune(v, etab, annees)
    lignes += comparaisons(lignes)
    df = ecrire_indicateurs(lignes, "irep")
    journal("irep", f"déclarations {annees[0]}–{annees[-1]}", len(lignes), "https://files.georisques.fr/irep/",
            f"{etab.identifiant.nunique()} établissements déclarants dans NCPA depuis {annees[0]}, "
            f"{etab[etab.annee == annees[-1]].identifiant.nunique()} en {annees[-1]}")
    resume(df, "irep")
    n = ecrire_couche("irep", couche(etab, e, v))
    print(f"  couche irep : {n} établissements")


if __name__ == "__main__":
    main()
