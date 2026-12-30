"""
Mise à jour des données : un seul point d'entrée, sur un poste, sur GitHub ou sur un serveur.

Lit data/config/collecte.csv (un script par ligne : sources, échéance, prérequis, poids), lance les scripts choisis
dans l'ordre du fichier, puis les contrôles, la construction du site et les tests.

- Une source en échec n'arrête pas les autres : les fichiers de data/processed sont remis dans l'état d'avant ce
  script, ses valeurs déjà publiées restent en place. Un script dont le prérequis a échoué est sauté.
  Même règle pour le détail des sources (data/detail), qui n'alimente que la base consolidée.
- Sur GitHub, une source dont le détail manque ou est plus ancien que ses valeurs est « à faire » avant son échéance.
- Une source déposée à la main (DEPOTS : export ORECAN, fichier des populations) est aussi « à faire », sur un
  poste, quand un fichier plus récent que sa dernière collecte a été déposé.
- Le rapport sorties/rapport_maj.md donne, par script : état, valeurs ajoutées, modifiées ou retirées, plus fortes
  variations de NCPA (repère de vigilance), et la fin du journal en cas d'échec. Journaux complets dans
  sorties/journaux/. Sur GitHub, le rapport s'affiche aussi dans le résumé du job.

Usage :
  python scripts/maj.py                     scripts arrivés à échéance (d'après journal_sources.csv)
  python scripts/maj.py --tout              tous les scripts
  python scripts/maj.py --sources bruit,rge quelques scripts (colonne « nom » de collecte.csv)
  python scripts/maj.py --liste             état de chaque script, sans rien lancer
Options : --sans-lourds (écarte les gros téléchargements), --sans-site (ni construction ni tests),
          --simulation (affiche ce qui serait lancé), --strict (code de sortie 2 si une source échoue).

Codes de sortie : 0 = contrôles et tests réussis (même si une source a échoué, sauf --strict) ;
1 = contrôles ou tests en échec (ne pas publier) ; 2 = une source au moins en échec avec --strict.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import date, datetime
from pathlib import Path

import pandas as pd

import detail
from commun import CONFIG, PROCESSED, RACINE, SIREN_NCPA, SORTIES, definitions, lire_csv

SCRIPTS = RACINE / "scripts"
JOURNAUX = SORTIES / "journaux"
RAPPORT = SORTIES / "rapport_maj.md"
RESULTAT = SORTIES / "derniere_maj.json"     # lu par la console locale
MARGE_JOURS = 5            # un script mensuel lancé le 3 de chaque mois reste « échu » après un mois de février
DELAI_SCRIPT_S = 40 * 60          # sous le délai du job (60 min) : un script bloqué laisse le temps d'enregistrer les autres
SAUVEGARDES = ["indicateurs.csv", "journal_sources.csv", "flux_energie.csv", "climat_futur.csv", "couches"]
CLE = ["code_insee", "indicateur", "annee"]
# Sources déposées à la main (pas de téléchargement) : sur un poste, un fichier plus récent que le dernier passage rend
# le script « à faire ». Pas sur GitHub (variable CI) : un clonage donne à tous les fichiers la date du jour.
DEPOTS = {"orecan": "data/sources/orecan", "referentiel": "data/sources/populations",
          "internes": "data/sources/internes"}
# Dépôts qui ne quittent jamais le poste (lignes non validées, noms d'agents ; ignorés par Git) : seules les valeurs
# validées qu'ils produisent dans data/processed sont envoyées.
PRIVES = {"internes"}


# --------------------------------------------------------------------------- configuration et échéances
def collecte() -> pd.DataFrame:
    c = lire_csv(CONFIG / "collecte.csv")
    for s in c.script:
        if not (SCRIPTS / s).exists():
            raise SystemExit(f"collecte.csv : script introuvable {s}")
    oublies = sorted(p.name for p in SCRIPTS.glob("[0-9][0-9]_*.py") if p.name not in set(c.script))
    if oublies:
        raise SystemExit(f"collecte.csv : scripts de collecte non déclarés {oublies}")
    noms = list(c.nom)
    for r in c.itertuples():
        if r.apres and (r.apres not in noms or noms.index(r.apres) > noms.index(r.nom)):
            raise SystemExit(f"collecte.csv : {r.nom} doit venir après {r.apres}")
    c["sources"] = c.sources.str.split("|")
    c["echeance_jours"] = c.echeance_jours.astype(int)
    return c


def etats(c: pd.DataFrame) -> pd.DataFrame:
    """Dernière collecte (la plus ancienne de ses sources) et échéance de chaque script."""
    f = PROCESSED / "journal_sources.csv"
    j = lire_csv(f).set_index("code_source").date_collecte if f.exists() else pd.Series(dtype=str)
    aujourd_hui = date.today()
    passages = lire_resultat().get("scripts", {})
    derniere, echu, depot, retard = [], [], [], []
    for r in c.itertuples():
        dates = [j.get(s) for s in r.sources]
        d = None if any(not x for x in dates) else min(date.fromisoformat(x) for x in dates)
        nouveau = depot_nouveau(r.nom, d, passages.get(r.nom) or {})
        derniere.append(d)
        depot.append(nouveau)
        retard.append(detail_en_retard(r.sources, j))
        echu.append(d is None or nouveau or retard[-1] or (aujourd_hui - d).days >= r.echeance_jours - MARGE_JOURS)
    return c.assign(derniere=derniere, echu=echu, depot_nouveau=depot, detail_retard=retard)


def detail_en_retard(sources: list[str], j: pd.Series) -> bool:
    """Détail absent, ou plus ancien que les valeurs de sa source (collectées depuis un poste, qui n'envoie que les
    valeurs). Sur GitHub seulement (variable CI) : c'est là que la base est publiée."""
    if not os.environ.get("CI"):
        return False
    dates = {t: detail.date_detail(t, detail.DOSSIER) for t in detail.tables_de(sources)}
    return any(d is None or d < j.get(detail.schema.DETAIL[t].source, "") for t, d in dates.items())


