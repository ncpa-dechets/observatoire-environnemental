"""
Console locale de l'observatoire : une page dans le navigateur qui suit le dossier cloné et pilote scripts/maj.py.

- État de chaque source (dernière collecte, échéance, dernier résultat), d'après collecte.csv, le journal des sources
  et sorties/derniere_maj.json.
- Mise à jour à la demande (sources cochées, sources échues ou tout), journal en direct, rapport.
- Surveillance du dossier : un changement dans data/config ou src relance les contrôles et reconstruit le site
  (dist/index.html).
- Dépôt GitHub : vérifie les nouveautés toutes les 15 min, les récupère sur demande ; enregistre et envoie les données
  (data/processed et les fichiers déposés à la main, comme l'export ORECAN) sur demande seulement (la collecte
  mensuelle reste celle de GitHub).
- Base consolidée : la construit et la vérifie, reprend le détail de la dernière version publiée, en tire un projet
  QGIS, des classeurs Excel et un fichier pour PostgreSQL (scripts/base.py, vers_postgres.py). Rien n'est publié depuis le poste.
- Option « automatique » : lance les sources échues quand le poste est allumé (désactivée par défaut).

N'écoute que sur 127.0.0.1. Aucune dépendance en plus de celles des scripts.

Usage : python scripts/console.py [--port 8770] [--sans-navigateur]   (ou double-clic sur console.bat)
"""
import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import detail
import maj
from commun import PROCESSED, RACINE, SORTIES, session

PAGE = Path(__file__).with_name("console.html")
DIST = RACINE / "dist"
REGLAGES = SORTIES / "console.json"
SURVEILLES = [RACINE / "data" / "config", RACINE / "src"]
# envoyés sur GitHub par « Enregistrer et envoyer » : les données produites et les fichiers déposés à la main, sauf
# les dépôts privés (classeur des données internes)
PUBLIES = ["data/processed", *(d for n, d in maj.DEPOTS.items() if n not in maj.PRIVES)]
PAS_SURVEILLANCE_S = 3
BASE = SORTIES / "observatoire_ncpa.gpkg"                  # base.FICHIER, sans importer geopandas à l'ouverture
FICHIER_SQL = SORTIES / "observatoire_ncpa.sql"
EXPORTS_BASE = [SORTIES / "observatoire_ncpa.qgz", SORTIES / "observatoire_ncpa_indicateurs.xlsx",
                SORTIES / "observatoire_ncpa_habitat.xlsx", FICHIER_SQL]
