"""
Tests des données internes : indicateurs déclarés, classeur de saisie (scripts/donnees_internes.py) et import des lignes
validées (scripts/34_donnees_internes.py). Sans réseau. Usage : python -m pytest tests/
"""
import hashlib
import importlib
import shutil
import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import openpyxl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from commun import CONFIG, definitions, lire_csv  # noqa: E402
import commun  # noqa: E402
import donnees_internes  # noqa: E402

imp = importlib.import_module("34_donnees_internes")
TERRITOIRE = "int_rdv_renovation"           # indicateur connu pour NCPA seulement
SOMME = "int_haies_plantees_m"              # indicateur saisissable par commune


# --------------------------------------------------------------------------- indicateurs déclarés
def test_p92_internes_relies():
    p92 = lire_csv(CONFIG / "pcaet_indicateurs_p92.csv")
    defs = definitions()
    for r in p92[p92.dispo == "I"].itertuples():
        ids = [i for i in r.indicateur_lie.split("|") if i]
        assert ids, r.libelle
        assert all(defs.loc[i, "code_source"] == "ncpa_interne" for i in ids), r.libelle


def test_indicateurs_internes_declares():
    defs = definitions()
    internes = defs[defs.code_source == "ncpa_interne"]
    assert len(internes) >= 17
    assert internes.index.str.startswith("int_").all()
    assert set(internes.agregation) <= {"territoire", "somme"}


# --------------------------------------------------------------------------- génération du classeur
def test_generer_feuilles_et_colonnes(tmp_path):
    f = donnees_internes.generer(tmp_path / "c.xlsx", 2025)
    wb = openpyxl.load_workbook(f)
    assert wb.sheetnames == ["Mode d'emploi", "Avancement", "Chiffres", "Listes", "Méta"]
    assert wb["Listes"].sheet_state == wb["Méta"].sheet_state == "hidden"
    assert [c.value for c in wb["Avancement"][1]] == donnees_internes.COLS_AVANCEMENT
    assert [c.value for c in wb["Chiffres"][1]] == donnees_internes.COLS_CHIFFRES
    assert wb["Avancement"].max_row == 1 + 97


def test_generer_une_ligne_par_indicateur(tmp_path):
    wb = openpyxl.load_workbook(donnees_internes.generer(tmp_path / "c.xlsx", 2025))
    lignes = list(wb["Chiffres"].iter_rows(min_row=2, values_only=True))
    assert sorted(r[3] for r in lignes) == sorted(donnees_internes.indicateurs_internes().index)
    assert {r[5] for r in lignes} == {2025}
    assert {r[6] for r in lignes} == {donnees_internes.COMMUNE_NCPA}


def test_generer_listes_deroulantes(tmp_path):
    ws = openpyxl.load_workbook(donnees_internes.generer(tmp_path / "c.xlsx", 2025))["Avancement"]
    formules = [dv.formula1 for dv in ws.data_validations.dataValidation]
    assert sum("Listes" in f for f in formules) >= 3          # Service, Avancement, Validé


def test_generer_communes_selon_agregation(tmp_path):
    """Indicateur connu pour NCPA seulement : la liste des communes ne propose que NCPA."""
    ws = openpyxl.load_workbook(donnees_internes.generer(tmp_path / "c.xlsx", 2025))["Chiffres"]
    defs = donnees_internes.indicateurs_internes()
    ligne = {r[3]: i for i, r in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2)}
    col = openpyxl.utils.get_column_letter(donnees_internes.COLS_CHIFFRES.index("Commune") + 1)
    def formule(i):
        return next(dv.formula1 for dv in ws.data_validations.dataValidation if f"{col}{ligne[i]}" in dv.sqref)
    territoire = defs.index[defs.agregation == "territoire"][0]
    somme = defs.index[defs.agregation == "somme"][0]
    assert formule(territoire) != formule(somme)
    assert "NCPA" in formule(territoire)


