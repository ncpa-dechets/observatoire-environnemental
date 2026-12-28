"""
Schéma de la base consolidée : tables, clés et liens, décrits une seule fois pour le GeoPackage (base.py) et pour
PostgreSQL (vers_postgres.py).

Chaque table a un `fid` entier (exigé par GeoPackage), une clé naturelle unique (CLES) et ses liens (ETRANGERES).
`communes`, les couches et le détail des sources (DETAIL) portent une géométrie : ils sont écrits par geopandas, sans
liens côté GeoPackage.
"""
from typing import NamedTuple

VERSION_SCHEMA = 1            # à augmenter quand une table ou une colonne est renommée ou retirée

T, E, R, B = "TEXT", "INTEGER", "REAL", "BOOLEAN"


def _textes(*noms: str, **types: str) -> dict[str, str]:
    """Colonnes en texte, sauf celles dont le type est précisé."""
    return {n: types.get(n, T) for n in noms}


COLONNES: dict[str, dict[str, str]] = {
    "territoires": _textes("code_territoire", "nom", "type"),
    "themes": _textes("id", "theme", "contenu", "composantes", "couvert_v0"),
    "sources": _textes("code_source", "producteur", "jeu", "acces", "url", "licence", "rythme"),
    "pcaet_actions": _textes("code", "axe", "axe_libelle", "libelle", "phare", "donnee_source", "dispo", "statut",
                             "origine", "vigilance_ees", "remarque"),
    "indicateurs": _textes("id", "libelle", "court", "theme_id", "composante", "id_action_pcaet", "unite", "decimales",
                           "agregation", "code_source", "calcul", "lecture", "representation", "decoupage", "seuils",
                           "libelles_seuils", "palette", "parent", decimales=E),
    "valeurs": _textes("code_territoire", "indicateur", "annee", "valeur", "statut", "date_collecte",
                       annee=E, valeur=R),
    "collectes": _textes("code_source", "date_collecte", "millesime", "nb_lignes", "url", "remarque", nb_lignes=E),
    "pcaet_actions_indicateurs": _textes("code_action", "indicateur"),
    "pcaet_fiches": _textes("code", "axe", "axe_libelle_long", "objectif_op", "libelle", "maitre_ouvrage",
                            "partenaires", "cout", "echeance", "secteurs", "cibles", "indicateurs_suivi", "impacts",
                            "autres_benefices", "descriptif", "page", "version", page=E),
    "pcaet_avancement": _textes("code", "avancement", "commentaire", "mis_a_jour", "service", "date_validation"),
    "pcaet_cibles": _textes("groupe", "libelle", "indicateur", "annee_ref", "valeur_ref", "annee", "valeur",
                            "evolution", "unite", "version", "source", "remarque",
                            annee_ref=E, valeur_ref=R, annee=E, valeur=R, evolution=R),
    "pcaet_etat_initial": _textes("libelle", "indicateur_lie", "annee", "valeur", "unite", "source", "page_ees",
                                  "remarque", annee=E, valeur=R, page_ees=E),
    "pcaet_indicateurs_p92": _textes("libelle", "unite", "composantes", "source", "dispo", "indicateur_lie",
                                     "remarque"),
    "dictionnaire": _textes("nom_table", "colonne", "type", "description"),
    "version": _textes("date_construction", "commit_git", "version_schema", "empreinte", "tables_en_attente",
                       version_schema=E),
}


class TableDetail(NamedTuple):
    source: str                 # code_source : celle dont le journal date le détail
    geometrie: str
    colonnes: dict[str, str]


def _detail(source: str, geometrie: str, *noms: str, **types: str) -> TableDetail:
    """Table de détail ; code_insee, code_source et date_collecte sont communes à toutes."""
    return TableDetail(source, geometrie, _textes("code_insee", *noms, "code_source", "date_collecte", **types))


