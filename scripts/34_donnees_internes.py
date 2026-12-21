"""
Données internes de NCPA : import des lignes validées du classeur de suivi du PCAET.

Le classeur est généré par scripts/donnees_internes.py, rempli à plusieurs par les chargés de mission, validé par le
responsable de l'observatoire (« oui » dans la colonne « Validé »), puis téléchargé en .xlsx et déposé dans
data/sources/internes/ — dossier NON versionné : le classeur contient des lignes non validées et des noms d'agents.
Le plus récent (date de génération, feuille « Méta ») est lu.

Une ligne « reconduit » (validée lors d'une campagne précédente) est comparée à la version publiée : identique, elle
reste publiée ; modifiée, elle attend la relecture du valideur (« oui ») et la version publiée est conservée.

Sorties, lignes validées seulement :
- valeurs des indicateurs `ncpa_interne` dans indicateurs.csv (statut « estimée » si la case est cochée) ;
- avancement des actions dans data/processed/avancement_actions.csv (sans la colonne « Renseigné par »).

Contrôles bloquants (rien n'est écrit) : identifiant ou code d'action inconnu, commune inconnue ou saisie pour un
indicateur connu à l'échelle de NCPA seulement, doublon, valeur ou date illisible, total NCPA différent de la somme des
communes. Lignes écartées et signalées : validée sans valeur ni état, année illisible ou hors bornes, indicateur
introuvable. Alertes : valeur qui varie d'un facteur 10 d'une année à l'autre (importée quand même) ; ligne publiée
qui n'est plus dans le classeur (retirée du site).

Sans classeur déposé (workflow GitHub), le script ne fait rien et ne modifie rien.

Usage : python scripts/34_donnees_internes.py
"""
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
import hashlib
import re

import pandas as pd

import commun
from commun import SEP, SIREN_NCPA, SOURCES, communes, ecrire_indicateurs, journal, lire_csv
import donnees_internes as di

DOSSIER = SOURCES / "internes"
TOLERANCE = 0.02            # comme scripts/check_data.py
FACTEUR = 10
POINT_MILLIERS = re.compile(r"-?[1-9]\d{0,2}(\.\d{3})+")       # « 1.250 » : 1 250 ou 1,25 ?


@dataclass
class Rapport:
    bloquants: list[str] = field(default_factory=list)
    ignorees: list[str] = field(default_factory=list)
    alertes: list[str] = field(default_factory=list)
    modifiees: list[str] = field(default_factory=list)      # reconduites puis modifiées : à relire
    en_attente: int = 0             # lignes saisies non validées, dont les modifiées


# --------------------------------------------------------------------------- lecture des cellules
def valide(x) -> bool:
    return isinstance(x, str) and x.strip().lower() == "oui"


def reconduite(x) -> bool:
    return isinstance(x, str) and x.strip().lower() == di.RECONDUIT


def nombre(x) -> float:
    """Nombre saisi dans une cellule : 12, 12.5, « 1 250,5 », « 12 % ». ValueError sinon, y compris pour « 1.250 »,
    qui peut vouloir dire 1 250 ou 1,25."""
    if isinstance(x, bool):
        raise ValueError(x)
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).replace(" ", "").replace(" ", "").replace(" ", "").rstrip("%")
    if POINT_MILLIERS.fullmatch(s):
        raise ValueError(x)
    return float(s.replace(",", "."))


def annee(x) -> int:
    v = nombre(x)
    if v != int(v):
        raise ValueError(x)
    return int(v)


def date_iso(x) -> str:
    """Date saisie : cellule date, numéro de série Excel, « 15/03/2026 » ou « 2026-03-15 ». ValueError sinon."""
    if x is None:
        return ""
    if isinstance(x, datetime):
        return x.date().isoformat()
    if isinstance(x, date):
        return x.isoformat()
    if isinstance(x, (int, float)) and not isinstance(x, bool):
        return (date(1899, 12, 30) + timedelta(days=int(x))).isoformat()
    s = str(x).strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d/%m/%y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError(x)


def texte(x) -> str:
    return "" if x is None else str(x).strip()


