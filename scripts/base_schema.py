"""
Schéma de la base consolidée : tables, clés et liens, décrits une seule fois pour le GeoPackage (base.py) et pour
PostgreSQL (vers_postgres.py).

Chaque table a un `fid` entier (exigé par GeoPackage), une clé naturelle unique (CLES) et ses liens (ETRANGERES).
`communes` et les couches portent une géométrie : elles sont écrites par geopandas, sans liens côté GeoPackage.
"""
VERSION_SCHEMA = 1            # à augmenter quand une table ou une colonne est renommée ou retirée

T, E, R = "TEXT", "INTEGER", "REAL"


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
    "version": _textes("date_construction", "commit_git", "version_schema", "empreinte", version_schema=E),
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
