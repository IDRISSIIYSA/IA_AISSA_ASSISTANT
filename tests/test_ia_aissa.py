import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ia_aissa import connaissances as K  # noqa: E402
from ia_aissa.ecole import MATIERES, PAR_CLE, charger, examen, precision, repondre  # noqa: E402
from ia_aissa.voix import bouton_ecouter, js  # noqa: E402


@pytest.mark.parametrize("revenu,ir", [(40_000, 0), (60_000, 2_000), (80_000, 6_000), (100_000, 12_000),
                                       (180_000, 39_200), (200_000, 46_600)])
def test_bareme_ir_continu(revenu, ir):
    assert K.calculer_ir(revenu)["ir_annuel"] == ir


def test_is_et_tva():
    assert K.calculer_is(1_000_000)["is"] == 200_000
    assert K.calculer_is(200_000_000)["taux"] == 0.35
    assert K.calculer_is(-5)["is"] == 0
    assert K.calculer_tva(120, 0.2, montant_est_ttc=True) == {"ht": 100.0, "taux": 0.2, "tva": 20.0, "ttc": 120.0}


def test_paie_plafond_cnss():
    p = K.calculer_paie(10_000)
    assert p["cnss_salarie"] == round(6_000 * 0.0448, 2) and p["amo_salarie"] == 226.0
    assert p["salaire_net"] < 10_000


def test_chaque_matiere_genere_des_exercices_valides():
    rng = np.random.default_rng(0)
    for m in MATIERES:
        x, y, enonce = m.generer(rng)
        assert x.shape == (m.dim,) and 0 <= y < len(m.actions) and enonce


@pytest.mark.parametrize("cle", [m.cle for m in MATIERES])
def test_cerveaux_fournis_reussissent_leur_examen(cle):
    cerveau, _ = charger(cle)
    assert cerveau is not None, f"cerveau manquant : python -m ia_aissa.entrainer {cle}"
    assert precision(cerveau, examen(PAR_CLE[cle])) >= 0.9


def test_reconnaissance_des_langues():
    assert repondre("langues", "wach kayn chi mochkil")[0]["reponse"] == "Darija"
    assert repondre("langues", "where is the invoice")[0]["reponse"] == "English"


def test_texte_ia_echappe_dans_le_html():
    h = bouton_ecouter("l'année </script><img src=x onerror=alert(1)>", "fr-FR")
    assert "</script><img" not in h and js("<") == '"\\u003c"'


def test_douane_et_wilson():
    d = K.calculer_droits_import(100_000, 0.175, 0.20)
    assert d["droit_importation"] == 17_500 and d["tva_import"] == 23_500
    w = K.quantite_wilson(12_000, 300, 8)
    assert abs(w["quantite_economique"] - 948.7) < 0.1


def test_outil_ecole_couvre_toutes_les_matieres_textuelles():
    from ia_aissa.assistant import OUTILS, executer_outil
    outil = next(o for o in OUTILS if o["name"] == "consulter_ecole")
    assert {"histoire", "incoterms", "transit", "epistemologie", "comptabilite"} <= set(
        outil["input_schema"]["properties"]["matiere"]["enum"])
    r = executer_outil("consulter_ecole", {"matiere": "epistemologie", "question": "une théorie doit pouvoir être réfutée"})
    assert r["propositions_ia_aissa"][0]["reponse"].startswith("Karl Popper")


def test_banque_statistiques_bcg():
    assert K.mensualite_credit(120_000, 0, 12)["mensualite"] == 10_000
    assert abs(K.mensualite_credit(100_000, 0.06, 60)["mensualite"] - 1933.28) < 0.01
    st = K.statistiques_descriptives([2, 4, 4, 4, 5, 5, 7, 9])
    assert st["moyenne"] == 5 and st["mediane"] == 4.5
    assert K.position_bcg(0.15, 2) == "Vedette" and K.position_bcg(0.02, 0.3) == "Poids mort"


