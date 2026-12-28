"""
Page « L'essentiel » : des phrases relues par le responsable, des chiffres calculés, un contrôle de validité.

Les phrases sont dans data/config/messages_elus.csv ; leurs repères ({production}, {annee}…) sont remplacés ici par les
chiffres de NCPA. Chaque message a une condition : si une nouvelle donnée contredit la phrase, le message est retiré de
la page et signalé « à relire », sans bloquer la mise à jour des données ni du site.

Changer une phrase : modifier le fichier. Ajouter un message : une ligne, et une fonction dans MESSAGES.
Conception : docs/superpowers/specs/2026-12-28-page-essentiel-elus-design.md

Usage : python scripts/essentiel.py      (relit les phrases avec les chiffres du jour, et celles à reprendre)
"""
from datetime import date
import re
import sys

import pandas as pd

from commun import CONFIG, PROCESSED, SIREN_NCPA, definitions, lire_csv

COLONNES = ["ordre", "id", "titre", "chiffre", "texte", "question", "note", "publie"]
OBLIGATOIRES = ["titre", "chiffre", "texte", "question"]
REPERE = re.compile(r"\{([^{}]*)\}")
ETATS = {"retard": "Objectif en retard", "ok": "Sur la trajectoire", "surveiller": "À surveiller"}


class Absente(Exception):
    """Une série nécessaire au message n'a pas de valeur pour NCPA."""


def nombre(v: float) -> str:
    """Nombre en français : entier à partir de 20, sinon une décimale (18,8 ; 14 ; 197)."""
    texte = f"{v:.1f}" if abs(v) < 20 else f"{v:,.0f}"
    return texte.removesuffix(".0").replace(",", "\u202f").replace(".", ",").replace("-", "−")


def pourcent(v: float) -> str:
    """Pourcentage : une décimale sous 10, sinon entier (−8,6 ; −15 ; 83)."""
    return nombre(v) if abs(v) < 10 else f"{v:.0f}".replace("-", "−")


def trajectoire(serie: dict[int, float], cibles: list[tuple[int, int, float]]) -> dict:
    """Situation face au premier objectif, sur une droite partant de l'année de référence.

    Même règle que trajectoire() dans src/js/08-pcaet.js : l'objectif, en %, s'applique à la valeur actuelle de l'année de
    référence. Un test compare les deux.
    """
    reference, cible, evolution = min(cibles, key=lambda c: c[1])
    if reference not in serie:
        raise Absente(f"pas de valeur en {reference}")
    depart, annee = serie[reference], max(serie)
    attendue = evolution * min(1, (annee - reference) / (cible - reference))
    return {"annee": annee, "valeur": serie[annee], "reference": depart, "annee_reference": reference,
            "annee_cible": cible, "attendu": depart * (1 + attendue / 100), "evolution_attendue": attendue,
            "evolution": (serie[annee] / depart - 1) * 100}


class Donnees:
    """Valeurs de NCPA et objectifs du PCAET, lus une fois pour tous les messages."""

    def __init__(self, d: pd.DataFrame, defs: pd.DataFrame, cibles: pd.DataFrame, annee: int):
        ncpa = d[(d.code_insee == SIREN_NCPA) & (d.valeur != "")]
        self.series: dict[str, dict[int, float]] = {}
        for r in ncpa.itertuples():
            self.series.setdefault(r.indicateur, {})[int(r.annee)] = float(r.valeur)
        self.defs, self.cibles, self.annee = defs, cibles, annee

    def serie(self, ind: str) -> dict[int, float]:
        if not self.series.get(ind):
            raise Absente(f"aucune valeur pour {ind}")
        return dict(sorted(self.series[ind].items()))

    def valeur(self, ind: str, annee: int | None = None) -> float:
        s = self.serie(ind)
        annee = max(s) if annee is None else annee
        if annee not in s:
            raise Absente(f"pas de valeur de {ind} en {annee}")
        return s[annee]

    def trajectoire(self, ind: str) -> dict:
        c = self.cibles[self.cibles.indicateur == ind]
        if c.empty:
            raise Absente(f"pas d'objectif pour {ind}")
        return trajectoire(self.serie(ind), [(int(x.annee_ref), int(x.annee), float(x.evolution)) for x in c.itertuples()])

    def enfants(self, ind: str) -> list[str]:
        return list(self.defs.index[self.defs.parent == ind])


# ---------- mesures et condition de chaque message ----------
# Chaque fonction rend : repères de la phrase, conditions [(vraie ?, motif si elle est fausse)], état, repères du graphique.
# Les motifs s'affichent dans la console de Windows : pas de signe moins typographique ni d'espace fine.

