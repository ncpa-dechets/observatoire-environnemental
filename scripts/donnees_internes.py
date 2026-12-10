"""
Données internes de NCPA : le classeur de suivi du PCAET que les chargés de mission remplissent à plusieurs.

Le classeur est généré à partir de la configuration (actions du cahier 4, indicateurs de source `ncpa_interne` de
indicateurs_def.csv). Deux feuilles de saisie :
- « Avancement » : une ligne par action (97), son état, un commentaire ;
- « Chiffres » : une ligne par indicateur interne et par année (une ligne vide pour l'année de la campagne).
Le responsable de l'observatoire met « oui » dans la colonne « Validé » ; seules ces lignes sont importées par
scripts/34_donnees_internes.py, qui lit le classeur redéposé dans data/sources/internes/ (non versionné).

La colonne « Renseigné par » sert au valideur à savoir qui relancer : elle n'est jamais exportée.

Usage : python scripts/donnees_internes.py generer [--annee 2025]
        → sorties/donnees_internes_<AAAA-MM-JJ>.xlsx
"""
import argparse
from datetime import date, datetime
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from commun import CONFIG, PROCESSED, SORTIES, communes, definitions, lire_csv

GABARIT = "1"
SOURCE = "ncpa_interne"
AVANCEMENTS = ["Pas commencée", "En cours", "Réalisée", "Abandonnée", "Reportée"]
OUI_NON = ["oui", "non"]
COMMUNE_NCPA = "NCPA (tout le territoire)"
FEUILLES = {"mode": "Mode d'emploi", "av": "Avancement", "ch": "Chiffres", "listes": "Listes", "meta": "Méta"}
COLS_AVANCEMENT = ["Code", "Axe", "Action", "Porteur (cahier 4)", "Service", "Avancement", "Commentaire",
                   "Mis à jour le", "Renseigné par", "Validé", "Remarque du valideur"]
COLS_CHIFFRES = ["Code action", "Indicateur", "Unité", "Identifiant", "Service", "Année", "Commune", "Valeur",
                 "Estimation ?", "Source ou fichier d'origine", "Renseigné par", "Validé", "Remarque du valideur"]
GENERES_AV = COLS_AVANCEMENT[:4]
GENERES_CH = COLS_CHIFFRES[:4]
VALIDEUR = ["Validé", "Remarque du valideur"]
AVANCEMENT_CSV = PROCESSED / "avancement_actions.csv"
COLS_AVANCEMENT_CSV = ["code", "avancement", "commentaire", "mis_a_jour", "service", "date_validation"]
PREMIERE_ANNEE = 2005
LIGNES_MAX = 2000           # étendue des listes déroulantes : les lignes ajoutées par les chargés de mission en profitent

GRIS = PatternFill("solid", fgColor="EEEEEE")
JAUNE = PatternFill("solid", fgColor="FFF2CC")
LARGEURS = {"Code": 9, "Axe": 22, "Action": 46, "Porteur (cahier 4)": 28, "Service": 18, "Avancement": 15,
            "Commentaire": 50, "Mis à jour le": 13, "Renseigné par": 16, "Validé": 9, "Remarque du valideur": 30,
            "Code action": 11, "Indicateur": 52, "Unité": 7, "Identifiant": 30, "Année": 8, "Commune": 26,
            "Valeur": 12, "Estimation ?": 11, "Source ou fichier d'origine": 34}

MODE_EMPLOI = [
    "Classeur de suivi du PCAET de Normandie Cabourg Pays d'Auge",
    "",
    "À quoi sert ce classeur ?",
    "Il rassemble ce que seuls les services de NCPA savent : où en sont les actions du plan climat, et les chiffres "
    "de suivi prévus par les fiches actions (tonnages, nombres d'aides, de participants…). Après validation, ces "
    "informations sont publiées dans l'observatoire environnemental.",
    "",
    "Comment le remplir ?",
    "1. Filtrez la colonne « Service » (ou « Code », « Code action ») pour ne voir que vos lignes.",
    "2. Remplissez les cellules blanches. Ne modifiez pas les cellules grises : elles viennent du plan climat.",
    "3. Feuille « Avancement » : choisissez l'état de l'action dans la liste et dites en une ou deux phrases ce qui a "
    "été fait ou ce qui bloque. Indiquez la date et votre nom (votre nom n'est jamais publié).",
    "4. Feuille « Chiffres » : une ligne par indicateur et par année. Pour une autre année, ou pour une commune "
    "quand la liste le propose, copiez la ligne entière et changez l'année ou la commune.",
    "5. Une valeur estimée plutôt que comptée ? Mettez « oui » dans « Estimation ? ». Indiquez d'où vient le "
    "chiffre (tableau de bord, rapport annuel, facture…).",
    "6. Les colonnes jaunes « Validé » et « Remarque du valideur » sont réservées au responsable de l'observatoire.",
    "",
    "Questions : le responsable de l'observatoire environnemental.",
]


