"""
Transports en commun : desserte un jour de semaine, d'après les horaires théoriques (GTFS) (actions MOB4.1, MOB4.3).

Source : base multimodale de la Région Normandie (transport.data.gouv.fr), qui réunit les trains régionaux
(Nomad Train), les cars régionaux (Nomad Car) et les réseaux urbains, dont Twisto (Caen la Mer).

- Jour de référence : parmi les mardis des six semaines qui suivent la collecte, le plus desservi dans NCPA (ce qui
  écarte les vacances scolaires et les jours fériés). Les lignes d'été ne sont donc comptées que si la collecte a lieu
  l'été : à comparer d'une année sur l'autre à la même saison.
- Arrêts desservis : noms d'arrêt distincts de la commune (les deux quais d'un même arrêt comptent pour un).
- Passages : arrêts de véhicules où l'on peut monter, ce jour-là (un car qui dessert trois arrêts de la commune
  compte trois passages).
- Lignes : lignes distinctes (réseau + numéro) qui desservent la commune ; NCPA : lignes distinctes du territoire.

Le GTFS ne décrit que l'offre à venir : chaque collecte ajoute son année et garde les années déjà publiées.

Couche web : couches/arrets_tc.geojson (un point par arrêt, avec ses lignes et ses passages du jour de référence).

Usage : python scripts/23_transports_gtfs.py
"""
from datetime import date, timedelta
import zipfile

import geopandas as gpd
import pandas as pd

from commun import (AUJOURDHUI, PROCESSED, RAW, SEP, SIREN_NCPA, codes, communes, contours_2154, ecrire_couche,
                    ecrire_indicateurs, journal, lignes_conservees, point, resume, telecharger)

URL = "https://transport.data.gouv.fr/resources/81942/download"
INDICATEURS = ["nb_arrets_tc", "passages_tc_jour", "lignes_tc", "passages_tc_1000hab"]


def lire(z: zipfile.ZipFile, f: str, **k) -> pd.DataFrame:
    return pd.read_csv(z.open(f), dtype=str, keep_default_na=False, **k)


def jours_actifs(z: zipfile.ZipFile, services: set[str], jours: list[date]) -> dict[str, set[str]]:
    """service_id → dates (AAAAMMJJ) parmi `jours` où il circule (calendar.txt et calendar_dates.txt)."""
    actifs = {s: set() for s in services}
    noms = z.namelist()
    if "calendar.txt" in noms:
        cal = lire(z, "calendar.txt")
        for r in cal[cal.service_id.isin(services)].itertuples():
            for j in jours:
                d = j.strftime("%Y%m%d")
                if r.start_date <= d <= r.end_date and getattr(r, j.strftime("%A").lower()) == "1":
                    actifs[r.service_id].add(d)
    if "calendar_dates.txt" in noms:
        cd = lire(z, "calendar_dates.txt")
        voulus = {j.strftime("%Y%m%d") for j in jours}
        for r in cd[cd.service_id.isin(services) & cd.date.isin(voulus)].itertuples():
            (actifs[r.service_id].add if r.exception_type == "1" else actifs[r.service_id].discard)(r.date)
    return actifs