def test_generer_meta(tmp_path):
    ws = openpyxl.load_workbook(donnees_internes.generer(tmp_path / "c.xlsx", 2025))["Méta"]
    meta = {r[0]: r[1] for r in ws.iter_rows(values_only=True)}
    assert meta["gabarit"] == "1" and meta["annee_campagne"] == 2025 and meta["genere_le"]


# --------------------------------------------------------------------------- import des lignes validées
@pytest.fixture
def env(tmp_path, monkeypatch):
    """Copie des données publiées dans tmp_path ; dépôt du classeur vide."""
    processed = tmp_path / "processed"
    processed.mkdir()
    for f in ("indicateurs.csv", "journal_sources.csv"):
        shutil.copy(commun.PROCESSED / f, processed / f)
    depot = tmp_path / "internes"
    depot.mkdir()
    monkeypatch.setattr(commun, "PROCESSED", processed)
    monkeypatch.setattr(donnees_internes, "AVANCEMENT_CSV", processed / "avancement_actions.csv")
    monkeypatch.setattr(imp, "DOSSIER", depot)
    return SimpleNamespace(processed=processed, depot=depot, tmp=tmp_path)


def remplir(env, actions=None, chiffres=(), nom="classeur.xlsx", annee=2025):
    """Génère un classeur dans le dépôt et y saisit : actions = {code: {colonne: valeur}} ; chiffres = lignes
    {colonne: valeur} avec « Identifiant » : la ligne générée de l'indicateur si elle est libre, sinon une ligne copiée
    en fin de feuille. Renvoie le chemin."""
    f = donnees_internes.generer(env.depot / nom, annee)
    wb = openpyxl.load_workbook(f)
    av, ch = wb["Avancement"], wb["Chiffres"]
    ca = {c: j for j, c in enumerate(donnees_internes.COLS_AVANCEMENT, start=1)}
    cc = {c: j for j, c in enumerate(donnees_internes.COLS_CHIFFRES, start=1)}
    for code, valeurs in (actions or {}).items():
        i = next(r for r in range(2, av.max_row + 1) if av.cell(r, 1).value == code)
        for c, v in valeurs.items():
            av.cell(i, ca[c], v)
    libres = {ch.cell(r, cc["Identifiant"]).value: r for r in range(2, ch.max_row + 1)}
    for valeurs in chiffres:
        ident = valeurs.get("Identifiant")
        if ident in libres:
            i = libres.pop(ident)
        else:
            i = ch.max_row + 1
            modele = next(r for r in range(2, i) if ch.cell(r, cc["Identifiant"]).value == ident)
            for c in donnees_internes.GENERES_CH:
                ch.cell(i, cc[c], ch.cell(modele, cc[c]).value)
        for c, v in valeurs.items():
            ch.cell(i, cc[c], v)
    wb.save(f)
    return f


def publies(env, source="ncpa_interne"):
    d = lire_csv(env.processed / "indicateurs.csv")
    return d[d.indicateur.map(definitions().code_source) == source]


def rapport(f):
    av, ch, _ = donnees_internes.lire_classeur(f)
    return imp.controler(av, ch)


def oui(ident, valeur, annee=2025, commune=donnees_internes.COMMUNE_NCPA, **autres):
    return {"Identifiant": ident, "Année": annee, "Commune": commune, "Valeur": valeur, "Validé": "oui", **autres}


def test_import_seulement_valide(env):
    f = remplir(env, chiffres=[oui(TERRITOIRE, 12), {"Identifiant": "int_aides_vae", "Valeur": 30}])
    assert imp.main() == 0
    p = publies(env)
    assert list(p.indicateur) == [TERRITOIRE] and list(p.valeur) == ["12"] and list(p.code_insee) == [commun.SIREN_NCPA]
    assert rapport(f).en_attente == 1