def lignes_actions() -> pd.DataFrame:
    """Colonnes générées de la feuille « Avancement » : les 97 actions, dans l'ordre du cahier 4."""
    a = lire_csv(CONFIG / "pcaet_actions.csv")
    porteurs = lire_csv(CONFIG / "pcaet_fiches.csv").set_index("code").maitre_ouvrage
    return pd.DataFrame({"Code": a.code, "Axe": a.axe_libelle, "Action": a.libelle,
                         "Porteur (cahier 4)": a.code.map(porteurs).fillna("")})


def indicateurs_internes() -> pd.DataFrame:
    """Indicateurs de source `ncpa_interne`, dans l'ordre de indicateurs_def.csv."""
    d = definitions()
    return d.loc[d.code_source == SOURCE, ["libelle", "unite", "id_action_pcaet", "agregation"]]


def _entete(ws, colonnes: list[str], generes: list[str], gele: str):
    for j, c in enumerate(colonnes, start=1):
        cell = ws.cell(row=1, column=j, value=c)
        cell.font = Font(bold=True)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        cell.fill = GRIS if c in generes else JAUNE if c in VALIDEUR else PatternFill()
        ws.column_dimensions[get_column_letter(j)].width = LARGEURS.get(c, 14)
    ws.freeze_panes = gele
    ws.auto_filter.ref = f"A1:{get_column_letter(len(colonnes))}1"


def _ligne(ws, i: int, colonnes: list[str], valeurs: dict, generes: list[str]):
    for j, c in enumerate(colonnes, start=1):
        cell = ws.cell(row=i, column=j, value=valeurs.get(c))
        cell.alignment = Alignment(wrap_text=c in ("Action", "Indicateur", "Commentaire", "Axe",
                                                   "Porteur (cahier 4)", "Remarque du valideur"), vertical="top")
        if c in generes:
            cell.fill = GRIS
        elif c in VALIDEUR:
            cell.fill = JAUNE
        if c == "Mis à jour le":
            cell.number_format = "DD/MM/YYYY"


def _colonne(colonnes: list[str], nom: str) -> str:
    return get_column_letter(colonnes.index(nom) + 1)


def _liste(ws, colonnes: list[str], nom: str, formule: str, libre: bool = False) -> DataValidation:
    dv = DataValidation(type="list", formula1=formule, allow_blank=True, showErrorMessage=not libre)
    dv.add(f"{_colonne(colonnes, nom)}2:{_colonne(colonnes, nom)}{LIGNES_MAX}")
    ws.add_data_validation(dv)
    return dv


def _listes(wb, noms_communes: list[str]) -> dict[str, str]:
    """Feuille masquée des listes déroulantes ; renvoie les formules par liste."""
    ws = wb.create_sheet(FEUILLES["listes"])
    colonnes = {"A": ("Avancement", AVANCEMENTS), "B": ("Oui / non", OUI_NON),
                "C": ("Services (à compléter)", []), "D": ("Communes", [COMMUNE_NCPA] + noms_communes)}
    for col, (titre, valeurs) in colonnes.items():
        ws[f"{col}1"] = titre
        for i, v in enumerate(valeurs, start=2):
            ws[f"{col}{i}"] = v
    ws.sheet_state = "hidden"
    q = f"'{FEUILLES['listes']}'"
    return {"avancement": f"{q}!$A$2:$A${1 + len(AVANCEMENTS)}", "oui_non": f"{q}!$B$2:$B$3",
            "service": f"{q}!$C$2:$C$60", "communes": f"{q}!$D$2:$D${2 + len(noms_communes)}",
            "territoire": f'"{COMMUNE_NCPA}"'}       # liste d'un seul choix, écrite dans la règle


