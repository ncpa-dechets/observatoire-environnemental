"""
Parc de voitures particulières par commune (SDES), au 1er janvier de chaque année depuis 2011, via l'API DiDo.

Fichier « Données sur le parc de véhicules au niveau communal » : une ligne par commune × motorisation × vignette
Crit'Air × statut de l'utilisateur × catégorie, une colonne PARC_<année>. Filtré côté serveur sur les 38 communes et
le groupe VP (voitures particulières).
- rechargeables : motorisation « Electrique », hybrides rechargeables (« … HR ») et hydrogène ;
- Crit'Air 3 et plus : vignettes 3, 4, 5 et « Non classé » (les plus anciennes).

La voiture est rattachée à l'adresse du certificat d'immatriculation (celle du locataire en location longue durée).
Les données de l'année la plus récente sont provisoires (statut « provisoire »), révisées avec les contrôles techniques.

Usage : python scripts/15_parc_vehicules.py
"""
import io

import pandas as pd

from commun import SIREN_NCPA, session, code_actuel, codes, ecrire_indicateurs, journal, resume

RID = "1582861b-e042-4490-9161-6429d8229703"
API = f"https://data.statistiques.developpement-durable.gouv.fr/dido/api/v1/datafiles/{RID}"
RECHARGEABLE = r"^(?:Electrique|Hydrog)|\bHR$"
CRITAIR_3PLUS = r"^Crit'Air [345]$|^Non class"


def parc() -> pd.DataFrame:
    r = session.get(f"{API}/csv", params={"withColumnName": "true", "withColumnDescription": "false",
                                           "COMMUNE_CODE": "in:" + ",".join(codes()), "GROUPE": "eq:VP"}, timeout=300)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.content.decode("utf-8")), sep=";", dtype={"COMMUNE_CODE": str})
    df["code_insee"] = df.COMMUNE_CODE.map(code_actuel)
    if df.code_insee.isna().any() or set(df.code_insee) != set(codes()):
        raise SystemExit(f"Parc : {df.code_insee.nunique()} communes sur {len(codes())}")
    return df


def main():
    df = parc()
    colonnes = sorted(c for c in df.columns if c.startswith("PARC_"))
    derniere = int(colonnes[-1][5:])
    rech = df.CARBURANT.str.contains(RECHARGEABLE, regex=True)
    vieux = df.CRIT_AIR.str.contains(CRITAIR_3PLUS, regex=True)
    print("  motorisations rechargeables :", sorted(df.CARBURANT[rech].unique()))
    print("  vignettes Crit'Air 3 et plus :", sorted(df.CRIT_AIR[vieux].unique()))

    somme = lambda masque: df[masque].groupby("code_insee")[colonnes].sum().reindex(codes(), fill_value=0)
    tout, nr, nv = somme(df.index == df.index), somme(rech), somme(vieux)
    for t in (tout, nr, nv):
        t.loc[SIREN_NCPA] = t.sum()

    lignes = []
    for col in colonnes:
        annee = int(col[5:])
        statut = "provisoire" if annee == derniere else ""
        for c in tout.index:
            n = tout.loc[c, col]
            for ind, v in {"nb_vp": n, "nb_vp_rechargeables": nr.loc[c, col],
                           "part_vp_rechargeables": nr.loc[c, col] / n * 100 if n else None,
                           "part_vp_critair_3plus": nv.loc[c, col] / n * 100 if n else None}.items():
                lignes.append({"code_insee": c, "indicateur": ind, "annee": annee, "valeur": v, "statut": statut})
    out = ecrire_indicateurs(lignes, "sdes_parc")
    journal("sdes_parc", f"parc au 1er janvier, {colonnes[0][5:]}–{derniere} ({derniere} provisoire)", len(lignes),
            f"{API}/csv", f"{tout.loc[SIREN_NCPA, colonnes[-1]]:.0f} voitures particulières dans NCPA au 1er janvier {derniere}")
    resume(out, "sdes_parc")


if __name__ == "__main__":
    main()