def test_import_avancement_sans_nom(env):
    remplir(env, actions={"HAB1.1": {"Avancement": "En cours", "Commentaire": "Deux permanences par mois",
                                     "Mis à jour le": datetime(2026, 11, 30), "Service": "Habitat",
                                     "Renseigné par": "Camille Dupont", "Validé": "oui"},
                          "MOB2.2": {"Avancement": "Réalisée", "Renseigné par": "Camille Dupont"}})
    assert imp.main() == 0
    texte = donnees_internes.AVANCEMENT_CSV.read_text(encoding="utf-8")
    a = lire_csv(donnees_internes.AVANCEMENT_CSV)
    assert list(a.columns) == donnees_internes.COLS_AVANCEMENT_CSV
    assert a.to_dict("records")[0] | {"date_validation": ""} == {
        "code": "HAB1.1", "avancement": "En cours", "commentaire": "Deux permanences par mois",
        "mis_a_jour": "2026-11-30", "service": "Habitat", "date_validation": ""}
    assert len(a) == 1 and "Camille" not in texte


def test_import_estimation(env):
    remplir(env, chiffres=[oui(TERRITOIRE, 12, **{"Estimation ?": "oui"})])
    assert imp.main() == 0
    assert list(publies(env).statut) == ["estimée"]


def test_import_somme_partielle(env):
    remplir(env, chiffres=[oui(SOMME, 3, commune="Cabourg"), oui(SOMME, 4, commune="Dozulé")])
    assert imp.main() == 0
    n = publies(env).set_index("code_insee").loc[commun.SIREN_NCPA]
    assert (n.valeur, n.statut) == ("7", "partiel")


def test_import_somme_ncpa_seule(env):
    """Total sans détail par commune : publié pour NCPA, marqué comme non localisé (contrôles de cohérence)."""
    remplir(env, chiffres=[oui(SOMME, 250)])
    assert imp.main() == 0
    p = publies(env)
    assert list(p.code_insee) == [commun.SIREN_NCPA] and list(p.statut) == ["dont non localisées"]


def test_import_somme_incoherente_bloquante(env):
    avant = (env.processed / "indicateurs.csv").read_bytes()
    f = remplir(env, chiffres=[oui(SOMME, 10), oui(SOMME, 3, commune="Cabourg"), oui(SOMME, 4, commune="Dozulé")])
    assert rapport(f).bloquants
    assert imp.main() != 0
    assert (env.processed / "indicateurs.csv").read_bytes() == avant


def test_import_commune_sur_territoire_bloquante(env):
    assert rapport(remplir(env, chiffres=[oui(TERRITOIRE, 5, commune="Cabourg")])).bloquants


def test_import_identifiant_inconnu_bloquant(env):
    f = remplir(env, chiffres=[oui(TERRITOIRE, 5)])
    wb = openpyxl.load_workbook(f)
    ws = wb["Chiffres"]
    ws.cell(2, donnees_internes.COLS_CHIFFRES.index("Identifiant") + 1, "int_inconnu")
    ws.cell(2, donnees_internes.COLS_CHIFFRES.index("Valeur") + 1, 5)
    ws.cell(2, donnees_internes.COLS_CHIFFRES.index("Validé") + 1, "oui")
    wb.save(f)
    assert any("int_inconnu" in b for b in rapport(f).bloquants)


def test_import_code_action_inconnu_bloquant(env):
    f = remplir(env, actions={"HAB1.1": {"Avancement": "En cours", "Validé": "oui"}})
    wb = openpyxl.load_workbook(f)
    wb["Avancement"].cell(2, 1, "HAB9.9")
    wb.save(f)
    assert any("HAB9.9" in b for b in rapport(f).bloquants)


