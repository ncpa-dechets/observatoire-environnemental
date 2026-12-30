"""
Contrôles de cohérence, bloquants : une erreur empêche la construction et la publication.

Usage : python scripts/check_data.py
"""
import json
import re
import sys

import pandas as pd

import essentiel
from commun import AUJOURDHUI, CONFIG, COUCHES, PROCESSED, SIREN_NCPA, codes, definitions, lire_csv

TOLERANCE = 0.02     # écart relatif admis entre la somme des communes et la ligne NCPA (arrondis)
STATUTS = {"", "partiel", "provisoire", "année en cours", "dont non localisées", "estimée"}
UNITES = {"%", "EH", "GWh", "g éq. CO₂/kWh", "ETP", "L", "MWh", "MWh/hab", "UGB", "classe", "dB", "ha", "hab", "j", "kW", "km", "km pour 1 000 hab",
          "kg", "logements", "catégorie", "m", "m/an", "m/ha", "mg/L", "mm", "m²", "m³", "nb", "pour 1 000 hab", "t", "t C", "t C/ha",
          "nW/cm²/sr", "t éq. CO₂", "t éq. CO₂/an", "t éq. CO₂/ha/an", "t éq. CO₂/hab", "µS/cm", "°C", "×", "€"}
PREMIERE_ANNEE = 1900
PIC = 10             # une valeur plus de PIC fois au-dessus de l'année d'avant et de celle d'après est un pic isolé


def pics(d: pd.DataFrame, defs: pd.DataFrame) -> tuple[list[str], list[str]]:
    """Pics isolés d'une série (commune ou NCPA) : erreurs pour les parts, ratios et concentrations, où un facteur 10
    entre deux années voisines trahit une erreur de source (unité, autre support analysé) ; alertes pour les effectifs
    et les flux, qui peuvent vraiment bondir une année (une opération d'aménagement)."""
    x = d[d.v.notna()].assign(an=d.annee.astype(int)).sort_values(["code_insee", "indicateur", "an"])
    g = x.groupby(["code_insee", "indicateur"]).v
    x = x.assign(avant=g.shift(1), apres=g.shift(-1))
    p = x[(x.avant > 0) & (x.apres > 0) & (x.v > PIC * x.avant) & (x.v > PIC * x.apres)]
    relatif = p.indicateur.map(defs.agregation).isin(["max", "ratio", "union"])
    texte = lambda r: f"{r.indicateur} {r.code_insee} {r.annee} : {r.avant:g} → {r.v:g} → {r.apres:g}"
    return ([f"pic isolé (×{PIC}), source à vérifier : {texte(r)}" for r in p[relatif].itertuples()],
            [f"pic isolé (×{PIC}) : {texte(r)}" for r in p[~relatif].itertuples()])


def representation_attendue(ind: str, agregation: str) -> str | None:
    """Absolu → cercles, relatif → aplats ; None quand la règle laisse le choix (agrégation « max », ou « territoire » :
    valeur connue pour NCPA seulement, jamais cartographiée). « categorie » : un code par commune, en aplats de couleurs."""
    if agregation == "categorie":
        return "categories"
    if agregation in ("somme", "distinct"):
        return "cercles"
    if agregation in ("union", "ratio"):
        return "aplats"
    return None


def controle_categories(ind: str, r) -> list[str]:
    """Indicateur à catégories : seuils = codes distincts, autant de libellés et de couleurs (#rrggbb) que de codes."""
    try:
        codes_ = [float(x) for x in r.seuils.split("|")]
    except ValueError:
        return [f"{ind} : codes de catégories illisibles « {r.seuils} »"]
    erreurs = []
    if len(set(codes_)) != len(codes_):
        erreurs.append(f"{ind} : codes de catégories en double")
    if r.decoupage:
        erreurs.append(f"{ind} : pas de découpage pour un indicateur à catégories")
    if len(r.libelles_seuils.split("|")) != len(codes_):
        erreurs.append(f"{ind} : {len(codes_)} libellés de catégories attendus")
    couleurs = r.palette.split("|")
    if len(couleurs) != len(codes_) or not all(re.fullmatch(r"#[0-9a-fA-F]{6}", c) for c in couleurs):
        erreurs.append(f"{ind} : {len(codes_)} couleurs #rrggbb attendues dans la palette")
    return erreurs


