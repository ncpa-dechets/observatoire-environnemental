"""
Surfaces exposées aux aléas, d'après les couches WFS de Géorisques (BRGM, DGPR).

- Retrait-gonflement des argiles : carte d'exposition du BRGM (ALEARG_REALISE), champ `id` = niveau d'exposition
  (1 faible, 2 moyen, 3 fort). Hors des polygones, l'exposition est « a priori nulle ».
- Enveloppes approchées des inondations potentielles (EAIP, évaluation préliminaire des risques d'inondation de 2011) :
  débordement de cours d'eau et ruissellement (EAIP_CE_GE), submersion marine (EAIP_SM_GE). Ce sont des enveloppes des
  phénomènes extrêmes, pas des zonages réglementaires : elles majorent la zone réellement inondable.

Les polygones sont fusionnés avant le calcul : la part NCPA est recalculée sur l'union, jamais moyennée.

Usage : python scripts/16_aleas_georisques.py
"""
import json

import geopandas as gpd

from commun import AUJOURDHUI, LAMBERT93, RAW, SIREN_NCPA, contours_2154, ecrire_indicateurs, get_json, journal, resume

GEORISQUES = "https://www.georisques.gouv.fr/services"
BRGM = "https://mapsref.brgm.fr/wxs/georisques/risques"
MAXI = 5000
COUCHES = {
    "part_rga_moyen_fort": (GEORISQUES, "ms:ALEARG_REALISE", lambda g: g[g["id"].isin(["2", "3"])]),
    "part_eaip_ce": (BRGM, "ms:EAIP_CE_GE", lambda g: g),
    "part_eaip_sm": (BRGM, "ms:EAIP_SM_GE", lambda g: g),
}


def couche(wfs: str, typename: str, bbox) -> gpd.GeoDataFrame:
    p = {"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature", "TYPENAMES": typename, "COUNT": MAXI,
         "OUTPUTFORMAT": "geojson", "SRSNAME": "EPSG:2154",
         "BBOX": f"{bbox[0]:.0f},{bbox[1]:.0f},{bbox[2]:.0f},{bbox[3]:.0f},urn:ogc:def:crs:EPSG::2154"}
    entites = get_json(wfs, p)["features"]
    if len(entites) >= MAXI:
        raise SystemExit(f"{typename} : {MAXI} entités, la réponse est peut-être tronquée")
    for f in entites:                       # géométries en double (WKB à plusieurs échelles) : inutiles et lourdes
        f["properties"] = {k: v for k, v in f["properties"].items() if not k.startswith("geom_")}
    dossier = RAW / "georisques_aleas" / AUJOURDHUI
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / f"{typename.split(':')[1]}.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": entites}, ensure_ascii=False), encoding="utf-8")
    g = gpd.GeoDataFrame.from_features(entites, crs=LAMBERT93)
    g["geometry"] = g.geometry.make_valid()
    return g


def main():
    annee = int(AUJOURDHUI[:4])
    com = contours_2154()
    ncpa = com.dissolve().geometry.iloc[0]
    emprise = ncpa.buffer(500).bounds
    lignes, notes = [], []
    for ind, (wfs, typename, filtre) in COUCHES.items():
        g = couche(wfs, typename, emprise)
        if typename == "ms:ALEARG_REALISE":
            niveaux = set(g["id"])
            if niveaux - {"1", "2", "3"}:
                raise SystemExit(f"Argiles : niveaux d'exposition inattendus {sorted(niveaux)}")
            notes.append(f"argiles : niveaux {', '.join(sorted(niveaux))}")
        expo = filtre(g).union_all() if len(filtre(g)) else None
        for c, geom in zip(com.code_insee, com.geometry):
            v = geom.intersection(expo).area / geom.area * 100 if expo is not None else 0.0
            lignes.append({"code_insee": c, "indicateur": ind, "annee": annee, "valeur": v})
        v = ncpa.intersection(expo).area / ncpa.area * 100 if expo is not None else 0.0
        lignes.append({"code_insee": SIREN_NCPA, "indicateur": ind, "annee": annee, "valeur": v})
        print(f"  {typename:<20} {len(g)} entités, NCPA {v:.1f} %")
    out = ecrire_indicateurs(lignes, "georisques_aleas")
    journal("georisques_aleas", f"couches au {AUJOURDHUI}", len(lignes), f"{GEORISQUES} ; {BRGM}", " ; ".join(notes))
    resume(out, "georisques_aleas")


if __name__ == "__main__":
    main()
