"""
Assemble l'observatoire en UN fichier HTML autonome : dist/index.html.

Entrées : src/index.template.html, src/js/*.js (ordre alphabétique), vendor/ (MapLibre),
          data/config/*.csv, data/processed/indicateurs.csv, journal_sources.csv, flux_energie.csv, climat_futur.csv,
          couches/*.geojson, data/sources/communes_simpl.geojson
Sortie  : dist/index.html (seuls les fonds de carte demandent internet)

Usage : python scripts/build_site.py
"""
import base64
from datetime import datetime, timezone
import json
import os
import subprocess
import sys

import essentiel
from commun import (CONFIG, COUCHES, PROCESSED, RACINE, SIREN_NCPA, SOURCES, communes, contours_2154, definitions,
                    lire_csv)

SRC = RACINE / "src"
VENDOR = RACINE / "vendor"
DIST = RACINE / "dist"
MAPLIBRE = "maplibre-gl-5.6.0"
ORDRE_COUCHES = ["eclairage_nocturne", "unites_paysageres", "tvb_corridors", "zones_humides", "znieff2", "znieff1",
                 "tvb_reservoirs", "natura2000", "protection_forte", "bruit_lden",
                 "amenagements_cyclables", "classement_sonore",
                 "sites_proteges", "abords_mh", "spr",
                 "erosion_cotiere", "stations_eau", "baignade", "step", "icpe", "irep", "rge", "arrets_tc", "irve", "covoiturage",
                 "monuments_historiques", "lieux_culture"]


def num(x: str):
    return None if x == "" else float(x)


def fiche(fiches, code: str) -> dict:
    """Contenu de la fiche action du cahier 4 (titre complet, porteur, coût, échéance, indicateurs de suivi…)."""
    if code not in fiches.index:
        return {}
    f = fiches.loc[code]
    liste = lambda x: [i.strip() for i in x.split("|") if i.strip()]
    return {"titre": f.libelle, "obj": f.objectif_op, "mo": f.maitre_ouvrage, "part": f.partenaires, "cout": f.cout,
            "ech": f.echeance, "sect": liste(f.secteurs), "cib": f.cibles, "suivi": liste(f.indicateurs_suivi),
            "imp": liste(f.impacts), "benef": f.autres_benefices, "desc": f.descriptif, "page": int(f.page)}


def avancements() -> dict:
    """Avancement validé des actions (données internes, scripts/34_donnees_internes.py), par code d'action."""
    f = PROCESSED / "avancement_actions.csv"
    if not f.exists():
        return {}
    return {a.code: {"s": a.avancement, "c": a.commentaire, "d": a.mis_a_jour, "srv": a.service}
            for a in lire_csv(f).itertuples()}


def flux_energie() -> list:
    """Consommation d'énergie finale par énergie et secteur : [année, énergie, secteur, GWh], flux nuls exclus."""
    f = PROCESSED / "flux_energie.csv"
    if not f.exists():
        return []
    return [[int(r.annee), r.energie, r.secteur, float(r.valeur_gwh)]
            for r in lire_csv(f).itertuples() if float(r.valeur_gwh) > 0]


def climat_futur() -> dict:
    """Projections climatiques de NCPA : {indicateur: [[horizon, valeur, bas, haut], …]}, la référence d'abord."""
    f = PROCESSED / "climat_futur.csv"
    out = {}
    if f.exists():
        for r in lire_csv(f).sort_values("horizon").itertuples():
            out.setdefault(r.indicateur, []).append([r.horizon, num(r.valeur), num(r.bas), num(r.haut)])
    return out


def messages_elus(v) -> dict:
    """Messages « L'essentiel », en tête de la synthèse (scripts/essentiel.py), sans ceux que les données contredisent."""
    affiches, a_relire, erreurs = essentiel.charger(v)
    if erreurs:
        raise SystemExit("\n".join(["ERREUR :", *erreurs]))
    for a in a_relire:
        print("ALERTE :", a)
    return {"messages": affiches}