def main():
    f = telecharger(URL, RAW / "gtfs" / "normandie.zip")
    z = zipfile.ZipFile(f)
    com = contours_2154().to_crs("EPSG:4326")
    nom = dict(communes().values)

    stops = lire(z, "stops.txt")
    stops = stops[stops.location_type.isin(["", "0"])]
    g = gpd.GeoDataFrame(stops, geometry=gpd.points_from_xy(stops.stop_lon.astype(float), stops.stop_lat.astype(float)),
                         crs="EPSG:4326")
    g = pd.DataFrame(gpd.sjoin(g, com, predicate="within").drop(columns=["geometry", "index_right"]))
    g["arret"] = g.stop_name.str.strip()
    ids = set(g.stop_id)
    st = pd.concat(c[c.stop_id.isin(ids)] for c in pd.read_csv(
        z.open("stop_times.txt"), dtype=str, keep_default_na=False, chunksize=2_000_000,
        usecols=lambda c: c in ("trip_id", "stop_id", "pickup_type")))
    if "pickup_type" not in st:
        st["pickup_type"] = ""
    st = st[st.pickup_type != "1"]
    trips = lire(z, "trips.txt")
    trips = trips[trips.trip_id.isin(st.trip_id)]
    routes = lire(z, "routes.txt")
    agences = lire(z, "agency.txt").set_index("agency_id").agency_name
    trips = trips.merge(routes[["route_id", "agency_id", "route_short_name", "route_type"]], on="route_id")
    trips["ligne"] = trips.agency_id.map(agences).str.split(" (", regex=False).str[0] + " " + trips.route_short_name

    debut = date.fromisoformat(AUJOURDHUI)
    mardis = [debut + timedelta(days=(1 - debut.weekday()) % 7 + 7 * k) for k in range(6)]
    actifs = jours_actifs(z, set(trips.service_id), mardis)
    x = st.merge(trips[["trip_id", "service_id", "ligne", "route_type"]], on="trip_id") \
          .merge(g[["stop_id", "code_insee", "arret", "stop_lon", "stop_lat"]], on="stop_id")
    par_jour = {d: x[x.service_id.map(lambda s: d in actifs[s])] for d in {d for v in actifs.values() for d in v}}
    if not par_jour:
        raise SystemExit("GTFS : aucun service les six prochains mardis (jeu périmé ?)")
    jour = max(sorted(par_jour), key=lambda d: len(par_jour[d]))
    j = par_jour[jour]
    jour_iso = f"{jour[:4]}-{jour[4:6]}-{jour[6:]}"

    annee = int(AUJOURDHUI[:4])
    pop = pd.read_csv(PROCESSED / "indicateurs.csv", sep=SEP, dtype={"code_insee": str})
    pop = pop[pop.indicateur == "population"].sort_values("annee").groupby("code_insee").valeur.last().astype(float)
    arrets = j.groupby("code_insee").arret.nunique()
    passages = j.groupby("code_insee").size()
    lignes_c = j.groupby("code_insee").ligne.nunique()
    lignes = []
    for c in codes() + [SIREN_NCPA]:
        n = (arrets.sum(), len(j), j.ligne.nunique()) if c == SIREN_NCPA else \
            (arrets.get(c, 0), passages.get(c, 0), lignes_c.get(c, 0))
        lignes += [{"code_insee": c, "indicateur": "nb_arrets_tc", "annee": annee, "valeur": n[0]},
                   {"code_insee": c, "indicateur": "passages_tc_jour", "annee": annee, "valeur": n[1]},
                   {"code_insee": c, "indicateur": "lignes_tc", "annee": annee, "valeur": n[2]},
                   {"code_insee": c, "indicateur": "passages_tc_1000hab", "annee": annee,
                    "valeur": n[1] / pop[c] * 1000 if pop.get(c) else None}]
    lignes += lignes_conservees(INDICATEURS, {annee})
    df = ecrire_indicateurs(lignes, "gtfs_normandie")

    mode = lambda t, l: "train" if t == "2" else "car" if l.startswith("Nomad Car") else "bus"
    entites = []
    for (c, a), s in j.groupby(["code_insee", "arret"]):
        modes = {mode(t, l) for t, l in zip(s.route_type, s.ligne)}
        entites.append(point(s.stop_lon.astype(float).mean(), s.stop_lat.astype(float).mean(), {
            "id": f"{c}-{a}", "nom": a, "commune": nom[c], "lignes": sorted(set(s.ligne)), "passages": len(s),
            "cat": "train" if "train" in modes else "car" if "car" in modes else "bus"}))
    ecrire_couche("arrets_tc", entites)
    journal("gtfs_normandie", f"mardi {jour_iso} (horaires théoriques au {AUJOURDHUI})", len(lignes), URL,
            f"{len(entites)} arrêts desservis, {len(j)} passages, lignes : {', '.join(sorted(set(j.ligne)))}")
    resume(df, "gtfs_normandie")


if __name__ == "__main__":
    main()