def renouvelable(x: Donnees):
    t = x.trajectoire("prod_enr_orecan_mwh")
    return ({"production": nombre(t["valeur"] / 1000), "attendu": nombre(t["attendu"] / 1000), "annee": t["annee"],
             "annee_cible": t["annee_cible"]},
            [(t["valeur"] > t["reference"], f"la production ne dépasse plus celle de {t['annee_reference']}"),
             (t["valeur"] < t["attendu"] / 2, "la production atteint la moitié du niveau attendu, le retard se réduit")],
            "retard", [])


def ges(x: Donnees):
    ind = "ges_orecan_teqco2"
    t = x.trajectoire(ind)
    secteurs = [x.series[e][t["annee"]] for e in x.enfants(ind) if t["annee"] in x.series.get(e, {})]
    industrie = x.valeur("ges_orecan_industrie", t["annee"])
    return ({"evolution": pourcent(t["evolution"]), "evolution_attendue": pourcent(t["evolution_attendue"]),
             "annee": t["annee"], "annee_reference": t["annee_reference"],
             "part_industrie": pourcent(industrie / t["valeur"] * 100),
             "part_procedes": pourcent(x.valeur("ges_orecan_procedes", t["annee"]) / t["valeur"] * 100)},
            [(t["valeur"] < t["reference"], f"les émissions ne sont plus sous leur niveau de {t['annee_reference']}"),
             (t["valeur"] > t["attendu"], "les émissions sont passées sous le repère"),
             (t["valeur"] <= t["attendu"] * 1.1, "l'écart au repère dépasse 10 %"),
             (industrie >= max(secteurs, default=industrie), "l'industrie n'est plus le premier secteur")],
            "retard", [])


def energie(x: Donnees):
    t = x.trajectoire("conso_energie_orecan_mwh")
    petrole = x.valeur("conso_petrole_mwh", t["annee"]) / t["valeur"] * 100
    return ({"evolution": pourcent(t["evolution"]), "evolution_attendue": pourcent(t["evolution_attendue"]),
             "annee": t["annee"], "annee_reference": t["annee_reference"], "annee_cible": t["annee_cible"],
             "part_petrole": pourcent(petrole)},
            [(t["valeur"] <= t["attendu"], f"la consommation dépasse le repère ({t['valeur'] / 1000:.0f} GWh pour "
                                           f"{t['attendu'] / 1000:.0f})"),
             (petrole > 50, "le pétrole fait moitié ou moins de la consommation")],
            "ok", [])


def sols(x: Donnees):
    s = x.serie("conso_enaf_ha")
    avant, depuis = [v for a, v in s.items() if 2011 <= a <= 2020], [v for a, v in s.items() if a >= 2021]
    if len(avant) != 10 or not depuis:
        raise Absente("série de consommation d'espaces incomplète")
    m0, m1, annee = sum(avant) / 10, sum(depuis) / len(depuis), max(s)
    return ({"moyenne_recente": nombre(m1), "moyenne_avant": f"{m0:.1f}".replace(".", ","), "repere": nombre(m0 / 2),
             "annee": annee, "derniere": nombre(s[annee])},
            [(m1 < m0, "la moyenne depuis 2021 ne baisse plus"),
             (m1 > m0 / 2, "la moyenne depuis 2021 atteint le rythme visé")],
            "surveiller", [{"v": round(m0, 2), "l": "Moyenne 2011-2020"}, {"v": round(m0 / 2, 2), "l": "Repère (la moitié)"}])


def eau(x: Donnees):
    s = x.serie("jours_secheresse_alerte")
    # l'année en cours ne compte qu'une fois touchée : un mois de janvier sans arrêté n'est pas une année calme
    s = {a: v for a, v in s.items() if a != x.annee or v > 0}
    dix = dict(list(s.items())[-10:])
    touchees = [a for a, v in dix.items() if v > 0]
    if len(dix) < 10:
        raise Absente("moins de dix années de restrictions d'eau")
    recente = max(touchees, default=max(dix))
    return ({"annees_touchees": len(touchees), "debut": min(dix), "fin": max(dix), "annee_recente": recente,
             "jours": nombre(dix[recente])},
            [(len(touchees) >= 4, f"{len(touchees)} années sur 10 avec des restrictions, au lieu de 4 au moins")],
            "surveiller", [])


def deplacements(x: Donnees):
    voiture, place = x.valeur("part_navettes_voiture"), x.serie("part_travail_commune")
    avant, annee = min(place), max(place)
    return ({"part_voiture": pourcent(voiture), "annee": max(x.serie("part_navettes_voiture")),
             "part_sur_place": pourcent(place[annee]), "part_sur_place_avant": pourcent(place[avant]), "annee_avant": avant},
            [(voiture >= 75, "la voiture sert à moins de 75 % des actifs"),
             (place[annee] < place[avant], f"la part travaillant sur place ne baisse plus depuis {avant}")],
            "surveiller", [])