def donnees() -> dict:
    defs = definitions()
    fiches = lire_csv(CONFIG / "pcaet_fiches.csv").set_index("code")
    themes = lire_csv(CONFIG / "themes.csv")
    v = lire_csv(PROCESSED / "indicateurs.csv")

    valeurs, statuts = {}, {}
    for r in v.itertuples():
        valeurs.setdefault(r.indicateur, {}).setdefault(r.code_insee, {})[r.annee] = num(r.valeur)
        if r.statut:
            statuts.setdefault(r.indicateur, {}).setdefault(r.code_insee, {})[r.annee] = r.statut

    av = avancements()
    # indicateurs internes renseignés : rattachés à leur action (pcaet_actions.csv ne les cite pas, ils n'ont de
    # valeur qu'une fois saisis et validés)
    internes = {}
    for i, r in defs[defs.code_source == "ncpa_interne"].iterrows():
        if i in valeurs and r.id_action_pcaet:
            internes.setdefault(r.id_action_pcaet, []).append(i)

    journal = lire_csv(PROCESSED / "journal_sources.csv").set_index("code_source")
    sources = []
    for s in lire_csv(CONFIG / "sources.csv").itertuples():
        j = journal.loc[s.code_source] if s.code_source in journal.index else None
        sources.append({"id": s.code_source, "p": s.producteur, "jeu": s.jeu, "acces": s.acces, "url": s.url,
                        "lic": s.licence, "rythme": s.rythme,
                        "collecte": j.date_collecte if j is not None else "",
                        "millesime": j.millesime if j is not None else "",
                        "n": int(j.nb_lignes) if j is not None else 0,
                        "rem": j.remarque if j is not None else ""})

    return {
        "ncpa": SIREN_NCPA,
        "communes": dict(communes().values),
        "themes": [{"id": t.id, "l": t.theme, "contenu": t.contenu,
                    "comp": [c for c in t.composantes.split("|") if c], "v0": t.couvert_v0 == "oui"}
                   for t in themes.itertuples()],
        "composantes": ["Climat", "Eaux", "Sols", "Biodiversité", "Paysages", "Patrimoine", "Santé", "Air",
                        "Bruit", "Risques"],
        "indicateurs": {i: {"l": r.libelle, "c": r.court, "t": r.theme_id, "comp": r.composante,
                            "act": r.id_action_pcaet, "u": r.unite, "d": int(r.decimales), "agr": r.agregation,
                            "src": r.code_source, "calc": r.calcul, "lect": r.lecture,
                            "rep": r.representation, "dec": r.decoupage,
                            "seuils": [float(x) for x in r.seuils.split("|") if x],
                            "libSeuils": [x for x in r.libelles_seuils.split("|") if x],
                            # catégories : une couleur par code (seuils), dans le même ordre que les libellés
                            "pal": r.palette.split("|") if r.representation == "categories" else r.palette,
                            "parent": r.parent}
                        for i, r in defs.iterrows() if i in valeurs},
        "valeurs": valeurs,
        "statuts": statuts,
        "actions": [{"code": a.code, "axe": int(a.axe), "axe_l": a.axe_libelle, "l": a.libelle,
                     "phare": a.phare == "oui", "src": a.donnee_source, "dispo": a.dispo,
                     "ind": [i for i in a.indicateurs.split("|") if i] + internes.get(a.code, []),
                     "statut": a.statut, "av": av.get(a.code),
                     "vig": a.vigilance_ees, "rem": a.remarque, **fiche(fiches, a.code)}
                    for a in lire_csv(CONFIG / "pcaet_actions.csv").itertuples()],
        "cibles": [{"g": c.groupe, "l": c.libelle, "ind": c.indicateur, "a0": int(c.annee_ref),
                    "v0": float(c.valeur_ref) if c.valeur_ref else None, "a": int(c.annee), "v": float(c.valeur),
                    "evol": float(c.evolution), "u": c.unite, "version": c.version, "src": c.source,
                    "rem": c.remarque}
                   for c in lire_csv(CONFIG / "pcaet_cibles.csv").itertuples()],
        "p92": [{"l": p.libelle, "u": p.unite, "comp": [c for c in p.composantes.split("|") if c],
                 "src": p.source, "dispo": p.dispo, "ind": [i for i in p.indicateur_lie.split("|") if i], "rem": p.remarque}
                for p in lire_csv(CONFIG / "pcaet_indicateurs_p92.csv").itertuples()],
        "etat0": [{"l": e.libelle, "ind": e.indicateur_lie, "a": e.annee, "v": float(e.valeur), "u": e.unite,
                   "src": e.source, "p": e.page_ees, "rem": e.remarque}
                  for e in lire_csv(CONFIG / "pcaet_etat_initial.csv").itertuples()],
        "sources": sources,
        "essentiel": messages_elus(v),
        "fluxEnergie": flux_energie(),
        "climatFutur": climat_futur(),
    }


