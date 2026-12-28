"""
Projet QGIS livré avec la base consolidée : couches rangées par groupes, couleurs du site, indicateurs clés par commune.

Écrit à partir de la base elle-même, sans QGIS (le format .qgs est du XML) : les années, les classes et la liste des
couches suivent donc chaque mise à jour. Une couche absente de COUCHES arrive quand même, en gris, dans « Autres couches ».
Le projet cherche la base dans son propre dossier : les deux fichiers restent ensemble.

Sémiologie de l'observatoire : cercles proportionnels pour les valeurs absolues, aplats pour les relatives.

Lancé par « python scripts/base.py qgis », et à la publication d'une version (base.py publier).
"""
import math
import sqlite3
import zipfile
from contextlib import closing
from pathlib import Path
from typing import NamedTuple
from xml.etree import ElementTree as ET

import base_schema as schema

PROJET = "observatoire_ncpa.qgz"
VERSION_PROJET = 2            # à augmenter quand la présentation change : la base est alors republiée
VERSION_QGIS = "3.28.0-Firenze"       # version annoncée : la plus ancienne visée, pour ne pas alarmer à l'ouverture

SEQ = ["#EEF1E6", "#CFD8B8", "#9FB27F", "#6B8A4E", "#3F5F2C"]                                     # 01-outils.js
DIV = ["#3F5F2C", "#9FB27F", "#F2C9A0", "#D9774A", "#B91E27"]
PRESSION = ["#F8EFDF", "#EBCB9B", "#D79C58", "#A9652A", "#663512"]
ZERO, CERCLES, AUTRE = "#FBFAF7", "#2A6F7F", "#8C877E"
SRSID = {2154: 145, 3857: 3857}      # numéro interne de QGIS : sans lui, il ignore le code EPSG
DIAMETRE_MAX = 14             # mm, pour la plus grande valeur communale

# Indicateurs prêts à afficher : une vingtaine, les 300 autres sont dans la table « Toutes les valeurs »
INDICATEURS = {
    "Population et habitat": ["population", "part_res_secondaires", "part_rp_avant_1971", "part_dpe_fg"],
    "Énergie": ["conso_elec_gaz_mwh", "conso_elec_gaz_mwh_hab", "prod_enr_mwh", "taux_couverture_enr"],
    "Sols": ["part_artif", "conso_enaf_depuis_2021_ha", "rythme_enaf_vs_ref"],
    "Nature et agriculture": ["part_zones_humides", "densite_haies_ml_ha", "part_prairies_perm", "part_bio",
                              "specialisation_agricole"],
    "Risques et nuisances": ["part_eaip_ce", "part_eaip_sm", "part_rga_moyen_fort", "nb_catnat",
                             "logements_bruit_lden55"],
    "Mobilité": ["part_navettes_voiture", "passages_tc_jour", "km_cyclable"],
}


class Couche(NamedTuple):
    nom: str
    couleur: str
    categories: dict[str, tuple[str, str]] = {}       # valeur → (libellé, couleur)
    champ: str = "cat"