def test_import_sans_identifiant_par_libelle(env):
    libelle = donnees_internes.indicateurs_internes().loc[TERRITOIRE, "libelle"]
    f = remplir(env, chiffres=[oui(TERRITOIRE, 5)])
    wb = openpyxl.load_workbook(f)
    ws = wb["Chiffres"]
    cc = {c: j for j, c in enumerate(donnees_internes.COLS_CHIFFRES, start=1)}
    for i, (lib, val) in enumerate(((libelle, 8), ("Indicateur inventé", 9)), start=ws.max_row + 1):
        for c, v in (("Indicateur", lib), ("Année", 2024), ("Commune", donnees_internes.COMMUNE_NCPA),
                     ("Valeur", val), ("Validé", "oui")):
            ws.cell(i, cc[c], v)
    wb.save(f)
    r = rapport(f)
    assert not r.bloquants and any("Indicateur inventé" in x for x in r.ignorees)
    assert imp.main() == 0
    assert sorted(publies(env).annee) == ["2024", "2025"]


def test_import_facteur_10_alerte(env):
    f = remplir(env, chiffres=[oui(TERRITOIRE, 10, annee=2024), oui(TERRITOIRE, 200)])
    assert rapport(f).alertes
    assert imp.main() == 0
    assert len(publies(env)) == 2


def test_import_classeur_absent(env):
    avant = {f: (env.processed / f).read_bytes() for f in ("indicateurs.csv", "journal_sources.csv")}
    assert imp.main() == 0
    assert {f: (env.processed / f).read_bytes() for f in avant} == avant
    assert not donnees_internes.AVANCEMENT_CSV.exists()


def test_import_gabarit_inconnu(env):
    f = remplir(env)
    wb = openpyxl.load_workbook(f)
    wb["Méta"]["B1"] = "0"
    wb.save(f)
    with pytest.raises(SystemExit, match="gabarit"):
        donnees_internes.lire_classeur(f)


def test_import_deux_classeurs_meme_generation(env):
    f = remplir(env, chiffres=[oui(TERRITOIRE, 5)])
    g = env.depot / "copie.xlsx"
    shutil.copy(f, g)
    wb = openpyxl.load_workbook(g)
    wb["Chiffres"].cell(2, donnees_internes.COLS_CHIFFRES.index("Valeur") + 1, 6)
    wb.save(g)
    assert hashlib.sha256(f.read_bytes()).digest() != hashlib.sha256(g.read_bytes()).digest()
    with pytest.raises(SystemExit, match="copie.xlsx"):
        imp.choisir_classeur()


def test_import_colonnes_deplacees(env):
    f = remplir(env, chiffres=[oui(TERRITOIRE, 12)])
    wb = openpyxl.load_workbook(f)
    ws = wb["Chiffres"]
    j = donnees_internes.COLS_CHIFFRES.index("Valeur") + 1
    ws.move_range(f"{ws.cell(1, j).coordinate}:{ws.cell(ws.max_row, j).coordinate}", cols=20)
    wb.save(f)
    assert imp.main() == 0
    assert list(publies(env).valeur) == ["12"]
    ws.delete_cols(donnees_internes.COLS_CHIFFRES.index("Validé") + 1)
    wb.save(f)
    with pytest.raises(SystemExit, match="Validé"):
        donnees_internes.lire_classeur(f)


def test_import_nombres_francais(env):
    remplir(env, chiffres=[oui(TERRITOIRE, "1 250,5"), oui("int_part_bio_cantines", "12 %")],
            actions={"HAB1.1": {"Avancement": "En cours", "Mis à jour le": "15/03/2026", "Validé": "oui"}})
    assert imp.main() == 0
    v = publies(env).set_index("indicateur").valeur
    assert (v[TERRITOIRE], v["int_part_bio_cantines"]) == ("1250.5", "12")
    assert lire_csv(donnees_internes.AVANCEMENT_CSV).mis_a_jour.tolist() == ["2026-03-15"]
    f = remplir(env, chiffres=[oui(TERRITOIRE, "beaucoup")], nom="autre.xlsx")
    assert any("ligne 2" in b and "beaucoup" in b for b in rapport(f).bloquants)


def test_import_doublon_bloquant(env):
    f = remplir(env, chiffres=[oui(TERRITOIRE, 5), oui(TERRITOIRE, 6)])
    assert any("ligne 2" in b and f"ligne {openpyxl.load_workbook(f)['Chiffres'].max_row}" in b
               for b in rapport(f).bloquants)


