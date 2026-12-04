"""
Risques par commune, API Géorisques v1 : CatNat (GASPAR), risques recensés, ICPE, CASIAS, radon,
cavités souterraines (BD Cavités) et mouvements de terrain (BD MVT).

Les surfaces exposées (argiles, enveloppes des inondations) sont calculées par 16_aleas_georisques.py.

Sorties : indicateurs.csv (format long) et couches/icpe.geojson (points des installations classées).

Usage : python scripts/03_georisques.py
"""
import json
import re

from commun import (AUJOURDHUI, COUCHES, RAW, SIREN_NCPA, codes, ecrire_indicateurs, get_json,
                    journal, reparer_texte, resume)

API = "https://georisques.gouv.fr/api/v1"
INONDATION = re.compile(r"inondation|submersion|chocs m[ée]caniques", re.I)
PAUSE = 0.25   # l'API limite le nombre d'appels par seconde


def pages(chemin: str, insee: str, taille: int = 100) -> list[dict]:
    donnees, page = [], 1
    while True:
        r = get_json(f"{API}/{chemin}", {"code_insee": insee, "page": page, "page_size": taille}, pause=PAUSE)
        donnees += r.get("data", [])
        if page >= (r.get("total_pages") or 1):
            return donnees
        page += 1


def main():
    annee = AUJOURDHUI[:4]
    lignes, icpe, brut = [], [], {}
    for insee in codes():
        catnat = pages("gaspar/catnat", insee)
        arretes = {a["code_national_catnat"] for a in catnat}
        inond = {a["code_national_catnat"] for a in catnat if INONDATION.search(a.get("libelle_risque_jo") or "")}

        risques = get_json(f"{API}/gaspar/risques", {"code_insee": insee}, pause=PAUSE).get("data", [])
        nb_risques = sum(len(r.get("risques_detail") or []) for r in risques)

        installations = pages("installations_classees", insee)
        installations = [i for i in installations if i.get("codeInsee") == insee]
        casias = get_json(f"{API}/ssp/casias", {"code_insee": insee, "page_size": 1}, pause=PAUSE)
        radon = get_json(f"{API}/radon", {"code_insee": insee}, pause=PAUSE).get("data", [])
        classe = int(radon[0]["classe_potentiel"]) if radon and radon[0].get("classe_potentiel") else None
        cavites = get_json(f"{API}/cavites", {"code_insee": insee, "page_size": 1}, pause=PAUSE).get("results")
        mvt = get_json(f"{API}/mvt", {"code_insee": insee, "page_size": 1}, pause=PAUSE).get("results")

        brut[insee] = {"catnat": catnat, "risques": risques, "icpe": installations,
                       "casias": casias.get("results"), "radon": radon, "cavites": cavites, "mvt": mvt}
        for ind, v in {"nb_catnat": len(arretes), "nb_catnat_inondation": len(inond), "nb_risques": nb_risques,
                       "nb_icpe": len(installations), "nb_casias": casias.get("results"), "radon": classe,
                       "nb_cavites": cavites, "nb_mvt": mvt}.items():
            lignes.append({"code_insee": insee, "indicateur": ind, "annee": annee, "valeur": v})
        for i in installations:
            if i.get("longitude") is None or i.get("latitude") is None:
                continue
            icpe.append({"type": "Feature",
                         "geometry": {"type": "Point", "coordinates": [round(i["longitude"], 5), round(i["latitude"], 5)]},
                         "properties": {"nom": reparer_texte(i.get("raisonSociale")), "regime": i.get("regime"),
                                        "seveso": i.get("statutSeveso"), "etat": reparer_texte(i.get("etatActivite")),
                                        "code_insee": insee, "aiot": i.get("codeAIOT")}})
        print(f"  {insee} : {len(arretes)} CatNat, {len(installations)} ICPE, radon {classe}, {cavites} cavités, {mvt} mvt")

    # NCPA : somme pour les dénombrements, maximum pour les classes et le nombre de risques
    par = {}
    for l in lignes:
        par.setdefault(l["indicateur"], []).append(l["valeur"])
    for ind, vals in par.items():
        if any(v is None for v in vals):
            v, statut = None, "partiel"
        else:
            v, statut = (max(vals) if ind in ("radon", "nb_risques") else sum(vals)), ""
        lignes.append({"code_insee": SIREN_NCPA, "indicateur": ind, "annee": annee, "valeur": v, "statut": statut})

    dossier = RAW / "georisques"
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / f"{AUJOURDHUI}.json").write_text(json.dumps(brut, ensure_ascii=False), encoding="utf-8")
    COUCHES.mkdir(parents=True, exist_ok=True)
    (COUCHES / "icpe.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": icpe},
                                                     ensure_ascii=False), encoding="utf-8")
    df = ecrire_indicateurs(lignes, "georisques")
    journal("georisques", f"situation au {AUJOURDHUI}", len(lignes), API, f"{len(icpe)} ICPE localisées")
    resume(df, "georisques")


if __name__ == "__main__":
    main()