# Mêmes noms et mêmes couleurs que la carte du site (DEF_COUCHES, src/js/01-outils.js ; contrôlé par site.test.cjs)
COUCHES: dict[str, dict[str, Couche]] = {
    "Nature et paysages": {
        "couche_protection_forte": Couche("Protection forte ou foncière", "#f47230"),
        "couche_natura2000": Couche("Natura 2000 (ZSC, ZPS)", "#00b894"),
        "couche_znieff1": Couche("ZNIEFF de type I", "#257de0"),
        "couche_znieff2": Couche("ZNIEFF de type II", "#6a4ce2"),
        "couche_zones_humides": Couche("Zones humides (DREAL)", "#1aa6b7"),
        "couche_tvb_reservoirs": Couche("Réservoirs de biodiversité (SRCE 2014)", "#2E6B1F", {
            "humide": ("Milieux humides", "#2A7FB8"), "littoral": ("Milieux littoraux", "#00A0A0"),
            "boise": ("Milieux boisés", "#2E6B1F"), "ouvert": ("Milieux ouverts", "#B5A33B")}),
        "couche_tvb_corridors": Couche("Corridors écologiques (SRCE 2014)", "#6BAF4F", {
            "B1": ("Corridor bleu fragile", "#2A7FB8"), "B2": ("Corridor bleu robuste", "#9CC8E6"),
            "V1": ("Corridor vert fragile", "#4F8F2A"), "V2": ("Corridor vert robuste", "#A6CB84"),
            "V3": ("Corridor vert très robuste", "#D9E8C9")}),
        "couche_unites_paysageres": Couche("Unités paysagères (atlas DREAL 2024)", "#8C877E", {
            "10": ("Plaine de Caen", "#C4502E"), "03": ("Littoral du Bessin à la Dives", "#00869E"),
            "04": ("Littoral de la Dives à la Touques", "#7B57B0"),
            "07": ("Plateaux et vallées du Pays d’Auge", "#4F8F2A"),
            "08": ("Marais de la Dives et coteaux", "#B88A12")}),
    },
    "Eau et littoral": {
        "couche_stations_eau": Couche("Stations de mesure de la qualité de l'eau", "#00869E", {
            "riviere": ("Cours d'eau", "#00869E"), "nappe": ("Nappe (source, forage, puits)", "#7B57B0")}),
        "couche_baignade": Couche("Sites de baignade", "#00869E"),
        "couche_step": Couche("Stations d’épuration", "#2A6F7F", {
            "conforme": ("Conforme (équipement et performance)", "#2A6F7F"), "non_conforme": ("Non conforme", "#B91E27"),
            "inconnue": ("Conformité inconnue", "#8C877E")}),
        "couche_erosion_cotiere": Couche("Évolution du trait de côte 2000–2020", "#B91E27", {
            "recul": ("Recul", "#B91E27"), "stable": ("Non perceptible", "#B88A12"), "avancee": ("Avancée", "#1E9E5A"),
            "ouvrage": ("Ouvrages (côte fixée)", "#5C5F5A"), "manquant": ("Traits de côte manquants", "#C9C5BC")}),
    },
    "Risques et nuisances": {
        "couche_icpe": Couche("Installations classées (ICPE)", "#B91E27"),
        "couche_irep": Couche("Établissements déclarant des rejets polluants (IREP)", "#8C3B12", {
            "actif": ("Déclarations récentes", "#8C3B12"),
            "ancien": ("Plus de déclaration depuis deux ans", "#B7A99A")}),
        "couche_classement_sonore": Couche("Voies classées bruyantes", "#B91E27", {
            "1": ("Catégorie 1 (300 m)", "#6E1423"), "2": ("Catégorie 2 (250 m)", "#B91E27"),
            "3": ("Catégorie 3 (100 m)", "#D9762B"), "4": ("Catégorie 4 (30 m)", "#E9A84C"),
            "5": ("Catégorie 5 (10 m)", "#C9B98A")}),
        "couche_bruit_lden": Couche("Bruit des routes et du fer (Lden, CBS 2022)", "#C2741A", {
            "55": ("55–60 dB", "#F2D27A"), "60": ("60–65 dB", "#E9A84C"), "65": ("65–70 dB", "#D9762B"),
            "70": ("70–75 dB", "#B91E27"), "75": ("75 dB et plus", "#6E1423")}),
        "couche_eclairage_nocturne": Couche("Éclairage public la nuit (changements détectés)", "#E0B13A", {
            "E": ("Extinction en cœur de nuit", "#1F2D50"), "R": ("Extinction partielle ou rénovation", "#6A7FB5"),
            "A": ("Abandon de l'extinction ou extension", "#E0B13A"), "D": ("Extension du parc", "#E8772E"),
            "X": ("Aucun changement détecté", "#BDB8AE"), "HT": ("Non étudiée (trop peu éclairée)", "#EFECE6")}),
    },
    "Mobilité": {
        "couche_arrets_tc": Couche("Arrêts de transport en commun", "#1B211F", {
            "train": ("Gare (train)", "#1F5FA8"), "car": ("Car régional", "#1B211F"), "bus": ("Bus urbain", "#8C877E")}),
        "couche_irve": Couche("Stations de recharge (IRVE)", "#1E9E5A"),
        "couche_covoiturage": Couche("Lieux de covoiturage", "#C2741A"),
        "couche_amenagements_cyclables": Couche("Aménagements cyclables", "#1E9E5A", {
            "voie_verte": ("Voie verte", "#1E9E5A"), "piste": ("Piste cyclable", "#257de0"),
            "bande": ("Bande ou double sens", "#C2741A"), "autre": ("Autre aménagement", "#8C877E")}),
    },
    "Patrimoine et culture": {
        "couche_monuments_historiques": Couche("Monuments historiques", "#7B3B6B", {
            "classe": ("Classé (au moins en partie)", "#7B3B6B"), "inscrit": ("Inscrit", "#E9A84C")}),
        "couche_lieux_culture": Couche("Lieux culturels", "#00869E", {
            "bibliotheque": ("Bibliothèque", "#00869E"), "cinema": ("Cinéma", "#C4502E"),
            "librairie": ("Librairie, presse", "#B88A12"), "autre": ("Autre (spectacle, musée)", "#7B57B0")}),
        "couche_spr": Couche("Site patrimonial remarquable", "#7B57B0"),
        "couche_sites_proteges": Couche("Sites classés et inscrits", "#4F8F2A", {
            "classe": ("Site classé", "#2E6B1F"), "inscrit": ("Site inscrit", "#9FB27F")}),
        "couche_abords_mh": Couche("Abords des monuments historiques", "#C2741A"),
    },
    "Habitat en détail": {
        "couche_rge": Couche("Entreprises RGE", "#7B57B0"),
        "detail_dpe": Couche("Diagnostics énergétiques (DPE)", AUTRE, {
            "A": ("A", "#009C6D"), "B": ("B", "#52B153"), "C": ("C", "#78BD76"), "D": ("D", "#F4E70F"),
            "E": ("E", "#F0B50F"), "F": ("F", "#EB8235"), "G": ("G", "#D7221F")}, "etiquette_dpe"),
        "detail_batiments_logements": Couche("Bâtiments de logements", "#8C877E", {
            "1": ("Exposé au bruit (Lden 55 dB ou plus)", "#C2741A"), "0": ("Non exposé", "#8C877E")}, "bruit_lden55"),
    },
}
NOMS_TABLES = {"v_valeurs": "Toutes les valeurs", "indicateurs": "Définition des indicateurs", "sources": "Sources et licences",
               "pcaet_fiches": "Fiches actions du PCAET", "dictionnaire": "Dictionnaire des colonnes"}
