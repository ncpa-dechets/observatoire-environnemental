"""
Fiches actions du PCAET de NCPA, extraites du cahier 4 (plan d'actions et dispositif de suivi, projet soumis à la
consultation du public de juin–août 2025) vers data/config/pcaet_fiches.csv.

Outil ponctuel, à relancer quand une nouvelle version du cahier 4 paraît (version approuvée…) : il ne fait pas partie
de la mise à jour mensuelle. Le PDF est téléchargé dans data/raw/pcaet/ s'il est absent.

Lecture par position des lignes de texte, pas par détection des tableaux : selon la version de PyMuPDF, `find_tables`
perd ou dédouble des fiches. Le texte est parcouru page après page, de haut en bas ; chaque fiche commence à la ligne
qui porte son code (HAB1.1…), et les intitulés du tableau (« maître d'ouvrage », « Descriptif de l'action »,
« Secteur(s) », « Indicateurs de suivi ») ouvrent chacun une section. Dans une section, une ligne est rangée sous
l'intitulé de colonne le plus proche de sa position horizontale. L'axe et l'objectif opérationnel sont les derniers
titres lus avant la fiche.

Usage : python scripts/pcaet_fiches.py [chemin du PDF]   (PyMuPDF : pip install -r scripts/requirements-dev.txt)
"""
import re
import sys
from pathlib import Path

import pandas as pd
import pymupdf

from commun import CONFIG, RAW, SEP, telecharger

URL = "https://www.normandiecabourgpaysdauge.fr/app/uploads/2025/06/PROJET_PCAET_NCPA-_Cahier-4_PLAN-DACTIONS.pdf"
VERSION = "cahier 4, projet de juin 2025"
CODE = re.compile(r"^([A-Z]{2,5}\d{1,2}\.\d{1,2})(?:\s+(.*))?$")
AXE = re.compile(r"^Axe (\d) ?: ?(.+)$")
OBJECTIF = re.compile(r"^Objectif opérationnel (\d+) ?: ?(.+)$")
PERIODE = re.compile(r"^20\d\d-20\d\d$")
PIED = 775                                     # ordonnée du pied de page (titre du cahier, numéro)
PERIODES = ("2020-2022", "2023-2025")
LIAISON = {"de", "des", "du", "la", "le", "les", "et", "en", "à", "pour", "par", "sur", "au", "aux", "dans", "avec",
           "un", "une"}
COLONNES = ["code", "axe", "axe_libelle_long", "objectif_op", "libelle", "maitre_ouvrage", "partenaires", "cout",
            "echeance", "secteurs", "cibles", "indicateurs_suivi", "impacts", "autres_benefices", "descriptif", "page",
            "version"]


def propre(s) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()


def lignes_page(page) -> list[tuple[float, float, float, str]]:
    """Lignes de texte de la page (y, x début, x fin, texte), de haut en bas puis de gauche à droite."""
    groupes = {}
    for x0, y0, x1, y1, mot, bloc, ligne, _ in page.get_text("words"):
        groupes.setdefault((bloc, ligne), []).append((x0, y0, x1, mot))
    lignes = [(min(m[1] for m in g), g[0][0], max(m[2] for m in g), propre(" ".join(m[3] for m in g)))
              for g in groupes.values()]
    return sorted((l for l in lignes if l[0] < PIED), key=lambda l: (round(l[0] / 2), l[1]))


INTITULES = re.compile(r"(maître d’ouvrage|partenaires?(?: potentiels?)?|coût prévisionnel|budget|descriptif de l’action|"
                       r"action|[ée]ch[ée]ance(?: de)?(?: mise)?(?: en)?(?: œuvre)?)", re.I)
GENRES = {"maître": "maitre_ouvrage", "partenaire": "partenaires", "coût": "cout", "budget": "cout",
          "descriptif": "descriptif", "action": "descriptif", "echéance": "echeance", "échéance": "echeance"}


def intitules(x0: float, x1: float, txt: str) -> list[tuple[float, str]]:
    """Intitulés de colonne d'une ligne d'en-tête (parfois plusieurs sur une ligne), avec leur centre approché."""
    if not re.fullmatch(rf"(?:{INTITULES.pattern}\s*)+", txt, re.I):     # rien d'autre que des intitulés
        return []
    larg = (x1 - x0) / max(len(txt), 1)
    return [(x0 + larg * (m.start() + m.end()) / 2, next(g for d, g in GENRES.items() if m.group(1).lower().startswith(d)))
            for m in INTITULES.finditer(txt)]


