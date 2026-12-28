"""
Tests de la page « L'essentiel » (scripts/essentiel.py). Les conditions sont vérifiées sur des séries fixes : une mise à
jour des données qui retire un message ne doit pas faire échouer les tests, donc la publication.
Usage : python -m pytest tests/test_essentiel.py
"""
import re
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import commun  # noqa: E402
import essentiel  # noqa: E402

TOUS = ["renouvelable", "ges", "energie", "sols", "eau", "deplacements", "mer"]


def series():
    """Valeurs de NCPA au 28 décembre 2026, arrondies."""
    return {
        "prod_enr_orecan_mwh": {2010: 43314, 2024: 58203},
        "ges_orecan_teqco2": {2010: 589033, 2023: 502013},
        "ges_orecan_industrie": {2023: 302282}, "ges_orecan_routier": {2023: 103855},
        "ges_orecan_procedes": {2023: 167416},
        "conso_energie_orecan_mwh": {2010: 1399000, 2023: 1278000}, "conso_petrole_mwh": {2023: 711000},
        "conso_enaf_ha": dict(zip(range(2011, 2025), [26.59, 29.3, 29.8, 21.23, 23.84, 23.71, 38.86, 36.31, 33.73, 16.11,
                                                      32.94, 19.52, 13.28, 9.34])),
        "jours_secheresse_alerte": dict(zip(range(2010, 2027), [0, 0, 65, 0, 0, 0, 0, 175, 0, 43, 0, 0, 93, 92, 0, 0, 126])),
        "part_navettes_voiture": {2012: 80.6, 2017: 83.6, 2023: 82.6},
        "part_travail_commune": {2012: 27.0, 2017: 25.4, 2023: 21.8},
        "part_eaip_sm": {2026: 27.41},
    }


def cibles():
    lignes = [("prod_enr_orecan_mwh", 2030, 506), ("prod_enr_orecan_mwh", 2050, 655), ("ges_orecan_teqco2", 2030, -28),
              ("ges_orecan_teqco2", 2050, -48), ("conso_energie_orecan_mwh", 2030, -12)]
    return pd.DataFrame([{"indicateur": i, "annee_ref": "2010", "annee": str(a), "evolution": str(e)} for i, a, e in lignes])


def phrases():
    return commun.lire_csv(commun.CONFIG / "messages_elus.csv")


def lancer(s=None, p=None, annee=2026):
    d = pd.DataFrame([{"code_insee": commun.SIREN_NCPA, "indicateur": i, "annee": str(a), "valeur": str(v)}
                      for i, x in (s or series()).items() for a, v in x.items()])
    return essentiel.messages(d, commun.definitions(), cibles(), phrases() if p is None else p, annee)


def test_les_sept_messages():
    affiches, alertes, erreurs = lancer()
    assert [m["id"] for m in affiches] == TOUS and not alertes and not erreurs
    m = {x["id"]: x for x in affiches}
    assert m["renouvelable"]["chiffre"] == "58 GWh" and "197 à cette date" in m["renouvelable"]["texte"]
    assert m["ges"]["chiffre"] == "−15 %" and "−18 % attendus" in m["ges"]["texte"] and "émet 60 %" in m["ges"]["texte"]
    assert m["ges"]["note"].startswith("33 % des émissions")
    assert m["energie"]["chiffre"] == "−8,6 %" and "56 %" in m["energie"]["texte"]
    assert m["sols"]["chiffre"] == "18,8 ha" and "27,9 ha" in m["sols"]["texte"] and "de 14 ha" in m["sols"]["texte"]
    assert m["eau"]["chiffre"] == "5 années sur 10" and "entre 2017 et 2026. En 2026, elles ont duré 126" in m["eau"]["texte"]
    assert m["deplacements"]["chiffre"] == "83 %" and "contre 27 % en 2012" in m["deplacements"]["texte"]
    assert m["mer"]["chiffre"] == "27 %"
    assert [x["etat"] for x in affiches] == ["retard", "retard", "ok"] + ["surveiller"] * 4