# Détail des sources, écrit par les scripts de collecte (detail.py). Jamais d'adresse : la base est publique.
DETAIL: dict[str, TableDetail] = {
    "detail_dpe": _detail("ademe_dpe", "Point", "numero_dpe", "date_etablissement", "etiquette_dpe", "etiquette_ges",
                          "type_logement", "methode", "periode_construction", "surface_m2", "conso_ep_m2",
                          "conso_ef_m2", "ges_m2", "energie_chauffage", "energie_ecs", "statut_geocodage",
                          "score_geocodage", surface_m2=R, conso_ep_m2=R, conso_ef_m2=R, ges_m2=R, score_geocodage=R),
    "detail_batiments_logements": _detail("cbs_bruit", "Point", "cleabs", "nb_logements", "bruit_lden55",
                                          "bruit_depassement", nb_logements=E, bruit_lden55=B, bruit_depassement=B),
}

CLES: dict[str, tuple[str, ...]] = {
    "communes": ("code_insee",),
    "territoires": ("code_territoire",),
    "themes": ("id",),
    "sources": ("code_source",),
    "pcaet_actions": ("code",),
    "indicateurs": ("id",),
    "valeurs": ("code_territoire", "indicateur", "annee"),
    "collectes": ("code_source",),
    "pcaet_actions_indicateurs": ("code_action", "indicateur"),
    "pcaet_fiches": ("code",),
    "pcaet_avancement": ("code",),
    "detail_dpe": ("numero_dpe",),
    "detail_batiments_logements": ("cleabs",),
}

# (table, colonne, table visée, colonne visée)
ETRANGERES: list[tuple[str, str, str, str]] = [
    ("communes", "code_insee", "territoires", "code_territoire"),
    ("valeurs", "code_territoire", "territoires", "code_territoire"),
    ("valeurs", "indicateur", "indicateurs", "id"),
    ("indicateurs", "parent", "indicateurs", "id"),
    ("indicateurs", "theme_id", "themes", "id"),
    ("indicateurs", "code_source", "sources", "code_source"),
    ("indicateurs", "id_action_pcaet", "pcaet_actions", "code"),
    ("collectes", "code_source", "sources", "code_source"),
    ("pcaet_actions_indicateurs", "code_action", "pcaet_actions", "code"),
    ("pcaet_actions_indicateurs", "indicateur", "indicateurs", "id"),
    ("pcaet_fiches", "code", "pcaet_actions", "code"),
    ("pcaet_avancement", "code", "pcaet_actions", "code"),
    ("pcaet_cibles", "indicateur", "indicateurs", "id"),
    ("pcaet_etat_initial", "indicateur_lie", "indicateurs", "id"),
    *((t, c, visee, c) for t in DETAIL for c, visee in (("code_insee", "communes"), ("code_source", "sources"))),
]


def ddl(table: str, supplementaires: tuple[str, ...] = ()) -> str:
    """CREATE TABLE (SQLite) ; `supplementaires` : colonnes apparues dans le CSV depuis, gardées en texte."""
    cle = CLES.get(table, ())
    colonnes = COLONNES[table] | {c: T for c in supplementaires}
    corps = ["fid INTEGER PRIMARY KEY"]
    corps += [f'"{c}" {t}' + (" NOT NULL" if c in cle else "") for c, t in colonnes.items()]
    if cle:
        corps.append("UNIQUE (" + ", ".join(f'"{c}"' for c in cle) + ")")
    corps += [f'FOREIGN KEY ("{c}") REFERENCES "{vt}" ("{vc}")' for t, c, vt, vc in ETRANGERES if t == table]
    return f'CREATE TABLE "{table}" (\n  ' + ",\n  ".join(corps) + "\n)"


TABLES: dict[str, str] = {t: ddl(t) for t in COLONNES}

# Le tableau à plat : même texte en SQLite et en PostgreSQL
VUE_VALEURS = """
SELECT v.fid AS fid, v.code_territoire, t.nom AS territoire, t.type, v.indicateur, i.libelle, th.theme,
       v.annee, v.valeur, i.unite, v.statut, s.producteur, s.licence, v.date_collecte
FROM valeurs v
JOIN territoires t ON t.code_territoire = v.code_territoire
JOIN indicateurs i ON i.id = v.indicateur
JOIN themes th ON th.id = i.theme_id
JOIN sources s ON s.code_source = i.code_source
""".strip()
