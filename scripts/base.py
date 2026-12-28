"""
Base de données consolidée : assemble les données déjà collectées en un seul fichier GeoPackage (une base SQLite avec
géométries), sorties/observatoire_ncpa.gpkg.

La base est refaite en entier à chaque fois à partir de data/config, data/processed, des contours communaux et du détail
des sources (data/detail, voir detail.py) ; le site n'en dépend pas. Tables et liens : base_schema.py.

Usage :
  python scripts/base.py reprendre      remet dans data/detail le détail de la dernière version publiée, sauf s'il y est
                                        déjà plus récent (--fichier <archive> : depuis une archive déjà téléchargée)
  python scripts/base.py construire     assemble la base
  python scripts/base.py verifier       la compare aux fichiers du projet ; code de sortie 1 au moindre écart
  python scripts/base.py publier        la vérifie, puis en publie une version datée sur GitHub si son contenu a changé
                                        (fait par le workflow de mise à jour ; demande l'outil `gh` connecté)
  python scripts/base.py excel          en tire des classeurs Excel, dans sorties/ (voir excel.py)
  python scripts/base.py qgis           écrit à côté d'elle un projet QGIS prêt à ouvrir (voir projet_qgis.py)
"""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import zipfile
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import geopandas as gpd
import pandas as pd
import requests
import shapely

import base_schema as schema
import detail
import excel
import projet_qgis
from commun import (CONFIG, LAMBERT93, NB_COMMUNES, NOM_NCPA, PROCESSED, RACINE, SIREN_NCPA, SORTIES, SOURCES, lire_csv,
                    session, telecharger)

FICHIER = SORTIES / "observatoire_ncpa.gpkg"
ARCHIVE = f"{FICHIER.name}.zip"
DERNIERE = "https://github.com/ncpa-dechets/observatoire-environnemental/releases/latest/download/" + ARCHIVE


class ErreurBase(SystemExit):
    """Base impossible à construire ou à publier : message pour l'utilisateur, code de sortie 1."""


class OutilAbsent(ErreurBase):
    """L'outil `gh` n'est pas installé."""


@dataclass(frozen=True)
class Chemins:
    config: Path
    processed: Path
    sources: Path
    detail: Path


CHEMINS = Chemins(CONFIG, PROCESSED, SOURCES, detail.DOSSIER)


# --------------------------------------------------------------------------- lecture des fichiers du projet
def lire_communes(c: Chemins) -> gpd.GeoDataFrame:
    """Les 38 communes : référentiel (CSV) et contour plein IGN, en Lambert 93."""
    ref = pd.read_csv(c.config / "communes_ncpa.csv", dtype=str)
    g = gpd.read_file(c.sources / "communes.geojson").rename(columns={
        "code_insee_du_canton": "code_canton", "code_insee_de_l_arrondissement": "code_arrondissement"})
    g = g[["code_insee", "code_siren", "code_postal", "code_canton", "code_arrondissement", "geometry"]]
    g = g[g.code_insee.isin(ref.code_insee)].to_crs(LAMBERT93)
    if len(ref) != NB_COMMUNES or len(g) != NB_COMMUNES:
        raise ErreurBase(f"communes : {len(ref)} au référentiel et {len(g)} contours, {NB_COMMUNES} attendus")
    g["geometry"] = g.geometry.make_valid()
    # superficie du contour, comme l'indicateur superficie_ha ; celle de communes_ncpa.csv s'en écarte jusqu'à 10 %
    g["superficie_km2"] = (g.area / 1e6).round(4)
    ref = ref.rename(columns={"nom_commune": "nom"})[["code_insee", "nom", "code_epci"]]
    return gpd.GeoDataFrame(ref.merge(g, on="code_insee", validate="1:1"), crs=LAMBERT93)