# --------------------------------------------------------------------------- lignes reconduites
def _publies_chiffres() -> dict[tuple, tuple]:
    """Chiffres publiés et saisis (hors sommes calculées) : {(indicateur, code_insee, annee): (valeur, estimee)}."""
    codes = {n: c for c, n in communes().values} | {di.COMMUNE_NCPA: SIREN_NCPA}
    return {(x["Identifiant"], codes[x["Commune"]], x["Année"]): (float(x["Valeur"]), valide(x["Estimation ?"]))
            for x in di.etat_publie()[1].to_dict("records")}


def _publies_avancement() -> dict[str, dict]:
    if not di.AVANCEMENT_CSV.exists():
        return {}
    return {x["code"]: x for x in lire_csv(di.AVANCEMENT_CSV)[di.COLS_AVANCEMENT_CSV[:-1]].to_dict("records")}


def _relire(ch_ou_av: str, x: dict, quoi: str, publiee: bool, r: Rapport):
    """Signale une ligne reconduite qui n'est plus la version publiée."""
    r.en_attente += 1
    r.modifiees.append(f"{ch_ou_av}, ligne {x['ligne']} : {quoi} " + (
        "modifiée depuis sa validation, la version publiée est conservée" if publiee
        else "« reconduit » mais jamais publiée (ligne recopiée, ou commune ou année changée)"))


def _chiffre_reconduit(x: dict, defs: pd.DataFrame, par_libelle: dict, noms: dict, publies: dict,
                       r: Rapport) -> tuple | None:
    """Clé (indicateur, code_insee, annee) à garder publiée pour cette ligne reconduite ; None s'il n'y en a pas.
    Une saisie illisible n'est pas bloquante : c'est une modification à relire."""
    ident = texte(x.get("Identifiant")) or par_libelle.get(texte(x.get("Indicateur")), "")
    commune = texte(x.get("Commune")) or di.COMMUNE_NCPA
    try:
        cle = (ident, noms.get(commune), annee(x.get("Année")))
    except (TypeError, ValueError):
        cle = None
    publiee = publies.get(cle)
    if publiee is None and x.get("Valeur") is None:
        return None
    try:
        v = round(nombre(x.get("Valeur")), int(defs.loc[ident, "decimales"]) + 2)       # arrondi de ecrire_indicateurs
    except (KeyError, TypeError, ValueError):
        v = None
    if publiee is None or publiee != (v, valide(x.get("Estimation ?"))):
        _relire("Chiffres", x, f"{ident} {texte(x.get('Année'))} ({commune})", publiee is not None, r)
    return cle if publiee is not None else None