PLAN_IGN = ("type=xyz&zmin=0&zmax=19&crs=EPSG:3857&url=https://data.geopf.fr/wmts?SERVICE%3DWMTS%26REQUEST%3DGetTile"
            "%26VERSION%3D1.0.0%26LAYER%3DGEOGRAPHICALGRIDSYSTEMS.PLANIGNV2%26STYLE%3Dnormal%26FORMAT%3Dimage/png"
            "%26TILEMATRIXSET%3DPM%26TILEMATRIX%3D%7Bz%7D%26TILEROW%3D%7By%7D%26TILECOL%3D%7Bx%7D")


# --------------------------------------------------------------------------- découpage (comme 01b-classes.js)
def jenks(tries: list[float], k: int) -> list[float]:
    """Seuils naturels de Fisher-Jenks : bornes supérieures (incluses) des k-1 premières classes."""
    n = len(tries)
    cumul, carres = [0.0], [0.0]
    for x in tries:
        cumul.append(cumul[-1] + x)
        carres.append(carres[-1] + x * x)
    ecart = lambda i, j: carres[j] - carres[i] - (cumul[j] - cumul[i]) ** 2 / (j - i)        # valeurs i à j-1
    cout = [[math.inf] * (n + 1) for _ in range(k + 1)]
    coupe = [[0] * (n + 1) for _ in range(k + 1)]
    cout[0][0] = 0
    for c in range(1, k + 1):
        for j in range(c, n + 1):
            cout[c][j], coupe[c][j] = min((cout[c - 1][i] + ecart(i, j), i) for i in range(c - 1, j))
    bornes, j = [], n
    for c in range(k, 1, -1):
        j = coupe[c][j]
        bornes.append(tries[j - 1])
    return bornes[::-1]


def teintes(palette: list[str], n: int) -> list[str]:
    return [palette[round(i * (len(palette) - 1) / max(1, n - 1))] for i in range(n)]


def nombre(x: float, decimales: int) -> str:
    return f"{x:,.{decimales}f}".replace(",", "\u202f").replace(".", ",")


