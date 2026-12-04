"""
Recensement agricole 2020 (Agreste, ministère de l'Agriculture), données communales de la cartographie Géoclip.

Le service cartographique renvoie, pour chaque indicateur, un tableau de valeurs aligné sur la liste des communes
du COG 2020 (GC_refdata.php) ; l'empreinte `ctrlCodesMD5` des deux réponses vérifie l'alignement.
- exploitations, SAU, UGB, emplois (ETP hors prestataires) en 2020 ;
- SAU 2010 = SAU 2020 − variation absolue 2010–2020 publiée (géographie 2020).
Les valeurs couvertes par le secret statistique valent -99999 ; ces indicateurs n'en ont pas, le script s'arrête
sinon.

Lecture : tout est rattaché à la commune du siège de l'exploitation, pas à celle des terres. Une commune peut
ainsi avoir plus de SAU que de superficie, ou aucune exploitation et des champs cultivés.

Le serveur n'envoie pas le certificat intermédiaire de sa chaîne TLS : le script le télécharge à l'adresse
indiquée par le certificat (AIA) et l'ajoute aux autorités de certifi, sans désactiver la vérification.

Usage : python scripts/19_recensement_agricole.py
"""
import ssl

import certifi

from commun import RAW, SIREN_NCPA, _session, codes, ecrire_indicateurs, journal, resume

GEOCLIP = "https://stats.agriculture.gouv.fr/cartostat"
INTERMEDIAIRE = "http://crt.harica.gr/HARICA-GEANT-TLS-R1.cer"   # émetteur du certificat du serveur
SECRET = -99999
SERIES = {                       # indicateur Géoclip : (jeu, indicateur de l'observatoire, année)
    "nbexpl20": ("stru_2020_1", "nb_exploitations", 2020),
    "sau20": ("stru_2020_1", "sau_exploitations_ha", 2020),
    "sauevabs20": ("stru_2020_1", None, None),
    "ugbtot20": ("elev_2020_1", "ugb_total", 2020),
    "etp20": ("empl_2020_1", "etp_agricoles", 2020),
}


def autorites() -> str:
    f = RAW / "agreste" / "autorites.pem"
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        r = _session.get(INTERMEDIAIRE, timeout=60)
        r.raise_for_status()
        f.write_text(open(certifi.where(), encoding="utf-8").read() + "\n" + ssl.DER_cert_to_PEM_cert(r.content),
                     encoding="utf-8")
    return str(f)


def geoclip(page: str, params: dict, ca: str) -> dict:
    r = _session.get(f"{GEOCLIP}/{page}", params={**params, "lang": "fr"}, timeout=120, verify=ca)
    r.raise_for_status()
    try:
        return r.json()["content"]
    except ValueError:
        raise SystemExit(f"Géoclip {page} {params} : réponse non JSON (HTTP {r.status_code})")


def main():
    ca = autorites()
    ref = geoclip("GC_refdata.php", {"nivgeo": "com2020", "extent": "extent1"}, ca)["territories"]
    rang = {c: i for i, c in enumerate(ref["codgeo"])}
    absentes = [c for c in codes() if c not in rang]
    if absentes:
        raise SystemExit(f"Recensement agricole : communes absentes du COG 2020 {absentes}")

    valeurs = {}
    for indic, (jeu, _, _) in SERIES.items():
        c = geoclip("GC_indic.php", {"indic": indic, "dataset": jeu, "view": "map11"}, ca)
        v = c["distribution"]["values"]
        if c["nivgeo"] != "com2020" or len(v) != len(ref["codgeo"]) \
                or c["options"].get("ctrlCodesMD5") != ref["ctrlCodesMD5"]:
            raise SystemExit(f"{indic} : valeurs non alignées sur la liste des communes")
        valeurs[indic] = {x: v[rang[x]] for x in codes()}
        secret = [x for x, y in valeurs[indic].items() if y == SECRET]
        if secret:
            raise SystemExit(f"{indic} : secret statistique pour {secret}, la somme NCPA serait fausse")

    sau10 = {x: valeurs["sau20"][x] - valeurs["sauevabs20"][x] for x in codes()}
    series = [(ind, annee, valeurs[i]) for i, (_, ind, annee) in SERIES.items() if ind]
    series.append(("sau_exploitations_ha", 2010, sau10))
    lignes = []
    for ind, annee, v in series:
        for x in codes():
            lignes.append({"code_insee": x, "indicateur": ind, "annee": annee, "valeur": v[x]})
        lignes.append({"code_insee": SIREN_NCPA, "indicateur": ind, "annee": annee, "valeur": sum(v.values())})

    out = ecrire_indicateurs(lignes, "agreste_ra")
    journal("agreste_ra", "recensement agricole 2020 (SAU 2010 déduite de la variation)", len(lignes), GEOCLIP,
            f"{sum(valeurs['nbexpl20'].values())} exploitations ayant leur siège dans NCPA en 2020")
    resume(out, "agreste_ra")


if __name__ == "__main__":
    main()
