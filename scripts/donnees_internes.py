"""
Données internes de NCPA : le classeur de suivi du PCAET que les chargés de mission remplissent à plusieurs.

Le classeur est généré à partir de la configuration (actions du cahier 4, indicateurs de source `ncpa_interne` de
indicateurs_def.csv). Deux feuilles de saisie :
- « Avancement » : une ligne par action (97), son état, un commentaire ;
- « Chiffres » : une ligne par indicateur interne et par année (une ligne vide pour l'année de la campagne).
Le responsable de l'observatoire met « oui » dans la colonne « Validé » ; seules ces lignes sont importées par
scripts/34_donnees_internes.py, qui lit le classeur redéposé dans data/sources/internes/ (non versionné).
D'une campagne à l'autre, une ligne validée est recopiée avec « reconduit » : elle reste publiée tant qu'elle est
identique à la version publiée ; modifiée, elle attend un nouveau « oui ».

La colonne « Renseigné par » sert au valideur à savoir qui relancer : elle n'est jamais exportée.

Usage : python scripts/donnees_internes.py generer [--annee 2025]
        → sorties/donnees_internes_<AAAA-MM-JJ>.xlsx
"""
import argparse
from datetime import date, datetime
from pathlib import Path
import re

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
RECONDUIT = "reconduit"     # validée lors d'une campagne précédente : écrit par generer(), jamais à la main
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
    "6. Les colonnes jaunes « Validé » et « Remarque du valideur » sont réservées au responsable de l'observatoire. "
    "« reconduit » signale une ligne déjà publiée : si vous la modifiez, elle sera relue avant publication.",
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
    return d.loc[d.code_source == SOURCE, ["libelle", "unite", "id_action_pcaet", "agregation", "decimales"]]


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
                "C": ("Services (à compléter)", []), "D": ("Communes", [COMMUNE_NCPA] + noms_communes),
                "E": ("Validé", OUI_NON + [RECONDUIT])}
    for col, (titre, valeurs) in colonnes.items():
        ws[f"{col}1"] = titre
        for i, v in enumerate(valeurs, start=2):
            ws[f"{col}{i}"] = v
    ws.sheet_state = "hidden"
    q = f"'{FEUILLES['listes']}'"
    return {"avancement": f"{q}!$A$2:$A${1 + len(AVANCEMENTS)}", "oui_non": f"{q}!$B$2:$B$3",
            "valide": f"{q}!$E$2:$E$4",
            "service": f"{q}!$C$2:$C$60", "communes": f"{q}!$D$2:$D${2 + len(noms_communes)}",
            "territoire": f'"{COMMUNE_NCPA}"'}       # liste d'un seul choix, écrite dans la règle


def _reconduire(x: dict) -> dict:
    """Ligne recopiée d'une campagne à l'autre : son « oui » valait pour l'ancienne version, il devient « reconduit »."""
    v = x.get("Validé")
    return x | {"Validé": RECONDUIT} if isinstance(v, str) and v.strip().lower() == "oui" else x


def _lignes_chiffres(defs: pd.DataFrame, annee: int, chiffres: pd.DataFrame | None) -> list[dict]:
    """Lignes de « Chiffres » : pour chaque indicateur, les lignes déjà saisies (valeur renseignée), puis une ligne
    vide pour l'année de la campagne si elle n'y est pas ; les saisies d'indicateurs inconnus à la fin."""
    saisies = [] if chiffres is None else [
        _reconduire({c: (None if isinstance(v, float) and v != v else v) for c, v in x.items()})
        for x in chiffres.to_dict("records") if x.get("Valeur") is not None and x.get("Valeur") == x.get("Valeur")]
    par_id = {}
    for x in saisies:
        par_id.setdefault(x.get("Identifiant"), []).append(x)
    ordre = lambda x: (x.get("Année") or 0, x.get("Commune") not in (None, COMMUNE_NCPA), str(x.get("Commune")))
    lignes = []
    for ind, d in defs.iterrows():
        genere = {"Code action": d.id_action_pcaet, "Indicateur": d.libelle, "Unité": d.unite, "Identifiant": ind}
        deja = sorted(par_id.pop(ind, []), key=ordre)
        lignes += [x | genere for x in deja]
        if not any(x.get("Année") == annee and x.get("Commune") in (None, COMMUNE_NCPA) for x in deja):
            lignes.append(genere | {"Année": annee, "Commune": COMMUNE_NCPA})
    return lignes + [x for reste in par_id.values() for x in reste]


