"""
Climat observé, émissions de polluants et de gaz à effet de serre.

- Climat : Météo-France, données climatologiques mensuelles du Calvados. Aucune station de NCPA ne mesure la
  température sur une longue période : les températures viennent de Caen-Carpiquet (14137001, à 25 km, depuis 1950),
  le cumul de pluie de Dozulé (14229001, dans NCPA, depuis 1968). Une année compte si ses douze mois sont complets
  (au plus trois jours manquants par mois) ; l'année en cours est écartée. Valeurs pour NCPA seulement (agrégation
  « territoire ») : une station n'est pas une commune.
- Air : Atmo Normandie, inventaire des émissions de polluants par EPCI (format Secten, années d'inventaire de 2005
  à la dernière publiée), en tonnes. Le service WFS publie une couche par année : la liste est lue à chaque collecte.
  NCPA seulement : l'inventaire n'est pas diffusé à la commune.
- Gaz à effet de serre : inventaire territorialisé du CITEPA pour 2016 (ADEME), en tonnes équivalent CO₂, par
  commune et par secteur. Transports internationaux et CO₂ de la biomasse exclus, comme dans les PCAET. Les anciennes
  communes fusionnées depuis (Gerrots → Victot-en-Auge) sont rattachées par les prédécesseurs du COG. Ordre de grandeur : le CITEPA
  prévient que la valeur communale n'a de sens qu'agrégée à l'EPCI.

Usage : python scripts/24_climat_air_ges.py
"""
import calendar
import io
import re

import pandas as pd

from commun import (AUJOURDHUI, PROCESSED, RAW, SEP, SIREN_NCPA, session, codes, ecrire_indicateurs, get_json,
                    journal, resume, telecharger)

ANNEE = int(AUJOURDHUI[:4])

# ---------------------------------------------------------------- climat
MF = "https://meteofrance.s3.sbg.io.cloud.ovh.net/data/synchro_ftp/BASE/MENS/MENSQ_14_{}.csv.gz"
# les deux fichiers changent de nom chaque année (previous-1950-<n-2>, latest-<n-1>-<n>) : on les lit dans la liste
# des ressources du jeu sur data.gouv.fr ; les noms ci-dessous ne servent qu'en repli, si la liste est illisible
JEU_MF = "https://www.data.gouv.fr/api/1/datasets/6569b3d7d193b4daf2b43edc/"
MF_REPLI = [MF.format(p) for p in ("previous-1950-2024", "latest-2025-2026")]
TEMPERATURE, PLUIE = "14137001", "14229001"
REFERENCE = (1961, 1990)


def fichiers_meteofrance() -> list[str]:
    """URL des fichiers mensuels du Calvados : série longue depuis 1950 et années récentes."""
    try:
        urls = [r["url"] for r in get_json(JEU_MF)["resources"]]
    except (SystemExit, KeyError) as e:
        print(f"  Météo-France : liste des fichiers illisible ({e}), noms de repli {MF_REPLI}")
        return MF_REPLI
    long = [u for u in urls if re.search(r"/MENSQ_14_previous-1950-\d{4}\.csv\.gz$", u)]
    recent = [u for u in urls if re.search(r"/MENSQ_14_latest-\d{4}-\d{4}\.csv\.gz$", u)]
    if len(long) != 1 or len(recent) != 1:
        print(f"  Météo-France : fichiers du Calvados introuvables dans le jeu ({long + recent}), noms de repli")
        return MF_REPLI
    return long + recent


def climat():
    fichiers = [telecharger(u, RAW / "climat" / u.rsplit("/", 1)[1]) for u in fichiers_meteofrance()]
    m = pd.concat([pd.read_csv(f, sep=";", dtype={"NUM_POSTE": str},
                               usecols=["NUM_POSTE", "AAAAMM", "TM", "NBTM", "RR", "NBRR", "NBJTX25", "NBJGELEE"])
                   for f in fichiers]).drop_duplicates(["NUM_POSTE", "AAAAMM"], keep="last")
    m["an"], m["mois"] = m.AAAAMM // 100, m.AAAAMM % 100
    m["jours"] = [calendar.monthrange(a, mo)[1] for a, mo in zip(m.an, m.mois)]
    m = m[m.an < ANNEE]

    def annuel(poste, champ, nb, agg):
        x = m[(m.NUM_POSTE == poste) & m[champ].notna() & (m[nb] >= m.jours - 3)]
        g = x.groupby("an")
        if agg == "moyenne":                        # moyenne des mois pondérée par leur nombre de jours
            v = g.apply(lambda d: (d[champ] * d.jours).sum() / d.jours.sum(), include_groups=False)
        else:
            v = g[champ].sum()
        return v[g.size() == 12]

    tm = annuel(TEMPERATURE, "TM", "NBTM", "moyenne")
    ref = tm.loc[REFERENCE[0]:REFERENCE[1]]
    if len(ref) != REFERENCE[1] - REFERENCE[0] + 1:
        raise SystemExit(f"Climat : période de référence incomplète ({len(ref)} ans)")
    series = {"temp_moyenne_c": tm, "ecart_temp_1961_1990": tm - ref.mean(),
              "jours_chauds_25": annuel(TEMPERATURE, "NBJTX25", "NBTM", "somme"),
              "jours_gel": annuel(TEMPERATURE, "NBJGELEE", "NBTM", "somme"),
              "cumul_pluie_mm": annuel(PLUIE, "RR", "NBRR", "somme")}
    lignes = [{"code_insee": SIREN_NCPA, "indicateur": i, "annee": int(a), "valeur": v}
              for i, s in series.items() for a, v in s.items()]
    df = ecrire_indicateurs(lignes, "meteofrance")
    journal("meteofrance", f"températures {tm.index.min()}–{tm.index.max()} (Caen-Carpiquet), "
                           f"pluie {series['cumul_pluie_mm'].index.min()}–{series['cumul_pluie_mm'].index.max()} (Dozulé)",
            len(lignes), MF.format("…"), f"moyenne {REFERENCE[0]}–{REFERENCE[1]} : {ref.mean():.2f} °C")
    resume(df, "meteofrance")


