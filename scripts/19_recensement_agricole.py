"""
Recensement agricole 2020 (Agreste, ministère de l'Agriculture), données communales de la cartographie Géoclip.

Le service cartographique renvoie, pour chaque indicateur, un tableau de valeurs aligné sur la liste des communes
du COG 2020 (GC_refdata.php) ; l'empreinte `ctrlCodesMD5` des deux réponses vérifie l'alignement.
- exploitations, SAU, UGB, emplois (ETP hors prestataires) en 2020 ;
- SAU 2010 = SAU 2020 − variation absolue 2010–2020 publiée (géographie 2020) ;
- spécialisation de la commune (OTEX en 12 postes) : la production qui fournit au moins les deux tiers de la production
  brute standard des exploitations de la commune, « polyculture, polyélevage » sinon. Indicateur à catégories : la
  valeur est le code OTEX (« 0000 », sans exploitation, devient 0), les libellés et couleurs sont déclarés dans
  indicateurs_def.csv (seuils, libelles_seuils, palette) et contrôlés ici contre ceux du service. Géoclip le sert sous
  forme de rangs dans sa liste de classes ; les valeurs qu'il marque estimées reçoivent le statut « estimée ».
  Pas de valeur pour NCPA : la spécialisation d'un ensemble de communes n'est pas publiée.
Les valeurs couvertes par le secret statistique valent -99999 ; ces indicateurs n'en ont pas, le script s'arrête
sinon.

Lecture : tout est rattaché à la commune du siège de l'exploitation, pas à celle des terres. Une commune peut
ainsi avoir plus de SAU que de superficie, ou aucune exploitation et des champs cultivés.

Le serveur n'envoie pas le certificat intermédiaire de sa chaîne TLS. Ce certificat (HARICA GEANT TLS R1, publié
seulement en HTTP à l'adresse AIA http://crt.harica.gr/HARICA-GEANT-TLS-R1.cer) est versionné dans data/config ;
son empreinte SHA-256 est vérifiée avant de l'ajouter aux autorités de certifi. La vérification TLS reste entière :
l'intermédiaire doit lui-même être signé par une racine de certifi. S'il est renouvelé, remplacer le fichier et
l'empreinte après avoir contrôlé que la connexion aboutit.

Usage : python scripts/19_recensement_agricole.py
"""
import hashlib
import ssl

import certifi

from commun import CONFIG, RAW, SIREN_NCPA, session, codes, definitions, ecrire_indicateurs, journal, resume

GEOCLIP = "https://stats.agriculture.gouv.fr/cartostat"
INTERMEDIAIRE = CONFIG / "harica_geant_tls_r1.pem"               # émetteur du certificat du serveur
EMPREINTE = "5b678dc44095a52895b63b31f27227f4b36c3e347491bf2bfa691837a5fb8c79"   # SHA-256 du certificat (DER)
SECRET = -99999
SERIES = {                       # indicateur Géoclip : (jeu, indicateur de l'observatoire, année)
    "nbexpl20": ("stru_2020_1", "nb_exploitations", 2020),
    "sau20": ("stru_2020_1", "sau_exploitations_ha", 2020),
    "sauevabs20": ("stru_2020_1", None, None),
    "ugbtot20": ("elev_2020_1", "ugb_total", 2020),
    "etp20": ("empl_2020_1", "etp_agricoles", 2020),
}
OTEX = ("otefda20", "otex_2020_1", "specialisation_agricole", 2020)     # indicateur Géoclip, jeu, indicateur, année


def autorites() -> str:
    """Fichier des autorités : celles de certifi, plus l'intermédiaire versionné, après contrôle de son empreinte."""
    pem = INTERMEDIAIRE.read_text(encoding="ascii")
    if hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest() != EMPREINTE:
        raise SystemExit(f"{INTERMEDIAIRE.name} : empreinte SHA-256 inattendue, certificat refusé")
    f = RAW / "agreste" / "autorites.pem"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(open(certifi.where(), encoding="utf-8").read() + "\n" + pem, encoding="utf-8")
    return str(f)


def geoclip(page: str, params: dict, ca: str) -> dict:
    r = session.get(f"{GEOCLIP}/{page}", params={**params, "lang": "fr"}, timeout=120, verify=ca)
    r.raise_for_status()
    try:
        return r.json()["content"]
    except ValueError:
        raise SystemExit(f"Géoclip {page} {params} : réponse non JSON (HTTP {r.status_code})")


def specialisation(ref: dict, rang: dict, ca: str) -> list[dict]:
    """Lignes de la spécialisation (code OTEX) des communes, ligne NCPA vide ; classes vérifiées contre la définition."""
    indic, jeu, ind, annee = OTEX
    c = geoclip("GC_indic.php", {"indic": indic, "dataset": jeu, "view": "map11"}, ca)
    classes, libelles = c["indic"]["classes"], c["indic"]["classeslib"]
    d = definitions().loc[ind]
    attendues = [int(float(x)) for x in d.seuils.split("|")]
    if [int(x) for x in classes] != attendues or libelles != d.libelles_seuils.split("|"):
        raise SystemExit(f"{indic} : classes du service {list(zip(classes, libelles))} différentes de indicateurs_def.csv")
    rangs, estimees = c["distribution"]["codes"], c["options"].get("values_estimated") or []
    if c["nivgeo"] != "com2020" or len(rangs) != len(ref["codgeo"]) \
            or c["options"].get("ctrlCodesMD5") != ref["ctrlCodesMD5"]:
        raise SystemExit(f"{indic} : valeurs non alignées sur la liste des communes")
    lignes = []
    for x in codes():
        k = rangs[rang[x]]                       # rang dans `classes`, compté à partir de 1 ; autre chose = absent
        v = int(classes[k - 1]) if isinstance(k, int) and 1 <= k <= len(classes) else None
        estimee = v is not None and rang[x] < len(estimees) and estimees[rang[x]]
        lignes.append({"code_insee": x, "indicateur": ind, "annee": annee, "valeur": v,
                       "statut": "estimée" if estimee else ""})
    if sum(l["valeur"] is None for l in lignes) > len(lignes) // 2:
        raise SystemExit(f"{indic} : spécialisation absente pour plus de la moitié des communes")
    lignes.append({"code_insee": SIREN_NCPA, "indicateur": ind, "annee": annee, "valeur": None, "statut": ""})
    return lignes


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
    otex = specialisation(ref, rang, ca)
    lignes += otex

    out = ecrire_indicateurs(lignes, "agreste_ra")
    journal("agreste_ra", "recensement agricole 2020 (SAU 2010 déduite de la variation)", len(lignes), GEOCLIP,
            f"{sum(valeurs['nbexpl20'].values())} exploitations ayant leur siège dans NCPA en 2020 ; "
            f"spécialisation : {sum(l['statut'] == 'estimée' for l in otex)} communes estimées")
    resume(out, "agreste_ra")


if __name__ == "__main__":
    main()
