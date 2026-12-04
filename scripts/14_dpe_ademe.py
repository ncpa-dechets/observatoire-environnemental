"""
Diagnostics de performance énergétique (DPE) des logements existants, ADEME (jeu dpe03existant, depuis juillet 2021).

Agrégation côté serveur (API data-fair, `values_agg`) : nombre de DPE par commune (code INSEE de la BAN) et par
étiquette énergie, maisons et appartements seulement. Les DPE d'immeuble entier sont écartés : ils recouvrent des
appartements déjà diagnostiqués un par un.

Lecture : un échantillon des logements vendus, loués ou rénovés depuis juillet 2021, pas le parc entier ; un logement
diagnostiqué deux fois compte deux fois. Valeur datée de l'année de collecte (cumul jusqu'à la date de collecte).

Usage : python scripts/14_dpe_ademe.py
"""
from commun import AUJOURDHUI, SIREN_NCPA, codes, ecrire_indicateurs, get_json, journal, resume

API = "https://data.ademe.fr/data-fair/api/v1/datasets/dpe03existant"
ETIQUETTES = list("ABCDEFG")


def main():
    annee = int(AUJOURDHUI[:4])
    q = f"code_insee_ban:({' OR '.join(codes())}) AND type_batiment:(maison OR appartement)"
    d = get_json(f"{API}/values_agg", {"field": "code_insee_ban;etiquette_dpe", "qs": q, "size": 0, "agg_size": 100})
    par = {a["value"]: {e["value"]: e["total"] for e in a["aggs"]} for a in d["aggs"]}
    if set(par) - set(codes()):
        raise SystemExit(f"DPE : codes inattendus {sorted(set(par) - set(codes()))}")
    meta = get_json(API)

    lignes, total_ncpa, fg_ncpa = [], 0, 0
    for c in codes():
        e = par.get(c, {})                    # commune sans aucun DPE : 0, pas une donnée absente
        inconnues = set(e) - set(ETIQUETTES)
        if inconnues:
            raise SystemExit(f"DPE {c} : étiquettes inconnues {inconnues}")
        n, fg = sum(e.values()), e.get("F", 0) + e.get("G", 0)
        total_ncpa, fg_ncpa = total_ncpa + n, fg_ncpa + fg
        lignes += [{"code_insee": c, "indicateur": "nb_dpe_logements", "annee": annee, "valeur": n},
                   {"code_insee": c, "indicateur": "part_dpe_fg", "annee": annee, "valeur": fg / n * 100 if n else None}]
    lignes += [{"code_insee": SIREN_NCPA, "indicateur": "nb_dpe_logements", "annee": annee, "valeur": total_ncpa},
               {"code_insee": SIREN_NCPA, "indicateur": "part_dpe_fg", "annee": annee, "valeur": fg_ncpa / total_ncpa * 100}]
    if total_ncpa != d["total"]:
        raise SystemExit(f"DPE : {total_ncpa} par commune ≠ {d['total']} au total")

    out = ecrire_indicateurs(lignes, "ademe_dpe")
    journal("ademe_dpe", f"DPE du 1er juillet 2021 au {AUJOURDHUI} (données du {str(meta.get('dataUpdatedAt', ''))[:10]})",
            len(lignes), API, f"{total_ncpa} DPE de logements, dont {fg_ncpa} classés F ou G")
    resume(out, "ademe_dpe")


if __name__ == "__main__":
    main()
