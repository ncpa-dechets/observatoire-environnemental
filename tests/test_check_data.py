"""
Tests des contrôles bloquants (scripts/check_data.py) : sur une copie des vraies données, chaque test introduit une
seule erreur et vérifie que le contrôle la signale et bloque la publication. Usage : python -m pytest tests/
"""
import re
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import check_data  # noqa: E402
import commun  # noqa: E402


@pytest.fixture(scope="module")
def vraies():
    """Indicateurs et journal publiés, lus une fois."""
    return (commun.lire_csv(commun.PROCESSED / "indicateurs.csv"),
            commun.lire_csv(commun.PROCESSED / "journal_sources.csv"))


@pytest.fixture
def controle(vraies, tmp_path, monkeypatch, capsys):
    """controle(modifier) : écrit une copie des données modifiée par `modifier(d, journal)`, lance les contrôles,
    renvoie (code de sortie, texte affiché)."""
    monkeypatch.setattr(check_data, "PROCESSED", tmp_path)
    monkeypatch.setattr(check_data, "COUCHES", tmp_path / "couches")      # les couches ne sont pas en jeu ici

    def lancer(modifier=None):
        d, j = vraies[0].copy(), vraies[1].copy()
        if modifier:
            d, j = modifier(d, j)
        d.to_csv(tmp_path / "indicateurs.csv", sep=commun.SEP, index=False, encoding="utf-8")
        j.to_csv(tmp_path / "journal_sources.csv", sep=commun.SEP, index=False, encoding="utf-8")
        capsys.readouterr()
        code = check_data.main()
        return code, capsys.readouterr().out
    return lancer


def serie(d: pd.DataFrame, agregation: str):
    """(indicateur, commune) d'une série communale d'au moins trois années, toutes positives, pour cette agrégation."""
    defs = commun.definitions()
    x = d[(d.code_insee != commun.SIREN_NCPA) & d.indicateur.map(defs.agregation).eq(agregation)]
    x = x.assign(positif=pd.to_numeric(x.valeur, errors="coerce") > 0)
    g = x.groupby(["indicateur", "code_insee"]).positif.agg(["size", "all"])
    return g[(g["size"] >= 3) & g["all"]].index[0]


def ligne(d, ind, code, rang=1):
    """Index de la ligne `rang` (par année croissante) de la série ind × code."""
    s = d[(d.indicateur == ind) & (d.code_insee == code)]
    return s.sort_values("annee", key=lambda a: a.astype(int)).index[rang]


def test_flux_energie(controle, tmp_path):
    """Les flux énergie × secteur publiés font la consommation finale ; un écart ou une année en moins bloque."""
    x = commun.lire_csv(commun.PROCESSED / "flux_energie.csv")

    def lancer(f):
        f.to_csv(tmp_path / "flux_energie.csv", sep=commun.SEP, index=False, encoding="utf-8")
        return controle()
    code, sortie = lancer(x)
    assert code == 0 and "flux_energie" not in sortie
    faux = x.copy()
    faux.loc[0, "valeur_gwh"] = str(float(faux.valeur_gwh[0]) + 1)
    for f, annee in ((faux, x.annee[0]), (x[x.annee != x.annee.max()], x.annee.max())):
        code, sortie = lancer(f)
        assert code == 1 and re.search(rf"flux_energie\.csv ≠ .*{annee}", sortie)


def test_climat_futur(controle, tmp_path):
    """Projections publiées cohérentes ; une valeur hors de sa fourchette ou un horizon en moins bloque."""
    x = commun.lire_csv(commun.PROCESSED / "climat_futur.csv")

    def lancer(f):
        f.to_csv(tmp_path / "climat_futur.csv", sep=commun.SEP, index=False, encoding="utf-8")
        return controle()
    code, sortie = lancer(x)
    assert code == 0 and "climat_futur" not in sortie
    faux = x.copy()
    faux.loc[1, "valeur"] = str(float(faux.haut[1]) + 1)
    for f in (faux, x.drop(index=1)):
        code, sortie = lancer(f)
        assert code == 1 and re.search(rf"climat_futur\.csv incohérent : {x.indicateur[1]} ", sortie)


