"""
Classeurs Excel tirés de la base consolidée, pour qui ne se sert ni de QGIS ni de SQL :

- observatoire_ncpa_indicateurs.xlsx : dernières valeurs (une colonne par commune), toutes les années, définitions, sources
- observatoire_ncpa_habitat.xlsx     : diagnostics énergétiques et bâtiments de logements, un par ligne

Lancé par « python scripts/base.py excel », et à la publication d'une version (base.py publier).
"""
import sqlite3
import unicodedata
from contextlib import closing
from pathlib import Path

import geopandas as gpd
import openpyxl
from openpyxl.cell import WriteOnlyCell
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

INDICATEURS = "observatoire_ncpa_indicateurs.xlsx"
HABITAT = "observatoire_ncpa_habitat.xlsx"

ENTETE = {"font": Font(bold=True, color="FFFFFF"), "fill": PatternFill("solid", fgColor="5E6B45"),
          "alignment": Alignment(vertical="center", wrap_text=True)}
LARGEUR_MAX = 60
UNITES = {"nb": "nombre", "catégorie": ""}

# Feuilles du classeur habitat : table → (nom de la feuille, {colonne de la base: en-tête})
FEUILLES_HABITAT = {
    "detail_dpe": ("DPE", {
        "commune": "Commune", "code_insee": "Code commune", "numero_dpe": "Numéro du DPE",
        "date_etablissement": "Date du diagnostic", "etiquette_dpe": "Étiquette DPE", "etiquette_ges": "Étiquette GES",
        "type_logement": "Type de logement", "periode_construction": "Période de construction",
        "surface_m2": "Surface (m²)", "conso_ep_m2": "Énergie primaire (kWh/m²/an)",
        "conso_ef_m2": "Énergie finale (kWh/m²/an)", "ges_m2": "Gaz à effet de serre (kg CO₂/m²/an)",
        "energie_chauffage": "Énergie de chauffage", "energie_ecs": "Énergie de l'eau chaude", "methode": "Méthode",
        "statut_geocodage": "Qualité de la position", "x": "X (Lambert 93)", "y": "Y (Lambert 93)",
        "date_collecte": "Date de collecte"}),
    "detail_batiments_logements": ("Bâtiments de logements", {
        "commune": "Commune", "code_insee": "Code commune", "cleabs": "Identifiant BD TOPO",
        "nb_logements": "Nombre de logements", "bruit_lden55": "Bruit : 55 dB(A) ou plus",
        "bruit_depassement": "Bruit : au-dessus de la valeur limite", "x": "X (Lambert 93)", "y": "Y (Lambert 93)",
        "date_collecte": "Date de collecte"}),
}


def cellule(feuille, valeur, format_: str | None = None):
    """Un texte n'est jamais lu comme une formule, et perd les caractères de contrôle qu'Excel refuse."""
    if isinstance(valeur, str):
        c = WriteOnlyCell(feuille, ILLEGAL_CHARACTERS_RE.sub("", valeur))
        if c.data_type == "f":
            c.data_type = "s"
        return c
    if format_ is None or valeur is None:
        return valeur
    c = WriteOnlyCell(feuille, valeur)
    c.number_format = format_
    return c


def ajouter_feuille(classeur, nom: str, entetes: list[str], lignes: list[tuple], figees: int = 1,
                    formats: list | None = None):
    """Feuille filtrable ; `figees` : colonnes qui restent visibles, `formats` : format des nombres, par ligne."""
    f = classeur.create_sheet(nom)
    for k, e in enumerate(entetes):
        contenu = max((len(str(r[k])) for r in lignes[:2000] if r[k] is not None), default=0)
        f.column_dimensions[get_column_letter(k + 1)].width = min(LARGEUR_MAX, max(contenu, min(len(e), 16), 9) + 2)
    f.row_dimensions[1].height = 45
    f.freeze_panes = f"{get_column_letter(figees + 1)}2"
    f.auto_filter.ref = f"A1:{get_column_letter(len(entetes))}{len(lignes) + 1}"
    premiere = []
    for e in entetes:
        c = WriteOnlyCell(f, e)
        c.font, c.fill, c.alignment = ENTETE["font"], ENTETE["fill"], ENTETE["alignment"]
        premiere.append(c)
    f.append(premiere)
    for k, r in enumerate(lignes):
        format_ = formats[k] if formats else None
        f.append([cellule(f, v, format_ if isinstance(v, float) else None) for v in r])


