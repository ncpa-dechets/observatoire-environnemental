"""
Assainissement collectif : stations de traitement des eaux usées (STEU), capacité, charge, conformité, communes raccordées.

- Source : portail de l'assainissement collectif (ministère de la Transition écologique), base des eaux résiduaires
  urbaines (ERU, outil ROSEAU). Le formulaire « accéder à la base de données » poste vers
  /controllers/GetDataExportSteuHandler.php : un export CSV (séparateur « | ») par département et par année, 2016–.
  Une ligne par station, avec la liste des communes raccordées (« 14046 : Bavent | 14724 : Varaville »).
- Une station est comptée dans sa commune d'implantation (code INSEE de la base), comme les prélèvements BNPE : sa
  capacité n'est jamais recopiée sur chaque commune raccordée. Les stations hors NCPA qui reçoivent des eaux de NCPA
  figurent sur la carte, pas dans les indicateurs.
- Conformité : jusqu'en 2022, conformité nationale (directive ERU) ; depuis 2023, conformité réglementaire (toutes
  les prescriptions de l'arrêté local). Performance avant 2023 : aucun « Non » parmi DBO, DCO, NGL, PT.
  Une station est conforme si elle l'est en équipement et en performance ; une conformité inconnue (« Inc », vide)
  ne la rend ni conforme ni non conforme : elle sort du calcul de la part conforme.
- Assainissement non collectif (SPANC) et indicateurs de service (SISPEA) : NCPA est l'unique service. Les extractions
  SISPEA (data.ofb.fr) refusent les téléchargements automatisés : non collectées ici (voir ROADMAP).

Couche web : couches/step.geojson (dernière année).

Usage : python scripts/27_assainissement.py
"""
import io
import re

import pandas as pd

from commun import (AUJOURDHUI, RAW, SIREN_NCPA, _session, codes, communes, ecrire_couche, ecrire_indicateurs,
                    journal, point, resume)

PORTAIL = "https://www.assainissement.developpement-durable.gouv.fr"
EXPORT = PORTAIL + "/controllers/GetDataExportSteuHandler.php"
FORMULAIRE = {"bassin": "SEINE-NORMANDIE", "region": "NORMANDIE", "departement": "14", "format": "csv",
              "tranche": "ALL", "confEquip": "ALL", "confPerf": "ALL", "confTsec": "ALL"}
PREMIERE = 2016
DOSSIER = RAW / "assainissement"
PERF_AVANT_2023 = ["Conformité ERU STEU perf DBO", "Conformité ERU STEU perf DCO", "Conformité ERU STEU perf NGL",
                   "Conformité ERU STEU perf PT"]


def export(annee: int) -> pd.DataFrame | None:
    """Export ERU du Calvados pour une année ; None si l'année n'est pas (encore) publiée."""
    r = _session.post(EXPORT, files={k: (None, v) for k, v in {**FORMULAIRE, "annee": str(annee)}.items()},
                      timeout=300)
    if r.status_code == 500:            # année non publiée : le portail répond par une erreur serveur
        return None
    r.raise_for_status()
    texte = r.text.lstrip("﻿").strip()
    if "|" not in texte.split("\n", 1)[0]:
        return None
    DOSSIER.mkdir(parents=True, exist_ok=True)
    (DOSSIER / f"eru_{annee}_14.csv").write_text(texte, encoding="utf-8")
    t = pd.read_csv(io.StringIO(texte), sep="|", dtype=str, keep_default_na=False)
    t.columns = [c.strip() for c in t.columns]
    obligatoires = ["Code du STEU", "Nom du STEU", "Code INSEE commune implantation", "Capacité nominale en EH",
                    "Charge maximale entrante (EH)", "Commune raccordée", f"Etat du STEU en {annee}"]
    manque = [c for c in obligatoires if c not in t.columns]
    if manque:
        raise SystemExit(f"ERU {annee} : colonnes absentes {manque}")
    return t


def oui_non(x: str):
    x = (x or "").strip().lower()
    return True if x == "oui" else False if x == "non" else None


def conformite(t: pd.DataFrame, annee: int) -> pd.DataFrame:
    if annee >= 2023:
        equip = t["Conformité réglementaire équipement STEU"].map(oui_non)
        perf = t["Conformité globale STEU réglementaire performances"].map(oui_non)
    else:
        equip = t["Conformité ERU équipement STEU"].map(oui_non)
        p = t[PERF_AVANT_2023].apply(lambda col: col.map(oui_non))
        perf = p.apply(lambda r: False if (r == False).any() else True if (r == True).any() else None, axis=1)  # noqa: E712
    globale = [False if e is False or q is False else True if e and q else None for e, q in zip(equip, perf)]
    return pd.DataFrame({"equip": equip, "perf": perf, "conforme": globale}, index=t.index)


def raccordees(x: str) -> list[str]:
    return re.findall(r"\b(\d[\dAB]\d{3})\s*:", x or "")