# ---------------------------------------------------------------- air
ATMO = "https://api.atmonormandie.fr/index.php/lizmap/service/"
ATMO_P = {"repository": "emissions", "project": "emi_normandie_epci", "SERVICE": "WFS"}
POLLUANTS = {"nox": "emissions_nox_t", "pm10": "emissions_pm10_t", "pm25": "emissions_pm25_t",
             "nh3": "emissions_nh3_t", "covnm": "emissions_covnm_t", "so2": "emissions_so2_t"}


def air():
    cap = session.get(ATMO, params={**ATMO_P, "VERSION": "1.1.0", "REQUEST": "GetCapabilities"}, timeout=90)
    cap.raise_for_status()
    couches = sorted(set(re.findall(r"emi_normandie_epci_(\d{4})", cap.text)))
    if not couches:
        raise SystemExit("Atmo Normandie : aucune couche d'inventaire dans les capacités WFS")
    lignes = []
    for a in couches:
        r = session.get(ATMO, params={**ATMO_P, "VERSION": "1.1.0", "REQUEST": "GetFeature",
                                       "TYPENAME": f"emi_normandie_epci_{a}", "OUTPUTFORMAT": "CSV",
                                       "PROPERTYNAME": "code_epci,annee_inv," + ",".join(f"{p}_kg" for p in POLLUANTS)},
                         timeout=120)
        r.raise_for_status()
        t = pd.read_csv(io.StringIO(r.text), dtype={"code_epci": str})
        n = t[t.code_epci == SIREN_NCPA]
        if len(n) != 1 or str(n.annee_inv.iloc[0]) != a:
            raise SystemExit(f"Atmo Normandie {a} : ligne NCPA introuvable ou année incohérente")
        lignes += [{"code_insee": SIREN_NCPA, "indicateur": ind, "annee": int(a), "valeur": n[f"{p}_kg"].iloc[0] / 1000}
                   for p, ind in POLLUANTS.items()]
    df = ecrire_indicateurs(lignes, "atmo_normandie")
    journal("atmo_normandie", f"inventaires {', '.join(couches)}", len(lignes), ATMO + "?repository=emissions",
            "émissions de l'EPCI, non diffusées à la commune")
    resume(df, "atmo_normandie")


# ---------------------------------------------------------------- gaz à effet de serre
IGT = "https://data.ademe.fr/data-fair/api/v1/datasets/igt-pouvoir-de-rechauffement-global/lines"
SECTEURS = {"Résidentiel": "ges_residentiel", "Tertiaire": "ges_tertiaire", "Routier": "ges_routier",
            "Autres_transports": "ges_autres_transports", "Agriculture": "ges_agriculture",
            "Industrie_hors-énergie": "ges_industrie", "Energie": "ges_energie", "Déchets": "ges_dechets"}
ANNEE_IGT = 2016
COG_PRECEDENTS = "https://api.insee.fr/metadonnees/geo/commune/{}/precedents"


def ges():
    passage = {}                                   # code de 2016 (ancienne commune comprise) → code actuel
    for c in codes():
        r = session.get(COG_PRECEDENTS.format(c), headers={"Accept": "application/json"}, timeout=60)
        if r.status_code != 404:                   # 404 : commune sans prédécesseur
            r.raise_for_status()
            passage.update({p["code"]: c for p in r.json()})
        passage[c] = c
    d = get_json(IGT, {"qs": f"INSEE_commune:({' OR '.join(passage)})", "size": 1000})
    t = pd.DataFrame(d["results"])
    t["code_insee"] = t.INSEE_commune.map(passage)
    if set(codes()) - set(t.code_insee):
        raise SystemExit(f"CITEPA : communes absentes {sorted(set(codes()) - set(t.code_insee))}")
    s = t.groupby("code_insee")[list(SECTEURS)].sum().fillna(0)
    pop = pd.read_csv(PROCESSED / "indicateurs.csv", sep=SEP, dtype={"code_insee": str})
    pop = pop[(pop.indicateur == "population")].copy()
    pop["ecart"] = (pop.annee - ANNEE_IGT).abs()
    pop = pop.sort_values("ecart").groupby("code_insee").valeur.first().astype(float)    # population la plus proche de 2016

    lignes = []
    for c in codes() + [SIREN_NCPA]:
        v = s.sum() if c == SIREN_NCPA else s.loc[c]
        lignes.append({"code_insee": c, "indicateur": "ges_teqco2", "annee": ANNEE_IGT, "valeur": v.sum()})
        lignes.append({"code_insee": c, "indicateur": "ges_teqco2_hab", "annee": ANNEE_IGT, "valeur": v.sum() / pop[c]})
        lignes += [{"code_insee": c, "indicateur": ind, "annee": ANNEE_IGT, "valeur": v[k]} for k, ind in SECTEURS.items()]
    df = ecrire_indicateurs(lignes, "citepa_igt")
    anciens = sorted(set(t.INSEE_commune) - set(codes()))
    journal("citepa_igt", f"inventaire territorialisé {ANNEE_IGT}", len(lignes), IGT,
            f"anciennes communes rattachées : {', '.join(anciens) or 'aucune'}")
    resume(df, "citepa_igt")


def main():
    climat()
    air()
    ges()


if __name__ == "__main__":
    main()
