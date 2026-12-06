"""
Patrimoine et paysages : monuments historiques, espaces protégés au titre du patrimoine, logements et DPE qui s'y
trouvent, lieux culturels, unités paysagères.

- Monuments historiques : base Mérimée (POP, ministère de la Culture), export complet (≈ 100 Mo, téléchargé dans
  data/raw/patrimoine/ s'il a plus de 30 jours). Un monument est rattaché à la commune où tombent ses coordonnées,
  à défaut au code INSEE de la notice (s'il est actuel). « Classé » : au moins une partie classée.
- Espaces protégés : servitudes d'utilité publique du Géoportail de l'urbanisme (WFS Géoplateforme `wfs_sup`) :
  AC1 (monument historique et ses abords, rayon de 500 m ou périmètre délimité), AC2 (sites classés et inscrits,
  enceinte du générateur, avec son type), AC4 (sites patrimoniaux remarquables). Les familles sont fusionnées avant
  le calcul des parts. Leur union est le secteur où un permis passe par l'architecte des Bâtiments de France (ABF).
  Un monument de Mérimée que le GPU ne couvre pas reçoit le rayon légal de 500 m (abords par défaut).
- Logements en espace protégé : bâtiments BD TOPO qui comptent au moins un logement, point intérieur dans l'union
  (même méthode que 25_bruit.py). DPE : DPE ADEME géolocalisés par la BAN (coordonnées Lambert 93) dans l'union.
- Lieux culturels : base Basilic (DEPS, ministère de la Culture), hors patrimoine (monuments, espaces protégés,
  lieux archéologiques : couverts par Mérimée et le GPU). Bibliothèques, cinémas, librairies et maisons de la
  presse, autres lieux (spectacle, musées, micro-folies).
- Unités paysagères : atlas des paysages de Normandie (DREAL, 2024), couche de lecture seulement.

Écartés faute de données exploitables : Maisons des Illustres et jardins remarquables (aucun dans NCPA),
sous-unités paysagères (non définies sur NCPA), installations solaires en secteur ABF (registre agrégé),
zones de présomption de prescription archéologique (non diffusées).

Usage : python scripts/28_patrimoine.py   (après 01_referentiel_communes.py)
"""
import importlib.util
import time
import zipfile

import geopandas as gpd
import pandas as pd
import shapely

from commun import (AUJOURDHUI, LAMBERT93, RACINE, RAW, SIREN_NCPA, SORTIES, codes, contours_2154, ecrire_couche,
                    ecrire_indicateurs, get_json, journal, point, resume, telecharger)

DOSSIER = RAW / "patrimoine"
MERIMEE = "https://ministere-culture.s3.sbg.io.cloud.ovh.net/POP/merimee.csv"
BASILIC_JEU = "https://www.data.gouv.fr/api/1/datasets/61777ddaa9101d073e5506cd/"
PAYSAGES = ("https://atom.geo-ide.developpement-durable.gouv.fr/atomArchive/GetResource"
            "?id=c4c91c8c-c3dd-4782-aa7b-c4791ccc349c&dataType=dataset")
DPE = "https://data.ademe.fr/data-fair/api/v1/datasets/dpe03existant/lines"
WFS = "https://data.geopf.fr/wfs/ows"
POP = "https://pop.culture.gouv.fr/notice/merimee/"
FRAICHEUR_JOURS = 30
RAYON_ABORDS_M = 500
SEUIL_PRESENCE_M2 = 10_000      # un SPR « présent » dans NCPA y a au moins 1 ha
MARGE_COUCHE_M = 1_000
SIMPLIFICATION_M = 8
CULTURE = {"Bibliothèque": "bibliotheque", "Cinéma": "cinema", "Librairie": "librairie",
           "Papeterie et maisons de la presse": "librairie"}
INDICATEURS_CULTURE = {"bibliotheque": "nb_bibliotheques", "cinema": "nb_cinemas", "librairie": "nb_librairies",
                       "autre": "nb_autres_lieux_culturels"}


def recent(f) -> bool:
    return f.exists() and time.time() - f.stat().st_mtime < FRAICHEUR_JOURS * 86400


def rattacher(points: gpd.GeoDataFrame, com: gpd.GeoDataFrame) -> pd.Series:
    """Commune de chaque point (jointure spatiale), NaN hors NCPA."""
    j = gpd.sjoin(points[["geometry"]], com[["code_insee", "geometry"]], how="left", predicate="within")
    return j[~j.index.duplicated()].code_insee


