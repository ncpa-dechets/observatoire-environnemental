"""
Base de données consolidée : assemble les données déjà collectées en un seul fichier GeoPackage (une base SQLite avec
géométries), sorties/observatoire_ncpa.gpkg.

La base est refaite en entier à chaque fois à partir de data/config, data/processed et des contours communaux ; elle ne
modifie rien dans data/, et le site n'en dépend pas. Tables et liens : base_schema.py.

Usage :
  python scripts/base.py construire     assemble la base
  python scripts/base.py verifier       la compare aux fichiers du projet ; code de sortie 1 au moindre écart
  python scripts/base.py publier        la vérifie, puis en publie une version datée sur GitHub si son contenu a changé
                                        (fait par le workflow de mise à jour ; demande l'outil `gh` connecté)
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
import shapely

import base_schema as schema
from commun import CONFIG, LAMBERT93, NB_COMMUNES, NOM_NCPA, PROCESSED, RACINE, SIREN_NCPA, SORTIES, SOURCES, lire_csv

FICHIER = SORTIES / "observatoire_ncpa.gpkg"


class ErreurBase(SystemExit):
    """Base impossible à construire ou à publier : message pour l'utilisateur, code de sortie 1."""


@dataclass(frozen=True)
class Chemins:
    config: Path
    processed: Path
    sources: Path


CHEMINS = Chemins(CONFIG, PROCESSED, SOURCES)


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
    de `couche_*` pour une couche, sinon celle de `*`. Vide si rien ne la décrit : `verifier` le signale."""
    d = lire_csv(c.config / "dictionnaire_base.csv")
    textes = {(r.table, r.colonne): r.description for r in d.itertuples()}
    lignes = []
    for t in sorted({*tables(db, vues=True), "dictionnaire", "version"}):
        sortes = [t, *(["couche_*"] if t.startswith("couche_") else []), "*"]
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
    with closing(sqlite3.connect(fichier)) as db:
        db.execute('CREATE UNIQUE INDEX communes_cle ON communes (code_insee)')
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
            "version_schema": str(schema.VERSION_SCHEMA), "empreinte": empreinte(fichier)}]))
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


def erreurs_geometrie(fichier: Path, couche: str) -> list[str]:
    g = gpd.read_file(fichier, layer=couche)
    if g.crs is None or g.crs.to_epsg() != 2154:
        return [f"{couche} : projection {g.crs} au lieu de {LAMBERT93}"]
    mauvaises = int((g.geometry.isna() | ~g.geometry.is_valid).sum())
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
        absentes = [t for t in ["communes", *schema.TABLES, *couches] if t not in presentes]
        if absentes:
            return [f"tables absentes : {', '.join(absentes)}"]
        for t, n in (("communes", NB_COMMUNES), ("territoires", NB_COMMUNES + 1)):
            lu = db.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
            if lu != n:
                erreurs.append(f"{t} : {lu} lignes, {n} attendues")
        erreurs += renvois_inconnus(db)
        erreurs += ecarts_valeurs(db, chemins)
        erreurs += [f"{t}{'.' + c if c else ''} : à décrire dans data/config/dictionnaire_base.csv" for t, c in
                    db.execute("SELECT nom_table, colonne FROM dictionnaire WHERE description IS NULL ORDER BY fid")]
    for t in ["communes", *couches]:
        erreurs += erreurs_geometrie(fichier, t)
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
              "GeoPackage (base SQLite avec géométries), lisible dans QGIS sans décompresser. La table `dictionnaire` "
              "décrit chaque colonne, la vue `v_valeurs` donne toutes les valeurs à plat.", "",
              f"Dernière collecte ({jour}) : {', '.join(sources)}.", "",
              "## Licences", "",
              f"Chaque donnée garde la licence de sa source (table `sources`) : {LICENCE_COURANTE}, sauf :", ""]
    lignes += [f"- {p}, {j} : **{lic}**" for p, j, lic in licences]
    lignes += ["", "## Contenu", "", "| Table | Lignes |", "|---|--:|"]
    lignes += [f"| {t} | {n} |" for t, n in compter(fichier).items()]
    return "\n".join([*lignes, "", f"Empreinte : `{empreinte_lue}`", ""])


def lire_empreinte(texte: str) -> str | None:
    m = re.search(r"Empreinte : `([0-9a-f]{64})`", texte)
    return m.group(1) if m else None


def gh(*args: str) -> str:
    """Outil en ligne de commande de GitHub ; toute erreur arrête la publication."""
    try:
        return subprocess.run(["gh", *args], cwd=RACINE, capture_output=True, text=True, encoding="utf-8",
                              check=True, timeout=120).stdout
    except subprocess.TimeoutExpired:
        raise ErreurBase(f"GitHub ({' '.join(args[:2])}) : sans réponse après 2 minutes")
    except FileNotFoundError:
        raise ErreurBase("Outil « gh » introuvable : la publication se fait par le workflow de mise à jour")
    except subprocess.CalledProcessError as e:
        raise ErreurBase(f"GitHub ({' '.join(args[:2])}) : {(e.stderr or '').strip()}")


def publier(fichier: Path = FICHIER, chemins: Chemins = CHEMINS) -> str | None:
    """Publie une version datée ; None si la dernière a déjà ce contenu."""
    erreurs = verifier(fichier, chemins)
    if erreurs:
        raise ErreurBase("Base non publiée : " + " ; ".join(erreurs[:10]))
    etiquettes = [v["tagName"] for v in json.loads(
        gh("release", "list", "--exclude-drafts", "--limit", "1000", "--json", "tagName"))]
    derniere, texte = derniere_version(etiquettes), description(fichier)
    if derniere and lire_empreinte(json.loads(gh("release", "view", derniere, "--json", "body"))["body"]) \
            == lire_empreinte(texte):
        return None
    with closing(sqlite3.connect(fichier)) as db:
        commit, = db.execute("SELECT commit_git FROM version").fetchone()
    etiquette = prochaine_version(f"{datetime.now():%Y-%m-%d}", etiquettes)
    with tempfile.TemporaryDirectory() as tmp:
        archive, notes = Path(tmp) / f"{FICHIER.name}.zip", Path(tmp) / "notes.md"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(fichier, FICHIER.name)
        notes.write_text(texte, encoding="utf-8")
        gh("release", "create", etiquette, str(archive), "--title", f"Base consolidée du {etiquette[5:15]}",
           "--notes-file", str(notes), "--latest", *(["--target", commit] if commit else []))
    return etiquette


# --------------------------------------------------------------------------- programme


def main() -> int:
    ap = argparse.ArgumentParser(description="Base de données consolidée de l'observatoire")
    ap.add_argument("commande", choices=["construire", "verifier", "publier"])
    commande = ap.parse_args().commande
    if commande == "verifier":
        erreurs = verifier()
        for e in erreurs:
            print(f"ERREUR  {e}")
        print(f"{len(erreurs)} erreur(s)" if erreurs else "Base conforme")
        return 1 if erreurs else 0
    if commande == "publier":
        etiquette = publier()
        print(f"Version publiée : {etiquette}" if etiquette else "Contenu inchangé : pas de nouvelle version")
        return 0
    f = construire()
    for nom, n in compter(f).items():
        print(f"  {nom:<32} {n:>7}")
    print(f"{f} : {f.stat().st_size / 1e6:.1f} Mo")
    return 0


if __name__ == "__main__":
    sys.exit(main())