# --------------------------------------------------------------------------- contrôles
def _chiffres(ch: pd.DataFrame, r: Rapport) -> pd.DataFrame:
    """Lignes à publier de « Chiffres » (validées et lisibles, ou reconduites) : ligne, indicateur, code_insee, annee,
    valeur, estimee. Remplit le rapport (lignes en attente, modifiées, écartées, retirées, bloquants de lecture)."""
    defs = di.indicateurs_internes()
    par_libelle = {l: i for i, l in defs.libelle.items()}
    noms = {n: c for c, n in communes().values} | {di.COMMUNE_NCPA: SIREN_NCPA, "NCPA": SIREN_NCPA}
    an_max = date.today().year
    publies = _publies_chiffres()
    ok, gardees = [], {}
    for x in ch.to_dict("records"):
        n = f"Chiffres, ligne {x['ligne']}"
        saisie = x.get("Valeur") is not None
        if reconduite(x.get("Validé")):
            cle = _chiffre_reconduit(x, defs, par_libelle, noms, publies, r)
            if cle:
                gardees.setdefault(cle, x["ligne"])
            continue
        if not valide(x.get("Validé")):
            r.en_attente += saisie
            continue
        ident = texte(x.get("Identifiant")) or par_libelle.get(texte(x.get("Indicateur")), "")
        if not ident:
            r.ignorees.append(f"{n} : indicateur introuvable « {texte(x.get('Indicateur'))} » (identifiant vide)")
            continue
        if ident not in defs.index:
            r.bloquants.append(f"{n} : identifiant inconnu « {ident} »")
            continue
        if not saisie:
            r.ignorees.append(f"{n} : validée sans valeur ({ident})")
            continue
        try:
            a = annee(x.get("Année"))
        except (TypeError, ValueError):
            r.ignorees.append(f"{n} : année illisible « {texte(x.get('Année'))} »")
            continue
        if not di.PREMIERE_ANNEE <= a <= an_max:
            r.ignorees.append(f"{n} : année {a} hors de {di.PREMIERE_ANNEE}–{an_max}")
            continue
        try:
            v = nombre(x["Valeur"])
        except ValueError:
            r.bloquants.append(f"{n} : valeur illisible « {x['Valeur']} » ({ident}) ; écrire 1250 ou 1,25, "
                               f"sans point de milliers")
            continue
        if v < 0:
            r.bloquants.append(f"{n} : valeur négative {v:g} ({ident})")
            continue
        commune = texte(x.get("Commune")) or di.COMMUNE_NCPA
        if commune not in noms:
            r.bloquants.append(f"{n} : commune inconnue « {commune} »")
            continue
        code = noms[commune]
        if code != SIREN_NCPA and defs.loc[ident, "agregation"] != "somme":
            r.bloquants.append(f"{n} : « {ident} » se saisit pour tout NCPA, pas pour {commune}")
            continue
        ok.append({"ligne": x["ligne"], "indicateur": ident, "code_insee": code, "annee": a, "valeur": v,
                   "estimee": valide(x.get("Estimation ?"))})
    # version publiée des lignes reconduites, sauf si le valideur a validé une autre ligne pour la même clé
    validees = {(x["indicateur"], x["code_insee"], x["annee"]) for x in ok}
    ok += [{"ligne": ligne, "indicateur": cle[0], "code_insee": cle[1], "annee": cle[2], "valeur": publies[cle][0],
            "estimee": publies[cle][1]} for cle, ligne in gardees.items() if cle not in validees]
    nom_de = {c: n for n, c in noms.items()}
    r.alertes += [f"{i} {a} ({nom_de[c]}) : publiée, absente des lignes validées du classeur, elle sera retirée du site"
                  for i, c, a in publies if (i, c, a) not in validees and (i, c, a) not in gardees]
    return pd.DataFrame(ok, columns=["ligne", "indicateur", "code_insee", "annee", "valeur", "estimee"])


def _coherence(c: pd.DataFrame, r: Rapport):
    """Doublons, total NCPA face à la somme des communes, sauts d'un facteur 10."""
    for (ind, code, a), g in c.groupby(["indicateur", "code_insee", "annee"]):
        if len(g) > 1:
            lignes = ", ".join(f"ligne {x}" for x in g.ligne)
            r.bloquants.append(f"Chiffres : {ind} {a} saisi plusieurs fois pour la même commune ({lignes})")
    for (ind, a), g in c.groupby(["indicateur", "annee"]):
        n = g[g.code_insee == SIREN_NCPA]
        com = g[g.code_insee != SIREN_NCPA]
        if len(n) == 1 and len(com):
            vn, s = n.valeur.iloc[0], com.valeur.sum()
            if abs(s - vn) > max(1, abs(vn)) * TOLERANCE:
                r.bloquants.append(f"Chiffres, ligne {n.ligne.iloc[0]} : {ind} {a}, total NCPA {vn:g} ≠ somme des "
                                   f"communes {s:g}")
    for (ind, code), g in c.groupby(["indicateur", "code_insee"]):
        s = g.drop_duplicates("annee").set_index("annee").valeur.sort_index()
        for a, v in s.items():
            p = s.get(a - 1)
            if p and v and (v > FACTEUR * p or p > FACTEUR * v):
                r.alertes.append(f"{ind} ({code}) : {a - 1} = {p:g}, {a} = {v:g} (×{FACTEUR}), à vérifier")