# ---------------------------------------------------------------- monuments historiques (Mérimée)
def monuments(com) -> gpd.GeoDataFrame:
    f = DOSSIER / "merimee.csv"
    if not recent(f):
        print("Téléchargement de Mérimée (≈ 100 Mo)…")
        telecharger(MERIMEE, f)
    cols = ["Reference", "Titre_editorial_de_la_notice", "Commune_forme_editoriale", "COG_Insee_lors_de_la_protection",
            "Typologie_de_la_protection", "Date_et_typologie_de_la_protection", "Format_abrege_du_siecle_de_construction",
            "Denomination_de_l_edifice", "coordonnees_au_format_WGS84", "Departement_format_numerique",
            "Typologie_du_dossier"]
    m = pd.read_csv(f, sep="|", dtype=str, keep_default_na=False, usecols=cols)
    m = m[m.Departement_format_numerique.str.contains("14") & m.Typologie_de_la_protection.str.contains("MH")]
    m = m[~m.Typologie_du_dossier.str.lower().str.contains("renvoi")].drop_duplicates("Reference")
    xy = m.coordonnees_au_format_WGS84.str.split(",", expand=True)
    m["lat"], m["lon"] = pd.to_numeric(xy[0], errors="coerce"), pd.to_numeric(xy[1], errors="coerce")
    g = gpd.GeoDataFrame(m, geometry=gpd.points_from_xy(m.lon, m.lat), crs="EPSG:4326").to_crs(LAMBERT93)
    g["code_insee"] = rattacher(g, com)
    sans = g.lat.isna()
    cog = g.COG_Insee_lors_de_la_protection.str.split(r"[;,| ]+").str[0]
    g.loc[sans, "code_insee"] = cog[sans].where(cog[sans].isin(codes()))
    g = g[g.code_insee.notna()].copy()
    g["classe"] = g.Typologie_de_la_protection.str.lower().str.contains("classé")
    print(f"Mérimée : {len(g)} monuments historiques dans NCPA ({g.classe.sum()} classés, "
          f"{sans[g.index].sum()} sans coordonnées, rattachés par le code INSEE)")
    return g


# ---------------------------------------------------------------- servitudes AC1, AC2, AC4 (GPU)
def wfs(typename: str, emprise, filtre: str = "") -> list[dict]:
    b = emprise
    cql = f"BBOX(the_geom,{b[0]:.0f},{b[1]:.0f},{b[2]:.0f},{b[3]:.0f},'EPSG:2154')" + (f" AND {filtre}" if filtre else "")
    entites, debut = [], 0
    while True:
        lot = get_json(WFS, {"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature", "TYPENAMES": typename,
                             "OUTPUTFORMAT": "application/json", "SRSNAME": "EPSG:2154", "COUNT": 1000,
                             "STARTINDEX": debut, "CQL_FILTER": cql})["features"]
        entites += lot
        if len(lot) < 1000:
            return entites
        debut += 1000


def servitudes(emprise) -> dict[str, gpd.GeoDataFrame]:
    ass = gpd.GeoDataFrame.from_features(wfs("wfs_sup:assiette_sup_s", emprise, "suptype IN ('ac1','ac4')"),
                                         crs=LAMBERT93)
    gen = gpd.GeoDataFrame.from_features(wfs("wfs_sup:generateur_sup_s", emprise, "suptype IN ('ac2','ac4')"),
                                         crs=LAMBERT93)
    # noms des servitudes : une requête par lot (la table n'a pas de géométrie, pas de BBOX)
    noms, ids = {}, sorted(set(gen.idsup))
    for i in range(0, len(ids), 40):
        lot = ids[i:i + 40]
        r = get_json(WFS, {"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature",
                           "TYPENAMES": "wfs_sup:servitude", "OUTPUTFORMAT": "application/json",
                           "CQL_FILTER": "idsup IN (" + ",".join(f"'{x}'" for x in lot) + ")"})
        noms |= {x["properties"]["idsup"]: x["properties"].get("nomsuplitt") or "" for x in r["features"]}
    gen["nom"] = gen.idsup.map(noms).fillna("")
    for g in (ass, gen):
        g["geometry"] = g.geometry.make_valid()
    ac1 = ass[ass.suptype == "ac1"][["typeass", "nomass", "geometry"]]
    ac2 = gen[gen.suptype == "ac2"].assign(protection=lambda d: d["type"].str.lower())[["nom", "protection", "idsup", "geometry"]]
    spr = ass[ass.suptype == "ac4"].copy()
    spr["nom"] = (spr.nomass.str.replace(r"^AC4_SPR-DE-", "", regex=True).str.replace(r"_ass$", "", regex=True)
                  .str.replace("-", " ").str.title().str.replace(" Sur ", "-sur-"))
    print(f"GPU : {len(ac1)} assiettes AC1, {len(ac2)} sites AC2 ({(ac2.protection == 'classé').sum()} classés), "
          f"{len(spr)} SPR dans l'emprise")
    return {"ac1": ac1, "ac2": ac2, "spr": spr[["nom", "geometry"]]}