def test_meta_intelligence_controle_de_gestion():
    import controle_gestion_ia as c
    df = c.preparer(c.generer_donnees_exemple(18))
    conseil, historique, journal = c.entrainer(df, n_episodes=8)
    decision, confiance = c.decider(conseil, df)
    assert len(decision) == len(df) and ((confiance >= 0) & (confiance <= 1)).all()
    assert len(journal) == 8 and "curiosite" in historique
    assert all("je passe" in p for p in c.principes_decouverts(conseil, df))


def test_orientation_automatique_sans_rubrique():
    from ia_aissa.ecole import SEUIL_CONFIANCE, repondre_automatiquement
    for question, attendu in [("dernier entré premier sorti", "Pile (LIFO)"), ("agadir", "Souss-Massa"),
                              ("impératif catégorique", "Kant")]:
        meilleure = repondre_automatiquement(question)[0]
        assert meilleure["reponse"] == attendu and meilleure["confiance"] >= SEUIL_CONFIANCE
    assert repondre_automatiquement("zzz qwerty xyz")[0]["confiance"] < 0.9



def test_comptabilite_abonnements_et_ordinateurs_portables():
    """Opérations courantes longtemps confondues (« abonnement wifi » donnait 6131 Locations) : formulations libres,
    absentes des exercices et du banc d'essai."""
    from ia_aissa.ecole import repondre
    for question, attendu in [("abonnement wifi de l'agence", "6145"), ("paiement de la fibre du bureau", "6145"),
                              ("ordinateur portable", "2355"), ("chrit laptop l charika", "2355")]:
        assert repondre("comptabilite", question)[0]["reponse"].startswith(attendu), question

def test_pas_d_apprentissage_adaptatif_et_meilleur_cerveau_garde():
    """Pas de départ selon le nombre de réponses, divisé par deux sur un plateau, meilleur cerveau à l'examen gardé.
    Rien n'est écrit dans ia_aissa/cerveaux (le cerveau entraîné reste en mémoire)."""
    from ia_aissa.ecole import LR_MIN, PAR_CLE, entrainer, examen, pas_initial, precision
    assert pas_initial(3) == 2e-3 and pas_initial(42) == 1e-3
    m = PAR_CLE["elasticite"]
    cerveau, historique = entrainer(m, pas=4000, patience=1)
    taux = [h["lr"] for h in historique]
    assert taux[0] == 2e-3 and min(taux) < 2e-3 and min(taux) >= LR_MIN          # baisse sur plateau, jamais sous le plancher
    assert all(a >= b for a, b in zip(taux, taux[1:]))                           # le pas ne remonte jamais
    meilleure = max(h["precision"] for h in historique)
    assert precision(cerveau, examen(m)) == meilleure                           # le cerveau rendu est le meilleur vu
    assert historique[-1]["precision"] == meilleure


def test_pytorch_importe_seulement_au_premier_usage_d_un_cerveau():
    """La page s'affiche sans attendre PyTorch : l'interface et le contrôle de gestion ne l'importent pas au
    chargement ; il arrive au premier cerveau utilisé (vérifié dans un processus neuf)."""
    import subprocess
    import sys
    code = ("import sys, controle_gestion_ia, ia_aissa.interface, ia_aissa.corrections; "
            "assert 'torch' not in sys.modules, 'torch importé au chargement'; "
            "from ia_aissa.ecole import Cerveau; c = Cerveau(8, 3); assert 'torch' in sys.modules; "
            "import controle_gestion_ia as cg; assert cg.Cerveau()(cg.torch.zeros(1, len(cg.FEATURES))).shape[-1] == 3; "
            "print('ok')")
    sortie = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=240)
    assert sortie.stdout.strip() == "ok", sortie.stderr[-800:]