def couches() -> dict:
    out = {}
    for nom in ORDRE_COUCHES:
        f = COUCHES / f"{nom}.geojson"
        if f.exists():
            out[nom] = json.loads(f.read_text(encoding="utf-8"))
    return out


def centres() -> dict:
    """Point intérieur de chaque commune (pôle d'inaccessibilité du plus grand polygone, Lambert 93), en WGS 84.

    Les cercles proportionnels y sont posés : contrairement au centroïde, il ne sort jamais d'une commune
    concave ou littorale.
    """
    import geopandas as gpd
    from shapely.ops import polylabel

    g = contours_2154()
    def interieur(geom):
        parties = getattr(geom, "geoms", [geom])
        poly = max((p for p in parties if p.geom_type == "Polygon"), key=lambda p: p.area)
        return polylabel(poly, tolerance=10)
    pts = gpd.GeoSeries([interieur(x) for x in g.geometry], crs=g.crs)
    if not all(p.within(x) for p, x in zip(pts, g.geometry)):
        raise SystemExit("Point intérieur hors de sa commune")
    pts = pts.to_crs("EPSG:4326")
    return {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"code_insee": c},
         "geometry": {"type": "Point", "coordinates": [round(p.x, 5), round(p.y, 5)]}}
        for c, p in zip(g.code_insee, pts)]}


def info_construction() -> dict:
    sha = os.environ.get("GITHUB_SHA")
    if not sha:
        try:
            sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=RACINE, capture_output=True,
                                 text=True, check=True).stdout.strip()
        except Exception:
            sha = "local"
    return {"date": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "version": (sha or "local")[:7]}


def js(obj) -> str:
    # « </ » neutralisé : une chaîne de données ne peut pas refermer la balise <script>
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def main() -> int:
    gabarit = (SRC / "index.template.html").read_text(encoding="utf-8")
    for marqueur in ("<!-- @@VENDOR_CSS@@ -->", "<!-- @@SCRIPTS@@ -->"):
        if marqueur not in gabarit:
            print(f"ERREUR : marqueur {marqueur} absent du gabarit")
            return 1

    geo = json.loads((SOURCES / "communes_simpl.geojson").read_text(encoding="utf-8"))
    build = info_construction()
    css_vendor = (VENDOR / f"{MAPLIBRE}.css").read_text(encoding="utf-8")
    js_vendor = (VENDOR / f"{MAPLIBRE}.js").read_text(encoding="utf-8")
    modules = sorted((SRC / "js").glob("[0-9]*.js"))
    logo = "data:image/png;base64," + base64.b64encode((SRC / "assets" / "logo-ncpa.png").read_bytes()).decode()
    app = "\n".join(m.read_text(encoding="utf-8") for m in modules)

    scripts = (
        f"<script>\n/* MapLibre GL JS 5.6.0, BSD-3-Clause */\n{js_vendor}\n</script>\n"
        "<script>\n"
        f"const DATA = {js(donnees())};\n"
        f"const GEO_COMMUNES = {js(geo)};\n"
        f"const COUCHES = {js(couches())};\n"
        f"const GEO_CENTRES = {js(centres())};\n"
        f"const BUILD = {js(build)};\n"
        "</script>\n"
        f"<script>\n{app}\n</script>"
    )
    html = (gabarit
            .replace("<!-- @@VENDOR_CSS@@ -->", f"<style>\n/* MapLibre GL JS 5.6.0 */\n{css_vendor}\n</style>")
            .replace("<!-- @@SCRIPTS@@ -->", scripts)
            .replace("@@LOGO@@", logo))
    DIST.mkdir(exist_ok=True)
    (DIST / "index.html").write_text(html, encoding="utf-8")
    print(f"dist/index.html : {len(html.encode()) / 1024:.0f} Ko, {len(modules)} modules, version {build['version']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