# ---------------------------------------------------------------- croisements
def logements(emprise) -> gpd.GeoDataFrame:
    spec = importlib.util.spec_from_file_location("bruit", RACINE / "scripts" / "25_bruit.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.logements_bdtopo(emprise)


def dpe() -> tuple[gpd.GeoDataFrame, int]:
    q = f"code_insee_ban:({' OR '.join(codes())}) AND type_batiment:(maison OR appartement)"
    p = {"qs": q, "size": 10000,
         "select": "numero_dpe,etiquette_dpe,code_insee_ban,coordonnee_cartographique_x_ban,coordonnee_cartographique_y_ban"}
    lignes, url, total = [], DPE, None
    while url:
        r = get_json(url, p if url == DPE else None)
        total = r["total"] if total is None else total
        lignes += r["results"]
        url = r.get("next")
    if len(lignes) != total:
        raise SystemExit(f"DPE : {len(lignes)} reçus sur {total}")
    d = pd.DataFrame(lignes)
    d = d[d.coordonnee_cartographique_x_ban.notna()]
    print(f"DPE : {total} DPE de logements, {len(d)} géolocalisés")
    return gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d.coordonnee_cartographique_x_ban,
                                                           d.coordonnee_cartographique_y_ban), crs=LAMBERT93), total


# ---------------------------------------------------------------- lieux culturels (Basilic)
def basilic(com) -> tuple[gpd.GeoDataFrame, str]:
    meta = get_json(BASILIC_JEU)
    res = max((r for r in meta["resources"] if r["format"] == "csv"), key=lambda r: r["last_modified"])
    f = DOSSIER / "basilic.csv"
    if not recent(f):
        print("Téléchargement de Basilic (≈ 50 Mo)…")
        telecharger(res["url"], f)
    b = pd.read_csv(f, sep=";", dtype=str, keep_default_na=False, encoding="utf-8-sig")
    b = b[(b.Domaine != "Patrimoine") | (b["Type équipement ou lieu"] == "Musée")]
    b = b[b.Demographie_AP.isin(["Actif", ""])]
    b["lat"], b["lon"] = pd.to_numeric(b.Latitude, errors="coerce"), pd.to_numeric(b.Longitude, errors="coerce")
    b = b[b.code_insee.str.startswith("14")]
    g = gpd.GeoDataFrame(b, geometry=gpd.points_from_xy(b.lon, b.lat), crs="EPSG:4326").to_crs(LAMBERT93)
    g["commune_ncpa"] = rattacher(g, com)
    g.loc[g.lat.isna(), "commune_ncpa"] = g.code_insee.where(g.code_insee.isin(codes()))
    g = g[g.commune_ncpa.notna()].copy()
    g = g.rename(columns={"Type équipement ou lieu": "type_lieu", "Label et appellation": "label"})
    g["cat"] = g.type_lieu.map(CULTURE).fillna("autre")
    print(f"Basilic : {len(g)} lieux culturels dans NCPA " + str(g.cat.value_counts().to_dict()))
    return g, res["last_modified"][:10]


# ---------------------------------------------------------------- couches
def surfaces(g: gpd.GeoDataFrame, zone, props) -> list[dict]:
    g = g.copy()
    g["geometry"] = g.geometry.intersection(zone).simplify(SIMPLIFICATION_M)
    g = g[~g.is_empty]
    return [{"type": "Feature", "properties": props(r),
             "geometry": shapely.geometry.mapping(shapely.set_precision(geom, 1e-5))}
            for r, geom in zip(g.itertuples(), g.to_crs("EPSG:4326").geometry)]


def unites_paysageres(zone) -> gpd.GeoDataFrame:
    f = DOSSIER / "unites_paysageres.zip"
    if not f.exists():
        telecharger(PAYSAGES, f)
    nom = next(n for n in zipfile.ZipFile(f).namelist() if n.endswith(".shp"))
    g = gpd.read_file(f"/vsizip/{f.as_posix()}/{nom}").to_crs(LAMBERT93)
    g["geometry"] = g.geometry.make_valid()
    return g[g.intersects(zone)]


