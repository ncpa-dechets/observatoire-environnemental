"""
Inventaire ORECAN (Atmo Normandie, Biomasse Normandie) : ce que les autres sources de l'observatoire ne donnent pas.

L'export « format de rapportage ORECAN » de NCPA est téléchargé à la main sur le site d'ORECAN et déposé dans
data/sources/orecan/ (celui qui porte sur les années les plus récentes est lu). Il n'existe qu'à la maille de
l'EPCI : valeurs pour NCPA seulement (agrégation « territoire »). Un nouvel export déposé fait passer le script
« à faire » dans la console, et « Enregistrer et envoyer » l'envoie sur GitHub avec les données.

On n'en prend que ce qui manquait, sans remplacer les sources déjà en place :
- Les totaux de consommation d'énergie finale et de production renouvelable : ce sont les grandeurs des objectifs
  chiffrés du PCAET (data/config/pcaet_cibles.csv).
- Consommation des énergies que l'Agence ORE ne suit pas (2005–2023, climat réel) : produits pétroliers par secteur
  (carburants, fioul), bois-énergie, autres énergies renouvelables (biocarburants, biomasse industrielle) et non
  renouvelables (combustibles de substitution). L'électricité et le gaz restent ceux de l'Agence ORE.
- Chaleur renouvelable (2004–2024) par filière, nombre d'équipements, surface de solaire thermique : ODRÉ ne suit
  que l'électricité.
- Historique des GES par secteur, par gaz, et part des procédés industriels (2005–2023), à côté de l'inventaire
  CITEPA 2016 qui reste la référence communale : conventions différentes (électricité imputée aux secteurs
  utilisateurs, production d'énergie exclue, comme dans les PCAET).
- Historique du photovoltaïque (2004–2024), à côté du registre ODRÉ (état au 31/12/2025, par commune).
- Dépendance énergétique et bilan carbone, calculés sur ces mêmes séries : part fossile de la consommation et
  consommation fossile par secteur, couverture de la consommation par la production renouvelable locale, intensité
  carbone de l'énergie (émissions de combustion, sans les procédés ni l'agriculture hors combustion), et, avec le
  flux de séquestration ALDO déjà collecté (26_carbone_aldo.py, à lancer avant), taux de compensation et bilan net.
- Croisement énergie × secteur (data/processed/flux_energie.csv, GWh, une ligne par année, énergie et secteur) : le
  diagramme de flux de la synthèse et du rapport. À part des indicateurs : l'électricité et le gaz y sont ceux
  d'ORECAN, pour rester dans un même inventaire, et feraient double emploi avec ceux de l'Agence ORE.
Les polluants ne sont pas repris : ce sont ceux d'Atmo Normandie, déjà collectés.

Usage : python scripts/29_orecan.py
"""
import hashlib
import sys

import pandas as pd

from commun import PROCESSED, SEP, SIREN_NCPA, SOURCES, ecrire_indicateurs, journal, resume

DOSSIER = SOURCES / "orecan"
ONGLETS = {"enr": "Production EnR", "conso": "Consommation", "ges": "Émissions de Gaz"}

PETROLE = {"Transport routier": "conso_petrole_routier_mwh", "Industrie hors branche énergie": "conso_petrole_industrie_mwh",
           "Résidentiel": "conso_petrole_residentiel_mwh", "Tertiaire": "conso_petrole_tertiaire_mwh",
           "Agriculture": "conso_petrole_agriculture_mwh"}
AUTRES_ENERGIES = {"Bois-énergie": "conso_bois_mwh", "Autres énergies renouvelables": "conso_autres_enr_mwh",
                   "Autres énergies non renouvelables": "conso_autres_non_enr_mwh"}
DEJA_SUIVIES = {"Electricité", "Gaz Naturel"}             # Agence ORE

CHALEUR = {"Bois domestique": "chaleur_bois_dom_mwh", "Aérothermie": "chaleur_aerothermie_mwh",
           "Bois collectif et industriel": "chaleur_bois_coll_mwh", "Géothermie": "chaleur_geothermie_mwh",
           "Solaire thermique": "chaleur_solaire_th_mwh"}