def classes(valeurs: list[float], decimales: int, seuils: list[float], libelles: list[str], palette: str) \
        -> list[tuple[float, float, str, str]]:
    """(minimum, maximum, libellé, couleur) : seuils de référence s'il y en a, sinon Jenks avec la classe 0 à part."""
    v = sorted(valeurs)
    if not v:
        return []
    pal = {"divergente": DIV, "divergente_inverse": DIV[::-1], "pression": PRESSION}.get(palette, SEQ)
    if seuils:
        bornes = [min(v[0], seuils[0]), *seuils, max(v[-1], seuils[-1])]
        noms = [f"moins de {nombre(seuils[0], decimales)}",
                *(f"{nombre(a, decimales)} à {nombre(b, decimales)}" for a, b in zip(seuils, seuils[1:])),
                f"{nombre(seuils[-1], decimales)} et plus"]
        noms = [libelles[i] if i < len(libelles) and libelles[i] else n for i, n in enumerate(noms)]
        return list(zip(bornes, bornes[1:], noms, teintes(pal, len(noms))))
    nz = [x for x in v if x != 0]
    zero = [(0.0, 0.0, "0", ZERO)] if len(nz) < len(v) else []
    if not nz:
        return zero
    k = min(len(SEQ) - len(zero), len(set(nz)))
    hauts = sorted({*jenks(nz, k), nz[-1]})
    bornes, debut = [], nz[0]
    for h in hauts:
        bornes.append((debut, h))
        debut = next((x for x in nz if x > h), h)
    return zero + [(a, b, nombre(a, decimales) if a == b else f"{nombre(a, decimales)} à {nombre(b, decimales)}", c)
                   for (a, b), c in zip(bornes, teintes(pal[len(zero):], len(bornes)))]


# --------------------------------------------------------------------------- écriture du XML
def el(parent, balise: str, texte: str | None = None, **attributs):
    e = ET.SubElement(parent, balise, {k.rstrip("_").replace("__", "-"): str(v) for k, v in attributs.items()})
    e.text = texte
    return e


def rgba(couleur: str, alpha: int = 255) -> str:
    return ",".join(str(int(couleur[i:i + 2], 16)) for i in (1, 3, 5)) + f",{alpha}"


def options(parent, valeurs: dict):
    o = el(parent, "Option", type="Map")
    for k, v in valeurs.items():
        el(o, "Option", type="QString", name=k, value=v)


def projection(parent, balise: str = "srs", code: int = 2154):
    s = el(el(parent, balise), "spatialrefsys", nativeFormat="Wkt")
    el(s, "srsid", str(SRSID[code]))
    el(s, "authid", f"EPSG:{code}")


def marqueur(parent, couleur: str, taille: float, alpha: int = 255, formule: str | None = None):
    c = el(parent, "layer", class_="SimpleMarker", enabled=1, locked=0, pass_=0)
    options(c, {"name": "circle", "color": rgba(couleur, alpha), "outline_color": "255,255,255,255",
                "outline_width": 0.2, "outline_width_unit": "MM", "size": taille, "size_unit": "MM",
                "scale_method": "diameter"})
    if formule:
        o = el(el(c, "data_defined_properties"), "Option", type="Map")
        el(o, "Option", type="QString", name="name", value="")
        taille_ = el(el(o, "Option", type="Map", name="properties"), "Option", type="Map", name="size")
        el(taille_, "Option", type="bool", name="active", value="true")
        el(taille_, "Option", type="QString", name="expression", value=formule)
        el(taille_, "Option", type="int", name="type", value=3)
        el(o, "Option", type="QString", name="type", value="collection")


def symbole(parent, nom: str, geometrie: str, couleur: str, alpha: int = 255, contour: str = "#FFFFFF",
            epaisseur: float = 0.2, taille: float = 2.6):
    s = el(parent, "symbol", type={"Point": "marker", "Line": "line", "Polygon": "fill"}[geometrie], name=nom, alpha=1,
           clip_to_extent=1, force_rhr=0)
    if geometrie == "Point":
        marqueur(s, couleur, taille)
    elif geometrie == "Line":
        options(el(s, "layer", class_="SimpleLine", enabled=1, locked=0, pass_=0),
                {"line_color": rgba(couleur), "line_width": 0.8, "line_width_unit": "MM", "capstyle": "round",
                 "joinstyle": "round"})
    else:
        options(el(s, "layer", class_="SimpleFill", enabled=1, locked=0, pass_=0),
                {"color": rgba(couleur, alpha), "style": "solid" if alpha else "no", "outline_color": rgba(contour),
                 "outline_style": "solid", "outline_width": epaisseur, "outline_width_unit": "MM"})
    return s