def generer(destination: Path, annee: int, avancement: pd.DataFrame | None = None,
            chiffres: pd.DataFrame | None = None) -> Path:
    """Écrit le classeur de la campagne `annee` (année des chiffres demandés) et renvoie son chemin.

    `avancement` et `chiffres` : lignes déjà saisies (colonnes des feuilles, comme les rend lire_classeur ou
    etat_publie), recopiées dans le nouveau classeur, « oui » devenant « reconduit »."""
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
    reprises = {} if avancement is None else {
        x["Code"]: _reconduire({c: v for c, v in x.items() if c not in GENERES_AV and v is not None and v == v})
        for x in avancement.to_dict("records")}
    for i, r in enumerate(lignes_actions().to_dict("records"), start=2):
        _ligne(av, i, COLS_AVANCEMENT, reprises.get(r["Code"], {}) | r, GENERES_AV)
    _liste(av, COLS_AVANCEMENT, "Service", f["service"], libre=True)
    _liste(av, COLS_AVANCEMENT, "Avancement", f["avancement"])
    _liste(av, COLS_AVANCEMENT, "Validé", f["valide"])
    date_ok = DataValidation(type="date", operator="greaterThan", formula1="DATE(2019,1,1)", allow_blank=True,
                             errorStyle="warning", error="Une date (jj/mm/aaaa)")
    date_ok.add(f"{_colonne(COLS_AVANCEMENT, 'Mis à jour le')}2:{_colonne(COLS_AVANCEMENT, 'Mis à jour le')}{LIGNES_MAX}")
    av.add_data_validation(date_ok)

    _entete(ch, COLS_CHIFFRES, GENERES_CH, "E2")
    commune_tout = DataValidation(type="list", formula1=f["communes"], allow_blank=True)
    commune_ncpa = DataValidation(type="list", formula1=f["territoire"], allow_blank=True)
    col_commune = _colonne(COLS_CHIFFRES, "Commune")
    defs = indicateurs_internes()
    for i, x in enumerate(_lignes_chiffres(defs, annee, chiffres), start=2):
        _ligne(ch, i, COLS_CHIFFRES, x, GENERES_CH)
        somme = x.get("Identifiant") in defs.index and defs.loc[x["Identifiant"], "agregation"] == "somme"
        (commune_tout if somme else commune_ncpa).add(f"{col_commune}{i}")
    ch.add_data_validation(commune_tout)
    ch.add_data_validation(commune_ncpa)
    _liste(ch, COLS_CHIFFRES, "Service", f["service"], libre=True)
    _liste(ch, COLS_CHIFFRES, "Estimation ?", f["oui_non"])
    _liste(ch, COLS_CHIFFRES, "Validé", f["valide"])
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


OBLIGATOIRES_AV = ["Code", "Service", "Avancement", "Commentaire", "Mis à jour le", "Validé"]
OBLIGATOIRES_CH = ["Indicateur", "Identifiant", "Service", "Année", "Commune", "Valeur", "Estimation ?", "Validé"]


def _valeur(cell):
    """Valeur d'une cellule telle que l'agent la voit : « 35 % » tapé dans Excel est stocké 0,35 au format pourcentage,
    on rend 35. Un « % » entre guillemets ou échappé dans le format est un simple suffixe : la valeur est déjà 35."""
    v = cell.value
    if isinstance(v, (int, float)) and not isinstance(v, bool) \
            and "%" in re.sub(r'"[^"]*"|\\.', "", cell.number_format or ""):
        return round(v * 100, 10)
    return v


def _feuille(wb, cle: str, colonnes: list[str], obligatoires: list[str], chemin: Path) -> pd.DataFrame:
    """Lignes non vides d'une feuille de saisie, colonnes repérées par leur en-tête ; colonne `ligne` = n° Excel."""
    nom = FEUILLES[cle]
    if nom not in wb.sheetnames:
        raise SystemExit(f"{chemin.name} : feuille « {nom} » absente")
    lignes = ([_valeur(c) for c in r] for r in wb[nom].iter_rows())
    entete = [str(c).strip() if c is not None else "" for c in next(lignes, ())]
    manquantes = [c for c in obligatoires if c not in entete]
    if manquantes:
        raise SystemExit(f"{chemin.name}, feuille « {nom} » : colonne(s) absente(s) {', '.join(manquantes)}")
    pos = {c: entete.index(c) for c in colonnes if c in entete}
    vide = lambda v: v is None or (isinstance(v, str) and not v.strip())
    enregistrements = []
    for i, r in enumerate(lignes, start=2):
        valeurs = {c: (r[j] if j < len(r) else None) for c, j in pos.items()}
        if all(vide(v) for v in valeurs.values()):
            continue
        enregistrements.append({c: (None if vide(v) else v.strip() if isinstance(v, str) else v)
                                for c, v in valeurs.items()} | {"ligne": i})
    return pd.DataFrame(enregistrements, columns=[*pos, "ligne"], dtype=object)