def test_import_lignes_vides_et_masquees(env):
    f = remplir(env, chiffres=[oui(TERRITOIRE, 5)])
    wb = openpyxl.load_workbook(f)
    ws = wb["Chiffres"]
    ws.row_dimensions[2].hidden = True
    for i in range(ws.max_row + 1, ws.max_row + 30):
        ws.cell(i, 1, None)
        ws.cell(i, 5, "")
    wb.save(f)
    r = rapport(f)
    assert not r.bloquants and not r.ignorees and not r.alertes
    assert imp.main() == 0
    assert list(publies(env).valeur) == ["5"]


def test_import_idempotent(env):
    remplir(env, chiffres=[oui(TERRITOIRE, 5), oui(SOMME, 3, commune="Cabourg")],
            actions={"HAB1.1": {"Avancement": "En cours", "Validé": "oui"}})
    assert imp.main() == 0
    premier = {f.name: f.read_bytes() for f in env.processed.iterdir()}
    assert imp.main() == 0
    assert {f.name: f.read_bytes() for f in env.processed.iterdir()} == premier


# --------------------------------------------------------------------------- reprise d'une campagne
def feuille(f, nom):
    ws = openpyxl.load_workbook(f)[nom]
    cols = [c.value for c in ws[1]]
    return [dict(zip(cols, r)) for r in ws.iter_rows(min_row=2, values_only=True)]


def test_reprise_depuis_classeur(env):
    f = remplir(env, actions={"HAB1.1": {"Avancement": "En cours", "Commentaire": "Permanences"}},
                chiffres=[{"Identifiant": TERRITOIRE, "Valeur": 12, "Service": "Habitat"}])
    av, ch, _ = donnees_internes.lire_classeur(f)
    g = donnees_internes.generer(env.tmp / "suite.xlsx", 2026, av, ch)
    a = {x["Code"]: x for x in feuille(g, "Avancement")}
    assert (a["HAB1.1"]["Avancement"], a["HAB1.1"]["Commentaire"], a["HAB1.1"]["Validé"]) == ("En cours", "Permanences", None)
    c = feuille(g, "Chiffres")
    assert [(x["Année"], x["Valeur"], x["Service"]) for x in c if x["Identifiant"] == TERRITOIRE] == [
        (2025, 12, "Habitat"), (2026, None, None)]
    assert {x["Identifiant"] for x in c if x["Année"] == 2026} == set(donnees_internes.indicateurs_internes().index)
    assert len([x for x in c if x["Année"] == 2025]) == 1          # les lignes vides de 2025 ne sont pas recopiées


def test_reprise_etat_publie(env):
    remplir(env, actions={"HAB1.1": {"Avancement": "Réalisée", "Mis à jour le": datetime(2026, 6, 1), "Validé": "oui"}},
            chiffres=[oui(TERRITOIRE, 12, **{"Estimation ?": "oui"}), oui(SOMME, 3, commune="Cabourg")])
    assert imp.main() == 0
    av, ch = donnees_internes.etat_publie()
    g = donnees_internes.generer(env.tmp / "suite.xlsx", 2026, av, ch)
    a = {x["Code"]: x for x in feuille(g, "Avancement")}
    assert (a["HAB1.1"]["Avancement"], a["HAB1.1"]["Validé"]) == ("Réalisée", "reconduit")
    assert a["HAB1.1"]["Mis à jour le"].date().isoformat() == "2026-06-01"
    c = [(x["Identifiant"], x["Commune"], x["Valeur"], x["Estimation ?"], x["Validé"])
         for x in feuille(g, "Chiffres") if x["Année"] == 2025]
    assert sorted(c) == [(SOMME, "Cabourg", 3, None, "reconduit"),       # la somme NCPA « partiel » n'est pas une saisie
                         (TERRITOIRE, donnees_internes.COMMUNE_NCPA, 12, "oui", "reconduit")]