def lisez_moi(classeur, titre: str, paragraphes: list[str]):
    f = classeur.create_sheet("Lisez-moi")
    f.column_dimensions["A"].width = 110
    c = WriteOnlyCell(f, titre)
    c.font = Font(bold=True, size=14)
    f.append([c])
    for p in paragraphes:
        c = cellule(f, p)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        f.append([c])


def tables(db) -> set[str]:
    return {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type IN ('table', 'view')")}


def attendus(base: Path) -> list[str]:
    """Classeurs que cette base permet d'écrire : pas d'habitat tant que son détail n'est pas collecté."""
    with closing(sqlite3.connect(base)) as db:
        return [INDICATEURS] + ([HABITAT] if tables(db) & set(FEUILLES_HABITAT) else [])


def sans_accent(nom: str) -> str:
    return unicodedata.normalize("NFD", nom).encode("ascii", "ignore").decode().lower()


def format_nombre(decimales) -> str:
    return "#,##0" + ("." + "0" * decimales if decimales else "")


def ecrire_indicateurs(base: Path, destination: Path) -> Path:
    with closing(sqlite3.connect(base)) as db:
        construite, = db.execute("SELECT date_construction FROM version").fetchone()
        territoires = db.execute("SELECT code_territoire, nom FROM territoires ORDER BY type = 'commune'").fetchall()
        territoires[1:] = sorted(territoires[1:], key=lambda t: sans_accent(t[1]))
        defs = db.execute("SELECT i.id, t.theme, i.libelle, i.unite, i.decimales, i.representation, i.seuils, "
                          "i.libelles_seuils, s.producteur FROM indicateurs i JOIN themes t ON t.id = i.theme_id "
                          "JOIN sources s ON s.code_source = i.code_source ORDER BY t.fid, i.fid").fetchall()
        # catégorie : le code de la source est remplacé par son libellé
        libelles = {d[0]: dict(zip((float(x) for x in d[6].split("|")), d[7].split("|")))
                    for d in defs if d[5] == "categories"}
        toutes, valeurs, annees, statuts = [], {}, {}, {}
        for ind, code, nom, type_, theme, lib, annee, v, unite, statut, prod, collecte in db.execute(
                "SELECT indicateur, code_territoire, territoire, type, theme, libelle, annee, valeur, unite, statut, "
                "producteur, date_collecte FROM v_valeurs ORDER BY fid"):
            if ind in libelles and v is not None:
                v = libelles[ind].get(v, v)
            toutes.append((code, nom, {"epci": "intercommunalité"}.get(type_, type_), theme, lib, annee, v,
                           UNITES.get(unite, unite), statut, prod, collecte, ind))
            if v is not None:
                valeurs[ind, code, annee] = v
                annees[ind] = max(annee, annees.get(ind, annee))
                if statut:
                    statuts.setdefault((ind, annee), {}).setdefault(statut, []).append(nom)
        decrits = db.execute("SELECT i.id, t.theme, i.libelle, i.unite, i.calcul, i.lecture, i.composante, "
                             "i.id_action_pcaet, s.producteur, s.jeu FROM indicateurs i JOIN themes t ON t.id = i.theme_id "
                             "JOIN sources s ON s.code_source = i.code_source ORDER BY t.fid, i.fid").fetchall()
        sources = db.execute("SELECT s.producteur, s.jeu, s.licence, c.date_collecte, c.millesime, s.url, c.remarque "
                             "FROM sources s JOIN collectes c USING (code_source) ORDER BY 1, 2").fetchall()

    dernieres, formats = [], []
    for ind, theme, lib, unite, decimales, *_, prod in defs:
        annee = annees.get(ind)
        if annee is None:
            continue
        notes = [f"{s} : {', '.join(noms) if len(noms) <= 5 else f'{len(noms)} territoires'}"
                 for s, noms in statuts.get((ind, annee), {}).items()]
        dernieres.append((theme, lib, UNITES.get(unite, unite), annee,
                          *(valeurs.get((ind, code, annee)) for code, _ in territoires),
                          " ; ".join(notes) or None, prod, ind))
        formats.append(format_nombre(decimales))
    decimales = {d[0]: format_nombre(d[4]) for d in defs}

    c = openpyxl.Workbook(write_only=True)
    lisez_moi(c, "Observatoire environnemental de NCPA : indicateurs", [
        f"Classeur tiré de la base consolidée construite le {construite}.", "",
        "Dernières valeurs : un indicateur par ligne, une colonne par commune, à la dernière année connue. Filtrer sur le thème.",
        "Toutes les années : une ligne par territoire, indicateur et année, pour un tableau croisé dynamique.",
        "Indicateurs : définition et mode de calcul de chacun. Sources : producteur, licence, date de collecte.", "",
        "Une case vide est une donnée absente, pas un zéro.",
        "NCPA a sa propre colonne et ses propres lignes : ne pas les additionner avec celles des communes.",
        "Le total de NCPA n'est pas toujours la somme des communes (parts, ratios, données partielles).",
        "La colonne « À savoir » signale les valeurs partielles, provisoires ou estimées.",
        "Les années diffèrent d'un indicateur à l'autre : les vérifier avant toute comparaison.", "",
        "Chaque donnée garde la licence de sa source (feuille « Sources ») : citer le producteur."])
    ajouter_feuille(c, "Dernières valeurs", ["Thème", "Indicateur", "Unité", "Année", *(n for _, n in territoires),
                                            "À savoir", "Producteur", "Identifiant"], dernieres, 4, formats)
    ajouter_feuille(c, "Toutes les années", ["Code", "Territoire", "Type", "Thème", "Indicateur", "Année", "Valeur",
                                            "Unité", "À savoir", "Producteur", "Date de collecte", "Identifiant"],
                    toutes, 2, [decimales[r[-1]] for r in toutes])
    ajouter_feuille(c, "Indicateurs", ["Identifiant", "Thème", "Indicateur", "Unité", "Mode de calcul", "Lecture",
                                       "Composante", "Action du PCAET", "Producteur", "Jeu de données"], decrits, 3)
    ajouter_feuille(c, "Sources", ["Producteur", "Jeu de données", "Licence", "Date de collecte", "Millésime",
                                   "Lien", "Remarque"], sources)
    c.save(destination)
    return destination


def ecrire_habitat(base: Path, destination: Path) -> Path:
    c = openpyxl.Workbook(write_only=True)
    with closing(sqlite3.connect(base)) as db:
        presentes = tables(db)
        noms = dict(db.execute("SELECT code_territoire, nom FROM territoires"))
        construite, = db.execute("SELECT date_construction FROM version").fetchone()
    lisez_moi(c, "Observatoire environnemental de NCPA : habitat en détail", [
        f"Classeur tiré de la base consolidée construite le {construite}.", "",
        "DPE : chaque diagnostic de performance énergétique de logement depuis juillet 2021 (ADEME), sans adresse. "
        "C'est un échantillon des logements vendus, loués ou rénovés, pas le parc entier.",
        "Une partie des positions est approchée (« Qualité de la position ») : pour compter par commune, se servir de la "
        "colonne « Commune ».", "",
        "Bâtiments de logements : chaque bâtiment de la BD TOPO qui compte un logement ou plus, et sa situation par "
        "rapport aux zones de bruit des grandes infrastructures.", "",
        "Une case vide est une donnée absente, pas un zéro."])
    for table, (nom, colonnes) in FEUILLES_HABITAT.items():
        if table not in presentes:
            continue
        g = gpd.read_file(base, layer=table)
        g["commune"], g["x"], g["y"] = g.code_insee.map(noms), g.geometry.x.round(1), g.geometry.y.round(1)
        d = g[list(colonnes)].sort_values(["commune", list(colonnes)[2]], key=lambda s: s.astype(str).map(sans_accent)).astype(object)
        d = d.where(d.notna(), None)
        for col in d.columns:
            if col.startswith("bruit_"):
                d[col] = d[col].map(lambda v: None if v is None else "oui" if v else "non")
        ajouter_feuille(c, nom, list(colonnes.values()), list(d.itertuples(index=False, name=None)), 3)
    c.save(destination)
    return destination


def ecrire(base: Path, dossier: Path) -> list[Path]:
    """Écrit les classeurs de `attendus(base)` dans `dossier`."""
    dossier.mkdir(parents=True, exist_ok=True)
    ecrivains = {INDICATEURS: ecrire_indicateurs, HABITAT: ecrire_habitat}
    try:
        return [ecrivains[n](base, dossier / n) for n in attendus(base)]
    except PermissionError as e:                  # Windows : classeur ouvert dans Excel
        raise SystemExit(f"{Path(e.filename).name} est ouvert dans un autre logiciel : le fermer, puis recommencer")