def lire_classeur(chemin: Path) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """(avancement, chiffres, méta) d'un classeur rempli. Arrêt si le gabarit n'est pas celui de ce script."""
    from openpyxl import load_workbook
    wb = load_workbook(chemin, data_only=True, read_only=True)
    if FEUILLES["meta"] not in wb.sheetnames:
        raise SystemExit(f"{chemin.name} : feuille « {FEUILLES['meta']} » absente (pas un classeur de suivi généré)")
    meta = {str(r[0]): r[1] for r in wb[FEUILLES["meta"]].iter_rows(values_only=True) if r and r[0]}
    if str(meta.get("gabarit")) != GABARIT:
        raise SystemExit(f"{chemin.name} : gabarit « {meta.get('gabarit')} », attendu « {GABARIT} » : "
                         f"régénérer le classeur avec scripts/donnees_internes.py")
    av = _feuille(wb, "av", COLS_AVANCEMENT, OBLIGATOIRES_AV, chemin)
    ch = _feuille(wb, "ch", COLS_CHIFFRES, OBLIGATOIRES_CH, chemin)
    wb.close()
    return av, ch, meta


def statut_somme(nb_communes: int, estimee: bool) -> str:
    """Statut de la ligne NCPA calculée comme somme des communes saisies."""
    return "partiel" if nb_communes < len(communes()) else "estimée" if estimee else ""


def etat_publie() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Avancement et chiffres publiés, au format des feuilles (« Validé » = oui), pour repartir d'un classeur neuf.
    Pour un indicateur saisi par commune, la ligne NCPA n'est reprise que si elle a été saisie : celle que l'import
    calcule (somme des communes, au même statut) le sera de nouveau."""
    import commun
    av = pd.DataFrame(columns=COLS_AVANCEMENT)
    if AVANCEMENT_CSV.exists():
        a = lire_csv(AVANCEMENT_CSV)
        av = pd.DataFrame({"Code": a.code, "Service": a.service.replace("", None), "Avancement": a.avancement,
                           "Commentaire": a.commentaire.replace("", None),
                           "Mis à jour le": [datetime.fromisoformat(x) if x else None for x in a.mis_a_jour],
                           "Validé": "oui"})
    defs = indicateurs_internes()
    d = lire_csv(commun.PROCESSED / "indicateurs.csv")
    d = d[d.indicateur.isin(defs.index) & (d.valeur != "")]
    noms = dict(communes().values) | {commun.SIREN_NCPA: COMMUNE_NCPA}
    lignes = []
    for (ind, a), g in d.groupby(["indicateur", "annee"]):
        com = g[g.code_insee != commun.SIREN_NCPA]
        n = g[g.code_insee == commun.SIREN_NCPA]
        if len(com) and len(n):
            somme = com.valeur.astype(float).sum()
            calculee = (n.statut.iloc[0] == statut_somme(len(com), (com.statut == "estimée").any())
                        and abs(float(n.valeur.iloc[0]) - somme) < 10 ** -(int(defs.loc[ind, "decimales"]) + 1))
            if calculee:
                g = com
        for x in g.itertuples():
            v = float(x.valeur)
            lignes.append({"Identifiant": ind, "Année": int(a), "Commune": noms[x.code_insee],
                           "Valeur": int(v) if v.is_integer() else v,
                           "Estimation ?": "oui" if x.statut == "estimée" else None, "Validé": "oui"})
    return av, pd.DataFrame(lignes, columns=COLS_CHIFFRES)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Classeur de suivi des données internes de NCPA")
    sous = ap.add_subparsers(dest="commande", required=True)
    g = sous.add_parser("generer", help="écrit un classeur vierge pour une campagne")
    g.add_argument("--annee", type=int, default=date.today().year - 1, help="année des chiffres demandés")
    g.add_argument("--depuis", type=Path, help="classeur rempli de la campagne précédente, recopié (validé ou non) ; "
                                               "sans cette option, on repart de ce qui est publié")
    args = ap.parse_args(argv)
    if args.depuis:
        av, ch, _ = lire_classeur(args.depuis)
    else:
        av, ch = etat_publie()
    f = generer(SORTIES / f"donnees_internes_{date.today().isoformat()}.xlsx", args.annee, av, ch)
    print(f"Classeur écrit : {f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