def depot_nouveau(nom: str, derniere: date | None, passage: dict) -> bool:
    """Un fichier déposé à la main (DEPOTS) après la dernière collecte réussie de ce script."""
    if nom not in DEPOTS or derniere is None or os.environ.get("CI"):
        return False
    fichiers = [f for f in (RACINE / DEPOTS[nom]).glob("*") if f.is_file() and not f.name.startswith(("~$", "."))]
    if not fichiers:
        return False
    repere = datetime.combine(derniere, datetime.min.time())
    if passage.get("date") and passage.get("etat") in ("à jour", "inchangé"):
        repere = max(repere, datetime.fromisoformat(passage["date"]))
    return max(f.stat().st_mtime for f in fichiers) > repere.timestamp()


def lire_resultat() -> dict:
    try:
        return json.loads(RESULTAT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def afficher_liste(c: pd.DataFrame):
    print(f"{'script':<22} {'dernière collecte':<18} {'tous les':>9}  état")
    for r in c.itertuples():
        d = r.derniere.isoformat() if r.derniere else "jamais"
        print(f"{r.nom:<22} {d:<18} {r.echeance_jours:>6} j  {'à faire' if r.echu else 'à jour'}"
              f"{'  (lourd)' if r.lourd == 'oui' else ''}{'  (nouveau fichier déposé)' if r.depot_nouveau else ''}"
              f"{'  (détail à collecter)' if r.detail_retard else ''}")


# --------------------------------------------------------------------------- exécution
def sauvegarder(dossier: Path, sources: list[str]):
    """Copie ce que le script de ces sources peut modifier."""
    for n in SAUVEGARDES:
        p = PROCESSED / n
        if p.is_dir():
            shutil.copytree(p, dossier / n)
        elif p.exists():
            shutil.copy2(p, dossier / n)
    for t in detail.tables_de(sources):
        if (detail.DOSSIER / f"{t}.gpkg").exists():
            shutil.copy2(detail.DOSSIER / f"{t}.gpkg", dossier)


def restaurer(dossier: Path, sources: list[str]):
    for n in SAUVEGARDES:
        src, dst = dossier / n, PROCESSED / n
        if src.is_dir():
            shutil.rmtree(dst, ignore_errors=True)
            shutil.copytree(src, dst)
        elif src.exists():
            shutil.copy2(src, dst)
    for t in detail.tables_de(sources):                  # un détail qui n'existait pas avant le script est retiré
        src, dst = dossier / f"{t}.gpkg", detail.DOSSIER / f"{t}.gpkg"
        if src.exists():
            shutil.copy2(src, dst)
        else:
            dst.unlink(missing_ok=True)


def lancer(commande: list[str], journal: Path, delai: int = DELAI_SCRIPT_S) -> tuple[int, str]:
    """Lance la commande depuis scripts/, affiche et garde sa sortie ; renvoie (code, fin du journal)."""
    journal.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ | {"PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    lignes, debut = [], time.monotonic()
    with open(journal, "w", encoding="utf-8") as log:
        p = subprocess.Popen(commande, cwd=SCRIPTS, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, encoding="utf-8", errors="replace")
        # surveillance à part : un script bloqué sans rien écrire (téléchargement figé) est arrêté lui aussi
        arrete = threading.Event()

        def arreter():
            arrete.set()
            p.kill()
        minuteur = threading.Timer(delai, arreter)
        minuteur.start()
        try:
            for ligne in p.stdout:
                print("    " + ligne.rstrip(), flush=True)
                log.write(ligne)
                lignes.append(ligne.rstrip())
            code = p.wait()
        finally:
            minuteur.cancel()
        if arrete.is_set():
            lignes.append(f"Arrêté après {delai // 60} min ({time.monotonic() - debut:.0f} s)")
            code = code or -9
    return code, "\n".join(lignes[-15:])


# --------------------------------------------------------------------------- comparaison avant / après
def valeurs() -> pd.DataFrame:
    f = PROCESSED / "indicateurs.csv"
    return lire_csv(f)[CLE + ["valeur"]] if f.exists() else pd.DataFrame(columns=CLE + ["valeur"])


def changements(avant: pd.DataFrame, apres: pd.DataFrame, indicateurs: set[str]) -> dict:
    a = avant[avant.indicateur.isin(indicateurs)].set_index(CLE).valeur
    b = apres[apres.indicateur.isin(indicateurs)].set_index(CLE).valeur
    communs = a.index.intersection(b.index)
    modif = communs[(a.loc[communs] != b.loc[communs]).values]
    variations = []
    for cle in modif:
        if cle[0] != SIREN_NCPA or a[cle] == "" or b[cle] == "":
            continue
        x, y = float(a[cle]), float(b[cle])
        variations.append((abs(y - x) / abs(x) if x else float("inf"), cle[1], cle[2], a[cle], b[cle]))
    variations.sort(reverse=True)
    return {"ajoutees": len(b.index.difference(a.index)), "retirees": len(a.index.difference(b.index)),
            "modifiees": len(modif), "variations": variations[:3]}


# --------------------------------------------------------------------------- rapport
def rapport(resultats: list[dict], etapes: list[dict], debut: datetime) -> str:
    duree = (datetime.now() - debut).seconds // 60
    n_ech = sum(r["etat"] == "échec" for r in resultats)
    h = [f"# Mise à jour des données — {debut:%Y-%m-%d %H:%M}", "",
         f"{len(resultats)} script(s) lancé(s) en {duree} min : "
         + ", ".join(f"{sum(r['etat'] == e for r in resultats)} {e}" for e in ("à jour", "inchangé", "échec", "sauté")
                     if any(r["etat"] == e for r in resultats)) + ".", ""]
    if resultats:
        h += ["| Script | État | Ajoutées | Modifiées | Retirées | Durée |", "|---|---|--:|--:|--:|--:|"]
        for r in resultats:
            c = r.get("chg") or {}
            h.append(f"| {r['nom']} | {r['etat']} | {c.get('ajoutees', '')} | {c.get('modifiees', '')} | "
                     f"{c.get('retirees', '')} | {r.get('duree', '')} |")
        vigilance = [(r["nom"], v) for r in resultats for v in (r.get("chg") or {}).get("variations", [])
                     if v[0] >= 0.2]
        if vigilance:
            h += ["", "## Variations de NCPA à vérifier (20 % ou plus)", ""]
            h += [f"- **{n}** · {ind} {an} : {x} → {y}" for n, (_, ind, an, x, y) in vigilance]
    if n_ech or any(r["etat"] == "sauté" for r in resultats):
        h += ["", "## Échecs", ""]
        for r in resultats:
            if r["etat"] == "échec":
                h += [f"### {r['nom']}", "", "Valeurs précédentes conservées. Fin du journal :", "", "```",
                      r["fin"], "```", ""]
            elif r["etat"] == "sauté":
                h.append(f"- {r['nom']} : sauté ({r['fin']})")
    h += ["", "## Contrôles et site", ""] + [f"- {e['nom']} : **{e['etat']}**" + (f"\n\n```\n{e['fin']}\n```" if
                                               e["etat"] == "échec" else "") for e in etapes]
    return "\n".join(h) + "\n"


def sortie_github(texte: str, resultats: list[dict]):
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(texte)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"echecs={sum(r['etat'] == 'échec' for r in resultats)}\n")
            f.write(f"resume={', '.join(r['nom'] for r in resultats if r['etat'] == 'à jour') or 'aucun changement'}\n")


# --------------------------------------------------------------------------- programme
def main() -> int:
    ap = argparse.ArgumentParser(description="Mise à jour des données de l'observatoire")
    ap.add_argument("--tout", action="store_true", help="tous les scripts, échus ou non")
    ap.add_argument("--sources", default="", help="scripts à lancer, séparés par des virgules (colonne nom)")
    ap.add_argument("--liste", action="store_true", help="état de chaque script, sans rien lancer")
    ap.add_argument("--sans-lourds", action="store_true", help="écarte les scripts à gros téléchargements")
    ap.add_argument("--sans-site", action="store_true", help="ni construction du site ni tests")
    ap.add_argument("--simulation", action="store_true", help="affiche ce qui serait lancé")
    ap.add_argument("--strict", action="store_true", help="code de sortie 2 si une source échoue")
    args = ap.parse_args()

    c = etats(collecte())
    if args.liste:
        afficher_liste(c)
        return 0
    if args.sources:
        voulus = [x.strip() for x in args.sources.split(",") if x.strip()]
        inconnus = set(voulus) - set(c.nom)
        if inconnus:
            raise SystemExit(f"Scripts inconnus : {', '.join(sorted(inconnus))} (voir --liste)")
        choix = c[c.nom.isin(voulus)]
    else:
        choix = c if args.tout else c[c.echu]
    if args.sans_lourds:
        choix = choix[choix.lourd != "oui"]
    print(f"{len(choix)} script(s) à lancer : {', '.join(choix.nom) or 'aucun'}")
    if args.simulation:
        return 0

    debut, defs = datetime.now(), definitions()
    resultats, echoues = [], set()
    for r in choix.itertuples():
        if r.apres and r.apres in echoues:
            resultats.append({"nom": r.nom, "etat": "sauté", "fin": f"prérequis {r.apres} en échec"})
            echoues.add(r.nom)
            continue
        print(f"\n=== {r.nom} ({r.script})", flush=True)
        avant, t0 = valeurs(), time.monotonic()
        with tempfile.TemporaryDirectory() as tmp:
            sauvegarder(Path(tmp), r.sources)
            code, fin = lancer([sys.executable, r.script], JOURNAUX / f"{r.nom}.log")
            if code != 0:
                restaurer(Path(tmp), r.sources)
        duree = f"{(time.monotonic() - t0) / 60:.1f} min"
        if code != 0:
            echoues.add(r.nom)
            resultats.append({"nom": r.nom, "etat": "échec", "fin": fin, "duree": duree})
            print(f"  → échec (code {code}), valeurs précédentes conservées", flush=True)
            continue
        chg = changements(avant, valeurs(), set(defs.index[defs.code_source.isin(r.sources)]))
        etat = "à jour" if chg["ajoutees"] or chg["modifiees"] or chg["retirees"] else "inchangé"
        resultats.append({"nom": r.nom, "etat": etat, "chg": chg, "duree": duree})

    etapes = []
    etapes_prevues = [("contrôles de cohérence", [sys.executable, "check_data.py"])]
    if not args.sans_site:
        etapes_prevues.append(("construction du site", [sys.executable, "build_site.py"]))
        if shutil.which("node"):
            etapes_prevues.append(("tests du site", ["node", "--test", str(RACINE / "tests" / "site.test.cjs")]))
        else:
            etapes.append({"nom": "tests du site", "etat": "non lancés (Node absent)"})
    for nom, commande in etapes_prevues:
        print(f"\n=== {nom}", flush=True)
        code, fin = lancer(commande, JOURNAUX / f"_{nom.split()[0]}.log")
        etapes.append({"nom": nom, "etat": "OK" if code == 0 else "échec", "fin": fin})
        if code != 0:
            break                                # pas de site construit sur des données incohérentes

    texte = rapport(resultats, etapes, debut)
    RAPPORT.parent.mkdir(parents=True, exist_ok=True)
    RAPPORT.write_text(texte, encoding="utf-8")
    # dernier passage de chaque script, gardé d'une mise à jour à l'autre (lu par la console locale)
    passages = lire_resultat().get("scripts", {})
    passages |= {r["nom"]: {"etat": r["etat"], "date": debut.isoformat(timespec="seconds"), "duree": r.get("duree", ""),
                            **{k: v for k, v in (r.get("chg") or {}).items() if k != "variations"}}
                 for r in resultats}
    RESULTAT.write_text(json.dumps({
        "date": debut.isoformat(timespec="seconds"),
        "scripts": passages,
        "etapes": {e["nom"]: e["etat"] for e in etapes}}, ensure_ascii=False, indent=1), encoding="utf-8")
    sortie_github(texte, resultats)
    print(f"\nRapport : {RAPPORT}")
    if any(e["etat"] == "échec" for e in etapes):
        return 1
    if args.strict and echoues:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