def rendu_simple(couche, geometrie: str, couleur: str, **style):
    symbole(el(el(couche, "renderer-v2", type="singleSymbol", enableorderby=0, forceraster=0), "symbols"), "0", geometrie,
            couleur, **style)


def rendu_categories(couche, geometrie: str, champ: str, categories: dict[str, tuple[str, str]], **style):
    r = el(couche, "renderer-v2", type="categorizedSymbol", attr=champ, enableorderby=0, forceraster=0, symbollevels=0)
    liste, symboles = el(r, "categories"), el(r, "symbols")
    for k, (valeur, (libelle, couleur)) in enumerate(categories.items()):
        el(liste, "category", type="string", value=valeur, label=libelle, symbol=k, render="true")
        symbole(symboles, str(k), geometrie, couleur, **style)


def rendu_classes(couche, champ: str, classes_: list[tuple]):
    r = el(couche, "renderer-v2", type="graduatedSymbol", attr=champ, graduatedMethod="GraduatedColor", enableorderby=0,
           forceraster=0, symbollevels=0)
    liste, symboles = el(r, "ranges"), el(r, "symbols")
    for k, (bas, haut, libelle, couleur) in enumerate(classes_):
        el(liste, "range", lower=repr(bas), upper=repr(haut), label=libelle, symbol=k, render="true")
        symbole(symboles, str(k), "Polygon", couleur, alpha=225)


def rendu_cercles(couche, champ: str, maximum: float):
    """Surface du cercle proportionnelle à la valeur, posé dans la commune."""
    s = el(el(el(couche, "renderer-v2", type="singleSymbol", enableorderby=0, forceraster=0), "symbols"), "symbol",
           type="fill", name="0", alpha=1, clip_to_extent=1, force_rhr=0)
    centre = el(s, "layer", class_="CentroidFill", enabled=1, locked=0, pass_=0)
    options(centre, {"point_on_surface": 1, "point_on_all_parts": 0, "clip_points": 0})
    marqueur(el(centre, "symbol", type="marker", name="@0@0", alpha=1, clip_to_extent=1, force_rhr=0), CERCLES,
             DIAMETRE_MAX, 165, f'coalesce({DIAMETRE_MAX} * sqrt(max("{champ}", 0) / {maximum!r}), 0)')


def etiquettes(couche, expression: str, priorite: int, gras: bool = False):
    """Une étiquette par commune ; deux couches affichées ensemble : la plus prioritaire l'emporte."""
    couche.set("labelsEnabled", "1")
    s = el(el(couche, "labeling", type="simple"), "settings", calloutType="simple")
    style = el(s, "text-style", fieldName=expression, isExpression=1, fontFamily="Open Sans", fontSize=8,
               fontSizeUnit="Point", fontWeight=75 if gras else 50, textColor="27,33,31,255", textOpacity=1)
    el(style, "text-buffer", bufferDraw=1, bufferSize=0.8, bufferSizeUnits="MM", bufferColor="255,255,255,255",
       bufferOpacity=0.85, bufferNoFill=1)
    el(s, "placement", placement=1, centroidInside=1, centroidWhole=1, quadOffset=4, priority=priorite)
    el(s, "rendering", drawLabels=1, obstacle=1, scaleVisibility=0)


