"""
Qualité des cours d'eau et des nappes : nitrates et phosphore, Hub'Eau (réseaux de surveillance des agences de l'eau).

- Cours d'eau : API « qualité des cours d'eau » (Naïades), stations physico-chimiques situées dans les 38 communes.
  Pour chaque station et chaque année, percentile 90 des concentrations (règle d'évaluation de l'état DCE), calculé
  s'il y a au moins 4 analyses dans l'année. Nitrates (paramètre Sandre 1340), phosphore total (1350).
- Nappes : API « qualité des nappes » (ADES), qualitomètres (sources, forages, puits) des 38 communes.
  Moyenne annuelle des nitrates de chaque qualitomètre (souvent 1 à 4 analyses par an).

Salinité des nappes (mêmes qualitomètres, depuis 1992) : chlorures (Sandre 1337), conductivité électrique à 25 °C
(1303 ; la conductivité à 20 °C, 1304, n'est plus mesurée depuis 2000 et n'est pas reprise), sodium (1375). Moyenne et
maximum annuels de chaque qualitomètre, nombre de qualitomètres mesurés, analyses au-delà des références de qualité
de l'eau potable (arrêté du 11 janvier 2007 : chlorures 250 mg/L, sodium 200 mg/L, conductivité 1 100 µS/cm à 25 °C).
Zoom sur le marais de la Dives : qualitomètres des communes dont au moins 20 % du territoire est dans la ZNIEFF II
« Marais de la Dives et ses affluents » (250008455, couche znieff2 de 02_zonages_inpn.py), valeurs pour NCPA seulement.
Hub'Eau place souvent les qualitomètres au bourg de la commune : leur position ne permet pas un test plus fin. Ce sont des signaux
de salinisation : ils ne suffisent pas à démontrer une intrusion marine (géologie, amendements, rejets).

Une commune sans station n'a pas de valeur (absence ≠ zéro). Une commune avec plusieurs stations prend la plus élevée,
NCPA la plus élevée des communes : l'indicateur suit le point le plus dégradé. Les résultats inférieurs à la limite
de quantification sont pris à la valeur de la limite (majorant). Années complètes seulement (jusqu'à l'an dernier).

Analyses retenues : celles de l'eau, dans l'unité attendue (mg(NO3)/L, mg(P)/L), sans les sédiments ni les matières en
suspension en mg/kg de matière sèche, qui arrivent avec le même code de paramètre (671 mg/kg à Saint-Samson en 2024 :
un percentile 90 de 67 mg/L publié par erreur) ; sans les analyses non faites (code remarque 0) ni celles qualifiées
« incorrecte » (2) ou « incertaine » (3). Une même analyse figure parfois deux fois (deux statuts de validation) :
elle n'est comptée qu'une fois.

Couche web : couches/stations_eau.geojson (stations de mesure, dernière valeur connue).

Usage : python scripts/20_qualite_eau.py
"""
import geopandas as gpd
import pandas as pd

from commun import AUJOURDHUI, COUCHES, SOURCES, SIREN_NCPA, codes, ecrire_couche, ecrire_indicateurs, get_json, journal, point, resume

H = "https://hubeau.eaufrance.fr/api"
STATIONS_RIV = f"{H}/v2/qualite_rivieres/station_pc"
ANALYSES_RIV = f"{H}/v2/qualite_rivieres/analyse_pc"
STATIONS_NAP = f"{H}/v1/qualite_nappes/stations"
ANALYSES_NAP = f"{H}/v1/qualite_nappes/analyses"
NITRATES, PHOSPHORE = "1340", "1350"
PREMIERE, DERNIERE = 2000, int(AUJOURDHUI[:4]) - 1
MIN_ANALYSES_P90 = 4
CHLORURES, CONDUCTIVITE, SODIUM = "1337", "1303", "1375"
PREMIERE_SALINITE = 1992                            # premières analyses de chlorures des qualitomètres de NCPA
UNITE = {NITRATES: "173", PHOSPHORE: "177",         # Sandre : mg(NO3)/L, mg(P)/L
         CHLORURES: "164", CONDUCTIVITE: "147", SODIUM: "326"}   # mg(Cl)/L, µS/cm, mg(Na)/L