EQUIPEMENTS = {"Bois domestique": "nb_foyers_bois", "Aérothermie": "nb_pac_aerothermie",
               "Bois collectif et industriel": "nb_chaufferies_bois"}
PV = "Solaire Photovoltaïque"

SECTEURS_GES = {"Résidentiel": "ges_orecan_residentiel", "Tertiaire": "ges_orecan_tertiaire",
                "Transport routier": "ges_orecan_routier", "Transport non routier": "ges_orecan_autres_transports",
                "Agriculture": "ges_orecan_agriculture", "Industrie hors branche énergie": "ges_orecan_industrie",
                "Déchets": "ges_orecan_dechets"}
GAZ = {"CO2": "ges_orecan_co2", "CH4": "ges_orecan_ch4", "N2O": "ges_orecan_n2o",
       "HFC": "ges_orecan_fluores", "PFC": "ges_orecan_fluores", "SF6": "ges_orecan_fluores", "NF3": "ges_orecan_fluores"}


# Dépendance énergétique : le gaz est celui d'ORECAN (et non de l'Agence ORE) pour rester dans un même inventaire.
# L'électricité n'est pas comptée fossile : son contenu fossile dépend du mix national, hors de portée du territoire.
FOSSILES = {"Produits pétroliers", "Gaz Naturel", "Autres énergies non renouvelables"}
FOSSILE_SECTEURS = {"Résidentiel": "conso_fossile_residentiel_gwh", "Tertiaire": "conso_fossile_tertiaire_gwh",
                    "Transport routier": "conso_fossile_routier_gwh",
                    "Transport non routier": "conso_fossile_autres_transports_gwh",
                    "Industrie hors branche énergie": "conso_fossile_industrie_gwh",
                    "Agriculture": "conso_fossile_agriculture_gwh"}
HORS_COMBUSTION = "Hors combustion"
ALDO_PERIODE = 10                                  # le flux ALDO est une moyenne des dix années qui finissent à son millésime


def derniers_millesimes(x: pd.ExcelFile) -> tuple[int, ...]:
    """Dernière année de chaque onglet lu : sert à choisir l'export le plus récent par son contenu."""
    return tuple(int(pd.read_excel(x, s, usecols=["Annee"]).Annee.max())
                 for k in ("conso", "enr", "ges") for s in x.sheet_names if s.startswith(ONGLETS[k]))


def export() -> tuple[pd.ExcelFile, str]:
    """L'export qui porte sur les années les plus récentes.

    Choix par le contenu, pas par la date du fichier : après un clonage (GitHub), tous les fichiers ont la même date.
    Deux exports différents couvrant les mêmes années (version corrigée) : on ne devine pas, il faut retirer l'ancien.
    """
    fichiers = sorted(f for f in DOSSIER.glob("*.xlsx") if not f.name.startswith("~$"))
    if not fichiers:
        raise SystemExit(f"ORECAN : aucun export dans {DOSSIER} (à télécharger sur orecan.fr, format de rapportage)")
    lus = {f: pd.ExcelFile(f) for f in fichiers}
    cles = {f: derniers_millesimes(x) for f, x in lus.items()}
    plus_recente = max(cles.values())
    retenus = [f for f in fichiers if cles[f] == plus_recente]
    if len({hashlib.sha256(f.read_bytes()).hexdigest() for f in retenus}) > 1:
        raise SystemExit(f"ORECAN : exports différents sur les mêmes années ({', '.join(f.name for f in retenus)}) : "
                         f"retirer l'ancien de {DOSSIER}")
    if len(fichiers) > 1:
        print(f"ORECAN : {len(fichiers)} exports, lu {retenus[0].name} (années les plus récentes)")
    return lus[retenus[0]], retenus[0].name