def _action(x: dict) -> dict | None:
    """Ligne d'avancement au format publié ; None si sa date est illisible."""
    try:
        maj = date_iso(x.get("Mis à jour le"))
    except ValueError:
        return None
    return {"code": texte(x.get("Code")), "avancement": texte(x.get("Avancement")),
            "commentaire": texte(x.get("Commentaire")).replace("\n", " "), "mis_a_jour": maj,
            "service": texte(x.get("Service"))}


def _avancement(av: pd.DataFrame, r: Rapport) -> pd.DataFrame:
    codes = set(di.lignes_actions().Code)
    publies = _publies_avancement()
    ok, gardees = [], {}
    for x in av.to_dict("records"):
        n = f"Avancement, ligne {x['ligne']}"
        etat = texte(x.get("Avancement"))
        saisie = bool(etat or texte(x.get("Commentaire")))
        code = texte(x.get("Code"))
        if reconduite(x.get("Validé")):
            publiee = publies.get(code)
            if publiee is None and not saisie:
                continue
            if publiee is None or publiee != _action(x):
                _relire("Avancement", x, code, publiee is not None, r)
            if publiee is not None:
                gardees.setdefault(code, x["ligne"])
            continue
        if not valide(x.get("Validé")):
            r.en_attente += saisie
            continue
        if code not in codes:
            r.bloquants.append(f"{n} : code d'action inconnu « {code} »")
            continue
        if not etat:
            r.ignorees.append(f"{n} : {code} validée sans état d'avancement")
            continue
        if etat not in di.AVANCEMENTS:
            r.bloquants.append(f"{n} : état « {etat} » inconnu ({', '.join(di.AVANCEMENTS)})")
            continue
        action = _action(x)
        if action is None:
            r.bloquants.append(f"{n} : date illisible « {x.get('Mis à jour le')} »")
            continue
        ok.append(action | {"ligne": x["ligne"]})
    validees = {x["code"] for x in ok}
    ok += [publies[c] | {"ligne": ligne} for c, ligne in gardees.items() if c not in validees]
    r.alertes += [f"{c} : avancement publié, absent des lignes validées du classeur, il sera retiré du site"
                  for c in publies if c not in validees and c not in gardees]
    a = pd.DataFrame(ok, columns=[*di.COLS_AVANCEMENT_CSV[:-1], "ligne"])
    for code, g in a.groupby("code"):
        if len(g) > 1:
            r.bloquants.append(f"Avancement : {code} validée plusieurs fois "
                               f"({', '.join(f'ligne {x}' for x in g.ligne)})")
    return a


def controler(av: pd.DataFrame, ch: pd.DataFrame) -> Rapport:
    r = Rapport()
    _coherence(_chiffres(ch, r), r)
    _avancement(av, r)
    return r


# --------------------------------------------------------------------------- sorties
def lignes_valeurs(ch: pd.DataFrame) -> list[dict]:
    """Lignes au format de ecrire_indicateurs : une ligne NCPA pour chaque indicateur et année (somme des communes si
    elle n'est pas saisie, au statut « partiel » tant que les 38 ne le sont pas)."""
    c = _chiffres(ch, Rapport())
    defs = di.indicateurs_internes()
    out = []
    for (ind, a), g in c.groupby(["indicateur", "annee"]):
        com = g[g.code_insee != SIREN_NCPA]
        n = g[g.code_insee == SIREN_NCPA]
        for x in com.itertuples():
            out.append({"code_insee": x.code_insee, "indicateur": ind, "annee": a, "valeur": x.valeur,
                        "statut": "estimée" if x.estimee else ""})
        if len(n):
            statut = ("estimée" if n.estimee.iloc[0]
                      else "dont non localisées" if defs.loc[ind, "agregation"] == "somme" and not len(com) else "")
            out.append({"code_insee": SIREN_NCPA, "indicateur": ind, "annee": a, "valeur": n.valeur.iloc[0],
                        "statut": statut})
        else:
            out.append({"code_insee": SIREN_NCPA, "indicateur": ind, "annee": a, "valeur": com.valeur.sum(),
                        "statut": di.statut_somme(len(com), com.estimee.any())})
    return out