@pytest.mark.parametrize("message, ind, annee, valeur", [
    ("renouvelable", "prod_enr_orecan_mwh", 2024, 43000),        # ne dépasse plus 2010
    ("renouvelable", "prod_enr_orecan_mwh", 2024, 120000),       # plus de la moitié du niveau attendu
    ("ges", "ges_orecan_teqco2", 2023, 595000),                  # au-dessus de 2010
    ("ges", "ges_orecan_teqco2", 2023, 470000),                  # sous le repère
    ("ges", "ges_orecan_teqco2", 2023, 560000),                  # écart de plus de 10 %
    ("ges", "ges_orecan_routier", 2023, 310000),                 # l'industrie n'est plus première
    ("energie", "conso_energie_orecan_mwh", 2023, 1320000),      # au-dessus du repère
    ("energie", "conso_petrole_mwh", 2023, 600000),              # pétrole : moitié ou moins
    ("sols", "conso_enaf_ha", 2024, 60),                         # ne ralentit plus
    ("sols", "conso_enaf_ha", 2021, 5),                          # rythme visé atteint
    ("eau", "jours_secheresse_alerte", 2019, 0),                 # encore 4 années sur 10 : voir le test suivant
    ("deplacements", "part_navettes_voiture", 2023, 74.9),
    ("deplacements", "part_travail_commune", 2023, 27.5),
    ("mer", "part_eaip_sm", 2026, 24.9),
    ("mer", "part_eaip_sm", 2026, 33.4),
])
def test_phrase_contredite_retiree_et_signalee(message, ind, annee, valeur):
    s = series()
    s[ind][annee] = valeur
    if message == "eau":
        s[ind][2022] = 0                                         # 3 années sur 10
    affiches, alertes, erreurs = lancer(s)
    assert [m["id"] for m in affiches] == [t for t in TOUS if t != message]
    assert len(alertes) == 1 and f"« {message} » à relire" in alertes[0] and not erreurs
    alertes[0].encode("cp1252")                                  # console Windows


def test_eau_quatre_annees_suffisent():
    s = series()
    s["jours_secheresse_alerte"][2019] = 0
    assert "eau" in [m["id"] for m in lancer(s)[0]]


def test_eau_annee_en_cours_sans_restriction_ignoree():
    s = series()
    s["jours_secheresse_alerte"][2027] = 0
    texte = lambda annee: next(m for m in lancer(s, annee=annee)[0] if m["id"] == "eau")["texte"]
    assert "entre 2017 et 2026" in texte(2027)                   # janvier 2027 : pas encore une année calme
    assert "entre 2018 et 2027" in texte(2028)                   # 2027 terminée : elle compte
    s["jours_secheresse_alerte"][2027] = 12
    assert "En 2027, elles ont duré 12 jours" in texte(2027)


@pytest.mark.parametrize("ind", list(series()))
def test_serie_absente_retire_le_message(ind):
    s = series()
    del s[ind]
    affiches, alertes, erreurs = lancer(s)
    assert not erreurs
    if ind != "ges_orecan_routier":                              # sert seulement à comparer les secteurs
        assert len(affiches) == 6 and len(alertes) == 1 and "à relire" in alertes[0]
        alertes[0].encode("cp1252")


def test_non_publie_sans_alerte():
    p = phrases()
    p.loc[p.id == "ges", "publie"] = "non"
    s = series()
    s["ges_orecan_teqco2"][2023] = 595000
    affiches, alertes, erreurs = lancer(s, p)
    assert len(affiches) == 6 and not alertes and not erreurs


@pytest.mark.parametrize("colonne, valeur, attendu", [
    ("id", "inconnu", "inconnu de essentiel.py"), ("id", "ges", "en double"), ("texte", " ", "texte vide"),
    ("publie", "peut-être", "au lieu de oui ou non"), ("titre", "{prodution} GWh", "repères inconnus"),
    ("titre", "{production GWh", "mal écrits"), ("ordre", "", "ordre")])
def test_fichier_mal_rempli(colonne, valeur, attendu):
    p = phrases()
    p.loc[0, colonne] = valeur
    erreurs = lancer(p=p)[2]
    assert erreurs and attendu in " ".join(erreurs)


def test_ordre_du_fichier():
    p = phrases()
    p.loc[p.id == "mer", "ordre"] = "0"
    assert lancer(p=p)[0][0]["id"] == "mer"


def test_vraies_donnees():
    """Quelles que soient les valeurs du jour : fichier valide, chaque message publié est affiché ou signalé."""
    affiches, alertes, erreurs = essentiel.charger()
    p = phrases()
    assert not erreurs and len(affiches) + len(alertes) == (p.publie == "oui").sum()
    for m in affiches:
        assert not re.search(r"[{}]|nan|—", " ".join(m[c] for c in ("titre", "chiffre", "texte", "question", "note")))
        assert not re.search(r"\b(?!PCAET|NCPA)[A-Z]{3,}\b", " ".join(m[c] for c in ("titre", "texte", "question")))