def onglet(x: pd.ExcelFile, debut: str) -> pd.DataFrame:
    noms = [s for s in x.sheet_names if s.startswith(debut)]
    if len(noms) != 1:
        raise SystemExit(f"ORECAN : onglet « {debut}… » introuvable ({x.sheet_names})")
    t = pd.read_excel(x, noms[0])
    if set(t.Code.astype(str)) != {SIREN_NCPA}:
        raise SystemExit(f"ORECAN : l'onglet {noms[0]} ne porte pas sur NCPA ({sorted(set(t.Code.astype(str)))})")
    return t


def millesime(x: pd.ExcelFile) -> str:
    m = pd.read_excel(x, x.sheet_names[0], header=None)
    for _, r in m.iterrows():
        v = [c for c in r if pd.notna(c)]
        if len(v) >= 2 and str(v[0]).startswith("Référence de l'inventaire"):
            return str(v[1])
    return "version non lue"


def lignes_serie(serie: pd.Series, ind: str, facteur: float = 1.0) -> list[dict]:
    return [{"code_insee": SIREN_NCPA, "indicateur": ind, "annee": int(a), "valeur": float(v) * facteur}
            for a, v in serie.items()]


def consommation(t: pd.DataFrame) -> list[dict]:
    v = t.columns[-1]
    if "GWh" not in v:
        raise SystemExit(f"ORECAN : unité de consommation inattendue « {v} »")
    inconnues = set(t.Combustible) - DEJA_SUIVIES - set(AUTRES_ENERGIES) - {"Produits pétroliers"}
    if inconnues:
        raise SystemExit(f"ORECAN : énergies non prévues {sorted(inconnues)}")
    ans = sorted(t.Annee.unique())
    lignes = lignes_serie(t.groupby("Annee")[v].sum().reindex(ans), "conso_energie_orecan_mwh", 1000)   # objectifs PCAET
    p = t[t.Combustible == "Produits pétroliers"].pivot_table(index="Annee", columns="Activite", values=v, aggfunc="sum")
    p = p.reindex(ans).fillna(0)
    hors = [s for s in p.columns if s not in PETROLE and p[s].abs().sum() > 0]
    if hors:
        raise SystemExit(f"ORECAN : produits pétroliers dans des secteurs non prévus {hors}")
    lignes += lignes_serie(p.sum(axis=1), "conso_petrole_mwh", 1000)
    for s, ind in PETROLE.items():
        lignes += lignes_serie(p[s] if s in p else pd.Series(0, index=ans), ind, 1000)
    for c, ind in AUTRES_ENERGIES.items():
        lignes += lignes_serie(t[t.Combustible == c].groupby("Annee")[v].sum().reindex(ans).fillna(0), ind, 1000)
    return lignes


def flux_energie(t: pd.DataFrame) -> pd.DataFrame:
    """Consommation d'énergie finale par année, énergie et secteur (GWh), telle que publiée : un zéro reste un zéro."""
    v = t.columns[-1]
    inconnus = set(t.Activite) - set(FOSSILE_SECTEURS)
    if inconnus:
        raise SystemExit(f"ORECAN : secteurs de consommation non prévus {sorted(inconnus)}")
    f = t[["Annee", "Combustible", "Activite", v]].set_axis(["annee", "energie", "secteur", "valeur_gwh"], axis=1)
    if f.valeur_gwh.isna().any() or f.duplicated(["annee", "energie", "secteur"]).any():
        raise SystemExit("ORECAN : consommation absente ou en double pour une énergie et un secteur")
    return f.sort_values(["annee", "energie", "secteur"], ignore_index=True)