def test_reprise_aller_retour(env):
    f = remplir(env, actions={"HAB1.1": {"Avancement": "En cours", "Commentaire": "x", "Validé": "oui"}},
                chiffres=[oui(TERRITOIRE, 12), oui(SOMME, 3, commune="Cabourg"), oui(SOMME, 250, annee=2024)])
    assert imp.main() == 0
    premier = {x.name: x.read_bytes() for x in env.processed.iterdir()}
    f.unlink()
    av, ch = donnees_internes.etat_publie()
    donnees_internes.generer(env.depot / "suite.xlsx", 2026, av, ch)
    assert imp.main() == 0
    assert {x.name: x.read_bytes() for x in env.processed.iterdir()} == premier


def test_console_n_envoie_pas_le_classeur():
    """Le classeur déposé (lignes non validées, noms d'agents) ne part jamais sur GitHub, et un chemin ignoré par Git
    passé à `git add` ferait échouer tout l'envoi."""
    import console
    import maj
    assert "data/sources/internes" in maj.DEPOTS.values()           # surveillé : un dépôt rend le script « à faire »
    assert not any(p.startswith("data/sources/internes") for p in console.PUBLIES)


# --------------------------------------------------------------------------- relecture finale
def modifier(f, feuille_, cle, valeurs):
    """Modifie dans le classeur f la ligne de `feuille_` dont les colonnes valent `cle` ({colonne: valeur})."""
    wb = openpyxl.load_workbook(f)
    ws = wb[feuille_]
    cols = {c.value: j for j, c in enumerate(ws[1], start=1)}
    i = next(r for r in range(2, ws.max_row + 1) if all(ws.cell(r, cols[c]).value == v for c, v in cle.items()))
    for c, v in valeurs.items():
        ws.cell(i, cols[c], v)
    wb.save(f)
    return ws.cell(i, cols["Validé"]).value


def test_reprise_modification_attend_validation(env):
    """Campagne suivante : une ligne publiée, reprise puis modifiée par un chargé de mission, n'est pas publiée sans
    que le valideur la revoie ; la version publiée est conservée."""
    f = remplir(env, actions={"HAB1.1": {"Avancement": "En cours", "Commentaire": "Permanences", "Validé": "oui"},
                              "MOB2.2": {"Avancement": "Réalisée", "Validé": "oui"}},
                chiffres=[oui(TERRITOIRE, 12), oui(SOMME, 3, commune="Cabourg")])
    assert imp.main() == 0
    f.unlink()
    av, ch = donnees_internes.etat_publie()
    g = donnees_internes.generer(env.depot / "campagne2.xlsx", 2026, av, ch)
    assert modifier(g, "Avancement", {"Code": "HAB1.1"},
                    {"Avancement": "Abandonnée", "Commentaire": "Bloqué, voir avec Camille Dupont"}) == "reconduit"
    modifier(g, "Chiffres", {"Identifiant": TERRITOIRE, "Année": 2025}, {"Valeur": 999})
    r = rapport(g)
    assert r.en_attente == 2 and len(r.modifiees) == 2
    assert imp.main() == 0
    a = lire_csv(donnees_internes.AVANCEMENT_CSV).set_index("code")
    assert (a.loc["HAB1.1", "avancement"], a.loc["HAB1.1", "commentaire"]) == ("En cours", "Permanences")
    assert a.loc["MOB2.2", "avancement"] == "Réalisée"                  # reconduite telle quelle : toujours publiée
    v = publies(env).set_index(["indicateur", "code_insee"]).valeur
    assert (v[(TERRITOIRE, commun.SIREN_NCPA)], v[(SOMME, "14117")]) == ("12", "3")
    modifier(g, "Avancement", {"Code": "HAB1.1"}, {"Validé": "oui"})       # le valideur a relu
    assert imp.main() == 0
    assert lire_csv(donnees_internes.AVANCEMENT_CSV).set_index("code").loc["HAB1.1", "avancement"] == "Abandonnée"