def lignes_avancement(av: pd.DataFrame) -> pd.DataFrame:
    """Avancement validé, au format de avancement_actions.csv. La date de validation d'une ligne inchangée est
    conservée (un nouvel import du même classeur ne modifie rien)."""
    a = _avancement(av, Rapport()).drop(columns="ligne").sort_values("code").reset_index(drop=True)
    avant = {}
    if di.AVANCEMENT_CSV.exists():
        p = lire_csv(di.AVANCEMENT_CSV)
        avant = {tuple(x[:-1]): x[-1] for x in p[di.COLS_AVANCEMENT_CSV].itertuples(index=False)}
    a["date_validation"] = [avant.get(tuple(x), commun.AUJOURDHUI) for x in a.itertuples(index=False)]
    return a[di.COLS_AVANCEMENT_CSV]


def retirer_source():
    """Plus aucune valeur validée : les lignes `ncpa_interne` publiées sont retirées."""
    f = commun.PROCESSED / "indicateurs.csv"
    d = lire_csv(f)
    ids = set(di.indicateurs_internes().index)
    d[~d.indicateur.isin(ids)].to_csv(f, sep=SEP, index=False, encoding="utf-8", lineterminator="\n")


def choisir_classeur():
    """Le classeur le plus récemment généré du dépôt ; None s'il n'y en a pas."""
    fichiers = sorted(f for f in DOSSIER.glob("*.xlsx") if not f.name.startswith("~$")) if DOSSIER.exists() else []
    if not fichiers:
        return None
    from openpyxl import load_workbook
    generes = {}
    for f in fichiers:
        wb = load_workbook(f, read_only=True)
        meta = {str(r[0]): r[1] for r in wb[di.FEUILLES["meta"]].iter_rows(values_only=True) if r and r[0]} \
            if di.FEUILLES["meta"] in wb.sheetnames else {}
        wb.close()
        generes[f] = str(meta.get("genere_le") or "")
    recent = max(generes.values())
    retenus = [f for f in fichiers if generes[f] == recent]
    if len({hashlib.sha256(f.read_bytes()).hexdigest() for f in retenus}) > 1:
        raise SystemExit(f"Données internes : classeurs différents de la même génération "
                         f"({', '.join(f.name for f in retenus)}) : retirer l'ancien de {DOSSIER}")
    if len(fichiers) > 1:
        print(f"Données internes : {len(fichiers)} classeurs, lu {retenus[0].name} (généré le {recent})")
    return retenus[0]


def afficher(r: Rapport):
    for titre, liste in (("BLOQUANT", r.bloquants), ("À RELIRE", r.modifiees), ("écartée", r.ignorees),
                         ("alerte", r.alertes)):
        for x in liste:
            print(f"  {titre} : {x}")
    print(f"  {r.en_attente} ligne(s) saisie(s) en attente de validation")


def main() -> int:
    f = choisir_classeur()
    if f is None:
        print(f"Données internes : aucun classeur dans {DOSSIER}, rien à importer (données publiées inchangées)")
        return 0
    av, ch, meta = di.lire_classeur(f)
    r = controler(av, ch)
    print(f"Données internes : {f.name} (généré le {meta.get('genere_le')})")
    afficher(r)
    if r.bloquants:
        print(f"{len(r.bloquants)} erreur(s) bloquante(s) : rien n'est importé. Corriger le classeur et le redéposer.")
        return 1

    lignes = lignes_valeurs(ch)
    if lignes:
        ecrire_indicateurs(lignes, di.SOURCE)
    else:
        retirer_source()
    a = lignes_avancement(av)
    a.to_csv(di.AVANCEMENT_CSV, sep=SEP, index=False, encoding="utf-8", lineterminator="\n")
    d = lire_csv(commun.PROCESSED / "indicateurs.csv")
    nb = int(d.indicateur.isin(set(di.indicateurs_internes().index)).sum())
    journal(di.SOURCE, str(meta.get("genere_le", ""))[:10], nb, "",
            f"{len(a)} actions et {nb} valeurs validées, {r.en_attente} lignes en attente de validation")
    print(f"Données internes : {nb} valeurs et {len(a)} états d'avancement publiés")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