def test_nouveau_cerveau_adopte_sur_la_moyenne_de_trois_graines(monkeypatch):
    """Un essai chanceux ne suffit pas : c'est la moyenne des graines qui doit égaler le cerveau actuel ; on garde
    alors le meilleur essai. Rien n'est écrit dans ia_aissa/cerveaux (comparer_graines ne sauvegarde pas)."""
    from ia_aissa import banc, ecole
    m = ecole.PAR_CLE["comptabilite"]
    qs = banc.questions_de("comptabilite")
    assert len(qs) >= 10 and all(a[:4].isdigit() for _, a in qs)
    assert banc.questions_de("orientation") == []
    actuel = banc.cerveau_d_origine("comptabilite")
    assert actuel is not None and next(actuel.parameters()).dtype.is_floating_point
    ref = banc.score_matiere("comptabilite", actuel, qs)

    def faux_entrainer(scores):
        essais = iter(scores)

        def entrainer(matiere, seed=0, **options):
            return next(essais), [{"pas": 0, "precision": 0.0}]
        return entrainer

    neuf = ecole.Cerveau(m.dim, len(m.actions))                      # jamais entraîné : rate presque tout
    # deux essais ratés et un excellent (le cerveau actuel) : la moyenne recule, rien n'est adopté
    monkeypatch.setattr(ecole, "entrainer", faux_entrainer([neuf, neuf, actuel]))
    r = banc.comparer_graines(m)
    assert r["actuel"]["banc"] == ref and len(r["essais"]) == 3 and r["meilleur"]["graine"] == 2  # meilleur à l'examen
    assert not r["adopter"] and r["ecart_banc"] > 0
    # trois essais aussi bons que l'actuel : adopté, le meilleur essai est gardé
    monkeypatch.setattr(ecole, "entrainer", faux_entrainer([actuel, actuel, actuel]))
    r = banc.comparer_graines(m)
    assert r["adopter"] and r["moyenne"]["banc"] == ref and r["ecart_banc"] == 0
    # second jeu (formulations libres des tests, jamais apprises) : il ne doit pas reculer non plus
    libres = banc.libres_de("comptabilite")
    assert len(libres) >= 8 and r["libres"] == len(libres) and r["moyenne"]["libres"] == r["actuel"]["libres"]
    assert banc.apprises_par_coeur(libres) == [] and not {q for q, _ in libres} & {q for q, _ in banc.TOUTES}
    import copy
    pareil = copy.deepcopy(actuel)                                    # même banc, même examen…
    vrai_score = banc.score_matiere
    monkeypatch.setattr(banc, "score_matiere", lambda cle, cerveau, qs: 0 if cerveau is pareil and qs == libres
                        else vrai_score(cle, cerveau, qs))            # … mais il rate tout le second jeu
    monkeypatch.setattr(ecole, "entrainer", faux_entrainer([pareil, pareil, pareil]))
    r = banc.comparer_graines(m)
    assert r["moyenne"]["banc"] == ref and r["moyenne"]["libres"] == 0 and not r["adopter"]


def test_atelier_voix_de_la_langue_de_la_phrase():
    """Une phrase française ou anglaise proposée en darija est lue par fr-FR ou en-US ; une phrase darija qui
    emprunte un mot français (« la facture ») garde la voix marocaine."""
    from ia_aissa.langues import LANGUES, PHRASES_PRO_DARIJA, voix_de_la_phrase
    assert voix_de_la_phrase("bonjour comment allez-vous", "Darija") == "fr-FR"
    assert voix_de_la_phrase("hello how are you today", "Arabe") == "en-US"
    assert voix_de_la_phrase("daba ghadi nsifet lik la facture", "Darija") == "ar-MA"
    assert voix_de_la_phrase("khassni nsawb la carte nationale", "Darija") == "ar-MA"
    assert voix_de_la_phrase("كيداير لاباس عليك", "Darija") == "ar-MA"
    assert voix_de_la_phrase("hello how are you today", "Français") == "fr-FR"     # la langue choisie d'abord
    assert all(voix_de_la_phrase(p, "Darija") == "ar-MA" for p, _ in PHRASES_PRO_DARIJA)
    assert all(voix_de_la_phrase(p, "Darija") == "ar-MA" for p in LANGUES["Darija"]["phrases"])