def lire_tables(c: Chemins, communes: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Les tables sans géométrie, telles que dans les CSV (tout en texte)."""
    territoires = [(r.code_insee, r.nom, "commune") for r in communes.itertuples()] + [(SIREN_NCPA, NOM_NCPA, "epci")]
    actions = lire_csv(c.config / "pcaet_actions.csv")
    liens = [(r.code, i.strip()) for r in actions.itertuples() for i in r.indicateurs.split("|") if i.strip()]
    valeurs = lire_csv(c.processed / "indicateurs.csv").rename(columns={"code_insee": "code_territoire"})
    return {
        "territoires": pd.DataFrame(territoires, columns=["code_territoire", "nom", "type"]),
        "themes": lire_csv(c.config / "themes.csv"),
        "sources": lire_csv(c.config / "sources.csv"),
        "pcaet_actions": actions.drop(columns="indicateurs"),
        "indicateurs": lire_csv(c.config / "indicateurs_def.csv"),
        # libellés, unité, thème et source se lisent dans `indicateurs` (vue v_valeurs)
        "valeurs": valeurs.drop(columns=["commune", "theme", "composante", "id_action_pcaet", "unite", "source"]),
        "collectes": lire_csv(c.processed / "journal_sources.csv"),
        "pcaet_actions_indicateurs": pd.DataFrame(liens, columns=["code_action", "indicateur"]),
        "pcaet_fiches": lire_csv(c.config / "pcaet_fiches.csv"),
        "pcaet_avancement": lire_csv(c.processed / "avancement_actions.csv"),
        "pcaet_cibles": lire_csv(c.config / "pcaet_cibles.csv"),
        "pcaet_etat_initial": lire_csv(c.config / "pcaet_etat_initial.csv"),
        "pcaet_indicateurs_p92": lire_csv(c.config / "pcaet_indicateurs_p92.csv"),
    }


def reparer(geom):
    """Géométrie valide de même dimension : une surface réparée ne garde pas les lignes ou points que
    la réparation en détache."""
    if geom.is_valid:
        return geom
    valide = shapely.make_valid(geom)
    dimension = shapely.get_dimensions(geom)
    parts = [p for p in shapely.get_parts(shapely.get_parts(valide)) if shapely.get_dimensions(p) == dimension]
    return shapely.union_all(parts) if parts else None


def lire_couche(fichier: Path) -> tuple[gpd.GeoDataFrame, int]:
    """Couche web en Lambert 93, et nombre d'entités écartées faute de géométrie. Listes en texte JSON."""
    entites = json.loads(fichier.read_text(encoding="utf-8"))["features"]
    for e in entites:
        e["properties"] = {k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else
                           None if v == "" else v for k, v in e["properties"].items()}
    if not entites:
        return gpd.GeoDataFrame({"geometry": []}, geometry="geometry", crs=LAMBERT93), 0
    g = gpd.GeoDataFrame.from_features(entites, crs="EPSG:4326")
    # sinon une seule valeur manquante change un entier en décimal et un booléen en texte
    for col in g.columns.drop("geometry"):
        types = {type(e["properties"].get(col)) for e in entites} - {type(None)}
        if types in ({int}, {bool}):
            g[col] = g[col].astype("Int64" if types == {int} else "boolean")
    g = g[g.geometry.notna() & ~g.geometry.is_empty].to_crs(LAMBERT93)
    g["geometry"] = [reparer(x) for x in g.geometry]
    g = g[g.geometry.notna()].reset_index(drop=True)
    return g, len(entites) - len(g)


# --------------------------------------------------------------------------- écriture
CONVERSIONS = {schema.T: str, schema.E: int, schema.R: float}


def convertir(table: str, colonne: str, type_sql: str, valeurs: pd.Series) -> list:
    """Texte → type de la colonne ; une chaîne vide devient NULL."""
    f = CONVERSIONS[type_sql]
    try:
        return [None if v == "" else f(v) for v in valeurs]
    except ValueError as e:
        raise ErreurBase(f"{table}.{colonne} : valeur illisible ({e})")


def ecrire_table(db: sqlite3.Connection, table: str, df: pd.DataFrame):
    prevues = schema.COLONNES[table]
    manquantes = [c for c in prevues if c not in df]
    if manquantes:
        raise ErreurBase(f"{table} : colonnes absentes {manquantes}")
    # une colonne ajoutée depuis au CSV n'est pas perdue : elle entre en texte, et `verifier` demande de la décrire
    en_plus = tuple(c for c in df if c not in prevues)
    types = prevues | {c: schema.T for c in en_plus}
    db.execute(schema.ddl(table, en_plus))
    noms = ", ".join(f'"{c}"' for c in types)
    try:
        db.executemany(f'INSERT INTO "{table}" ({noms}) VALUES ({", ".join("?" * len(types))})',
                       zip(*(convertir(table, c, t, df[c]) for c, t in types.items())))
    except sqlite3.IntegrityError as e:
        raise ErreurBase(f"{table} : {e}")
    inscrire(db, table)


def inscrire(db: sqlite3.Connection, nom: str):
    """Déclare une table ou une vue sans géométrie dans le GeoPackage, pour que QGIS la propose."""
    db.execute("INSERT INTO gpkg_contents (table_name, data_type, identifier) VALUES (?, 'attributes', ?)", (nom, nom))


def renvois_inconnus(db: sqlite3.Connection) -> list[str]:
    """Liens rompus : « table.colonne : valeur » absente de la table visée."""
    trouves = set()
    for table, rowid, visee, numero in db.execute("PRAGMA foreign_key_check").fetchall():
        colonne = next(r[3] for r in db.execute(f'PRAGMA foreign_key_list("{table}")') if r[0] == numero)
        valeur = db.execute(f'SELECT "{colonne}" FROM "{table}" WHERE rowid = ?', (rowid,)).fetchone()[0]
        trouves.add(f"{table}.{colonne} : « {valeur} » absent de {visee}")
    return sorted(trouves)


def tables(db: sqlite3.Connection, vues: bool = False) -> list[str]:
    """Tables de la base (et ses vues), hors tables techniques de GeoPackage."""
    types = "('table', 'view')" if vues else "('table')"
    return [r[0] for r in db.execute("SELECT c.table_name FROM gpkg_contents c JOIN sqlite_master m "
                                     f"ON m.name = c.table_name WHERE m.type IN {types} ORDER BY 1")]


def colonnes(db: sqlite3.Connection, table: str) -> dict[str, str]:
    return {r[1]: r[2] for r in db.execute(f'PRAGMA table_info("{table}")')}


def dictionnaire(db: sqlite3.Connection, c: Chemins) -> list[dict]:
    """Description de chaque table et colonne, d'après config/dictionnaire_base.csv : la ligne au nom exact, sinon celle
    de `couche_*` ou `detail_*` pour une couche ou un détail, sinon celle de `*`. Vide si rien ne la décrit : `verifier` le signale."""
    d = lire_csv(c.config / "dictionnaire_base.csv")
    textes = {(r.table, r.colonne): r.description for r in d.itertuples()}
    lignes = []
    for t in sorted({*tables(db, vues=True), "dictionnaire", "version"}):
        sortes = [t, *(f"{p}*" for p in ("couche_", "detail_") if t.startswith(p)), "*"]
        reelles = colonnes(db, t) or {"fid": "INTEGER"} | schema.COLONNES.get(t, {})     # tables écrites après
        lignes.append({"nom_table": t, "colonne": "", "type": "", "description": textes.get((t, ""), "")})
        lignes += [{"nom_table": t, "colonne": col, "type": ty,
                    "description": next((textes[s, col] for s in sortes if textes.get((s, col))), "")}
                   for col, ty in reelles.items()]
    return lignes


def commit_git() -> str:
    """Commit du dépôt au moment de la construction, vide hors d'un dépôt Git."""
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=RACINE, capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


# `collectes` contient des dates du jour jusque dans ses remarques ; les deux autres décrivent la base elle-même
HORS_EMPREINTE = {"collectes", "dictionnaire", "version"}


def empreinte(fichier: Path) -> str:
    """Résumé du contenu, sans les dates de collecte ni l'ordre des lignes : identique tant que rien n'a changé."""
    h = hashlib.sha256()
    with closing(sqlite3.connect(fichier)) as db:
        for t in tables(db):
            if t in HORS_EMPREINTE:
                continue
            cols = sorted(set(colonnes(db, t)) - {"fid", "date_collecte"})
            h.update(repr((t, cols)).encode())
            noms = ", ".join(f'"{c}"' for c in cols)
            for ligne in sorted(repr(r) for r in db.execute(f'SELECT {noms} FROM "{t}"')):
                h.update(ligne.encode())
    return h.hexdigest()


def assembler(fichier: Path, c: Chemins):
    communes = lire_communes(c)
    communes.to_file(fichier, layer="communes", driver="GPKG", promote_to_multi=True)
    for f in sorted((c.processed / "couches").glob("*.geojson")):
        couche, ecartees = lire_couche(f)
        if ecartees:
            print(f"  {f.stem} : {ecartees} entité(s) sans géométrie écartée(s)")
        couche.to_file(fichier, layer=f"couche_{f.stem}", driver="GPKG")
    en_attente = []
    for t, prevu in schema.DETAIL.items():
        g = detail.lire_detail(t, c.detail)
        if g is None:
            en_attente.append(t)
        else:
            g.to_file(fichier, layer=t, driver="GPKG", geometry_type=prevu.geometrie)
    with closing(sqlite3.connect(fichier)) as db:
        for t in ["communes", *(t for t in schema.DETAIL if t not in en_attente)]:
            db.execute(f'CREATE UNIQUE INDEX "{t}_cle" ON "{t}" ({", ".join(schema.CLES[t])})')
        for table, df in lire_tables(c, communes).items():
            ecrire_table(db, table, df)
        rompus = renvois_inconnus(db)
        if rompus:
            raise ErreurBase("Renvois inconnus : " + " ; ".join(rompus[:10]))
        db.execute(f"CREATE VIEW v_valeurs AS {schema.VUE_VALEURS}")
        inscrire(db, "v_valeurs")
        ecrire_table(db, "dictionnaire", pd.DataFrame(dictionnaire(db, c)))
        db.commit()
        ecrire_table(db, "version", pd.DataFrame([{
            "date_construction": datetime.now().isoformat(sep=" ", timespec="seconds"), "commit_git": commit_git(),
            "version_schema": str(schema.VERSION_SCHEMA), "empreinte": empreinte(fichier),
            "tables_en_attente": "|".join(en_attente)}]))
        db.commit()
        db.execute("VACUUM")


def construire(fichier: Path = FICHIER, chemins: Chemins = CHEMINS) -> Path:
    """Assemble la base à côté, puis la met en place d'un coup : une erreur laisse la base précédente intacte."""
    fichier.parent.mkdir(parents=True, exist_ok=True)
    provisoire = fichier.with_name(f"{fichier.stem}.provisoire.gpkg")
    provisoire.unlink(missing_ok=True)
    try:
        assembler(provisoire, chemins)
        try:
            os.replace(provisoire, fichier)
        except PermissionError:
            raise ErreurBase(f"{fichier} est ouverte dans un autre logiciel (QGIS ?) : fermez-la, puis relancez. "
                             f"L'ancienne base est intacte.")
        # journaux d'un logiciel interrompu : SQLite appliquerait à la nouvelle base les écritures de l'ancienne
        for suite in ("-wal", "-shm", "-journal"):
            fichier.with_name(fichier.name + suite).unlink(missing_ok=True)
    finally:
        for reste in fichier.parent.glob(f"{provisoire.name}*"):
            reste.unlink(missing_ok=True)
    return fichier


# --------------------------------------------------------------------------- contrôles
def ecarts_valeurs(db: sqlite3.Connection, c: Chemins) -> list[str]:
    """Différences entre la table `valeurs` et indicateurs.csv, le fichier dont le site est tiré."""
    csv = lire_csv(c.processed / "indicateurs.csv")
    attendu = {(r.code_insee, r.indicateur, int(r.annee)): (float(r.valeur) if r.valeur else None, r.statut or None)
               for r in csv.itertuples()}
    lu = {r[:3]: r[3:] for r in db.execute("SELECT code_territoire, indicateur, annee, valeur, statut FROM valeurs")}
    differents = [k for k in attendu.keys() | lu.keys() if k not in lu or k not in attendu or attendu[k] != lu[k]]
    return [f"valeurs : {len(differents)} différence(s) avec indicateurs.csv, par exemple {sorted(differents)[:3]}"
            ] if differents else []


# Indicateurs publiés recalculés depuis le détail : table, indicateur, calcul, valeur d'une commune sans aucune ligne
RECALCULS: list[tuple[str, str, str, float | None]] = [
    ("detail_dpe", "nb_dpe_logements", "count(*)", 0),
    ("detail_dpe", "part_dpe_fg", "100.0 * sum(etiquette_dpe IN ('F', 'G')) / count(*)", None),
    ("detail_batiments_logements", "logements_bruit_lden55", "sum(nb_logements * bruit_lden55)", 0),
    ("detail_batiments_logements", "logements_bruit_depassement", "sum(nb_logements * bruit_depassement)", 0),
    ("detail_batiments_logements", "part_logements_bruit_lden55",
     "100.0 * sum(nb_logements * bruit_lden55) / sum(nb_logements)", None),
]


def ecarts_recalcul(db: sqlite3.Connection, table: str) -> list[str]:
    """Indicateurs dont la dernière année publiée ne se retrouve pas à partir de la table de détail."""
    erreurs = []
    communes = [r[0] for r in db.execute("SELECT code_insee FROM communes")]
    for indicateur, calcul, sans_ligne in [r[1:] for r in RECALCULS if r[0] == table]:
        calcules = dict.fromkeys([*communes, SIREN_NCPA], sans_ligne)
        calcules |= dict(db.execute(f'SELECT code_insee, {calcul} FROM "{table}" GROUP BY code_insee'))
        calcules[SIREN_NCPA] = db.execute(f'SELECT {calcul} FROM "{table}"').fetchone()[0]
        publies = dict(db.execute("SELECT code_territoire, valeur FROM valeurs WHERE indicateur = ?1 AND annee = "
                                  "(SELECT max(annee) FROM valeurs WHERE indicateur = ?1)", (indicateur,)))
        decimales, = db.execute("SELECT decimales FROM indicateurs WHERE id = ?", (indicateur,)).fetchone()
        tolerance = 0.5 * 10 ** -(decimales + 2) + 1e-9              # l'arrondi de commun.ecrire_indicateurs
        differents = [k for k in sorted(calcules.keys() | publies.keys())
                      if k not in calcules or k not in publies or (calcules[k] is None) != (publies[k] is None)
                      or calcules[k] is not None and abs(calcules[k] - publies[k]) > tolerance]
        if differents:
            k = differents[0]
            erreurs.append(f"{table} : {indicateur} ne se recalcule pas pour {len(differents)} territoire(s), par "
                           f"exemple {k} (publié {publies.get(k)}, recalculé {calcules.get(k)})")
    return erreurs


def erreurs_detail(db: sqlite3.Connection, table: str) -> list[str]:
    """Codes inconnus, détail d'une autre collecte que les valeurs, indicateurs qui ne se recalculent pas."""
    erreurs = []
    for t, c, visee, vc in schema.ETRANGERES:
        if t == table:
            erreurs += [f"{table}.{c} : « {v} » absent de {visee}" for v, in db.execute(
                f'SELECT DISTINCT "{c}" FROM "{t}" WHERE "{c}" IS NULL OR "{c}" NOT IN (SELECT "{vc}" FROM "{visee}")')]
    source = schema.DETAIL[table].source
    dates = [r[0] for r in db.execute(f'SELECT DISTINCT date_collecte FROM "{table}"')]
    valeurs = [r[0] for r in db.execute("SELECT date_collecte FROM collectes WHERE code_source = ?", (source,))]
    if dates != valeurs:
        return erreurs + [f"{table} : détail du {', '.join(map(str, dates))}, valeurs de {source} du "
                          f"{', '.join(map(str, valeurs))} ; relancer la collecte de cette source"]
    return erreurs + ecarts_recalcul(db, table)


def avertissements(fichier: Path = FICHIER) -> list[str]:
    """Ce qui manque à la base sans la rendre fausse : les tables de détail pas encore collectées."""
    with closing(sqlite3.connect(fichier)) as db:
        presentes = tables(db)
    return [f"{t} absente : elle se remplit par la collecte de sa source ({d.source}) ou par « base.py reprendre »"
            for t, d in schema.DETAIL.items() if t not in presentes]


def erreurs_geometrie(fichier: Path, couche: str, sans_position: bool = False) -> list[str]:
    """`sans_position` : une ligne peut n'avoir aucune géométrie (détail)."""
    g = gpd.read_file(fichier, layer=couche)
    if g.crs is None or g.crs.to_epsg() != 2154:
        return [f"{couche} : projection {g.crs} au lieu de {LAMBERT93}"]
    absentes = g.geometry.isna()
    mauvaises = int((~absentes & ~g.geometry.is_valid | absentes & (not sans_position)).sum())
    return [f"{couche} : {mauvaises} géométrie(s) absente(s) ou invalide(s)"] if mauvaises else []


def verifier(fichier: Path = FICHIER, chemins: Chemins = CHEMINS) -> list[str]:
    """Contrôles bloquants avant publication ; liste vide = base conforme aux fichiers du projet."""
    if not fichier.exists():
        return [f"{fichier} absente : lancer d'abord « python scripts/base.py construire »"]
    erreurs = []
    with closing(sqlite3.connect(fichier)) as db:
        etat = db.execute("PRAGMA integrity_check").fetchone()[0]
        if etat != "ok":
            return [f"fichier abîmé : {etat}"]
        presentes = tables(db)
        couches = sorted(f"couche_{f.stem}" for f in (chemins.processed / "couches").glob("*.geojson"))
        details = [t for t in schema.DETAIL if t in presentes]
        collectes = [t for t in schema.DETAIL if detail.date_detail(t, chemins.detail)]
        absentes = [t for t in ["communes", *schema.TABLES, *couches, *collectes] if t not in presentes]
        if absentes:
            return [f"tables absentes : {', '.join(absentes)} ; reconstruire la base"]
        for t, n in (("communes", NB_COMMUNES), ("territoires", NB_COMMUNES + 1)):
            lu = db.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
            if lu != n:
                erreurs.append(f"{t} : {lu} lignes, {n} attendues")
        erreurs += renvois_inconnus(db)
        erreurs += ecarts_valeurs(db, chemins)
        for t in details:
            erreurs += erreurs_detail(db, t)
        erreurs += [f"{t}{'.' + c if c else ''} : à décrire dans data/config/dictionnaire_base.csv" for t, c in
                    db.execute("SELECT nom_table, colonne FROM dictionnaire WHERE description IS NULL ORDER BY fid")]
    for t in ["communes", *couches]:
        erreurs += erreurs_geometrie(fichier, t)
    for t in details:
        erreurs += erreurs_geometrie(fichier, t, sans_position=True)
    return erreurs


# --------------------------------------------------------------------------- versions datées sur GitHub
ETIQUETTE = re.compile(r"base-(\d{4}-\d{2}-\d{2})(?:-(\d+))?")
LICENCE_COURANTE = "Licence Ouverte 2.0"


def compter(fichier: Path) -> dict[str, int]:
    """Nombre de lignes de chaque table de données."""
    with closing(sqlite3.connect(fichier)) as db:
        return {n: db.execute(f'SELECT count(*) FROM "{n}"').fetchone()[0] for n in tables(db)}


def rang(etiquette: str) -> tuple[str, int] | None:
    """« base-2027-01-03-2 » → (jour, numéro dans la journée) ; None pour une étiquette étrangère à la base."""
    m = ETIQUETTE.fullmatch(etiquette)
    return (m.group(1), int(m.group(2) or 1)) if m else None


def derniere_version(etiquettes: list[str]) -> str | None:
    return max((e for e in etiquettes if rang(e)), key=rang, default=None)


def prochaine_version(jour: str, etiquettes: list[str]) -> str:
    numeros = [r[1] for r in map(rang, etiquettes) if r and r[0] == jour]
    return f"base-{jour}" + (f"-{max(numeros) + 1}" if numeros else "")


def description(fichier: Path) -> str:
    """Texte de la version : contenu, licences particulières et empreinte, relue à la publication suivante."""
    with closing(sqlite3.connect(fichier)) as db:
        (construite, empreinte_lue), = db.execute("SELECT date_construction, empreinte FROM version")
        jour, = db.execute("SELECT max(date_collecte) FROM collectes").fetchone()
        sources = [r[0] for r in db.execute("SELECT code_source FROM collectes WHERE date_collecte = ? ORDER BY 1",
                                            (jour,))]
        licences = db.execute("SELECT producteur, jeu, licence FROM sources JOIN collectes USING (code_source) "
                              "WHERE licence <> ? AND nb_lignes > 0 ORDER BY 1", (LICENCE_COURANTE,)).fetchall()
    lignes = [f"Base de données consolidée de l'observatoire environnemental de NCPA, construite le {construite}.", "",
              *lisez_moi_archive(), "",
              "GeoPackage : base SQLite avec géométries. La table `dictionnaire` "
              "décrit chaque colonne, la vue `v_valeurs` donne toutes les valeurs à plat.", "",
              "Les classeurs Excel en sont tirés : mêmes valeurs, sans les géométries.", "",
              f"Dernière collecte ({jour}) : {', '.join(sources)}.", "",
              "## Licences", "",
              f"Chaque donnée garde la licence de sa source (table `sources`) : {LICENCE_COURANTE}, sauf :", ""]
    lignes += [f"- {p}, {j} : **{lic}**" for p, j, lic in licences]
    lignes += ["", "## Contenu", "", "| Table | Lignes |", "|---|--:|"]
    lignes += [f"| {t} | {n} |" for t, n in compter(fichier).items()]
    return "\n".join([*lignes, "", f"Empreinte : `{empreinte_lue}`", f"Projet QGIS : `{projet_qgis.VERSION_PROJET}`", ""])


def lire_empreinte(texte: str) -> str | None:
    m = re.search(r"Empreinte : `([0-9a-f]{64})`", texte)
    return m.group(1) if m else None


def lire_projet(texte: str) -> str | None:
    """Présentation du projet QGIS livré avec une version ; None avant le premier projet."""
    m = re.search(r"Projet QGIS : `(\d+)`", texte)
    return m.group(1) if m else None


def lisez_moi_archive() -> list[str]:
    return [f"Décompresser {ARCHIVE} (clic droit, Extraire tout), puis ouvrir {projet_qgis.PROJET} dans QGIS (testé avec "
            "3.44 et 4.4) : couches rangées par thème et indicateurs par commune, déjà mis en couleurs.",
            f"Garder les deux fichiers dans le même dossier. {FICHIER.name} s'ouvre aussi seul, dans QGIS ou en SQL."]


def gh(*args: str) -> str:
    """Outil en ligne de commande de GitHub ; toute erreur arrête la publication."""
    try:
        return subprocess.run(["gh", *args], cwd=RACINE, capture_output=True, text=True, encoding="utf-8",
                              check=True, timeout=120).stdout
    except subprocess.TimeoutExpired:
        raise ErreurBase(f"GitHub ({' '.join(args[:2])}) : sans réponse après 2 minutes")
    except FileNotFoundError:
        raise OutilAbsent("Outil « gh » introuvable : la publication se fait par le workflow de mise à jour")
    except subprocess.CalledProcessError as e:
        raise ErreurBase(f"GitHub ({' '.join(args[:2])}) : {(e.stderr or '').strip()}")


def versions_publiees() -> list[str]:
    return [v["tagName"] for v in json.loads(
        gh("release", "list", "--exclude-drafts", "--limit", "1000", "--json", "tagName"))]


def telecharger_derniere(dossier: Path) -> Path | None:
    """Dernière version publiée, par son lien public (poste sans `gh`) ; None s'il n'y en a pas encore."""
    try:
        if session.head(DERNIERE, allow_redirects=True, timeout=30).status_code == 404:
            return None
    except requests.RequestException as e:
        raise ErreurBase(f"GitHub injoignable : {e}")
    return telecharger(DERNIERE, dossier / ARCHIVE)


def reprendre(archive: Path | None = None, chemins: Chemins = CHEMINS) -> str | None:
    """Remet le détail d'une version publiée dans data/detail ; None s'il n'existe encore aucune version.

    Une table inutilisable (autres colonnes, commune disparue) est laissée de côté : sa source sera relue."""
    with tempfile.TemporaryDirectory() as tmp:
        try:
            nom = archive.name if archive else derniere_version(versions_publiees())
        except OutilAbsent:
            archive = telecharger_derniere(Path(tmp))
            nom = "la dernière version publiée" if archive else None
        if nom is None:
            return None
        if archive is None:
            gh("release", "download", nom, "--pattern", ARCHIVE, "--dir", tmp)
            archive = Path(tmp) / ARCHIVE
        try:
            with zipfile.ZipFile(archive) as z:
                ancienne = Path(z.extract(FICHIER.name, tmp))
        except (OSError, KeyError, zipfile.BadZipFile) as e:
            raise ErreurBase(f"{archive.name} : archive de la base illisible ({e})")
        for t in schema.DETAIL:
            date, locale = detail.date_table(ancienne, t), detail.date_detail(t, chemins.detail)
            if date is None:
                print(f"  {t} : absente de {nom}, ou écrite avec d'autres colonnes ; à collecter")
            elif locale and locale >= date:
                print(f"  {t} : détail local du {locale} gardé")
            else:
                try:
                    detail.enregistrer(t, detail.lire_table(ancienne, t), chemins.detail)
                    print(f"  {t} : détail du {date} repris")
                except SystemExit as e:
                    print(f"  {e} ; à collecter")
    return nom


def tables_publiees(texte: str) -> set[str]:
    """Tables d'une version, d'après le tableau « Contenu » de sa description."""
    return set(re.findall(r"^\| (\w+) \| \d+ \|$", texte, re.MULTILINE))


def publier(fichier: Path = FICHIER, chemins: Chemins = CHEMINS) -> str | None:
    """Publie une version datée ; None si la dernière a déjà ce contenu."""
    erreurs = verifier(fichier, chemins)
    if erreurs:
        raise ErreurBase("Base non publiée : " + " ; ".join(erreurs[:10]))
    etiquettes, texte = versions_publiees(), description(fichier)
    fichiers = {ARCHIVE, *excel.attendus(fichier)}
    derniere = derniere_version(etiquettes)
    if derniere:
        vue = json.loads(gh("release", "view", derniere, "--json", "body,assets"))
        precedent = vue["body"].replace("\r\n", "\n")
        perdues = sorted((tables_publiees(precedent) & set(schema.DETAIL)) - tables_publiees(texte))
        if perdues:
            raise ErreurBase(f"Base non publiée : {', '.join(perdues)} absente, alors que {derniere} la contient")
        # même contenu, mais fichiers incomplets (avant les classeurs) ou projet QGIS dépassé : nouvelle version
        if (lire_empreinte(precedent) == lire_empreinte(texte) and lire_projet(precedent) == lire_projet(texte)
                and fichiers <= {a["name"] for a in vue["assets"]}):
            return None
    with closing(sqlite3.connect(fichier)) as db:
        commit, = db.execute("SELECT commit_git FROM version").fetchone()
    etiquette = prochaine_version(f"{datetime.now():%Y-%m-%d}", etiquettes)
    with tempfile.TemporaryDirectory() as tmp:
        archive, notes = Path(tmp) / ARCHIVE, Path(tmp) / "notes.md"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(fichier, FICHIER.name)
            z.write(projet_qgis.ecrire(fichier, Path(tmp) / projet_qgis.PROJET, FICHIER.name), projet_qgis.PROJET)
            z.writestr("LISEZ-MOI.txt", "\r\n\r\n".join(lisez_moi_archive()) + "\r\n")
        notes.write_text(texte, encoding="utf-8")
        classeurs = [str(f) for f in excel.ecrire(fichier, Path(tmp))]
        gh("release", "create", etiquette, str(archive), *classeurs, "--title", f"Base consolidée du {etiquette[5:15]}",
           "--notes-file", str(notes), "--latest", *(["--target", commit] if commit else []))
    return etiquette


# --------------------------------------------------------------------------- programme


def main() -> int:
    ap = argparse.ArgumentParser(description="Base de données consolidée de l'observatoire")
    ap.add_argument("commande", choices=["reprendre", "construire", "verifier", "publier", "excel", "qgis"])
    ap.add_argument("--fichier", type=Path, help="reprendre : archive déjà téléchargée, au lieu de la dernière version en ligne")
    args = ap.parse_args()
    commande = args.commande
    if args.fichier and commande != "reprendre":
        ap.error("--fichier ne sert qu'à « reprendre »")
    if commande == "reprendre":
        nom = reprendre(args.fichier)
        print(f"Détail repris de {nom}" if nom else "Aucune version publiée : rien à reprendre")
        return 0
    if commande == "verifier":
        erreurs = verifier()
        for e in erreurs:
            print(f"ERREUR  {e}")
        for a in avertissements() if FICHIER.exists() else []:
            print(f"À noter  {a}")
        print(f"{len(erreurs)} erreur(s)" if erreurs else "Base conforme")
        return 1 if erreurs else 0
    if commande == "publier":
        etiquette = publier()
        print(f"Version publiée : {etiquette}" if etiquette else "Contenu inchangé : pas de nouvelle version")
        return 0
    if commande in ("excel", "qgis"):
        if not FICHIER.exists():
            raise ErreurBase("Base absente : lancer d'abord « python scripts/base.py construire »")
        for f in excel.ecrire(FICHIER, SORTIES) if commande == "excel" else [
                projet_qgis.ecrire(FICHIER, SORTIES / projet_qgis.PROJET)]:
            print(f"{f} : {f.stat().st_size / 1e6:.2f} Mo")
        return 0
    f = construire()
    for nom, n in compter(f).items():
        print(f"  {nom:<32} {n:>7}")
    print(f"{f} : {f.stat().st_size / 1e6:.1f} Mo")
    return 0


if __name__ == "__main__":
    sys.exit(main())