def renouvelables(t: pd.DataFrame) -> list[dict]:
    t = t[t.Annee.notna()].copy()
    ans = sorted(t.Annee.unique())
    hors = t[~t.Filiere.isin(CHALEUR) & (t["Production chaleur"] > 0)].Filiere.unique()
    if len(hors):
        raise SystemExit(f"ORECAN : chaleur renouvelable d'une filière non prévue {sorted(hors)}")
    if (t["Production injection"] > 0).any():
        raise SystemExit("ORECAN : biométhane injecté, non prévu (ajouter un indicateur)")
    autres_elec = t[(t.Filiere != PV) & (t["Production électrique"] > 0)].Filiere.unique()
    if len(autres_elec):
        raise SystemExit(f"ORECAN : électricité renouvelable hors photovoltaïque {sorted(autres_elec)} (ajouter un indicateur)")
    f = t.set_index(["Filiere", "Annee"])

    def col(filiere, champ):
        return f.loc[filiere][champ].reindex(ans).fillna(0) if filiere in f.index.get_level_values(0) else pd.Series(0, index=ans)

    total = t.groupby("Annee")[["Production électrique", "Production chaleur", "Production injection"]].sum().sum(axis=1)
    lignes = lignes_serie(total.reindex(ans), "prod_enr_orecan_mwh")                                    # objectifs PCAET
    lignes += lignes_serie(t.groupby("Annee")["Production chaleur"].sum().reindex(ans), "prod_chaleur_enr_mwh")
    for fil, ind in CHALEUR.items():
        lignes += lignes_serie(col(fil, "Production chaleur"), ind)
    for fil, ind in EQUIPEMENTS.items():
        lignes += lignes_serie(col(fil, "Nombre installations"), ind)
    lignes += lignes_serie(col("Solaire thermique", "Surface (m²)"), "surface_solaire_th_m2")
    pv = f.loc[PV]
    pv = pv[pv["Nombre installations"] > 0]                   # années avant la première installation : rien à suivre
    lignes += lignes_serie(pv["Production électrique"], "prod_pv_orecan_mwh")
    lignes += lignes_serie(pv["Puissance électrique (MW)"], "puissance_pv_orecan_kw", 1000)
    lignes += lignes_serie(pv["Nombre installations"], "nb_installations_pv_orecan")
    return lignes


def ges(t: pd.DataFrame) -> list[dict]:
    if set(t.Activite) - set(SECTEURS_GES):
        raise SystemExit(f"ORECAN : secteurs de GES non prévus {sorted(set(t.Activite) - set(SECTEURS_GES))}")
    if set(t.Polluant) - set(GAZ):
        raise SystemExit(f"ORECAN : gaz non prévus {sorted(set(t.Polluant) - set(GAZ))}")
    ans = sorted(t.Annee.unique())
    lignes = lignes_serie(t.groupby("Annee").GES.sum(), "ges_orecan_teqco2")
    s = t.pivot_table(index="Annee", columns="Activite", values="GES", aggfunc="sum").reindex(ans).fillna(0)
    for sec, ind in SECTEURS_GES.items():
        lignes += lignes_serie(s[sec] if sec in s else pd.Series(0, index=ans), ind)
    g = t.assign(ind=t.Polluant.map(GAZ)).pivot_table(index="Annee", columns="ind", values="GES", aggfunc="sum")
    g = g.reindex(ans).fillna(0)
    for ind in dict.fromkeys(GAZ.values()):
        lignes += lignes_serie(g[ind] if ind in g else pd.Series(0, index=ans), ind)
    proc = t[(t.Activite == "Industrie hors branche énergie") & (t.Combustible == "Hors combustion")]
    lignes += lignes_serie(proc.groupby("Annee").GES.sum().reindex(ans).fillna(0), "ges_orecan_procedes")
    return lignes


def dependance(t: pd.DataFrame) -> list[dict]:
    """Part fossile de la consommation d'énergie finale et consommation fossile par secteur (GWh)."""
    v = t.columns[-1]
    ans = sorted(t.Annee.unique())
    fos = t[t.Combustible.isin(FOSSILES)]
    hors = set(fos.Activite) - set(FOSSILE_SECTEURS)
    if hors:
        raise SystemExit(f"ORECAN : énergie fossile dans des secteurs non prévus {sorted(hors)}")
    total = t.groupby("Annee")[v].sum().reindex(ans)
    f = fos.pivot_table(index="Annee", columns="Activite", values=v, aggfunc="sum").reindex(ans).fillna(0)
    lignes = lignes_serie(f.sum(axis=1) / total * 100, "part_conso_fossile")
    lignes += lignes_serie(f.sum(axis=1), "conso_fossile_gwh")
    for sec, ind in FOSSILE_SECTEURS.items():
        lignes += lignes_serie(f[sec] if sec in f else pd.Series(0, index=ans), ind)
    return lignes