def test_atelier_theme_choisi_dans_le_chat():
    """« apprends-moi le darija de la banque » : l'atelier s'ouvre et ne propose que les phrases de la banque."""
    import random
    from ia_aissa.espace import intention
    from ia_aissa.langues import PHRASES_PRO_DARIJA, THEMES_ATELIER, phrase_a_travailler, phrases_du_theme, theme_atelier
    assert intention("apprends-moi le darija de la banque") == "prononciation"
    assert intention("darija pour la douane") == "prononciation"
    assert theme_atelier("apprends-moi le darija de la banque") == "banque"
    assert theme_atelier("apprends-moi la darija de l'administration") == "administration"
    assert theme_atelier("apprends-moi à dire bonjour en darija") is None
    assert sum(fin - debut for debut, fin in THEMES_ATELIER.values()) == len(PHRASES_PRO_DARIJA)   # rien d'oublié
    assert "lbanka" in phrases_du_theme("banque")[0][0] and "ddiwana" in phrases_du_theme("douane")[-1][0]
    assert phrases_du_theme(None) == PHRASES_PRO_DARIJA
    banque = {p for p, _ in phrases_du_theme("banque")}
    essais = [{"phrase": "salam, bghit nhder m3a lmoudir 3afak", "score": 10}]    # phrase faible d'un autre thème
    assert all(phrase_a_travailler(essais, phrases_du_theme("banque"), random.Random(i))[0] in banque
               for i in range(10))


def test_comptabilite_loyer_et_vehicules_en_ecriture_arabe():
    """« خلصت الكرا ديال المحل » donnait 6171 Rémunérations et « شريت طوموبيل للشركة » 2355 Matériel informatique :
    formulations libres, absentes des exercices ; les salaires gardent 6171."""
    from ia_aissa.ecole import repondre
    for question, attendu in [("خلصت الكرا ديال المحل", "6131"), ("خلصت الكرا ديال المكتب هاد الشهر", "6131"),
                              ("شريت طوموبيل للشركة", "2340"), ("شريت كاميون للشركة", "2340"),
                              ("خلصت الخدامة", "6171"), ("شريت حاسوب", "2355")]:
        assert repondre("comptabilite", question)[0]["reponse"].startswith(attendu), question


def test_comptabilite_telephone_et_materiel_de_bureau():
    """« achat d'un téléphone portable pour un commercial » donnait 2321 Bâtiments : le compte 2352 Matériel de bureau
    du CGNC est enseigné (formulations libres ci-dessous, absentes des exercices) ; la facture du téléphone reste une
    charge (6145) et l'ordinateur du matériel informatique (2355)."""
    from ia_aissa.ecole import repondre
    for question, attendu in [("achat d'un iphone pour le directeur commercial", "2352"), ("شريت تيليفون", "2352"),
                              ("facture du téléphone portable", "6145"), ("achat d'ordinateurs", "2355")]:
        assert repondre("comptabilite", question)[0]["reponse"].startswith(attendu), question


def test_moyenne_par_theme_de_l_atelier():
    """Séance du 30/12/2026 : la moyenne des derniers essais de chaque thème, le plus faible d'abord ; les phrases hors
    thème (série de mots difficiles, phrase de l'élève) ne comptent pas, et la phrase du chat redonne bien le thème."""
    from ia_aissa.langues import DU_THEME, THEMES_ATELIER, moyennes_par_theme, phrases_du_theme, theme_atelier
    banque, douane = phrases_du_theme("banque"), phrases_du_theme("douane")
    essais = ([{"phrase": banque[0][0], "score": 20}] + [{"phrase": banque[i % 7][0], "score": 72} for i in range(10)]
              + [{"phrase": douane[0][0], "score": 40}, {"phrase": douane[1][0], "score": 50},
                 {"phrase": "Ta phrase à toi", "score": 0}])
    assert moyennes_par_theme(essais) == [("douane", 45.0, 2), ("banque", 72.0, 10)]   # les 10 derniers seulement
    assert moyennes_par_theme([]) == []
    assert set(DU_THEME) == set(THEMES_ATELIER)
    assert all(theme_atelier(f"apprends-moi le darija {DU_THEME[t]}") == t for t in THEMES_ATELIER)
