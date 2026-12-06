"""
Séquestration carbone : stocks et flux de carbone des sols, de la biomasse et des produits bois (ADEME, outil ALDO).

- Source : exports communaux de l'outil ALDO sur data.ademe.fr (API data-fair), un jeu « stocks » et trois jeux « flux ».
  Surfaces d'occupation du sol du CITEPA (millésime lu dans la description du jeu), stocks de référence par hectare
  (GIS Sol pour les sols, IGN pour la biomasse forestière), linéaire de haies, produits bois de la récolte locale.
- Stock (t C) = somme des stocks par occupation + produits bois (approche « récolte ») : vérifié à chaque collecte.
- Flux (t éq. CO₂/an, moyenne de la période de changements d'occupation) = changements d'occupation + accroissement
  net des forêts + produits bois (approche « récolte »), vérifié aussi. Signe de l'export ALDO conservé :
  positif = séquestration nette, négatif = émission nette (déstockage).
- Codes communaux : référentiel ADMIN EXPRESS 2018. Gerrots (14300) est rattachée à Victot-en-Auge (14743) par le COG.
- Contrôle : la somme des communes égale la ligne de NCPA du jeu « EPCI » publié par l'ADEME.
- Les années publiées s'ajoutent (`lignes_conservees`) : chaque nouveau millésime ALDO allonge la série.

Usage : python scripts/26_carbone_aldo.py
"""
import re

import pandas as pd

from commun import (SIREN_NCPA, code_actuel, codes, ecrire_indicateurs, get_json, journal, lignes_conservees,
                    resume)

API = "https://data.ademe.fr/data-fair/api/v1/datasets/"
STOCKS, STOCKS_EPCI = "aldo-stocks-de-carbone", "mbw0pe2oab7x714q56531vro"
FLUX1, FLUX1_EPCI = "aldo-flux-total-et-surfaces-converties", "zbdcpk04a40g6vj09j0957d8"
FLUX3 = "aldo-flux-annuels-lies-a-laccroissement-net-de-la-biomasse-en-forets"
TOLERANCE = 0.001

# détail du stock : préfixes des colonnes « <occupation>_stock_total_tc » de l'export
GROUPES_STOCK = {"forets": ("foret_",), "prairies": ("prairies_",), "cultures": ("cultures_",),
                 "zones_humides": ("zones_humides_",), "haies": ("haies_",), "sols_artif": ("sols_artificiels_",),
                 "vergers_vignes": ("vergers_", "vignes_")}


def lire(jeu: str, filtre: str) -> pd.DataFrame:
    d = get_json(API + jeu + "/lines", {"qs": filtre, "size": 200})
    if d["total"] > 200:
        raise SystemExit(f"ALDO {jeu} : {d['total']} lignes, pagination à prévoir")
    return pd.DataFrame(d["results"])


def millesime(jeu: str, motif: str) -> re.Match:
    desc = get_json(API + jeu).get("description", "")
    m = re.search(motif, desc)
    if not m:
        raise SystemExit(f"ALDO {jeu} : millésime introuvable dans la description ({motif})")
    return m


def par_commune(t: pd.DataFrame, colonnes: list[str]) -> pd.DataFrame:
    """Valeurs des communes actuelles de NCPA (anciennes communes additionnées), plus la ligne NCPA."""
    t = t.copy()
    t["code_insee"] = t.insee.map(code_actuel)
    t = t[t.code_insee.notna()]
    s = t.groupby("code_insee")[colonnes].sum()
    manquantes = set(codes()) - set(s.index)
    if manquantes:
        raise SystemExit(f"ALDO : communes absentes {sorted(manquantes)}")
    s.loc[SIREN_NCPA] = s.sum()
    return s


def ligne_epci(jeu: str) -> pd.DataFrame:
    """Ligne de NCPA dans un jeu publié à l'échelle des EPCI, indexée par le SIREN."""
    t = lire(jeu, SIREN_NCPA)
    t = t[t.epci.astype(str) == SIREN_NCPA].set_index("epci")
    if len(t) != 1:
        raise SystemExit(f"ALDO {jeu} : ligne NCPA introuvable")
    return t