def main():
    DOSSIER.mkdir(parents=True, exist_ok=True)
    annee = int(AUJOURDHUI[:4])
    com = contours_2154()
    ncpa = com.dissolve().geometry.iloc[0]
    zone = ncpa.buffer(MARGE_COUCHE_M)
    emprise = ncpa.buffer(2_000).bounds

    mh = monuments(com)
    sup = servitudes(emprise)
    # SPR voisins (Deauville, Villers-sur-Mer) : une frange de numérisation touche parfois la limite communale
    sup["spr"] = sup["spr"][sup["spr"].intersection(ncpa).area >= SEUIL_PRESENCE_M2]

    # abords : GPU, complété du rayon légal autour des monuments que le GPU ne couvre pas
    abords_gpu = sup["ac1"].union_all()
    # dans un SPR, les abords ne s'appliquent pas : le règlement du SPR les remplace
    couvert = shapely.union_all([abords_gpu, *sup["spr"].geometry])
    hors = mh[mh.geometry.notna() & ~mh.is_empty & ~mh.within(couvert)]
    complement = hors.buffer(RAYON_ABORDS_M)
    abords = shapely.union_all([abords_gpu, *complement.geometry]) if len(hors) else abords_gpu
    print(f"Abords : {len(hors)} monuments hors des servitudes AC1 du GPU, rayon de {RAYON_ABORDS_M} m ajouté"
          + (f" ({', '.join(hors.Titre_editorial_de_la_notice.head(5))}…)" if len(hors) else ""))
    familles = {
        "part_abords_mh": abords,
        "part_sites_classes": sup["ac2"][sup["ac2"].protection == "classé"].union_all(),
        "part_sites_inscrits": sup["ac2"][sup["ac2"].protection == "inscrit"].union_all(),
        "part_spr": sup["spr"].union_all(),
    }
    union = shapely.union_all([g for g in familles.values() if g is not None and not g.is_empty])
    familles["part_espaces_patrimoniaux"] = union

    lignes = []
    def ajoute(code, ind, v):
        lignes.append({"code_insee": code, "indicateur": ind, "annee": annee, "valeur": v})

    # parts de surface (unions, NCPA recalculée sur l'union)
    for ind, geom in familles.items():
        vide = geom is None or geom.is_empty
        for c, g in zip(com.code_insee, com.geometry):
            ajoute(c, ind, 0.0 if vide else geom.intersection(g).area / g.area * 100)
        ajoute(SIREN_NCPA, ind, 0.0 if vide else geom.intersection(ncpa).area / ncpa.area * 100)

    # monuments historiques
    for c in codes():
        s = mh[mh.code_insee == c]
        ajoute(c, "nb_monuments_historiques", len(s))
        ajoute(c, "nb_mh_classes", int(s.classe.sum()))
        ajoute(c, "nb_mh_inscrits", int((~s.classe).sum()))
    ajoute(SIREN_NCPA, "nb_monuments_historiques", len(mh))
    ajoute(SIREN_NCPA, "nb_mh_classes", int(mh.classe.sum()))
    ajoute(SIREN_NCPA, "nb_mh_inscrits", int((~mh.classe).sum()))
    df = ecrire_indicateurs([x for x in lignes if x["indicateur"].startswith("nb_m")], "merimee")
    ecrire_indicateurs([x for x in lignes if x["indicateur"].startswith("part_")], "gpu_sup")

    # logements et DPE en espace protégé
    lg = logements(emprise)
    lg["code_insee"] = rattacher(lg, com)
    lg = lg[lg.code_insee.notna()]
    lg["dedans"] = lg.within(union)
    dp, nb_dpe = dpe()
    dp["code_insee"] = rattacher(dp, com)
    dp = dp[dp.code_insee.notna()]
    dp["dedans"] = dp.within(union)
    dp["fg"] = dp.etiquette_dpe.isin(["F", "G"])
    croise = []
    for c, sl, sd in [(c, lg[lg.code_insee == c], dp[dp.code_insee == c]) for c in codes()] + [(SIREN_NCPA, lg, dp)]:
        log_in, log_tot = sl.logements[sl.dedans].sum(), sl.logements.sum()
        d_in = sd[sd.dedans]
        croise += [
            {"code_insee": c, "indicateur": "logements_espaces_patrimoniaux", "annee": annee, "valeur": log_in},
            {"code_insee": c, "indicateur": "part_logements_espaces_patrimoniaux", "annee": annee,
             "valeur": log_in / log_tot * 100 if log_tot else None},
            {"code_insee": c, "indicateur": "nb_dpe_espaces_patrimoniaux", "annee": annee, "valeur": len(d_in)},
            {"code_insee": c, "indicateur": "part_dpe_fg_espaces_patrimoniaux", "annee": annee,
             "valeur": d_in.fg.mean() * 100 if len(d_in) else None}]
    ecrire_indicateurs(croise, "abf_croisements")

    # lieux culturels
    cu, maj_basilic = basilic(com)
    culture = []
    for c, s in [(c, cu[cu.commune_ncpa == c]) for c in codes()] + [(SIREN_NCPA, cu)]:
        culture.append({"code_insee": c, "indicateur": "nb_lieux_culturels", "annee": annee, "valeur": len(s)})
        for cat, ind in INDICATEURS_CULTURE.items():
            culture.append({"code_insee": c, "indicateur": ind, "annee": annee, "valeur": int((s.cat == cat).sum())})
    df = ecrire_indicateurs(culture, "basilic")

    # couches web
    n = ecrire_couche("monuments_historiques", [point(lon, lat, {
        "nom": r.Titre_editorial_de_la_notice, "commune": r.Commune_forme_editoriale,
        "cat": "classe" if r.classe else "inscrit", "protection": r.Date_et_typologie_de_la_protection,
        "siecle": r.Format_abrege_du_siecle_de_construction, "url": POP + r.Reference})
        for r, lon, lat in zip(mh.itertuples(), mh.lon, mh.lat) if pd.notna(lon)])
    a = gpd.GeoDataFrame(geometry=[abords], crs=LAMBERT93)
    ecrire_couche("abords_mh", surfaces(a, zone, lambda r: {"nom_site": "Abords de monuments historiques",
                                                            "type": "rayon de 500 m ou périmètre délimité"}))
    ecrire_couche("sites_proteges", surfaces(sup["ac2"], zone, lambda r: {
        "nom_site": r.nom or "Site", "type": f"site {r.protection}", "cat": "classe" if r.protection == "classé" else "inscrit"}))
    ecrire_couche("spr", surfaces(sup["spr"], zone, lambda r: {"nom_site": f"SPR de {r.nom}",
                                                               "type": "site patrimonial remarquable"}))
    up = unites_paysageres(ncpa)
    ecrire_couche("unites_paysageres", surfaces(up, zone, lambda r: {
        "nom_site": r.nom, "type": f"unité paysagère {r.etiquette}", "cat": r.etiquette, "url_fiche": r.lien_pg_at}))
    ecrire_couche("lieux_culture", [point(lon, lat, {
        "nom": r.Nom.replace("&amp;", "&"), "commune": r.libelle_geographique, "cat": r.cat,
        "type": r.type_lieu, "label": r.label})
        for r, lon, lat in zip(cu.itertuples(), cu.lon, cu.lat) if pd.notna(lon)])

    journal("merimee", f"base Mérimée au {AUJOURDHUI}", len(mh) * 3, MERIMEE,
            f"{len(mh)} monuments, {int(mh.classe.sum())} classés ; {n} sur la carte")
    journal("gpu_sup", f"servitudes AC1, AC2, AC4 au {AUJOURDHUI}", 5 * 39, WFS,
            f"{len(sup['ac2'])} sites, {len(sup['spr'])} SPR dans l'emprise ; {len(hors)} monuments sans abords au "
            f"GPU, rayon de {RAYON_ABORDS_M} m ajouté")
    journal("abf_croisements", f"BD TOPO et DPE au {AUJOURDHUI}", len(croise), WFS + " ; " + DPE,
            f"{int(lg.logements.sum())} logements BD TOPO, {len(dp)} DPE géolocalisés sur {nb_dpe}")
    journal("basilic", f"Basilic du {maj_basilic}", len(culture), BASILIC_JEU, f"{len(cu)} lieux dans NCPA")
    journal("dreal_paysages", "atlas des paysages de Normandie (2024)", len(up), PAYSAGES,
            f"{len(up)} unités paysagères touchent NCPA (couche seulement)")
    for s in ("merimee", "gpu_sup", "abf_croisements", "basilic"):
        resume(df, s)

    SORTIES.mkdir(exist_ok=True)
    f = SORTIES / "observatoire.gpkg"
    mh[["Reference", "Titre_editorial_de_la_notice", "code_insee", "classe", "geometry"]].to_file(
        f, layer="patrimoine_monuments_historiques", driver="GPKG")
    a.to_file(f, layer="patrimoine_abords_mh", driver="GPKG")
    sup["ac2"].to_file(f, layer="patrimoine_sites", driver="GPKG")
    sup["spr"].to_file(f, layer="patrimoine_spr", driver="GPKG")
    up[["nom", "etiquette", "geometry"]].to_file(f, layer="paysages_unites", driver="GPKG")


if __name__ == "__main__":
    main()