class Projet:
    def __init__(self, titre: str, emprise: tuple[float, float, float, float]):
        self.qgis = ET.Element("qgis", projectname=titre, version=VERSION_QGIS)
        el(self.qgis, "title", titre)
        projection(self.qgis, "projectCrs")
        self.arbre = el(self.qgis, "layer-tree-group")
        toile = el(self.qgis, "mapcanvas", name="theMapCanvas", annotationsVisible=1)
        el(toile, "units", "meters")
        e = el(toile, "extent")
        for nom, v in zip(("xmin", "ymin", "xmax", "ymax"), emprise):
            el(e, nom, str(v))
        projection(toile, "destinationsrs")
        self.couches = el(self.qgis, "projectlayers")
        proprietes = el(self.qgis, "properties")
        el(el(proprietes, "Paths"), "Absolute", "false", type="bool")
        el(el(proprietes, "SpatialRefSys"), "ProjectionsEnabled", "1", type="int")

    def groupe(self, nom: str, parent=None, ouvert: bool = False):
        return el(self.arbre if parent is None else parent, "layer-tree-group", name=nom, checked="Qt::Checked",
                  expanded=int(ouvert))

    def couche(self, groupe, identifiant: str, nom: str, source: str, geometrie: str | None, visible: bool = False,
               resume: str = "", alias: dict[str, str] | None = None, fournisseur: str = "ogr"):
        identifiant = f"observatoire_{identifiant}"           # QGIS renomme les identifiants trop courts
        el(groupe, "layer-tree-layer", id=identifiant, name=nom, checked="Qt::Checked" if visible else "Qt::Unchecked",
           expanded=int(visible and fournisseur == "ogr"), source=source, providerKey=fournisseur)
        image = fournisseur == "wms"
        c = el(self.couches, "maplayer", type="raster" if image else "vector", autoRefreshEnabled=0)
        if not image:
            c.set("geometry", geometrie or "No geometry")
            c.set("labelsEnabled", "0")
        el(c, "id", identifiant)
        el(c, "datasource", source)
        el(c, "layername", nom)
        if resume:
            el(c, "abstract", resume)
        if image:
            projection(c, code=3857)
        elif geometrie:
            projection(c)
        el(c, "provider", fournisseur, **({} if image else {"encoding": "UTF-8"}))
        if alias:
            a = el(c, "aliases")
            for k, (champ, libelle) in enumerate(alias.items()):
                el(a, "alias", field=champ, name=libelle, index=k)
        return c

    def ecrire(self, destination: Path) -> Path:
        ET.indent(self.qgis)
        texte = "<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>\n" + ET.tostring(self.qgis, "unicode") + "\n"
        with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(destination.with_suffix(".qgs").name, texte)
        return destination


# --------------------------------------------------------------------------- contenu du projet
ALIAS = {"nom": "Commune", "code_insee": "Code commune", "valeur": "Valeur", "annee": "Année", "unite": "Unité",
         "libelle": "Indicateur", "statut": "À savoir", "producteur": "Producteur"}


def requete(indicateur: str, annee: int) -> str:
    """Une ligne par commune, vide si la donnée est absente. L'indicateur et l'année se changent dans le filtre."""
    return ("SELECT c.fid, c.geom, c.nom, c.code_insee, v.valeur, v.annee, v.unite, v.libelle, v.statut, v.producteur "
            "FROM communes c LEFT JOIN v_valeurs v ON v.code_territoire = c.code_insee "
            f"AND v.indicateur = '{indicateur}' AND v.annee = {annee}")


def decouper(texte: str | None) -> list[str]:
    return [x.strip() for x in (texte or "").split("|") if x.strip()]


def ajouter_indicateur(p: Projet, db, groupe, source: str, ind: str, visible: bool):
    ligne = db.execute("SELECT libelle, unite, decimales, representation, seuils, libelles_seuils, palette, lecture "
                       "FROM indicateurs WHERE id = ?", (ind,)).fetchone()
    annee = db.execute("SELECT max(annee) FROM valeurs JOIN communes ON code_insee = code_territoire "
                       "WHERE indicateur = ? AND valeur IS NOT NULL", (ind,)).fetchone()[0]
    if ligne is None or annee is None:
        return
    libelle, unite, decimales, representation, seuils, libelles, palette, lecture = ligne
    valeurs = [v for v, in db.execute("SELECT valeur FROM valeurs JOIN communes ON code_insee = code_territoire WHERE "
                                      "indicateur = ? AND annee = ? AND valeur IS NOT NULL", (ind, annee))]
    precision = "" if unite in ("nb", "classe", "catégorie") else f", {unite}"
    c = p.couche(groupe, f"ind_{ind}", f"{libelle}{precision} ({annee})",
                 f"{source}|layername=communes|subset={requete(ind, annee)}", "Polygon", visible, lecture or "", ALIAS)
    bornes = [float(x) for x in decouper(seuils)]
    if representation == "categories":
        presentes = set(valeurs)
        rendu_categories(c, "Polygon", "valeur", {
            f"{code:g}": (lib, couleur) for code, lib, couleur in zip(bornes, decouper(libelles), decouper(palette))
            if code in presentes}, alpha=225)
    elif representation == "cercles":
        rendu_cercles(c, "valeur", max(max(valeurs), 0) or 1.0)
        etiquettes(c, f'"nom" || if("valeur" IS NULL, \'\', \'\\n\' || format_number("valeur", {decimales or 0}))', 10)
    else:
        rendu_classes(c, "valeur", classes(valeurs, decimales or 0, bornes, decouper(libelles), palette))