def nombre(x: str) -> float:
    try:
        return float(str(x).replace(",", ".").replace(" ", ""))
    except ValueError:
        return float("nan")


def main():
    cs, noms = codes(), dict(communes().values)
    lignes, derniere, stations = [], None, None
    for annee in range(PREMIERE, int(AUJOURDHUI[:4])):
        t = export(annee)
        if t is None:
            if derniere is None:
                raise SystemExit(f"ERU {annee} : export impossible")
            print(f"  {annee} : pas encore publiée")
            break
        t = t[t[f"Etat du STEU en {annee}"].str.strip().str.lower() == "en service"].copy()
        t = pd.concat([t, conformite(t, annee)], axis=1)
        t["cap"] = t["Capacité nominale en EH"].map(nombre)
        t["charge"] = t["Charge maximale entrante (EH)"].map(nombre)
        t["communes"] = t["Commune raccordée"].map(raccordees)
        t["ncpa"] = t["Code INSEE commune implantation"].isin(cs)
        servies = t[t.communes.map(lambda l: bool(set(l) & set(cs)))]
        n = t[t.ncpa]

        def par_commune(serie: pd.Series, defaut) -> pd.Series:
            return serie.groupby(n["Code INSEE commune implantation"]).sum().reindex(cs, fill_value=defaut)

        nb = par_commune(pd.Series(1, index=n.index), 0)
        cap = par_commune(n.cap, 0)
        charge = par_commune(n.charge, 0)
        non_conf = par_commune((n.conforme == False).astype(int), 0)  # noqa: E712
        connue = n[n.conforme.notna()]
        cap_connue = connue.cap.groupby(connue["Code INSEE commune implantation"]).sum()
        cap_conf = connue[connue.conforme == True].cap.groupby(connue["Code INSEE commune implantation"]).sum()  # noqa: E712
        for c in cs + [SIREN_NCPA]:
            total = c == SIREN_NCPA
            v = {"nb_step": nb.sum() if total else nb[c], "capacite_step_eh": cap.sum() if total else cap[c],
                 "charge_max_step_eh": charge.sum() if total else charge[c],
                 "nb_step_non_conformes": non_conf.sum() if total else non_conf[c]}
            k = v["capacite_step_eh"]
            v["taux_charge_step"] = v["charge_max_step_eh"] / k * 100 if k else None
            cc = cap_connue.sum() if total else cap_connue.get(c, 0)
            v["part_capacite_step_conforme"] = (cap_conf.sum() if total else cap_conf.get(c, 0)) / cc * 100 if cc else None
            lignes += [{"code_insee": c, "indicateur": i, "annee": annee, "valeur": x} for i, x in v.items()]
        rac = sorted({c for l in t.communes for c in l} & set(cs))
        lignes.append({"code_insee": SIREN_NCPA, "indicateur": "nb_communes_raccordees", "annee": annee,
                       "valeur": len(rac)})
        derniere, stations = annee, servies
        print(f"  {annee} : {len(n)} stations dans NCPA, {len(servies) - len(n)} hors NCPA qui en reçoivent les eaux, "
              f"{len(rac)} communes raccordées")
    if derniere is None:
        raise SystemExit("ERU : aucun export lisible")
    df = ecrire_indicateurs(lignes, "eru_steu")

    def etat(x):
        return "conforme" if x is True else "non_conforme" if x is False else "inconnue"
    entites = []
    for _, r in stations.iterrows():
        lat, lon = nombre(r["Latitude du STEU (WGS84)"]), nombre(r["Longitude du STEU (WGS84)"])
        if lat != lat or lon != lon:
            continue
        rac = [noms.get(c, c) for c in r.communes if c in cs]
        autres = len([c for c in r.communes if c not in cs])
        entites.append(point(lon, lat, {
            "id": r["Code du STEU"], "nom": r["Nom du STEU"].strip(), "commune": r["Commune implantation"].strip().title(),
            "hors_ncpa": not r.ncpa, "capacite": r.cap, "charge": r.charge,
            "taux": round(r.charge / r.cap * 100) if r.cap else None, "annee": derniere,
            "equipement": etat(r.equip), "performance": etat(r.perf), "cat": etat(r.conforme),
            "cause": r.get("Cause de non conformité", "").strip(), "mise_en_service": r["Date de mise en service du STEU"][:4],
            "maitre_ouvrage": r["Maître ouvrage"].strip().title(), "exploitant": r["Exploitant"].strip(),
            "filiere": r["Filière eau principale"].strip(), "raccordees": rac, "autres_communes": autres}))
    ecrire_couche("step", entites)
    journal("eru_steu", f"exports ERU {PREMIERE}–{derniere}", len(lignes), PORTAIL + "/pages/data/basededonneesteu.php",
            f"{len(entites)} stations sur la carte ; conformité réglementaire depuis 2023, nationale avant")
    resume(df, "eru_steu")


if __name__ == "__main__":
    main()