def controle_semiologie(defs: pd.DataFrame, d: pd.DataFrame) -> list[str]:
    """Représentation, découpage et parenté déclarés dans indicateurs_def.csv ; somme des détails = parent."""
    erreurs = []
    for ind, r in defs.iterrows():
        if r.agregation not in ("somme", "distinct", "union", "ratio", "max", "territoire", "categorie"):
            erreurs.append(f"{ind} : agrégation « {r.agregation} » inconnue")
        if r.representation not in ("cercles", "aplats", "categories"):
            erreurs.append(f"{ind} : représentation « {r.representation} » inconnue")
            continue
        attendue = representation_attendue(ind, r.agregation)
        if attendue and r.representation != attendue:
            erreurs.append(f"{ind} : agrégation {r.agregation} → {attendue}, pas {r.representation}")
        if r.representation == "categories":
            erreurs += controle_categories(ind, r)
            continue
        if r.decoupage not in ("", "jenks", "quantiles", "seuils"):
            erreurs.append(f"{ind} : découpage « {r.decoupage} » inconnu")
        if r.decoupage == "seuils":
            try:
                s = [float(x) for x in r.seuils.split("|")]
            except ValueError:
                s = []
            if not s or any(b <= a for a, b in zip(s, s[1:])):
                erreurs.append(f"{ind} : seuils absents ou non croissants « {r.seuils} »")
            elif r.libelles_seuils and len(r.libelles_seuils.split("|")) != len(s) + 1:
                erreurs.append(f"{ind} : {len(s) + 1} libellés de seuils attendus")
        if r.palette not in ("", "sequentielle", "pression", "divergente", "divergente_inverse"):
            erreurs.append(f"{ind} : palette « {r.palette} » inconnue")
        if r.parent:
            if r.parent not in defs.index:
                erreurs.append(f"{ind} : parent inconnu {r.parent}")
            elif defs.loc[r.parent, "representation"] != r.representation:
                erreurs.append(f"{ind} : représentation différente de son parent {r.parent}")

    for parent, enfants in defs[defs.parent != ""].groupby("parent").groups.items():
        p = d[d.indicateur == parent].set_index(["code_insee", "annee"])
        e = d[d.indicateur.isin(enfants)]
        somme = e.groupby(["code_insee", "annee"]).v.sum()
        partiel = e[e.statut != ""].groupby(["code_insee", "annee"]).size()
        for cle, r in p.iterrows():
            if pd.isna(r.v) or r.statut or cle in partiel.index:
                continue
            s = somme.get(cle, 0.0)
            if abs(s - r.v) > max(1, abs(r.v)) * TOLERANCE:
                erreurs.append(f"{parent} {cle} : {r.v} ≠ somme des détails {s}")
    return erreurs


def controle_flux(d: pd.DataFrame) -> tuple[list[str], list[str]]:
    """Flux énergie × secteur (29_orecan.py) : leur somme est la consommation d'énergie finale publiée, chaque année."""
    f = PROCESSED / "flux_energie.csv"
    if not f.exists():
        return [], ["flux_energie.csv absent : diagramme des flux d'énergie non affiché (lancer 29_orecan.py)"]
    x = lire_csv(f)
    somme = pd.to_numeric(x.valeur_gwh, errors="coerce").groupby(x.annee).sum(min_count=1) * 1000
    total = d[(d.indicateur == "conso_energie_orecan_mwh") & (d.code_insee == SIREN_NCPA)].set_index("annee").v
    ecarts = [a for a in sorted(set(somme.index) | set(total.index))
              if not abs(somme.get(a, float("nan")) - total.get(a, float("nan"))) <= 1]
    return ([f"flux_energie.csv ≠ consommation d'énergie finale : {', '.join(ecarts)}"] if ecarts else []), []


def controle_climat_futur() -> tuple[list[str], list[str]]:
    """Projections climatiques (36_climat_futur.py) : référence et trois horizons par indicateur, valeur dans sa
    fourchette, aucun nombre de jours négatif."""
    f = PROCESSED / "climat_futur.csv"
    if not f.exists():
        return [], ["climat_futur.csv absent : bloc « Climat futur » non affiché (lancer 36_climat_futur.py)"]
    x = lire_csv(f)
    n = x[["valeur", "bas", "haut"]].apply(pd.to_numeric, errors="coerce")
    ref = x.horizon == "1976-2005"
    bon = (n.valeur >= 0) & (ref | ((n.bas >= 0) & (n.bas <= n.valeur) & (n.valeur <= n.haut)))
    faux = [f"{r.indicateur} {r.horizon}" for r in x[~bon].itertuples()]
    faux += [f"{i} (horizons {', '.join(h)})" for i, h in x.groupby("indicateur").horizon.apply(sorted).items()
             if h != ["1976-2005", "2030", "2050", "2100"]]
    return ([f"climat_futur.csv incohérent : {'; '.join(faux)}"] if faux or x.empty else []), []