def ecrire(base: Path, destination: Path, nom: str | None = None) -> Path:
    """Projet QGIS de cette base, à livrer dans le même dossier qu'elle ; `nom` : nom qu'elle y portera."""
    source = f"./{nom or base.name}"
    with closing(sqlite3.connect(base)) as db:
        contenu = dict(db.execute("SELECT table_name, min_x || ' ' || min_y || ' ' || max_x || ' ' || max_y "
                                  "FROM gpkg_contents"))
        types = {t: "Point" if "POINT" in g else "Line" if "LINE" in g else "Polygon"
                 for t, g in db.execute("SELECT table_name, geometry_type_name FROM gpkg_geometry_columns")}
        descriptions = dict(db.execute("SELECT nom_table, description FROM dictionnaire WHERE colonne IS NULL"))
        p = Projet("Observatoire environnemental de NCPA", tuple(float(x) for x in contenu["communes"].split()))

        reperes = p.groupe("Repères", ouvert=True)
        c = p.couche(reperes, "communes", "Communes", f"{source}|layername=communes", "Polygon", True,
                     descriptions.get("communes") or "", {"nom": "Commune", "code_insee": "Code commune"})
        rendu_simple(c, "Polygon", "#FFFFFF", alpha=0, contour="#5F6B6D", epaisseur=0.4)
        etiquettes(c, "nom", 5, gras=True)

        connues = {t: (g, d) for g, contenu_ in COUCHES.items() for t, d in contenu_.items()}
        rangement = {g: [t for t in d if t in types] for g, d in COUCHES.items()}
        rangement["Autres couches"] = sorted(t for t in types if t not in connues and t != "communes")
        for g, liste in rangement.items():
            if not liste:
                continue
            noeud = p.groupe(g)
            for t in sorted(liste, key=lambda t: ("Point", "Line", "Polygon").index(types[t])):
                d = connues[t][1] if t in connues else Couche(t.removeprefix("couche_").replace("_", " ").capitalize(), AUTRE)
                petit = {"taille": 1.4} if t in schema.DETAIL else {}
                c = p.couche(noeud, t, d.nom, f"{source}|layername={t}", types[t], resume=descriptions.get(t) or "")
                if d.categories:
                    # une valeur apparue depuis garde un symbole, en gris
                    rendu_categories(c, types[t], d.champ, d.categories | {"": ("Autre", AUTRE)}, alpha=130, **petit)
                else:
                    rendu_simple(c, types[t], d.couleur, alpha=90, contour=d.couleur, epaisseur=0.4, **petit)

        indicateurs = p.groupe("Indicateurs par commune", ouvert=True)
        for k, (g, liste) in enumerate(INDICATEURS.items()):
            noeud = p.groupe(g, indicateurs, ouvert=k == 0)
            for ind in liste:
                ajouter_indicateur(p, db, noeud, source, ind, visible=ind == "part_dpe_fg")

        tables = p.groupe("Tables")
        for t, nom in NOMS_TABLES.items():
            if t in contenu:
                p.couche(tables, t, nom, f"{source}|layername={t}", None, resume=descriptions.get(t) or "")

    c = p.couche(p.groupe("Fond de carte"), "plan_ign", "Plan IGN (demande internet)", PLAN_IGN, None, True,
                 fournisseur="wms")
    tuyau = el(c, "pipe")
    el(tuyau, "rasterrenderer", type="singlebandcolordata", band=1, opacity=0.8, alphaBand=-1)
    el(tuyau, "huesaturation", saturation=-100, grayscaleMode=1, colorizeOn=0)
    return p.ecrire(destination)