REFERENCES = {CHLORURES: 250, SODIUM: 200, CONDUCTIVITE: 1100}  # références de qualité, arrêté du 11 janvier 2007
SALINITE = {CHLORURES: "chlorures", CONDUCTIVITE: "conductivite", SODIUM: "sodium"}
ZNIEFF_MARAIS_DIVES = "250008455"
PART_MIN_MARAIS = 20                                # % du territoire communal dans la ZNIEFF
QUALIFICATIONS_ECARTEES = {"2", "3"}                 # incorrecte, incertaine
REMARQUE_NON_FAITE = "0"


def retenues(a: pd.DataFrame, par: str, cles: list[str], remarque: str) -> pd.DataFrame:
    """Analyses d'eau valides du paramètre, sans doublon ; signale ce qui est écarté."""
    n0 = len(a)
    a = a.dropna(subset=["resultat"])
    a = a[(a.code_unite.astype(str) == UNITE[par])
          & ~a.code_qualification.astype(str).isin(QUALIFICATIONS_ECARTEES)
          & (a[remarque].astype(str) != REMARQUE_NON_FAITE)]
    a = a.drop_duplicates(cles + ["resultat"])
    if len(a) < n0:
        print(f"  paramètre {par} : {n0 - len(a)} analyses écartées sur {n0} (autre unité, non valides, doublons)")
    return a


def tout(url: str, params: dict) -> list[dict]:
    rows = []
    while url:
        d = get_json(url, params)
        rows += d["data"]
        url, params = d.get("next"), None
    return rows


def par_commune(serie: pd.DataFrame, indicateur: str) -> list[dict]:
    """serie : code_insee, annee, valeur (une par station) → maximum par commune et pour NCPA, chaque année."""
    lignes = []
    for annee, g in serie.groupby("annee"):
        m = g.groupby("code_insee").valeur.max()
        lignes += [{"code_insee": c, "indicateur": indicateur, "annee": int(annee), "valeur": m.get(c)} for c in codes()]
        lignes.append({"code_insee": SIREN_NCPA, "indicateur": indicateur, "annee": int(annee), "valeur": m.max()})
    return lignes


def rivieres():
    st = pd.DataFrame(tout(STATIONS_RIV, {"code_commune": ",".join(codes()), "size": 500,
                                          "fields": "code_station,libelle_station,code_commune,nom_cours_eau,"
                                                    "longitude,latitude"}))
    lignes, valeurs = [], {}
    for par, ind in ((NITRATES, "nitrates_rivieres_p90"), (PHOSPHORE, "phosphore_rivieres_p90")):
        a = pd.DataFrame(tout(ANALYSES_RIV, {"code_station": ",".join(st.code_station), "code_parametre": par,
                                             "date_debut_prelevement": f"{PREMIERE}-01-01",
                                             "date_fin_prelevement": f"{DERNIERE}-12-31", "size": 20000,
                                             "fields": "code_station,date_prelevement,heure_prelevement,resultat,"
                                                       "code_unite,code_qualification,code_remarque"}))
        a = retenues(a, par, ["code_station", "date_prelevement", "heure_prelevement"], "code_remarque")
        a["annee"] = a.date_prelevement.str[:4].astype(int)
        g = a.groupby(["code_station", "annee"]).resultat
        p90 = pd.DataFrame({"n": g.size(), "valeur": g.quantile(0.9)}).reset_index()
        p90 = p90[p90.n >= MIN_ANALYSES_P90].merge(st[["code_station", "code_commune"]], on="code_station")
        lignes += par_commune(p90.rename(columns={"code_commune": "code_insee"}), ind)
        valeurs[ind] = p90.sort_values("annee").groupby("code_station").last()
        print(f"  {ind} : {len(a)} analyses, {p90.code_station.nunique()} stations")
    df = ecrire_indicateurs(lignes, "hubeau_rivieres")
    journal("hubeau_rivieres", f"analyses {PREMIERE}–{DERNIERE}", len(lignes), ANALYSES_RIV,
            f"{len(st)} stations dans NCPA, percentile 90 si au moins {MIN_ANALYSES_P90} analyses par an")
    resume(df, "hubeau_rivieres")

    entites = []
    for s in st.itertuples():
        n, p = valeurs["nitrates_rivieres_p90"], valeurs["phosphore_rivieres_p90"]
        if s.code_station not in n.index and s.code_station not in p.index:
            continue                               # station sans mesure depuis 2000
        entites.append(point(s.longitude, s.latitude, {
            "id": s.code_station, "cat": "riviere", "nom": s.libelle_station.title(), "cours_eau": s.nom_cours_eau,
            "nitrates": round(float(n.loc[s.code_station, "valeur"]), 1) if s.code_station in n.index else None,
            "an_nitrates": int(n.loc[s.code_station, "annee"]) if s.code_station in n.index else None,
            "phosphore": round(float(p.loc[s.code_station, "valeur"]), 3) if s.code_station in p.index else None,
            "an_phosphore": int(p.loc[s.code_station, "annee"]) if s.code_station in p.index else None}))
    return entites