def mer(x: Donnees):
    v = x.valeur("part_eaip_sm")
    return ({"part_mer": pourcent(v)}, [(25 <= v < 100 / 3, "la part exposée n'est plus entre un quart et un tiers")],
            "surveiller", [])


# id → (indicateur ouvert par « Voir le détail et la source », fonction)
MESSAGES = {
    "renouvelable": ("prod_enr_orecan_mwh", renouvelable),
    "ges": ("ges_orecan_teqco2", ges),
    "energie": ("conso_energie_orecan_mwh", energie),
    "sols": ("conso_enaf_ha", sols),
    "eau": ("jours_secheresse_alerte", eau),
    "deplacements": ("part_navettes_voiture", deplacements),
    "mer": ("part_eaip_sm", mer),
}


def controle_fichier(phrases: pd.DataFrame, defs: pd.DataFrame) -> list[str]:
    """Erreurs du fichier des phrases, hors repères (vérifiés avec les mesures)."""
    if list(phrases.columns) != COLONNES:
        return [f"messages élus : colonnes attendues {COLONNES}"]
    erreurs = [f"message élus « {i} » en double" for i in sorted(set(phrases.id[phrases.id.duplicated()]))]
    for m in phrases.itertuples():
        if m.id not in MESSAGES:
            erreurs.append(f"message élus « {m.id} » inconnu de essentiel.py")
        elif MESSAGES[m.id][0] not in defs.index:
            erreurs.append(f"message élus « {m.id} » : indicateur {MESSAGES[m.id][0]} non déclaré")
        if not str(m.ordre).isdigit():
            erreurs.append(f"message élus « {m.id} » : ordre « {m.ordre} » invalide")
        if m.publie not in ("oui", "non"):
            erreurs.append(f"message élus « {m.id} » : publie vaut « {m.publie} » au lieu de oui ou non")
        erreurs += [f"message élus « {m.id} » : {c} vide" for c in OBLIGATOIRES if not getattr(m, c).strip()]
    return erreurs


def messages(d: pd.DataFrame, defs: pd.DataFrame, cibles: pd.DataFrame, phrases: pd.DataFrame,
             annee: int | None = None) -> tuple[list[dict], list[str], list[str]]:
    """Messages à afficher, alertes (phrases à relire) et erreurs (fichier mal rempli)."""
    erreurs = controle_fichier(phrases, defs)
    if erreurs:
        return [], [], erreurs
    x = Donnees(d, defs, cibles, annee or date.today().year)
    affiches, alertes = [], []
    for m in sorted(phrases.itertuples(), key=lambda m: int(m.ordre)):
        ind, mesurer = MESSAGES[m.id]
        try:
            reperes, conditions, etat, refs = mesurer(x)
        except Absente as e:
            if m.publie == "oui":
                alertes.append(f"message élus « {m.id} » à relire : {e}")
            continue
        textes = {c: getattr(m, c) for c in [*OBLIGATOIRES, "note"]}
        inconnus = sorted({r for t in textes.values() for r in REPERE.findall(t)} - set(reperes))
        if inconnus or any(re.search(r"[{}]", REPERE.sub("", t)) for t in textes.values()):
            erreurs.append(f"message élus « {m.id} » : repères inconnus ou mal écrits {inconnus}, "
                           f"possibles : {sorted(reperes)}")
            continue
        if m.publie == "non":
            continue
        motifs = [motif for vraie, motif in conditions if not vraie]
        if motifs:
            alertes.append(f"message élus « {m.id} » à relire : {', '.join(motifs)}")
            continue
        affiches.append({"id": m.id, "etat": etat, "ind": ind, "refs": refs,
                         **{c: REPERE.sub(lambda r: str(reperes[r[1]]), t) for c, t in textes.items()}})
    return affiches, alertes, erreurs


def charger(d: pd.DataFrame | None = None, annee: int | None = None) -> tuple[list[dict], list[str], list[str]]:
    """Les messages d'après les fichiers du projet (`d` : valeurs déjà lues)."""
    d = lire_csv(PROCESSED / "indicateurs.csv") if d is None else d
    return messages(d, definitions(), lire_csv(CONFIG / "pcaet_cibles.csv"), lire_csv(CONFIG / "messages_elus.csv"), annee)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    affiches, alertes, erreurs = charger()
    print("## Page « L'essentiel »\n")
    for m in affiches:
        print(f"- **{m['titre']}** ({ETATS[m['etat']]}) : {m['chiffre']} {m['texte']}")
    if alertes or erreurs:
        print("\n**À reprendre dans data/config/messages_elus.csv :**\n")
        print("\n".join(f"- {a}" for a in erreurs + alertes))
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