def generer(destination: Path, annee: int) -> Path:
    """Écrit le classeur de la campagne `annee` (année des chiffres demandés) et renvoie son chemin."""
    wb = Workbook()
    mode = wb.active
    mode.title = FEUILLES["mode"]
    mode.column_dimensions["A"].width = 110
    for i, t in enumerate(MODE_EMPLOI, start=1):
        c = mode.cell(row=i, column=1, value=t)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        if i == 1 or t.endswith("?"):
            c.font = Font(bold=True, size=13 if i == 1 else 11)

    av = wb.create_sheet(FEUILLES["av"])
    ch = wb.create_sheet(FEUILLES["ch"])
    noms = sorted(communes().iloc[:, 1])
    f = _listes(wb, noms)

    _entete(av, COLS_AVANCEMENT, GENERES_AV, "B2")
    for i, r in enumerate(lignes_actions().to_dict("records"), start=2):
        _ligne(av, i, COLS_AVANCEMENT, r, GENERES_AV)
    _liste(av, COLS_AVANCEMENT, "Service", f["service"], libre=True)
    _liste(av, COLS_AVANCEMENT, "Avancement", f["avancement"])
    _liste(av, COLS_AVANCEMENT, "Validé", f["oui_non"])
    date_ok = DataValidation(type="date", operator="greaterThan", formula1="DATE(2019,1,1)", allow_blank=True,
                             errorStyle="warning", error="Une date (jj/mm/aaaa)")
    date_ok.add(f"{_colonne(COLS_AVANCEMENT, 'Mis à jour le')}2:{_colonne(COLS_AVANCEMENT, 'Mis à jour le')}{LIGNES_MAX}")
    av.add_data_validation(date_ok)

    _entete(ch, COLS_CHIFFRES, GENERES_CH, "E2")
    commune_tout = DataValidation(type="list", formula1=f["communes"], allow_blank=True)
    commune_ncpa = DataValidation(type="list", formula1=f["territoire"], allow_blank=True)
    col_commune = _colonne(COLS_CHIFFRES, "Commune")
    defs = indicateurs_internes()
    for i, (ind, d) in enumerate(defs.iterrows(), start=2):
        _ligne(ch, i, COLS_CHIFFRES, {"Code action": d.id_action_pcaet, "Indicateur": d.libelle, "Unité": d.unite,
                                      "Identifiant": ind, "Année": annee, "Commune": COMMUNE_NCPA}, GENERES_CH)
        (commune_tout if d.agregation == "somme" else commune_ncpa).add(f"{col_commune}{i}")
    ch.add_data_validation(commune_tout)
    ch.add_data_validation(commune_ncpa)
    _liste(ch, COLS_CHIFFRES, "Service", f["service"], libre=True)
    _liste(ch, COLS_CHIFFRES, "Estimation ?", f["oui_non"])
    _liste(ch, COLS_CHIFFRES, "Validé", f["oui_non"])
    for nom, dv in (("Année", DataValidation(type="whole", operator="between", formula1=str(PREMIERE_ANNEE),
                                             formula2=str(date.today().year), allow_blank=True,
                                             error=f"Une année entre {PREMIERE_ANNEE} et {date.today().year}")),
                    ("Valeur", DataValidation(type="decimal", operator="greaterThanOrEqual", formula1="0",
                                              allow_blank=True, errorStyle="warning",
                                              error="Un nombre, sans unité (l'unité est dans la colonne C)"))):
        dv.add(f"{_colonne(COLS_CHIFFRES, nom)}2:{_colonne(COLS_CHIFFRES, nom)}{LIGNES_MAX}")
        ch.add_data_validation(dv)

    meta = wb.create_sheet(FEUILLES["meta"])
    for cle, v in (("gabarit", GABARIT), ("genere_le", datetime.now().isoformat(timespec="seconds")),
                   ("annee_campagne", annee), ("identifiants", "|".join(defs.index))):
        meta.append([cle, v])
    meta.sheet_state = "hidden"

    destination.parent.mkdir(parents=True, exist_ok=True)
    wb.save(destination)
    return destination


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Classeur de suivi des données internes de NCPA")
    sous = ap.add_subparsers(dest="commande", required=True)
    g = sous.add_parser("generer", help="écrit un classeur vierge pour une campagne")
    g.add_argument("--annee", type=int, default=date.today().year - 1, help="année des chiffres demandés")
    args = ap.parse_args(argv)
    f = generer(SORTIES / f"donnees_internes_{date.today().isoformat()}.xlsx", args.annee)
    print(f"Classeur écrit : {f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