def communes_marais() -> set[str]:
    """Communes dont au moins PART_MIN_MARAIS % du territoire est dans la ZNIEFF II du marais de la Dives.

    Hub'Eau place souvent les qualitomètres au bourg de leur commune (plusieurs points au même endroit) : un test
    « point dans la ZNIEFF » n'aurait pas de sens, on retient donc les qualitomètres des communes du marais.
    """
    f = COUCHES / "znieff2.geojson"
    z = gpd.read_file(f) if f.exists() else None
    if z is None or (z.id_mnhn == ZNIEFF_MARAIS_DIVES).sum() == 0:
        raise SystemExit(f"ZNIEFF {ZNIEFF_MARAIS_DIVES} (marais de la Dives) absente de {f} : lancer 02_zonages_inpn.py")
    z = z[z.id_mnhn == ZNIEFF_MARAIS_DIVES].to_crs(2154).union_all()
    c = gpd.read_file(SOURCES / "communes.geojson").to_crs(2154)
    part = c.geometry.intersection(z).area / c.geometry.area * 100
    retenues = set(c.code_insee[part >= PART_MIN_MARAIS])
    print(f"  marais de la Dives : {len(retenues)} communes à {PART_MIN_MARAIS} % au moins dans la ZNIEFF")
    return retenues


def salinite(st: pd.DataFrame) -> tuple[list[dict], dict]:
    """Chlorures, conductivité, sodium : indicateurs par commune et propriétés des qualitomètres pour la couche."""
    an = []
    for par in SALINITE:
        a = pd.DataFrame(tout(ANALYSES_NAP, {"bss_id": ",".join(st.bss_id), "code_param": par,
                                             "date_debut_prelevement": f"{PREMIERE_SALINITE}-01-01",
                                             "date_fin_prelevement": f"{DERNIERE}-12-31", "size": 20000,
                                             "fields": "bss_id,date_debut_prelevement,resultat,code_unite,"
                                                       "code_qualification,code_remarque_analyse"}))
        if a.empty:
            continue
        a = retenues(a, par, ["bss_id", "date_debut_prelevement"], "code_remarque_analyse")
        an.append(a.assign(par=par, annee=a.date_debut_prelevement.str[:4].astype(int)))
    a = pd.concat(an, ignore_index=True).merge(st[["bss_id", "code_insee", "marais"]], on="bss_id")
    a["depasse"] = a.resultat > a.par.map(REFERENCES)
    print(f"  salinité : {len(a)} analyses, {a.bss_id.nunique()} qualitomètres, {int(a.depasse.sum())} au-delà des références")

    lignes = []
    g = a.groupby(["par", "bss_id", "code_insee", "annee"]).resultat
    stats = pd.DataFrame({"moy": g.mean(), "max": g.max()}).reset_index()
    for par, nom in SALINITE.items():
        sp = stats[stats.par == par]
        lignes += par_commune(sp.rename(columns={"moy": "valeur"}), f"{nom}_nappes_moy")
        if par != SODIUM:
            lignes += par_commune(sp.rename(columns={"max": "valeur"}), f"{nom}_nappes_max")
    # nombre de points, analyses au-delà des références : sommes par commune, NCPA = total
    mesures = a[a.par.isin([CHLORURES, CONDUCTIVITE])]
    for annee in sorted(a.annee.unique()):
        x, m = a[a.annee == annee], mesures[mesures.annee == annee]
        pts = m.groupby("code_insee").bss_id.nunique()
        n, d = x.groupby("code_insee").size(), x.groupby("code_insee").depasse.sum()
        for c in codes():
            lignes += [{"code_insee": c, "indicateur": "nb_qualitometres_salinite", "annee": int(annee),
                        "valeur": pts.get(c)},
                       {"code_insee": c, "indicateur": "nb_analyses_salinite_depassement", "annee": int(annee),
                        "valeur": d.get(c)},
                       {"code_insee": c, "indicateur": "part_analyses_salinite_depassement", "annee": int(annee),
                        "valeur": d[c] / n[c] * 100 if c in n.index else None}]
        lignes += [{"code_insee": SIREN_NCPA, "indicateur": "nb_qualitometres_salinite", "annee": int(annee),
                    "valeur": m.bss_id.nunique() or None},
                   {"code_insee": SIREN_NCPA, "indicateur": "nb_analyses_salinite_depassement", "annee": int(annee),
                    "valeur": int(x.depasse.sum())},
                   {"code_insee": SIREN_NCPA, "indicateur": "part_analyses_salinite_depassement", "annee": int(annee),
                    "valeur": x.depasse.mean() * 100}]
    # marais de la Dives : qualitomètre le plus salé de la ZNIEFF, chaque année
    for par in (CHLORURES, CONDUCTIVITE):
        sm = stats[(stats.par == par) & stats.bss_id.isin(st.bss_id[st.marais])]
        lignes += [{"code_insee": SIREN_NCPA, "indicateur": f"{SALINITE[par]}_nappes_marais_moy", "annee": int(y),
                    "valeur": v} for y, v in sm.groupby("annee").moy.max().items()]

    # couche : dernière moyenne annuelle et historique de chaque qualitomètre
    props = {}
    for b, x in stats.groupby("bss_id"):
        p = {"marais": bool(st.set_index("bss_id").marais[b])}
        for par, nom in SALINITE.items():
            h = x[x.par == par].sort_values("annee")
            if len(h):
                p[nom] = round(float(h.moy.iloc[-1]), 0)
                p[f"an_{nom}"] = int(h.annee.iloc[-1])
                if par != SODIUM:
                    p[f"hist_{nom}"] = [[int(y), round(float(v), 0)] for y, v in zip(h.annee, h.moy)]
        props[b] = p
    return lignes, props