def test_donnees_publiees_passent(controle):
    code, sortie = controle()
    assert code == 0, sortie
    assert "Contrôles réussis." in sortie


def test_pic_isole_d_un_maximum_bloque(controle):
    def pic(d, j):
        ind, c = serie(d, "max")
        i = ligne(d, ind, c)
        d.loc[i, "valeur"] = str(float(d.loc[i, "valeur"]) * 1000)            # erreur d'unité de la source
        return d, j
    code, sortie = controle(pic)
    assert code == 1 and "pic isolé" in sortie and "source à vérifier" in sortie


def test_valeur_negative_bloque(controle):
    def negatif(d, j):
        defs = commun.definitions()
        ind, c = serie(d, "somme")
        assert defs.loc[ind, "palette"] not in ("divergente", "divergente_inverse")
        d.loc[ligne(d, ind, c), "valeur"] = "-5"
        return d, j
    code, sortie = controle(negatif)
    assert code == 1 and "valeurs négatives" in sortie


def test_somme_ncpa_differente_bloque(controle):
    def somme(d, j):
        ind, c = serie(d, "somme")
        an = d.loc[ligne(d, ind, c), "annee"]
        i = d.index[(d.indicateur == ind) & (d.code_insee == commun.SIREN_NCPA) & (d.annee == an)][0]
        d.loc[i, "valeur"] = str(float(d.loc[i, "valeur"]) * 2)
        return d, j
    code, sortie = controle(somme)
    assert code == 1 and "somme des communes" in sortie


def test_statut_inconnu_bloque(controle):
    def statut(d, j):
        d.loc[d.index[0], "statut"] = "estimé"
        return d, j
    code, sortie = controle(statut)
    assert code == 1 and "statuts inconnus" in sortie


def test_annee_future_bloque(controle):
    def futur(d, j):
        i = d.index[d.indicateur == "population"][0]
        d.loc[i, "annee"] = str(int(commun.AUJOURDHUI[:4]) + 1)
        return d, j
    code, sortie = controle(futur)
    assert code == 1 and "années hors de" in sortie


def test_unite_differente_de_la_definition_bloque(controle):
    def unite(d, j):
        d.loc[d.indicateur == "population", "unite"] = "nb"
        return d, j
    code, sortie = controle(unite)
    assert code == 1 and "unité différente" in sortie


def test_nombre_de_lignes_du_journal_bloque(controle):
    def journal(d, j):
        i = j.index[0]
        j.loc[i, "nb_lignes"] = str(int(j.loc[i, "nb_lignes"]) + 1)
        return d, j
    code, sortie = controle(journal)
    assert code == 1 and "nombre de lignes faux" in sortie


def test_code_hors_perimetre_bloque(controle):
    def hors(d, j):
        d.loc[d.index[0], "code_insee"] = "75056"
        return d, j
    code, sortie = controle(hors)
    assert code == 1 and "hors périmètre" in sortie


def test_internes_sans_valeur_sans_alerte(controle):
    """Les indicateurs internes attendent la saisie des services : pas d'alerte « sans valeur » pour chacun, un compte."""
    code, texte = controle()
    assert code == 0
    assert not re.search(r"déclarés sans valeur : \[[^\]]*'int_", texte)
    assert re.search(r"indicateurs internes sans valeur validée : \d+", texte)


def test_message_elus_contredit_alerte_sans_bloquer(controle):
    """Une phrase de la page « L'essentiel » que les données contredisent est signalée, la publication continue."""
    def hausse(d, j):
        s = d[(d.code_insee == commun.SIREN_NCPA) & (d.indicateur == "conso_energie_orecan_mwh") & (d.valeur != "")]
        d.loc[s.annee.astype(int).idxmax(), "valeur"] = "1390000"
        return d, j
    code, sortie = controle(hausse)
    assert code == 0 and "ALERTE : message élus « energie » à relire" in sortie