def test_reprise_depuis_classeur_reconduit(env):
    f = remplir(env, actions={"HAB1.1": {"Avancement": "En cours", "Validé": "oui"}}, chiffres=[oui(TERRITOIRE, 12)])
    av, ch, _ = donnees_internes.lire_classeur(f)
    g = donnees_internes.generer(env.tmp / "suite.xlsx", 2026, av, ch)
    assert {x["Code"]: x["Validé"] for x in feuille(g, "Avancement")}["HAB1.1"] == "reconduit"
    assert [x["Validé"] for x in feuille(g, "Chiffres") if x["Identifiant"] == TERRITOIRE] == ["reconduit", None]


def test_import_pourcentage_format_excel(env):
    """« 35 % » tapé dans Excel ou Sheets est stocké 0,35 au format pourcentage : on publie ce que l'agent voit."""
    f = remplir(env, chiffres=[oui("int_part_bio_cantines", 0.35)])
    wb = openpyxl.load_workbook(f)
    ws = wb["Chiffres"]
    cc = {c: j for j, c in enumerate(donnees_internes.COLS_CHIFFRES, start=1)}
    i = next(r for r in range(2, ws.max_row + 1) if ws.cell(r, cc["Identifiant"]).value == "int_part_bio_cantines")
    ws.cell(i, cc["Valeur"]).number_format = "0%"
    wb.save(f)
    assert imp.main() == 0
    assert list(publies(env).valeur) == ["35"]


def test_import_point_milliers_bloquant(env):
    """« 1.250 » : mille deux cent cinquante ou un virgule vingt-cinq ? Refusé, avec le numéro de ligne."""
    f = remplir(env, chiffres=[oui(TERRITOIRE, "1.250")])
    assert any("ligne 2" in b and "1.250" in b for b in rapport(f).bloquants)
    f = remplir(env, chiffres=[oui(TERRITOIRE, "12.5")], nom="autre.xlsx")
    assert not rapport(f).bloquants


def test_reprise_garde_total_ncpa_saisi(env):
    """Total NCPA saisi à côté d'une partie des communes : la reprise le garde, la valeur publiée ne change pas."""
    f = remplir(env, chiffres=[oui(SOMME, 100), oui(SOMME, 99, commune="Cabourg")])
    assert imp.main() == 0
    premier = publies(env)[["code_insee", "valeur", "statut"]].values.tolist()
    f.unlink()
    av, ch = donnees_internes.etat_publie()
    donnees_internes.generer(env.depot / "suite.xlsx", 2026, av, ch)
    assert imp.main() == 0
    assert publies(env)[["code_insee", "valeur", "statut"]].values.tolist() == premier


def suite(env, f, annee=2026):
    """Publie le classeur f, le retire du dépôt et y met celui de la campagne suivante."""
    assert imp.main() == 0
    f.unlink()
    return donnees_internes.generer(env.depot / "suite.xlsx", annee, *donnees_internes.etat_publie())


def test_reprise_inchangee_sans_relecture(env):
    r = rapport(suite(env, remplir(env, actions={"HAB1.1": {"Avancement": "En cours", "Commentaire": "a\nb", "Validé": "oui"}},
                                   chiffres=[oui(TERRITOIRE, 1 / 3), oui(SOMME, 3, commune="Cabourg")])))
    assert (r.modifiees, r.alertes, r.bloquants, r.en_attente) == ([], [], [], 0)


def test_reprise_ligne_copiee_autre_annee(env):
    """Ligne reconduite copiée pour une autre année, « reconduit » compris : elle attend la validation."""
    g = suite(env, remplir(env, chiffres=[oui(TERRITOIRE, 12)]))
    modifier(g, "Chiffres", {"Identifiant": TERRITOIRE, "Année": 2026}, {"Valeur": 15, "Validé": "reconduit"})
    assert len(rapport(g).modifiees) == 1
    assert imp.main() == 0
    assert list(publies(env).annee) == ["2025"]
    modifier(g, "Chiffres", {"Identifiant": TERRITOIRE, "Année": 2026}, {"Validé": "oui"})
    assert imp.main() == 0
    assert list(publies(env).valeur) == ["12", "15"]