def nappes():
    st = pd.DataFrame(tout(STATIONS_NAP, {"code_commune": ",".join(codes()), "size": 500,
                                          "fields": "bss_id,code_bss,code_insee,nom_commune,nom_nature_pe,"
                                                    "longitude,latitude"}))
    a = pd.DataFrame(tout(ANALYSES_NAP, {"bss_id": ",".join(st.bss_id), "code_param": NITRATES,
                                         "date_debut_prelevement": f"{PREMIERE}-01-01",
                                         "date_fin_prelevement": f"{DERNIERE}-12-31", "size": 20000,
                                         "fields": "bss_id,date_debut_prelevement,resultat,code_unite,"
                                                   "code_qualification,code_remarque_analyse"}))
    a = retenues(a, NITRATES, ["bss_id", "date_debut_prelevement"], "code_remarque_analyse")
    a["annee"] = a.date_debut_prelevement.str[:4].astype(int)
    moy = a.groupby(["bss_id", "annee"]).resultat.mean().rename("valeur").reset_index()
    moy = moy.merge(st[["bss_id", "code_insee"]], on="bss_id")
    lignes = par_commune(moy, "nitrates_nappes_moy")
    st["marais"] = st.code_insee.isin(communes_marais())
    sal, props = salinite(st)
    df = ecrire_indicateurs(lignes + sal, "hubeau_nappes")
    journal("hubeau_nappes", f"nitrates {PREMIERE}–{DERNIERE}, salinité {PREMIERE_SALINITE}–{DERNIERE}",
            len(lignes) + len(sal), ANALYSES_NAP,
            f"{len(a)} analyses de nitrates, {moy.bss_id.nunique()} qualitomètres mesurés sur {len(st)} dans NCPA ; "
            f"chlorures, conductivité, sodium de {len(props)} qualitomètres, dont {int(st.marais.sum())} "
            f"dans le marais de la Dives")
    resume(df, "hubeau_nappes")

    der = moy.sort_values("annee").groupby("bss_id").last()
    return [point(s.longitude, s.latitude, {
        "id": s.bss_id, "cat": "nappe", "nom": f"{s.nom_nature_pe} {s.code_bss}", "commune": s.nom_commune,
        "nitrates": round(float(der.loc[s.bss_id, "valeur"]), 1) if s.bss_id in der.index else None,
        "an_nitrates": int(der.loc[s.bss_id, "annee"]) if s.bss_id in der.index else None,
        **props.get(s.bss_id, {})})
        for s in st.itertuples() if s.bss_id in der.index or s.bss_id in props]


def main():
    n = ecrire_couche("stations_eau", rivieres() + nappes())
    print(f"  couche stations_eau : {n} stations")


if __name__ == "__main__":
    main()