def genre_entete(txt: str) -> str:
    i = intitules(0, 1, txt)
    return i[0][1] if i else ""


def joindre_items(lignes: list[str]) -> list[str]:
    """Recolle les éléments coupés sur plusieurs lignes (suite en minuscule ou après un mot de liaison)."""
    items = []
    for l in lignes:
        prec = items[-1] if items else ""
        if prec and (l[:1].islower() or l[:1] in "(-" or prec.split()[-1].lower() in LIAISON
                     or prec.endswith(("’", "'"))):
            items[-1] = f"{prec} {l}"
        else:
            items.append(l)
    return items


class Fiche(dict):
    def __init__(self, code, libelle, page, axe, obj):
        super().__init__(code=code, libelle=libelle, page=page, axe=axe[0], axe_libelle_long=axe[1], objectif_op=obj,
                         version=VERSION)
        self.section, self.entetes, self.periodes, self.croix, self.morceaux = "titre", [], [], [], {}
        self.x_cible = self.x_impact = self.x_autres = 1e9

    def ajouter(self, champ, txt):
        self.morceaux.setdefault(champ, []).append(txt)

    def colonne(self, x0, x1) -> str:
        """Intitulé de colonne dont le centre est le plus proche du centre de la ligne."""
        m = (x0 + x1) / 2
        return min(self.entetes, key=lambda e: abs(e[0] - m))[1]

    def lire(self, x0, x1, txt):
        s = self.section
        if s == "titre":
            if (i := txt.find("Echéance")) > 0:               # intitulé collé à la fin du titre
                self.entetes.append((x0 + (x1 - x0) * (i + 12) / len(txt), "echeance"))
                txt = txt[:i]
            self["libelle"] += " " + txt
        elif s == "entete":
            if intitules(x0, x1, txt):
                self.entetes += intitules(x0, x1, txt)
            elif PERIODE.match(txt):
                self.periodes.append(((x0 + x1) / 2, txt))
            elif txt.lower() == "x":
                self.croix.append((x0 + x1) / 2)
            elif self.entetes:
                c = self.colonne(x0, x1)
                if not (c == "echeance" and re.fullmatch(r"(20\d\d-?|(de )?mise( en)?( œuvre)?|(en )?œuvre)", txt)):
                    self.ajouter(c, txt)
        elif s == "descriptif":
            self.ajouter("descriptif", txt)
        elif s == "secteurs":
            self.ajouter("cibles" if x0 >= self.x_cible - 5 else "secteurs", txt)
        elif s == "indicateurs":
            c = ("autres_benefices" if x0 >= self.x_autres - 5 else "impacts" if x0 >= self.x_impact - 5
                 else "indicateurs_suivi")
            self.ajouter(c, txt)

    def periodes_cochees(self) -> str:
        """Périodes cochées : la croix va à l'intitulé de période le plus proche, sinon moitié gauche ou droite."""
        if not self.croix:
            return ""
        if self.periodes:
            res = {min((abs(px - x), t) for px, t in self.periodes)[1] for x in self.croix}
        else:                                   # périodes écrites sur deux lignes : gauche ou droite de l'intitulé
            ech = next((x for x, g in self.entetes if g == "echeance"), sum(self.croix) / len(self.croix))
            res = {PERIODES[0] if x < ech else PERIODES[1] for x in self.croix}
        return " et ".join(sorted(res))

    def finir(self) -> dict:
        m = self.morceaux
        cases = lambda champ: [propre(x) for x in re.findall(r"☒([^☐☒]+)", " ".join(m.get(champ, [])))]
        f = dict(self)
        f["libelle"] = propre(f["libelle"])
        for champ in ("maitre_ouvrage", "partenaires", "cout", "cibles", "autres_benefices", "descriptif"):
            v = " ".join(m.get(champ, []))
            v = re.sub(r"\b20\d\d-\s+20\d\d-\s+20\d\d\s+20\d\d\b", " ", v)   # périodes coupées sur deux lignes
            f[champ] = propre(re.sub(r"(•\s*)+$|^(•\s*)+", "", propre(v)) if champ != "descriptif" else v)
            if champ == "maitre_ouvrage":
                f[champ] = propre(re.sub(r"(\s*•)+\s*", ", ", f[champ]))
        f["echeance"] = self.periodes_cochees() or propre(" ".join(m.get("echeance", [])))
        f["secteurs"] = " | ".join(cases("secteurs"))
        f["impacts"] = " | ".join(cases("impacts"))
        f["indicateurs_suivi"] = " | ".join(joindre_items(m.get("indicateurs_suivi", [])))
        return f


