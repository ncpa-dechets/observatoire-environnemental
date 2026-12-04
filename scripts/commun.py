"""
Fonctions partagées par les scripts de collecte.

- référentiel des 38 communes (codes INSEE actuels, jamais de repli sur le nom) ;
- contours communaux en Lambert 93 (EPSG:2154) pour tous les calculs de surface ;
- écriture au format long dans data/processed/indicateurs.csv : chaque script remplace
  uniquement les lignes des indicateurs qu'il produit ;
- journal des sources (date de collecte, millésime, nombre de lignes).
"""
from datetime import date
from pathlib import Path
import time

import pandas as pd
import requests

RACINE = Path(__file__).resolve().parent.parent
CONFIG = RACINE / "data" / "config"
SOURCES = RACINE / "data" / "sources"
RAW = RACINE / "data" / "raw"
PROCESSED = RACINE / "data" / "processed"
COUCHES = PROCESSED / "couches"
SORTIES = RACINE / "sorties"

SIREN_NCPA = "200065563"
NOM_NCPA = "NCPA"
LAMBERT93 = "EPSG:2154"
SEP = ";"
COLONNES = ["code_insee", "commune", "theme", "composante", "id_action_pcaet", "indicateur",
            "annee", "valeur", "unite", "statut", "source", "date_collecte"]
AUJOURDHUI = date.today().isoformat()

_session = requests.Session()
_session.headers["User-Agent"] = "observatoire-environnemental-ncpa/0.1 (donnees ouvertes)"


def lire_csv(chemin: Path, **kw) -> pd.DataFrame:
    return pd.read_csv(chemin, sep=SEP, dtype=str, keep_default_na=False, encoding="utf-8", **kw)


def communes() -> pd.DataFrame:
    """Les 38 communes : code_insee, nom_commune."""
    c = pd.read_csv(CONFIG / "communes_ncpa.csv", dtype=str)
    if len(c) != 38 or c.code_insee.duplicated().any():
        raise SystemExit(f"Référentiel communal invalide : {len(c)} lignes")
    return c[["code_insee", "nom_commune"]]


def codes() -> list[str]:
    return list(communes().code_insee)


COG_SUIVANTS = "https://api.insee.fr/metadonnees/geo/commune/{}/suivants"
_passage: dict[str, str | None] = {}


def code_actuel(code: str) -> str | None:
    """Code INSEE actuel d'une commune, d'après les successions du COG (API INSEE).

    Les fichiers anciens utilisent parfois le code d'une commune fusionnée depuis : on la rattache
    à la commune nouvelle, jamais par le nom. Renvoie None si la commune n'est pas dans NCPA.
    """
    actuels = set(codes())
    if code in actuels:
        return code
    if code not in _passage:
        trouve, file, vus = None, [code], set()
        while file and not trouve:
            c = file.pop()
            vus.add(c)
            for date in ("2010-01-01", "2016-01-01", "2019-01-01", "2024-01-01"):
                r = _session.get(COG_SUIVANTS.format(c), params={"date": date},
                                 headers={"Accept": "application/json"}, timeout=60)
                if r.status_code == 404:          # pas de successeur à cette date
                    continue
                r.raise_for_status()
                for s in r.json():
                    if s["code"] in actuels:
                        trouve = s["code"]
                    elif s["code"] not in vus:
                        file.append(s["code"])
        _passage[code] = trouve
        print(f"  passage COG : {code} → {trouve or 'hors NCPA'}")
    return _passage[code]


def contours_2154():
    """Contours IGN pleins des 38 communes, en Lambert 93."""
    import geopandas as gpd
    g = gpd.read_file(SOURCES / "communes.geojson")[["code_insee", "geometry"]]
    g = g[g.code_insee.isin(codes())].to_crs(LAMBERT93)
    if len(g) != 38:
        raise SystemExit(f"Contours : {len(g)} communes rattachées sur 38")
    g["geometry"] = g.geometry.make_valid()
    return g.reset_index(drop=True)


def definitions() -> pd.DataFrame:
    return lire_csv(CONFIG / "indicateurs_def.csv").set_index("id")


def get_json(url: str, params: dict | None = None, essais: int = 4, pause: float = 0.0):
    """GET JSON avec reprises ; s'arrête avec un message clair si la source ne répond pas."""
    for i in range(essais):
        try:
            r = _session.get(url, params=params, timeout=90)
            if r.status_code == 429 or r.status_code >= 500:
                raise requests.HTTPError(f"HTTP {r.status_code}")
            r.raise_for_status()
            if pause:
                time.sleep(pause)
            return r.json()
        except (requests.RequestException, ValueError) as e:
            if i == essais - 1:
                raise SystemExit(f"Source injoignable : {url} {params or ''} → {e}")
            time.sleep(2 * (i + 1))


def reparer_texte(s):
    """Certaines API renvoient de l'UTF-8 relu en Latin-1 (« PrÃ©s ») : on le répare."""
    if isinstance(s, str) and ("Ã" in s or "Â" in s):
        try:
            return s.encode("latin-1").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            return s
    return s