@pytest.mark.parametrize("valeurs", [{"Valeur": "beaucoup"}, {"Estimation ?": "oui"}])
def test_reprise_modification_garde_publiee(env, valeurs):
    """Valeur illisible ou estimation cochée sur une ligne reconduite : à relire, sans bloquer l'import."""
    g = suite(env, remplir(env, chiffres=[oui(TERRITOIRE, 12)]))
    modifier(g, "Chiffres", {"Identifiant": TERRITOIRE, "Année": 2025}, valeurs)
    r = rapport(g)
    assert not r.bloquants and len(r.modifiees) == 1
    assert imp.main() == 0
    assert publies(env)[["valeur", "statut"]].values.tolist() == [["12", ""]]


def test_reprise_valeur_effacee_garde_publiee(env):
    g = suite(env, remplir(env, chiffres=[oui(TERRITOIRE, 12)]))
    wb = openpyxl.load_workbook(g)
    ws = wb["Chiffres"]
    j = donnees_internes.COLS_CHIFFRES.index("Valeur") + 1
    i = next(r for r in range(2, ws.max_row + 1) if ws.cell(r, j).value == 12)
    ws.cell(i, j).value = None
    wb.save(g)
    assert len(rapport(g).modifiees) == 1
    assert imp.main() == 0
    assert list(publies(env).valeur) == ["12"]


def test_reprise_retrait_signale(env):
    """Le valideur retire une valeur publiée en mettant « non » : elle quitte le site et le rapport le dit."""
    g = suite(env, remplir(env, chiffres=[oui(TERRITOIRE, 12)],
                           actions={"HAB1.1": {"Avancement": "En cours", "Validé": "oui"}}))
    modifier(g, "Chiffres", {"Identifiant": TERRITOIRE, "Année": 2025}, {"Validé": "non"})
    modifier(g, "Avancement", {"Code": "HAB1.1"}, {"Validé": "non"})
    assert len([x for x in rapport(g).alertes if "sera retiré" in x]) == 2
    assert imp.main() == 0
    assert publies(env).empty and lire_csv(donnees_internes.AVANCEMENT_CSV).empty


def test_reprise_somme_complete(env):
    """Les 38 communes saisies : le total calculé n'est pas repris comme une saisie, la publication ne change pas."""
    g = suite(env, remplir(env, chiffres=[oui(SOMME, 1.1, commune=n) for n in commun.communes().iloc[:, 1]]))
    assert not any(x["Commune"] == donnees_internes.COMMUNE_NCPA and x["Valeur"] for x in feuille(g, "Chiffres"))
    premier = publies(env)[["code_insee", "valeur", "statut"]].values.tolist()
    assert imp.main() == 0 and len(premier) == 39
    assert publies(env)[["code_insee", "valeur", "statut"]].values.tolist() == premier


@pytest.mark.parametrize("valeur, format_, attendu", [
    (0.07, "0.0%", 7), (35, '0"%"', 35), (35, "0\\%", 35), (12, "General", 12)])
def test_lecture_format_pourcentage(env, valeur, format_, attendu):
    ws = openpyxl.Workbook().active
    ws["A1"] = valeur
    ws["A1"].number_format = format_
    assert donnees_internes._valeur(ws["A1"]) == attendu


@pytest.mark.parametrize("saisie, attendu", [("12.5", 12.5), ("0.125", 0.125), ("1250.500", 1250.5), ("1,250", 1.25)])
def test_nombre_accepte(saisie, attendu):
    assert imp.nombre(saisie) == attendu


@pytest.mark.parametrize("saisie", ["1.250", "12.500", "1.250.000", "1.250,5", "1.250 %"])
def test_nombre_refuse_point_milliers(saisie):
    with pytest.raises(ValueError):
        imp.nombre(saisie)