def verifier(nom: str, a: pd.Series, b: pd.Series):
    ecart = (a - b).abs() / b.abs().clip(lower=1)
    if (ecart > TOLERANCE).any():
        raise SystemExit(f"ALDO, {nom} : décomposition incohérente {ecart[ecart > TOLERANCE].round(4).to_dict()}")


def main():
    an_stock = int(millesime(STOCKS, r"surfaces CITEPA ann[ée]e (\d{4})").group(1))
    debut, fin = map(int, millesime(FLUX1, r"changements de surface CITEPA (\d{4})\s*[-–]\s*(\d{4})").groups())

    # ---------------------------------------------------------------- stocks
    st = lire(STOCKS, f"epci:{SIREN_NCPA}")
    totaux = [c for c in st.columns if c.endswith("_stock_total_tc")]
    surfaces = [c for c in st.columns if c.endswith("_surface_ha")]
    s = par_commune(st, ["stock_tc", "produit_bois_recolte_total_tc", *totaux, *surfaces])
    detail = {k: s[[c for c in totaux if c.startswith(p)]].sum(axis=1) for k, p in GROUPES_STOCK.items()}
    detail["produits_bois"] = s.produit_bois_recolte_total_tc
    classees = {c for p in GROUPES_STOCK.values() for c in totaux if c.startswith(p)}
    if set(totaux) - classees:
        raise SystemExit(f"ALDO : occupations non classées {sorted(set(totaux) - classees)}")
    verifier("stock", sum(detail.values()), s.stock_tc)
    surface = s[surfaces].sum(axis=1)

    verifier("stock NCPA / jeu EPCI", s.stock_tc.loc[[SIREN_NCPA]], ligne_epci(STOCKS_EPCI).stock_tc)

    # ---------------------------------------------------------------- flux
    f1 = lire(FLUX1, f"epci:{SIREN_NCPA}")
    chg = [c for c in f1.columns if "_vers_" in c and c.endswith("_tco2e_an1")]
    f1 = par_commune(f1, ["flux_tco2e_an1", *chg])
    f3 = lire(FLUX3, f"epci:{SIREN_NCPA}")
    forets = [c for c in f3.columns if c.startswith("foret_") and c.endswith("_flux_tco2e_an1")]
    f3 = par_commune(f3, ["total_recolte_flux_tco2e_an1", *forets])
    flux = {"changements": f1[chg].sum(axis=1), "forets": f3[forets].sum(axis=1),
            "produits_bois": f3.total_recolte_flux_tco2e_an1}
    verifier("flux", sum(flux.values()), f1.flux_tco2e_an1)
    verifier("flux NCPA / jeu EPCI", f1.flux_tco2e_an1.loc[[SIREN_NCPA]], ligne_epci(FLUX1_EPCI).flux_tco2e_an1)

    # ---------------------------------------------------------------- lignes
    lignes = []
    for c in codes() + [SIREN_NCPA]:
        def ajout(ind, an, v):
            lignes.append({"code_insee": c, "indicateur": ind, "annee": an, "valeur": float(v)})
        ajout("stock_carbone_tc", an_stock, s.stock_tc[c])
        for k, v in detail.items():
            ajout(f"stock_carbone_{k}_tc", an_stock, v[c])
        ajout("stock_carbone_tc_ha", an_stock, s.stock_tc[c] / surface[c])
        ajout("flux_carbone_tco2e", fin, f1.flux_tco2e_an1[c])
        for k, v in flux.items():
            ajout(f"flux_carbone_{k}_tco2e", fin, v[c])
        ajout("flux_carbone_tco2e_ha", fin, f1.flux_tco2e_an1[c] / surface[c])
    ids = sorted({l["indicateur"] for l in lignes})
    lignes += lignes_conservees(ids, {an_stock, fin})
    df = ecrire_indicateurs(lignes, "ademe_aldo")
    negatifs = [c for c in codes() if f1.flux_tco2e_an1[c] < 0]
    anciens = sorted(set(st.insee) - set(codes()))
    journal("ademe_aldo", f"stocks {an_stock}, flux {debut}–{fin}", len(lignes), API + STOCKS,
            f"{len(negatifs)} communes en déstockage net ; codes 2018 rattachés : {', '.join(anciens) or 'aucun'}")
    resume(df, "ademe_aldo")


if __name__ == "__main__":
    main()