API_VERSION = "https://api.github.com/repos/ncpa-dechets/observatoire-environnemental/releases/latest"
JOUR_COLLECTE = 3              # .github/workflows/maj-donnees.yml
ATTENTE_STABLE_S = 2           # une rafale d'enregistrements ne déclenche qu'une construction
PAS_GIT_S = 15 * 60
PAS_AUTO_S = 60 * 60
LIGNES_MAX = 4000
GIT = shutil.which("git")
ENV = os.environ | {"PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}


# --------------------------------------------------------------------------- tâche en cours (une à la fois)
class Tache:
    def __init__(self):
        self.verrou = threading.Lock()
        self.nom, self.lignes, self.code, self.debut, self.fin = "", [], None, None, None
        self.numero = 0

    @property
    def en_cours(self) -> bool:
        return self.debut is not None and self.fin is None

    def lancer(self, nom: str, commandes: list[list[str]], apres=None) -> bool:
        """Lance les commandes l'une après l'autre (arrêt au premier échec) ; False si une tâche tourne déjà."""
        with self.verrou:
            if self.en_cours:
                return False
            self.numero += 1
            self.nom, self.lignes, self.code, self.debut, self.fin = nom, [], None, datetime.now(), None
        threading.Thread(target=self._executer, args=(commandes, apres), daemon=True).start()
        return True

    def ecrire(self, ligne: str):
        self.lignes.append(ligne)
        if len(self.lignes) > LIGNES_MAX:
            del self.lignes[:len(self.lignes) - LIGNES_MAX]

    def _executer(self, commandes, apres):
        code = 0
        try:
            for cmd in commandes:
                self.ecrire("$ " + " ".join(Path(c).name if i == 0 else c for i, c in enumerate(cmd)))
                p = subprocess.Popen(cmd, cwd=RACINE / "scripts", env=ENV, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
                for ligne in p.stdout:
                    self.ecrire(ligne.rstrip())
                code = p.wait()
                if code != 0:
                    self.ecrire(f"→ code de sortie {code}")
                    break
        except Exception as e:                    # commande introuvable…
            self.ecrire(f"Erreur : {e}")
            code = -1
        self.code, self.fin = code, datetime.now()
        if apres:
            apres(code)


TACHE = Tache()


# --------------------------------------------------------------------------- réglages, git, surveillance
def lire_reglages() -> dict:
    try:
        return json.loads(REGLAGES.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"auto": False}


def ecrire_reglages(r: dict):
    REGLAGES.parent.mkdir(parents=True, exist_ok=True)
    REGLAGES.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")


def git(*args, delai=120) -> tuple[int, str]:
    if not GIT:
        return 127, "git introuvable"
    p = subprocess.run([GIT, *args], cwd=RACINE, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=delai)
    return p.returncode, (p.stdout + p.stderr).strip()


ETAT_GIT = {"disponible": False, "branche": "", "en_retard": 0, "en_avance": 0, "donnees_modifiees": [],
            "autres_modifies": 0, "verifie": None, "erreur": ""}


def lire_git(fetch: bool = False):
    if not GIT or git("rev-parse", "--is-inside-work-tree")[0] != 0:
        ETAT_GIT["disponible"] = False
        return
    ETAT_GIT["disponible"] = True
    if fetch:
        code, sortie = git("fetch", "--quiet", delai=60)
        ETAT_GIT["erreur"] = "" if code == 0 else sortie.splitlines()[-1] if sortie else "fetch impossible"
        ETAT_GIT["verifie"] = datetime.now().isoformat(timespec="minutes")
    ETAT_GIT["branche"] = git("rev-parse", "--abbrev-ref", "HEAD")[1]
    code, compte = git("rev-list", "--left-right", "--count", "HEAD...@{upstream}")
    if code == 0:
        avance, retard = (int(x) for x in compte.split())
        ETAT_GIT["en_avance"], ETAT_GIT["en_retard"] = avance, retard
    lignes = git("status", "--porcelain")[1].splitlines()
    chemins = [l[3:] for l in lignes if l.strip()]
    ETAT_GIT["donnees_modifiees"] = [c for c in chemins if c.strip('"').startswith(tuple(PUBLIES))]
    ETAT_GIT["autres_modifies"] = len(chemins) - len(ETAT_GIT["donnees_modifiees"])


def empreinte() -> dict:
    vus = {}
    for d in SURVEILLES:
        if d.exists():
            for p in d.rglob("*"):
                if p.is_file() and not p.name.startswith(("~$", ".")):
                    try:
                        vus[str(p)] = p.stat().st_mtime
                    except OSError:
                        pass
    return vus


SURVEILLANCE = {"dernier_changement": None, "fichiers": [], "construction": None, "en_attente": False}
CONSTRUIT_A = [0.0]        # fin de la dernière construction réussie (horloge monotone) : changements vus avant, pris en compte
CONTROLE_ET_CONSTRUCTION = [[sys.executable, "check_data.py"], [sys.executable, "build_site.py"]]


def site_construit(code: int):
    if code == 0:
        CONSTRUIT_A[0] = time.monotonic()


def construire(motif: str):
    def fini(code):
        site_construit(code)
        SURVEILLANCE["construction"] = {"date": datetime.now().isoformat(timespec="seconds"),
                                       "ok": code == 0, "motif": motif}
    return TACHE.lancer("contrôles et construction du site", CONTROLE_ET_CONSTRUCTION, fini)


def boucle_surveillance():
    avant, change_a, modifies = empreinte(), None, {}          # fichier modifié → moment où il a été vu
    while True:
        time.sleep(PAS_SURVEILLANCE_S)
        maintenant = empreinte()
        diff = {p for p in maintenant.keys() | avant.keys() if maintenant.get(p) != avant.get(p)}
        avant = maintenant
        if diff:
            change_a = time.monotonic()
            modifies |= dict.fromkeys(diff, change_a)
            SURVEILLANCE["dernier_changement"] = datetime.now().isoformat(timespec="seconds")
        # déjà dans le site : une construction (récupération GitHub, mise à jour…) a fini après qu'ils ont été vus
        modifies = {p: t for p, t in modifies.items() if t > CONSTRUIT_A[0]}
        if modifies:
            SURVEILLANCE["fichiers"] = sorted(str(Path(p).relative_to(RACINE)).replace("\\", "/") for p in modifies)[:12]
        SURVEILLANCE["en_attente"] = bool(modifies)
        if modifies and time.monotonic() - change_a >= ATTENTE_STABLE_S and not TACHE.en_cours:
            noms = ", ".join(sorted(Path(p).name for p in modifies)[:4])
            if construire(f"modification : {noms}{'…' if len(modifies) > 4 else ''}"):
                modifies = {}


def boucle_git():
    while True:
        try:
            lire_git(fetch=True)
        except Exception as e:
            ETAT_GIT["erreur"] = str(e)
        lire_version_publiee()
        time.sleep(PAS_GIT_S)


def boucle_auto():
    while True:
        time.sleep(PAS_AUTO_S)
        if lire_reglages().get("auto") and not TACHE.en_cours:
            try:
                if maj.etats(maj.collecte()).echu.any():
                    TACHE.lancer("mise à jour automatique (sources échues)", [[sys.executable, "maj.py"]])
            except SystemExit:
                pass


# --------------------------------------------------------------------------- base consolidée
VERSION_PUBLIEE = {"etat": "inconnue", "date": None}       # « ok », « aucune » ou « inconnue » (GitHub injoignable)


def lire_version_publiee():
    try:
        r = session.get(API_VERSION, timeout=30)
        if r.status_code == 404:
            VERSION_PUBLIEE.update(etat="aucune", date=None)
        elif r.ok:
            VERSION_PUBLIEE.update(etat="ok", date=r.json()["published_at"][:10])
    except Exception:                              # réseau coupé : dernier état connu gardé
        pass


def prochaine_collecte(jour: date) -> date:
    if jour.day < JOUR_COLLECTE:
        return jour.replace(day=JOUR_COLLECTE)
    return date(jour.year + jour.month // 12, jour.month % 12 + 1, JOUR_COLLECTE)


def etat_base() -> dict:
    """`etat` : absente, perimee (données plus récentes), a_verifier, ecarts ou conforme."""
    e = {"publiee": VERSION_PUBLIEE, "prochaine": prochaine_collecte(date.today()).isoformat(), "etat": "absente",
         "date": None, "taille": None, "exports": [], "sans_detail": not any(detail.DOSSIER.glob("*.gpkg"))}
    if not BASE.exists():
        return e
    vue = BASE.stat()
    donnees = [PROCESSED / "indicateurs.csv", PROCESSED / "journal_sources.csv", *detail.DOSSIER.glob("*.gpkg")]
    controle = lire_reglages().get("base_controle", {})
    if any(f.exists() and f.stat().st_mtime > vue.st_mtime for f in donnees):
        e["etat"] = "perimee"
    elif controle.get("mtime") != vue.st_mtime:
        e["etat"] = "a_verifier"
    else:
        e["etat"] = "conforme" if controle["ok"] else "ecarts"
    quand = lambda s: datetime.fromtimestamp(s.st_mtime).isoformat(timespec="seconds")
    e |= {"date": quand(vue), "taille": vue.st_size}
    e["exports"] = [{"nom": f.name, "date": quand(f.stat()), "taille": f.stat().st_size,
                     "ancien": f.stat().st_mtime < vue.st_mtime} for f in EXPORTS_BASE if f.exists()]
    return e


def lancer_base(quoi: str) -> bool:
    """Un export part toujours d'une base à jour et conforme : elle est refaite et vérifiée avant, au besoin."""
    py = lambda *args: [sys.executable, *args]
    refaire = [py("base.py", "construire"), py("base.py", "verifier")]
    projet = py("base.py", "qgis")
    avant = [] if etat_base()["etat"] == "conforme" else refaire
    nom, commandes = {
        "construire": ("construction et contrôle de la base", [*refaire, projet]),
        "reprendre": ("reprise de la version publiée", [py("base.py", "reprendre"), *refaire, projet]),
        "excel": ("classeurs Excel", [*avant, py("base.py", "excel")]),
        "sql": ("fichier pour PostgreSQL", [*avant, py("vers_postgres.py", "--sql", str(FICHIER_SQL))]),
    }[quoi]

    def fini(code):
        if py("base.py", "verifier") in commandes and BASE.exists():
            ecrire_reglages(lire_reglages() | {"base_controle": {"mtime": BASE.stat().st_mtime,
                                                                 "ok": "Base conforme" in TACHE.lignes}})
    return TACHE.lancer(nom, commandes, fini)


def ouvrir_dossier(dossier: Path):
    if sys.platform == "win32":
        os.startfile(dossier)
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(dossier)])


# --------------------------------------------------------------------------- état pour la page
_LU_GIT = [0.0]
PAS_GIT_LOCAL_S = 10


def etat() -> dict:
    if time.monotonic() - _LU_GIT[0] > PAS_GIT_LOCAL_S and not TACHE.en_cours:   # état local : rapide, sans réseau
        _LU_GIT[0] = time.monotonic()
        lire_git()
    erreur, sources, derniere = "", [], {}
    try:
        c = maj.etats(maj.collecte())
        derniere = json.loads(maj.RESULTAT.read_text(encoding="utf-8")) if maj.RESULTAT.exists() else {}
        for r in c.itertuples():
            res = derniere.get("scripts", {}).get(r.nom)
            prochaine = (date.fromordinal(r.derniere.toordinal() + r.echeance_jours - maj.MARGE_JOURS).isoformat()
                         if r.derniere else None)
            sources.append({"nom": r.nom, "description": r.description, "derniere": r.derniere.isoformat() if r.derniere else None,
                            "echeance": r.echeance_jours, "prochaine": prochaine, "echu": bool(r.echu),
                            "lourd": r.lourd == "oui", "apres": r.apres, "resultat": res,
                            "depot": maj.DEPOTS.get(r.nom), "depot_nouveau": bool(r.depot_nouveau)})
    except SystemExit as e:
        erreur = str(e)
    site = DIST / "index.html"
    return {
        "dossier": str(RACINE), "sources": sources, "erreur": erreur,
        "derniere_maj": {"date": derniere.get("date"), "etapes": derniere.get("etapes", {})} if sources else {},
        "rapport": maj.RAPPORT.exists(),
        "site": datetime.fromtimestamp(site.stat().st_mtime).isoformat(timespec="seconds") if site.exists() else None,
        "tache": {"nom": TACHE.nom, "en_cours": TACHE.en_cours, "code": TACHE.code, "numero": TACHE.numero,
                  "debut": TACHE.debut.isoformat(timespec="seconds") if TACHE.debut else None,
                  "fin": TACHE.fin.isoformat(timespec="seconds") if TACHE.fin else None, "lignes": len(TACHE.lignes)},
        "git": ETAT_GIT, "surveillance": SURVEILLANCE | {"dossiers": [str(d.relative_to(RACINE)).replace("\\", "/")
                                                                       for d in SURVEILLES if d.exists()]},
        "reglages": lire_reglages(), "base": etat_base(),
    }


# --------------------------------------------------------------------------- actions
def action(chemin: str, corps: dict) -> tuple[int, dict]:
    if chemin == "/api/maj":
        args = [sys.executable, "maj.py"]
        if corps.get("tout"):
            args.append("--tout")
        elif corps.get("sources"):
            noms = [n for n in corps["sources"] if isinstance(n, str) and n.replace("_", "").isalnum()]
            args += ["--sources", ",".join(noms)]
        if corps.get("sans_lourds"):
            args.append("--sans-lourds")
        libelle = "tout" if corps.get("tout") else ", ".join(corps.get("sources") or []) or "sources échues"
        def fini(code):
            if code in (0, 2) and not corps.get("sans_site"):     # maj.py a reconstruit le site après ses contrôles
                site_construit(0)
            lire_git()
        ok = TACHE.lancer(f"mise à jour ({libelle})", [args], fini)
        return (202, {"ok": True}) if ok else (409, {"ok": False, "message": "Une tâche est déjà en cours."})
    if chemin == "/api/construire":
        return (202, {"ok": True}) if construire("demande") else (409, {"ok": False, "message": "Une tâche est déjà en cours."})
    if chemin == "/api/reglages":
        r = lire_reglages() | {"auto": bool(corps.get("auto"))}
        ecrire_reglages(r)
        return 200, {"ok": True, "reglages": r}
    if chemin == "/api/base/dossier":
        SORTIES.mkdir(exist_ok=True)
        ouvrir_dossier(SORTIES)
        return 200, {"ok": True}
    if chemin in ("/api/base/construire", "/api/base/reprendre", "/api/base/excel", "/api/base/sql"):
        ok = lancer_base(chemin.rsplit("/", 1)[1])
        return (202, {"ok": True}) if ok else (409, {"ok": False, "message": "Une tâche est déjà en cours."})
    if chemin == "/api/git/verifier":
        lire_git(fetch=True)
        return 200, {"ok": True}
    if chemin == "/api/git/recuperer":
        if TACHE.en_cours:
            return 409, {"ok": False, "message": "Une tâche est en cours."}
        def fini(code):
            site_construit(code)
            lire_git()
        ok = TACHE.lancer("récupération depuis GitHub", [[GIT, "pull", "--ff-only"], *CONTROLE_ET_CONSTRUCTION], fini)
        return (202, {"ok": True}) if ok else (409, {"ok": False, "message": "Une tâche est déjà en cours."})
    if chemin == "/api/git/publier":
        lire_git()
        if not ETAT_GIT["donnees_modifiees"]:
            return 400, {"ok": False, "message": "Aucune donnée modifiée à enregistrer."}
        message = f"Mise à jour des données ({date.today().isoformat()}, poste local)"
        ok = TACHE.lancer("enregistrement et envoi des données", [
            [GIT, "pull", "--ff-only"],              # d'abord les nouveautés de GitHub : jamais d'écrasement
            [GIT, "add", "--", *PUBLIES],
            [GIT, "commit", "-m", message, "--", *PUBLIES],
            [GIT, "push"]], lambda code: lire_git())
        return (202, {"ok": True}) if ok else (409, {"ok": False, "message": "Une tâche est déjà en cours."})
    return 404, {"ok": False, "message": "Action inconnue"}


# --------------------------------------------------------------------------- serveur HTTP
class Gestionnaire(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def envoyer(self, code: int, corps: bytes, type_: str):
        self.send_response(code)
        self.send_header("Content-Type", type_)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

    def json(self, code: int, obj):
        self.envoyer(code, json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8"), "application/json; charset=utf-8")

    def hote_refuse(self) -> bool:
        """Refuse (403) une requête dont l'en-tête Host n'est pas la console elle-même : un site tiers dont le nom
        pointerait vers 127.0.0.1 (rebinding DNS) ne peut ainsi ni lire l'état ni lancer une action."""
        port = self.server.server_address[1]
        if self.headers.get("Host", "").lower() in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return False
        self.envoyer(403, "Hôte refusé".encode("utf-8"), "text/plain; charset=utf-8")
        return True

    def do_GET(self):
        if self.hote_refuse():
            return
        u = urlparse(self.path)
        if u.path == "/":
            return self.envoyer(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        if u.path == "/api/etat":
            return self.json(200, etat())
        if u.path == "/api/journal":
            depuis = int(parse_qs(u.query).get("depuis", ["0"])[0] or 0)
            return self.json(200, {"numero": TACHE.numero, "lignes": TACHE.lignes[depuis:], "total": len(TACHE.lignes)})
        if u.path == "/api/rapport":
            texte = maj.RAPPORT.read_text(encoding="utf-8") if maj.RAPPORT.exists() else ""
            return self.envoyer(200, texte.encode("utf-8"), "text/plain; charset=utf-8")
        if u.path in ("/site", "/site/"):
            f = DIST / "index.html"
            if not f.exists():
                return self.envoyer(404, "Site pas encore construit.".encode("utf-8"), "text/plain; charset=utf-8")
            return self.envoyer(200, f.read_bytes(), "text/html; charset=utf-8")
        self.envoyer(404, b"", "text/plain")

    def do_POST(self):
        if self.hote_refuse():
            return
        # en-tête maison : une page d'un autre site ne peut pas l'ajouter sans autorisation (CORS)
        if self.headers.get("X-Console") != "1":
            return self.json(403, {"ok": False, "message": "Requête refusée"})
        n = int(self.headers.get("Content-Length") or 0)
        try:
            corps = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            corps = {}
        try:
            code, rep = action(urlparse(self.path).path, corps)
        except Exception as e:
            code, rep = 500, {"ok": False, "message": str(e)}
        self.json(code, rep)


def port_libre(port: int) -> bool:
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def main():
    ap = argparse.ArgumentParser(description="Console locale de l'observatoire")
    ap.add_argument("--port", type=int, default=8770)
    ap.add_argument("--sans-navigateur", action="store_true")
    args = ap.parse_args()
    adresse = f"http://127.0.0.1:{args.port}/"
    if not port_libre(args.port):
        print(f"La console tourne déjà : {adresse}")
        if not args.sans_navigateur:
            webbrowser.open(adresse)
        return
    lire_git()
    for f in (boucle_surveillance, boucle_git, boucle_auto):
        threading.Thread(target=f, daemon=True).start()
    serveur = ThreadingHTTPServer(("127.0.0.1", args.port), Gestionnaire)
    print(f"Console de l'observatoire : {adresse}  (Ctrl+C pour arrêter)")
    if not args.sans_navigateur:
        threading.Timer(0.8, lambda: webbrowser.open(adresse)).start()
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        print("Console arrêtée.")


if __name__ == "__main__":
    main()