def telecharger(url: str, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with _session.get(url, stream=True, timeout=300) as r:
        r.raise_for_status()
        with open(destination, "wb") as f:
            for bloc in r.iter_content(1 << 20):
                f.write(bloc)
    return destination


def ecrire_indicateurs(lignes: list[dict], code_source: str) -> pd.DataFrame:
    """Remplace dans indicateurs.csv les lignes des indicateurs de `code_source`.

    Chaque ligne fournie : code_insee, indicateur, annee, valeur (None = absent), statut (facultatif).
    Thème, composante, action, unité et source sont tirés de indicateurs_def.csv.
    """
    defs = definitions()
    themes = lire_csv(CONFIG / "themes.csv").set_index("id")["theme"]
    src = lire_csv(CONFIG / "sources.csv").set_index("code_source")
    noms = dict(communes().values) | {SIREN_NCPA: NOM_NCPA}
    attendus = set(defs.index[defs.code_source == code_source])

    df = pd.DataFrame(lignes)
    inconnus = set(df.indicateur) - attendus
    if inconnus:
        raise SystemExit(f"Indicateurs non déclarés pour {code_source} : {sorted(inconnus)}")
    hors = set(df.code_insee) - set(noms)
    if hors:
        raise SystemExit(f"Codes hors périmètre : {sorted(hors)}")
    if df.duplicated(["code_insee", "indicateur", "annee"]).any():
        raise SystemExit("Doublon commune × indicateur × année")

    d = defs.loc[df.indicateur]
    df["commune"] = df.code_insee.map(noms)
    df["theme"] = d.theme_id.map(themes).values
    df["composante"] = d.composante.values
    df["id_action_pcaet"] = d.id_action_pcaet.values
    df["unite"] = d.unite.values
    df["source"] = src.loc[code_source, "producteur"]
    df["date_collecte"] = AUJOURDHUI
    if "statut" not in df:
        df["statut"] = ""
    df["statut"] = df.statut.fillna("")
    dec = d.decimales.astype(int).values
    df["valeur"] = [("" if v is None or pd.isna(v) else f"{round(float(v), n + 2):.{n + 2}f}".rstrip("0").rstrip("."))
                    for v, n in zip(df.valeur, dec)]
    df["annee"] = df.annee.astype(int).astype(str)
    df = df[COLONNES]

    PROCESSED.mkdir(parents=True, exist_ok=True)
    f = PROCESSED / "indicateurs.csv"
    if f.exists():
        ancien = lire_csv(f)
        ancien = ancien[~ancien.indicateur.isin(attendus)]
        df = pd.concat([ancien, df], ignore_index=True)
    ordre = {c: i for i, c in enumerate(defs.index)}
    df = df.sort_values(["indicateur", "code_insee", "annee"],
                        key=lambda s: s.map(ordre) if s.name == "indicateur" else s)
    df.to_csv(f, sep=SEP, index=False, encoding="utf-8", lineterminator="\n")
    return df


def lignes_conservees(indicateurs: list[str], sauf_annees: set[int]) -> list[dict]:
    """Lignes déjà publiées des `indicateurs`, hors `sauf_annees` : pour une source qui ne publie que l'état présent
    (GTFS…), chaque collecte ajoute son année et garde les précédentes."""
    f = PROCESSED / "indicateurs.csv"
    if not f.exists():
        return []
    a = lire_csv(f)
    a = a[a.indicateur.isin(indicateurs) & ~a.annee.astype(int).isin(sauf_annees)]
    return [{"code_insee": r.code_insee, "indicateur": r.indicateur, "annee": int(r.annee),
             "valeur": float(r.valeur) if r.valeur != "" else None, "statut": r.statut} for r in a.itertuples()]


def ecrire_couche(nom: str, entites: list[dict]) -> int:
    """Couche web couches/<nom>.geojson (WGS 84), entités déjà construites."""
    COUCHES.mkdir(parents=True, exist_ok=True)
    import json
    (COUCHES / f"{nom}.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": entites},
                                                      ensure_ascii=False, allow_nan=False), encoding="utf-8")
    return len(entites)


def point(lon: float, lat: float, proprietes: dict) -> dict:
    """Entité ponctuelle ; une propriété absente (NaN de pandas) devient null, le JSON reste valide."""
    propres = {k: (None if isinstance(v, float) and v != v else v) for k, v in proprietes.items()}
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(float(lon), 5), round(float(lat), 5)]},
            "properties": propres}


def journal(code_source: str, millesime: str, nb_lignes: int, url: str, remarque: str = ""):
    f = PROCESSED / "journal_sources.csv"
    cols = ["code_source", "date_collecte", "millesime", "nb_lignes", "url", "remarque"]
    j = lire_csv(f) if f.exists() else pd.DataFrame(columns=cols)
    j = j[j.code_source != code_source]
    j = pd.concat([j, pd.DataFrame([[code_source, AUJOURDHUI, millesime, str(nb_lignes), url, remarque]],
                                   columns=cols)], ignore_index=True).sort_values("code_source")
    j.to_csv(f, sep=SEP, index=False, encoding="utf-8", lineterminator="\n")


def resume(df: pd.DataFrame, code_source: str):
    defs = definitions()
    ids = defs.index[defs.code_source == code_source]
    s = df[df.indicateur.isin(ids)]
    ncpa = s[s.code_insee == SIREN_NCPA].sort_values("annee").groupby("indicateur").last()
    print(f"{code_source} : {len(s)} lignes, {s.indicateur.nunique()} indicateurs")
    for i in ids:
        if i in ncpa.index:
            r = ncpa.loc[i]
            print(f"  {i:<28} NCPA {r.annee} = {r.valeur} {r.unite} {r.statut}")