def main() -> int:
    erreurs, alertes = [], []
    defs = definitions()
    d = lire_csv(PROCESSED / "indicateurs.csv")
    attendus = set(codes()) | {SIREN_NCPA}

    if set(d.code_insee) - attendus:
        erreurs.append(f"codes hors périmètre : {sorted(set(d.code_insee) - attendus)}")
    if d.duplicated(["code_insee", "indicateur", "annee"]).any():
        erreurs.append("doublons commune × indicateur × année")
    if set(d.indicateur) - set(defs.index):
        erreurs.append(f"indicateurs non déclarés : {sorted(set(d.indicateur) - set(defs.index))}")
    manquants = set(defs.index) - set(d.indicateur)
    # les indicateurs internes attendent la saisie des services (classeur de suivi) : un compte, pas une liste
    internes = {i for i in manquants if defs.loc[i, "code_source"] == "ncpa_interne"}
    if manquants - internes:
        alertes.append(f"indicateurs déclarés sans valeur : {sorted(manquants - internes)}")
    if internes:
        alertes.append(f"indicateurs internes sans valeur validée : {len(internes)}")
    if (d.date_collecte == "").any():
        erreurs.append("date de collecte manquante")

    v = pd.to_numeric(d.valeur.replace("", None), errors="coerce")
    if v[d.valeur != ""].isna().any():
        erreurs.append("valeurs non numériques")
    d = d.assign(v=v)
    pct = d[d.unite == "%"]
    hors = pct[(pct.v < 0) | ((pct.v > 100.0001) & ~pct.indicateur.isin(["rythme_enaf_vs_ref", "taux_charge_step"]))]
    if len(hors):
        erreurs.append(f"parts hors de [0, 100] : {hors[['code_insee', 'indicateur', 'v']].values.tolist()[:5]}")
    signe_libre = set(defs.index[defs.palette.isin(["divergente", "divergente_inverse"])])
    neg = d[(d.v < 0) & ~d.indicateur.isin(signe_libre)]
    if len(neg):
        erreurs.append(f"valeurs négatives pour des indicateurs sans palette divergente : "
                       f"{sorted(set(neg.indicateur))[:5]}")
    if set(defs.unite) - UNITES:
        erreurs.append(f"unités inconnues dans indicateurs_def.csv : {sorted(set(defs.unite) - UNITES)} "
                       f"(à ajouter à UNITES si elles sont voulues)")
    ecart = d[d.unite != d.indicateur.map(defs.unite)]
    if len(ecart):
        erreurs.append(f"unité différente de la définition : {sorted(set(ecart.indicateur))[:5]}")
    if set(d.statut) - STATUTS:
        erreurs.append(f"statuts inconnus : {sorted(set(d.statut) - STATUTS)}")
    an = pd.to_numeric(d.annee, errors="coerce")
    if an.isna().any() or (an < PREMIERE_ANNEE).any() or (an > int(AUJOURDHUI[:4])).any():
        erreurs.append(f"années hors de [{PREMIERE_ANNEE}, {AUJOURDHUI[:4]}] ou illisibles : "
                       f"{sorted(set(d.annee[an.isna() | (an < PREMIERE_ANNEE) | (an > int(AUJOURDHUI[:4]))]))[:5]}")
    e, a = pics(d, defs)
    erreurs += e
    alertes += a

    for ind, groupe in d.groupby("indicateur"):
        regle = defs.loc[ind, "agregation"]
        if regle == "categorie":
            permis = {float(x) for x in defs.loc[ind, "seuils"].split("|")}
            inconnus = sorted(set(groupe.v.dropna()) - permis)
            if inconnus:
                erreurs.append(f"{ind} : codes hors des catégories déclarées {inconnus[:5]}")
            if groupe[groupe.code_insee == SIREN_NCPA].v.notna().any():
                erreurs.append(f"{ind} : une catégorie n'a pas de valeur NCPA (ligne NCPA vide attendue)")
        for annee, g in groupe.groupby("annee"):
            n = g[g.code_insee == SIREN_NCPA]
            com = g[g.code_insee != SIREN_NCPA]
            if len(n) != 1:
                erreurs.append(f"{ind} {annee} : ligne NCPA absente")
                continue
            if regle == "territoire" and com.v.notna().any():
                erreurs.append(f"{ind} {annee} : valeurs communales pour un indicateur connu à l'échelle de NCPA seulement")
            vn = n.v.iloc[0]
            if regle == "somme" and pd.notna(vn) and n.statut.iloc[0] == "":
                s = com.v.sum()
                if abs(s - vn) > max(1, abs(vn)) * TOLERANCE:
                    erreurs.append(f"{ind} {annee} : NCPA {vn} ≠ somme des communes {s}")
            if regle == "max" and pd.notna(vn) and com.v.max() != vn:
                erreurs.append(f"{ind} {annee} : NCPA {vn} ≠ maximum communal {com.v.max()}")
            if regle in ("union", "ratio") and pd.notna(vn) and com.v.notna().any():
                if not (com.v.min() - 1e-6 <= vn <= com.v.max() + 1e-6):
                    erreurs.append(f"{ind} {annee} : NCPA {vn} hors de l'intervalle des communes")
            if regle == "somme" and ind in ("population", "superficie_ha") and com.v.notna().sum() != len(codes()):
                erreurs.append(f"{ind} {annee} : {com.v.notna().sum()} communes sur {len(codes())}")

    erreurs += controle_semiologie(defs, d)
    for e, al in (controle_flux(d), controle_climat_futur()):
        erreurs += e
        alertes += al

    j = lire_csv(PROCESSED / "journal_sources.csv")
    sources = set(lire_csv(CONFIG / "sources.csv").code_source)
    if set(defs.code_source) - set(j.code_source):
        erreurs.append(f"sources sans entrée au journal : {sorted(set(defs.code_source) - set(j.code_source))}")
    if set(j.code_source) - sources:
        erreurs.append(f"journal : sources inconnues {sorted(set(j.code_source) - sources)}")
    reel = d.indicateur.map(defs.code_source).value_counts()
    annonce = pd.to_numeric(j.set_index("code_source").nb_lignes, errors="coerce")
    faux = [f"{s} ({int(annonce[s]) if pd.notna(annonce[s]) else '?'} annoncées, {n} réelles)"
            for s, n in reel.items() if s in annonce.index and annonce[s] != n]
    if faux:
        erreurs.append(f"journal : nombre de lignes faux pour {faux}")

    actions = lire_csv(CONFIG / "pcaet_actions.csv")
    if actions.code.duplicated().any():
        erreurs.append(f"codes d'action en double : {actions.code[actions.code.duplicated()].tolist()}")
    lies = {i for x in actions.indicateurs for i in x.split("|") if i}
    if lies - set(defs.index):
        erreurs.append(f"actions liées à des indicateurs inconnus : {sorted(lies - set(defs.index))}")
    p92 = lire_csv(CONFIG / "pcaet_indicateurs_p92.csv")
    if len(p92) != 25:
        erreurs.append(f"indicateurs p. 92 : {len(p92)} lignes au lieu de 25")
    comp_ees = {"Climat", "Eaux", "Sols", "Biodiversité", "Paysages", "Patrimoine", "Santé", "Air", "Bruit", "Risques"}
    inconnues = {c for x in p92.composantes for c in x.split("|") if c} - comp_ees
    if inconnues:
        erreurs.append(f"indicateurs p. 92 : composantes inconnues {sorted(inconnues)}")
    if set(actions.origine) - {"cahier 4 (projet 2025)"}:
        erreurs.append(f"actions : origine inconnue {sorted(set(actions.origine))}")
    fiches = lire_csv(CONFIG / "pcaet_fiches.csv")
    if set(actions.code) != set(fiches.code):
        erreurs.append(f"actions et fiches du cahier 4 différentes : {sorted(set(actions.code) ^ set(fiches.code))}")
    rattachees = {i for i in defs.id_action_pcaet if i}
    if rattachees - set(actions.code):
        erreurs.append(f"indicateurs rattachés à des actions inconnues : {sorted(rattachees - set(actions.code))}")
    cibles = lire_csv(CONFIG / "pcaet_cibles.csv")
    if set(cibles.indicateur) - set(defs.index):
        erreurs.append(f"objectifs PCAET liés à des indicateurs inconnus : {sorted(set(cibles.indicateur) - set(defs.index))}")
    for col in ("annee_ref", "annee", "valeur", "evolution"):
        if pd.to_numeric(cibles[col], errors="coerce").isna().any():
            erreurs.append(f"objectifs PCAET : {col} non numérique")
    etat = lire_csv(CONFIG / "pcaet_etat_initial.csv")
    lies = {i for i in etat.indicateur_lie if i}
    if lies - set(defs.index):
        erreurs.append(f"état initial lié à des indicateurs inconnus : {sorted(lies - set(defs.index))}")
    if (pd.to_numeric(etat.valeur, errors="coerce").isna()).any():
        erreurs.append("état initial : valeurs non numériques")

    # page « L'essentiel » : une phrase contredite par les données est retirée et signalée, elle ne bloque rien
    if not erreurs:
        _, a_relire, fichier = essentiel.charger(d)
        alertes += a_relire
        erreurs += fichier

    for f in COUCHES.glob("*.geojson"):
        try:
            n = len(json.loads(f.read_text(encoding="utf-8"))["features"])
        except Exception as e:
            erreurs.append(f"couche {f.name} illisible : {e}")
            continue
        if n == 0:
            alertes.append(f"couche {f.name} vide")

    print(f"{len(d)} valeurs, {d.indicateur.nunique()} indicateurs, {len(actions)} actions PCAET")
    for a in alertes:
        print("ALERTE :", a)
    for e in erreurs:
        print("ERREUR :", e)
    print("Contrôles réussis." if not erreurs else f"{len(erreurs)} erreur(s) : publication bloquée.")
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