def couverture(conso: pd.DataFrame, enr: pd.DataFrame) -> list[dict]:
    """Production renouvelable locale ÷ consommation d'énergie finale, sur les années communes aux deux onglets."""
    c = conso.groupby("Annee")[conso.columns[-1]].sum() * 1000                               # GWh → MWh
    e = enr[enr.Annee.notna()].groupby("Annee")[["Production électrique", "Production chaleur",
                                                  "Production injection"]].sum().sum(axis=1)
    e.index = e.index.astype(int)
    ans = sorted(set(c.index) & set(e.index))
    return lignes_serie(e.reindex(ans) / c.reindex(ans) * 100, "taux_couverture_orecan")


def intensite(conso: pd.DataFrame, g: pd.DataFrame) -> list[dict]:
    """Émissions de combustion (électricité imputée comprise) et leur rapport à l'énergie consommée (g éq. CO₂/kWh)."""
    ans = sorted(set(conso.Annee) & set(g.Annee))
    e = g[g.Combustible != HORS_COMBUSTION].groupby("Annee").GES.sum().reindex(ans).fillna(0)
    c = conso.groupby("Annee")[conso.columns[-1]].sum().reindex(ans) * 1e6                  # GWh → kWh
    return lignes_serie(e, "ges_energie_orecan_teqco2") + lignes_serie(e * 1e6 / c, "intensite_carbone_energie")


def flux_aldo() -> tuple[int, float] | None:
    """Flux de séquestration nette ALDO de NCPA (t éq. CO₂/an, positif = stockage) et son millésime."""
    f = PROCESSED / "indicateurs.csv"
    if not f.exists():
        return None
    d = pd.read_csv(f, sep=SEP, dtype={"code_insee": str})
    d = d[(d.indicateur == "flux_carbone_tco2e") & (d.code_insee == SIREN_NCPA) & d.valeur.notna()]
    if d.empty:
        return None
    r = d.sort_values("annee").iloc[-1]
    return int(r.annee), float(r.valeur)


def bilan_carbone(g: pd.DataFrame) -> list[dict]:
    """Taux de compensation des émissions par la séquestration et bilan net, sur la période du flux ALDO.

    ALDO ne donne qu'un flux moyen (2013–2023) : on ne l'applique qu'aux années d'inventaire de cette période,
    pas aux années antérieures où l'occupation du sol et la forêt étaient autres.
    """
    aldo = flux_aldo()
    if aldo is None:
        print("ORECAN : flux ALDO absent de indicateurs.csv (lancer 26_carbone_aldo.py), "
              "compensation et bilan net non calculés", file=sys.stderr)
        return []
    fin, flux = aldo
    e = g.groupby("Annee").GES.sum()
    e = e[(e.index > fin - ALDO_PERIODE) & (e.index <= fin)]
    return lignes_serie(flux / e * 100, "taux_compensation_carbone") + lignes_serie(e - flux, "bilan_net_ges_teqco2")


def main():
    x, nom = export()
    conso, enr, g = (onglet(x, ONGLETS[k]) for k in ("conso", "enr", "ges"))
    lignes = consommation(conso) + renouvelables(enr) + ges(g)
    lignes += dependance(conso) + couverture(conso, enr) + intensite(conso, g) + bilan_carbone(g)
    flux = flux_energie(conso)
    df = ecrire_indicateurs(lignes, "orecan")
    flux.to_csv(PROCESSED / "flux_energie.csv", sep=SEP, index=False, encoding="utf-8", lineterminator="\n")
    journal("orecan", f"{millesime(x)} ; consommation et GES {conso.Annee.min()}–{conso.Annee.max()}, "
                      f"EnR {int(enr.Annee.min())}–{int(enr.Annee.max())}",
            len(lignes), "https://www.orecan.fr/", f"export {nom} déposé à la main, maille EPCI")
    resume(df, "orecan")


if __name__ == "__main__":
    main()