def main():
    pdf = Path(sys.argv[1]) if len(sys.argv) > 1 else RAW / "pcaet" / "cahier4_plan_actions_2025.pdf"
    if not pdf.exists():
        telecharger(URL, pdf)
    fiches, axe, obj, f = [], ("", ""), "", None
    for n, page in enumerate(pymupdf.open(pdf), 1):
        lignes = lignes_page(page)
        titres_seuls, lues = {}, set()
        for y, x0, x1, txt in lignes:                           # code seul : titre sur 1 à 3 lignes centrées à côté
            if (m := CODE.match(txt)) and x0 < 90 and not m.group(2):
                voisins = [l for l in lignes if abs(l[0] - y) < 14 and x1 < l[1] < 300]
                titres_seuls[(y, x0)] = " ".join(l[3] for l in voisins)
                lues |= {(l[0], l[1]) for l in voisins}
        for y, x0, x1, txt in lignes:
            if (y, x0) in lues:
                continue
            meme_rang = [l for l in lignes if abs(l[0] - y) < 4]
            if (m := AXE.match(txt) or OBJECTIF.match(txt)) and x0 < 120:
                suite, bas = [], y                                    # titre sur plusieurs lignes
                for l in lignes:
                    if bas < l[0] < bas + 15 and l[1] < 120 and not (CODE.match(l[3]) or OBJECTIF.match(l[3])):
                        suite.append(l)
                        bas = l[0]
                lues |= {(l[0], l[1]) for l in suite}
                titre = propre(" ".join([m.group(2)] + [l[3] for l in suite]))
                if m.re is AXE:
                    axe = (m.group(1), titre)
                else:
                    obj = titre
                f = None
            elif (m := CODE.match(txt)) and x0 < 90:
                f = Fiche(m.group(1), m.group(2) or titres_seuls[(y, x0)], n, axe, obj)
                fiches.append(f)
                if (i := txt.find(" Echéance")) > 0:          # intitulé collé au titre sur la ligne du code
                    f.entetes.append((x0 + (x1 - x0) * (i + 13) / len(txt), "echeance"))
                    f["libelle"] = f["libelle"][:f["libelle"].find(" Echéance")]
            elif f is None:
                continue
            elif genre_entete(txt) and f.section == "titre":
                f.section = "entete"
                f.lire(x0, x1, txt)
            elif txt == "Descriptif de l’action" and f.section == "entete" and (f.morceaux or f.croix):
                f.section = "descriptif"                         # sinon : colonne « Descriptif » de l'en-tête
            elif txt.startswith("Secteur(s)"):
                f.section = "secteurs"
                f.x_cible = next((l[1] for l in meme_rang if l[3].startswith("Cible")), 1e9)
            elif txt == "Indicateurs de suivi":
                f.section = "indicateurs"
                f.x_impact = next((l[1] for l in meme_rang if l[3].startswith("Impact")), 1e9)
                f.x_autres = next((l[1] for l in meme_rang if l[3].startswith("Autres")), 1e9)
            elif txt.startswith(("Cible(s)", "Impact climat", "Autres bénéfices")) and f.section != "descriptif":
                continue
            else:
                f.lire(x0, x1, txt)
    df = pd.DataFrame([f.finir() for f in fiches]).reindex(columns=COLONNES).fillna("").astype(str)
    doubles = df[df.code.duplicated(keep=False)]
    for code, g in doubles.groupby("code"):                  # fiche imprimée deux fois (ADAP1.4 en 2025)
        if len(g.drop(columns=["page"]).drop_duplicates()) > 1:
            print(f"{code} : exemplaires différents p. {', '.join(g.page)} (premier gardé)")
            for c in COLONNES:
                if g[c].nunique() > 1 and c != "page":
                    print(f"  {c} : {' / '.join(v[:80] for v in g[c])}")
    df = df.drop_duplicates("code")
    for c in df.columns:
        df[c] = df[c].str.replace(SEP, ",", regex=False)       # le séparateur ne doit pas apparaître dans un champ
    df.to_csv(CONFIG / "pcaet_fiches.csv", sep=SEP, index=False, encoding="utf-8", lineterminator="\r\n")
    print(f"{len(df)} fiches, {df.axe.nunique()} axes, {df.objectif_op.nunique()} objectifs opérationnels")
    print(f"champs vides : { {c: int((df[c] == '').sum()) for c in COLONNES if (df[c] == '').any()} }")


if __name__ == "__main__":
    main()
