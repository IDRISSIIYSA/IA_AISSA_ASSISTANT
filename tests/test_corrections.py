import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ia_aissa import corrections as C  # noqa: E402
from ia_aissa import ecole  # noqa: E402
from ia_aissa.memoire import Memoire  # noqa: E402


@pytest.fixture
def labo(tmp_path, monkeypatch):
    """Cerveaux copiés dans un dossier temporaire : les tests ne modifient jamais ceux du dépôt."""
    dossier = tmp_path / "cerveaux"
    shutil.copytree(ecole.DOSSIER_CERVEAUX, dossier)
    monkeypatch.setattr(ecole, "DOSSIER_CERVEAUX", dossier)
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    C.brancher(mem)
    yield mem, tmp_path
    ecole.STOCKAGE = None
    ecole._CACHE.clear()


def test_validation_des_reponses():
    assert C.valider_reponse("comptabilite", "2355") == "2355 Matériel informatique"
    assert C.valider_reponse("philosophie", "kant") == "Kant"
    assert C.valider_reponse("histoire", "almohades") == "Almohades (1121-1269)"
    assert C.valider_reponse("comptabilite", "n'importe quoi") is None


def test_correction_invalide_refusee(labo):
    mem, _ = labo
    with pytest.raises(ValueError, match="Réponses possibles"):
        C.corriger(mem, "Aissa", "philosophie", "cogito", "Confucius")


def test_correction_enseigne_aussi_l_aiguilleur(labo):
    mem, _ = labo
    C.corriger(mem, "Aissa", "histoire", "qui a construit la koutoubia ?", "almohades")
    assert {(x["matiere"], x["bonne_reponse"]) for x in mem.corrections_de()} == {
        ("histoire", "Almohades (1121-1269)"), ("orientation", "histoire")}


PUB = "6144 Publicité, publications et relations publiques"


def test_revision_apprend_et_persiste(labo):
    mem, tmp = labo
    question = "khlast lpub dyal lmagasin"   # encore ratée par le cerveau d'école (l'assurance est apprise le 18/12)
    assert ecole.repondre("comptabilite", question)[0]["reponse"] != PUB
    C.corriger(mem, "Aissa", "comptabilite", question, "6144")
    bilan = C.reviser(mem, "comptabilite")
    assert bilan["adoptee"] and bilan["corrections_apres"] == 1.0
    assert bilan["examen_apres"] >= bilan["examen_avant"] - C.TOLERANCE_EXAMEN
    assert mem.corrections_de("comptabilite", seulement_nouvelles=True) == []
    # redémarrage (nouvelle connexion, cache vidé) : le cerveau révisé revient de la base, l'original est intact
    assert not (ecole.dossier_revises() / "comptabilite.pt").exists()
    C.brancher(Memoire(f"sqlite:///{tmp / 'm.db'}"))
    assert ecole.repondre("comptabilite", question)[0]["reponse"] == PUB
    # nouvelle version de l'école (cerveau d'origine changé) : la révision périmée est oubliée, les corrections
    # repassent « à apprendre », puis sont réapprises sur le nouveau cerveau
    original = ecole.DOSSIER_CERVEAUX / "comptabilite.pt"
    original.write_bytes(original.read_bytes() + b" ")
    mem2 = Memoire(f"sqlite:///{tmp / 'm.db'}")
    C.brancher(mem2)
    assert mem2.matieres_revisees() == [] or "comptabilite" not in mem2.matieres_revisees()
    assert mem2.corrections_de("comptabilite", seulement_nouvelles=True)
    C.reviser_tout(mem2)
    assert ecole.repondre("comptabilite", question)[0]["reponse"] == PUB


def test_revision_qui_regresse_est_refusee(labo, monkeypatch):
    mem, _ = labo
    C.corriger(mem, "Aissa", "philosophie", "cogito ergo sum", "Descartes")
    avant = ecole.repondre("philosophie", "impératif catégorique")[0]
    mauvais = ecole.Cerveau(ecole.PAR_CLE["philosophie"].dim, len(ecole.PAR_CLE["philosophie"].actions))
    monkeypatch.setattr(C, "affiner", lambda cle, exemples: (ecole.charger(cle)[0], mauvais, []))
    bilan = C.reviser(mem, "philosophie")
    assert not bilan["adoptee"] and mem.revisions()[0]["adoptee"] is False
    assert ecole.repondre("philosophie", "impératif catégorique")[0] == avant
    assert mem.corrections_de("philosophie", seulement_nouvelles=True)      # toujours en attente


def test_outil_de_correction_de_l_assistante(labo):
    from ia_aissa.assistant import OUTILS, executer_outil
    mem, _ = labo
    assert any(o["name"] == "corriger_ia_aissa" for o in OUTILS)
    r = executer_outil("corriger_ia_aissa", {"matiere": "comptabilite", "question": "achat de laptops",
                                             "bonne_reponse": "2355"}, None,
                       lambda cle, q, rep: C.corriger(mem, "Aissa", cle, q, rep))
    assert r["bonne_reponse"] == "2355 Matériel informatique"


LACUNES_COMPTABLES = [("khlast lpub dyal lmagasin", "6144"), ("khlast transport dyal sel3a", "6142"),
                      ("khlast lcnss dyal lkhdama", "6174"), ("khlast ddriba dyal lmagasin", "6161"),
                      ("khlast l'expert comptable", "6136"), ("khlast lavocat", "6136")]


def test_etude_autonome_des_lacunes(labo):
    import json
    from types import SimpleNamespace as NS
    from ia_aissa import autonomie as A
    mem, _ = labo
    # une opération que le cerveau Comptabilité ne sait pas encore (chaque nouvel entraînement en apprend : on prend
    # la première encore incertaine de la liste plutôt qu'une phrase fixe)
    (question, compte), (autre, compte_autre) = [
        (q, c) for q, c in LACUNES_COMPTABLES
        if ecole.repondre_automatiquement(q)[0]["confiance"] < ecole.SEUIL_CONFIANCE][:2]
    for q in [question, "bonjour comment ça va", autre]:
        assert A.noter_si_lacune(mem, q)
    assert not A.noter_si_lacune(mem, "agadir")                       # IA AISSA est sûre d'elle : pas de lacune
    reponses = {question: ("comptabilite", compte), autre: ("comptabilite", compte_autre)}

    def moteur(**kw):
        consigne = kw["messages"][0]["content"]
        lignes = consigne.split("Questions :\n")[1].split("\n\n")[0].splitlines()
        sortie = []
        for ligne in lignes:
            i, q = ligne.split(". ", 1)
            m, r = reponses.get(q, (None, None))
            sortie.append({"id": int(i), "matiere": m, "reponse": r})
        return NS(content=[NS(type="text", text=json.dumps(sortie))])

    bilan = A.etudier_seule(mem, {"type": "anthropic", "modele": "claude-opus-5-5"}, NS(messages=NS(create=moteur)),
                            explorer=False)
    assert (bilan["etudiees"], bilan["apprises"], bilan["hors_programme"]) == (3, 2, 1)
    assert mem.lacunes_ouvertes() == []
    revisions = {b["matiere"]: b["adoptee"] for b in bilan["revisions"]}
    assert revisions["comptabilite"] and "orientation" in revisions   # l'aiguilleur révise aussi (adopté ou refusé)
    assert ecole.repondre("comptabilite", question)[0]["reponse"].startswith(compte)
    assert {c["source"] for c in mem.croissance()} == {"étude autonome"}


def test_lacune_hors_programme_gardee_et_revue_une_fois_par_semaine(tmp_path):
    """Séance du 20/12/2026 : une vraie question hors programme reste ouverte (relecture, repas du jour) et le moteur
    payant ne la revoit qu'au bout de 7 jours ; une salutation est fermée ; rien à étudier : aucun appel au moteur."""
    import json
    from datetime import datetime, timedelta, timezone
    from types import SimpleNamespace as NS
    from ia_aissa import autonomie as A
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    mem.ajouter_lacune("comment se forme un séisme sous la mer", "sciences", 0.1)
    mem.ajouter_lacune("salut toi comment tu vas", "langues", 0.1)
    appels = []

    def moteur(**kw):
        lignes = kw["messages"][0]["content"].split("Questions :\n")[1].split("\n\n")[0].splitlines()
        appels.append(len(lignes))
        sortie = [{"id": int(l.split(". ", 1)[0]), "matiere": None, "reponse": None,
                   "a_chercher": "séisme" in l} for l in lignes]
        return NS(content=[NS(type="text", text=json.dumps(sortie))])

    client, t = NS(messages=NS(create=moteur)), datetime(2026, 12, 20, 1, tzinfo=timezone.utc)
    bilan = A.etudier_seule(mem, {"type": "anthropic", "modele": "x"}, client, explorer=False, quand=t)
    assert (bilan["hors_programme"], bilan["gardees"]) == (2, 1)
    assert [l["question"] for l in mem.lacunes_ouvertes()] == ["comment se forme un séisme sous la mer"]
    assert A.lacunes_a_etudier(mem, quand=t + timedelta(days=6)) == []
    assert A.etudier_seule(mem, {"type": "anthropic", "modele": "x"}, client, explorer=False,
                           quand=t + timedelta(days=6))["etudiees"] == 0 and appels == [2]   # pas de nouvel appel
    assert len(A.lacunes_a_etudier(mem, quand=t + timedelta(days=7))) == 1                    # une semaine après
    mem.resoudre_lacune(mem.lacunes_ouvertes()[0]["id"])                 # la relecture y répond : marque oubliée
    assert A.lacunes_a_etudier(mem, quand=t) == [] and mem.reglages(A.CLE_ETUDE) == {}


def test_oublier_une_lacune_depuis_l_administration(tmp_path):
    """Séance du 23/12/2026 : « Oublier cette lacune » ferme la question (rien n'est effacé), note qui et quand, et
    retire ses marques d'étude et de repas ; l'étude et le repas du jour ne la revoient plus."""
    import json
    from streamlit.testing.v1 import AppTest
    from ia_aissa import autonomie as A
    from ia_aissa.nourrir import PREFIXE_SUITE
    url = f"sqlite:///{tmp_path / 'm.db'}"
    mem = Memoire(url)
    mem.ajouter_lacune("tu te souviens de ma tante Fatima ?", "langues", 0.1)
    mem.ajouter_lacune("comment se forme un séisme sous la mer", "sciences", 0.1)
    perso = mem.lacunes_ouvertes()[0]["id"]
    mem.definir_reglage(f"{PREFIXE_SUITE}{perso}", json.dumps({"depuis": "Tante", "liens": [], "epuise": True}))
    mem.definir_reglage(f"{A.CLE_ETUDE}{perso}", "2026-12-20T00:00:00+00:00")

    def page():
        import streamlit as st
        from ia_aissa.espace_admin import oublier_des_lacunes
        from ia_aissa.memoire import Memoire
        oublier_des_lacunes(Memoire(st.session_state["url"]))

    at = AppTest.from_function(page, default_timeout=120)
    at.session_state["url"] = url
    at.run()
    assert not at.exception and at.selectbox(key="lacune_a_oublier").value["id"] == perso
    at.button(key="oublier_lacune").click().run()
    assert not at.exception
    assert [l["question"] for l in mem.lacunes_ouvertes()] == ["comment se forme un séisme sous la mer"]
    assert A.lacunes_oubliees(mem)[perso]["qui"] == "Aissa" and "1 lacune(s) oubliée(s)" in at.caption[0].value
    assert mem.reglage(f"{PREFIXE_SUITE}{perso}") is None and mem.reglage(f"{A.CLE_ETUDE}{perso}") is None
    assert mem.compter_lacunes() == (2, 1)                              # fermée, pas effacée
    assert not A.oublier_lacune(mem, perso)                             # déjà fermée : rien à faire


def test_croissance_par_famille_de_sciences(labo):
    from ia_aissa import croissance
    mem, _ = labo
    depart = croissance.serie(mem).iloc[-1]
    C.corriger(mem, "Aissa", "unites", "la force se mesure en ?", "newton")
    C.reviser_tout(mem)
    apres = croissance.serie(mem).iloc[-1]
    assert apres["Sciences naturelles"] == depart["Sciences naturelles"] + 1
    assert apres["Sciences formelles"] == depart["Sciences formelles"]          # l'aiguilleur ne compte pas
    assert croissance.famille("comptabilite") == croissance.HUMAINES


def test_curiosite_guidee_par_le_progres(tmp_path):
    from ia_aissa.autonomie import par_progres
    from ia_aissa.croissance import vitesse_apprentissage
    from ia_aissa.memoire import Memoire
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    v = vitesse_apprentissage(mem)
    assert not v.empty and v["progres"].is_monotonic_decreasing and "orientation" not in set(v["matiere"])
    premiere, derniere = v["matiere"].iloc[0], v["matiere"].iloc[-1]
    lacunes = [{"id": 1, "matiere_devinee": derniere}, {"id": 2, "matiere_devinee": premiere}]
    assert [l["id"] for l in par_progres(mem, lacunes)] == [2, 1]


ARTICLE_LOCAL = ("Le contrôle de gestion aide la direction à piloter la performance. Le budget fixe les objectifs "
                 "de chaque centre de responsabilité. Le contrôle de gestion compare ensuite le budget au réalisé "
                 "et analyse chaque écart budgétaire. Un écart budgétaire défavorable déclenche une action corrective. "
                 "Le tableau de bord résume les indicateurs du contrôle de gestion pour chaque centre. ") * 2


def test_ia_aissa_lit_seule_sans_moteur(labo):
    from ia_aissa.autodidacte import ruminer_local
    from ia_aissa.bibliotheque import digerer
    d = ruminer_local(ARTICLE_LOCAL)
    noms = [c["nom"] for c in d["concepts"]]
    assert "Contrôle" in noms or "Budget" in noms or "Gestion" in noms
    assert d["famille"] in ("Sciences formelles", "Sciences naturelles", "Sciences humaines et gestion",
                            "Sciences appliquées") and 0 < d["confiance"] <= 0.6
    mem, _ = labo
    bilan = digerer(mem, None, None, "Wikipédia — Contrôle de gestion", ARTICLE_LOCAL, nb_bouchees=1)
    assert bilan["concepts"] >= 2 and bilan["exercices"] == 0 and mem.digestions()


def test_pratique_deliberee_sans_regression(labo):
    from ia_aissa.autodidacte import pratiquer
    mem, _ = labo
    bilan = pratiquer(mem, cle="ohm", pas=300)
    assert bilan["matiere"] == "ohm" and isinstance(bilan["adoptee"], bool)
    assert bilan["adoptee"] == (bilan["apres"] >= bilan["avant"] + 0.005)        # jamais d'adoption sans progrès
    assert mem.revisions()[0]["matiere"] == "ohm"
    assert pratiquer(mem, pas=200)["matiere"] != "orientation"                  # choisit seule sa matière


def test_pratique_de_nuit_sur_deux_graines(labo, monkeypatch):
    """La nuit (serveur calme), la pratique s'entraîne deux fois : adoptée seulement si les deux essais progressent,
    le meilleur est gardé ; le jour, un seul essai."""
    import datetime
    from ia_aissa import autodidacte as A
    mem, _ = labo
    nuit = datetime.datetime(2026, 12, 18, 3, 0, tzinfo=datetime.timezone.utc).timestamp()
    midi = datetime.datetime(2026, 12, 18, 12, 0, tzinfo=datetime.timezone.utc).timestamp()
    assert A.serveur_calme(nuit) and not A.serveur_calme(midi)
    monkeypatch.setattr(A, "serveur_calme", lambda maintenant=None: True)
    bilan = A.pratiquer(mem, cle="ohm", pas=200)
    assert bilan["graines"] == 2 and len(bilan["essais"]) == 2 and bilan["apres"] == max(bilan["essais"])
    assert bilan["adoptee"] == (min(bilan["essais"]) >= bilan["avant"] + A.GAIN_MINIMAL)
    # un essai chanceux et un autre sans progrès : rien n'est adopté
    from ia_aissa import corrections
    monkeypatch.setattr(A, "precision", lambda cerveau, epreuve: next(precisions))
    monkeypatch.setattr(corrections, "affiner", lambda cle, exemples, pas, seed: (None, f"cerveau {seed}", []))
    gardes = []
    monkeypatch.setattr(A.ecole, "sauvegarder", lambda m, cerveau, historique, revision=False: gardes.append(cerveau))
    precisions = iter([0.90, 0.80, 0.80])                        # essai 1 (+10 pts), essai 2 (0), puis « avant »
    bilan = A.pratiquer(mem, cle="ohm", pas=200)
    assert bilan["essais"] == [0.90, 0.80] and bilan["avant"] == 0.80 and not bilan["adoptee"] and gardes == []
    monkeypatch.setattr(A, "serveur_calme", lambda maintenant=None: False)
    precisions = iter([0.90, 0.80])
    bilan = A.pratiquer(mem, cle="ohm", pas=200)
    assert bilan["graines"] == 1 and bilan["adoptee"]            # le jour, un seul essai suffit (comme avant)
    assert len(gardes) == 1


def test_apprendre_de_ses_propres_reponses(labo):
    from ia_aissa.autodidacte import apprendre_de_soi
    from ia_aissa.pensee import penser
    mem, _ = labo
    conclusion = {}
    penser("chkoun li bna lkoutoubia", mem, conclusion)
    assert conclusion["accord"] and conclusion["reponse"] == "Almohades (1121-1269)"
    assert apprendre_de_soi(mem, "chkoun li bna lkoutoubia", conclusion)
    assert any(c["source"] == "auto-apprentissage" for c in mem.corrections_de("histoire"))
    assert not apprendre_de_soi(mem, "bla bla bla", {"cle": "histoire", "reponse": "Almohades (1121-1269)",
                                                   "confiance": 0.5, "accord": True})        # pas assez sûre


def test_elle_se_corrige_avec_son_programme(labo):
    from ia_aissa.autodidacte import apprendre_du_programme, forme_originale
    mem, _ = labo
    assert forme_originale("photosynthese", "La photosynthèse des plantes") == "Photosynthèse"
    assert apprendre_du_programme(mem, "photosynthèse", "Sciences naturelles")
    assert mem.corrections_de("familles_sciences")[0]["bonne_reponse"] == "Sciences naturelles"
    assert not apprendre_du_programme(mem, "théorie des graphes", "Sciences formelles")     # déjà su


def test_fiscalite_locale_is_cotisation_minimale_et_tva_due():
    from ia_aissa import connaissances as K
    from ia_aissa.pensee import penser
    assert K.calculer_is_du(500_000, 2_000_000)["is_du"] == 100_000                      # IS 20 % > CM
    assert K.calculer_is_du(-50_000, 3_000_000)["is_du"] == 7_500                        # déficit : CM 0,25 %
    assert K.calculer_is_du(10_000, 100_000)["is_du"] == 3_000                           # plancher de 3 000 DH
    assert K.calculer_tva_due(50_000, 30_000)["tva_due"] == 20_000
    assert K.calculer_tva_due(20_000, 26_000)["credit_de_tva"] == 6_000
    assert "IS dû 7 500" in penser("déficit de 50 000 dh avec un chiffre d'affaires de 3 000 000 dh")[0]
    assert "IS dû 100 000" in penser("IS pour un bénéfice de 500 000 dh et un chiffre d affaires de 2 000 000 dh")[0]
    assert "crédit de TVA 6 000" in penser("tva collectée 20 000 dh, tva déductible 26 000 dh")[0]


def test_hygiene_de_la_memoire(labo):
    import json
    import time
    from ia_aissa.pensee import elaguer
    mem, _ = labo
    concept = lambda nom: json.dumps([{"nom": nom, "explication": "x"}])
    mem.garder_digestion("IA AISSA", "web", "Sciences naturelles", concept("Photosynthèse"), "", 0.5)
    mem.garder_digestion("IA AISSA", "web", "Sciences naturelles", concept("photosynthese"), "", 0.5)   # doublon
    mem.garder_digestion("Aissa", "mon livre", "Sciences humaines et gestion", concept("Budget"), "", 0.9)
    assert elaguer(mem)["dense"] is False and len(mem.digestions()) == 3                 # pas dense : rien ne bouge
    bilan = elaguer(mem, forcer=True)
    assert bilan["fusionnes"] == 1 and len(mem.digestions()) == 2
    premiere = min(d["id"] for d in mem.digestions())
    mem.definir_reglage(f"lecture_utilisee:{premiere}", "1")                             # utilisée pour répondre
    bilan = elaguer(mem, forcer=True, maintenant=time.time() + 8 * 86_400)              # 8 jours plus tard
    assert bilan["oublies"] == 0 and {d["source"] for d in mem.digestions()} == {"web", "mon livre"}
    mem.garder_digestion("IA AISSA", "web2", "Sciences naturelles", concept("Volcan"), "", 0.5)
    bilan = elaguer(mem, forcer=True, maintenant=time.time() + 8 * 86_400)
    assert bilan["oublies"] == 1 and "web2" not in {d["source"] for d in mem.digestions()}  # jamais utilisée : oubliée


def test_quarantaine_rumination_recursive_et_analogies(labo):
    from ia_aissa.autodidacte import (analogies_mathematiques, mettre_en_quarantaine, pertinence_programme,
                                      quarantaine, ruminer_recursif)
    mem, _ = labo
    assert pertinence_programme(ARTICLE_LOCAL) >= 0.15
    assert pertinence_programme("Zorglub frimousse zorglub frimousse quibble wobble quibble wobble") < 0.15
    mettre_en_quarantaine(mem, "Wikipédia — Zorglub", "zorglub", 0.02)
    assert quarantaine(mem)[0]["sujet"] == "zorglub"
    d, essais = ruminer_recursif(ARTICLE_LOCAL * 2, ARTICLE_LOCAL[:600])
    assert essais == 4 and d["concepts"]                                                 # 3 reformulations sous 75 %
    assert analogies_mathematiques(mem, "Photosynthèse", "Wikipédia — Photosynthèse") == 3
    titres = [i["titre"] for i in mem.idees_de("IA AISSA")]
    assert len(titres) == 3 and all("Photosynthèse" in t for t in titres)


def test_crises_financieres_synthetiques(labo):
    import numpy as np
    from ia_aissa.autodidacte import generer_crise, resoudre_crises
    mem, _ = labo
    rng = np.random.default_rng(3)
    crises = [generer_crise(rng) for _ in range(200)]
    assert any(c["ecart_pct"] >= 0.25 for c in crises) and any(c["ecart_pct"] < 0.1 for c in crises)
    bilan = resoudre_crises(mem, n=5, rng=np.random.default_rng(4))
    assert bilan["crises"] == 5 and 0 <= bilan["justes"] <= 5
    assert (bilan["pratique"] is None) == (bilan["justes"] == 5)                         # une erreur = s'exercer
    assert mem.reglages("crises:")


def test_memoire_vive_mesuree_et_allegee():
    from ia_aissa import ecole
    from ia_aissa.pensee import alleger, memoire_vive_mo
    ram = memoire_vive_mo()
    assert ram is None or ram > 10
    ecole.charger("tva")
    bilan = alleger(plafond=1)                       # plafond minuscule : elle doit s'alléger
    assert bilan["allege"] and not ecole._CACHE
    assert not alleger(plafond=10**9)["allege"]


def test_la_conversation_d_aissa_rejouee():
    """Les messages réels d'Aissa qui avaient mis IA AISSA en défaut."""
    from ia_aissa import connaissances as K
    from ia_aissa.espace import intention
    from ia_aissa.pensee import penser
    assert K.calculer_paie(K.brut_pour_net(6000))["salaire_net"] == 6000
    o = K.optimiser_salaire(6000)
    assert o["avec_indemnites"]["cout_employeur"] < o["tout_salaire"]["cout_employeur"]
    question = "SI UN SALAIRE DE 6000 NET QUEL SERA LE SALIRE BRUTE OPTIMSES LE MOINS CHERE EN CNSS ET IR SANS PERDRE AVANTAGES"
    r = penser(question)[0]
    assert "6 459.87" in r and "Optimisation légale" in r and "droits CNSS" in r       # honnête sur les avantages
    suite = penser("EXLIQUE PLUS", precedente=question)[0]
    assert suite.startswith("Je reprends ta question précédente") and "Comment j'ai raisonné" in suite
    assert intention("SIMULE UN BULLETIN DE PAIE CAS MAROC") is None                    # pas le bulletin de notes
    assert "7 273.65" in penser("SIMULE UN BULLETIN DE PAIE CAS MAROC")[0]
    assert "trompée" in penser("NON")[0] and "J'apprends en continu" in penser("TU DOIS APPRENDRE")[0]
    reponse, _, confiance = penser("bof")
    assert "pas sûre de comprendre" in reponse and confiance < 0.5                     # plus de réponse au hasard


def test_non_c_est_corrige_pendant_la_conversation(labo):
    from ia_aissa.pensee import correction_dans_la_conversation
    mem, _ = labo
    precedente = "paiement de la facture maroc telecom"
    merci = correction_dans_la_conversation("non, c'est 6145", mem,
                                            {"cle": "comptabilite", "reponse": "6125"}, precedente)
    assert "6145 Frais postaux" in merci
    assert mem.corrections_de("comptabilite")[0]["question"] == precedente
    assert correction_dans_la_conversation("non", mem, {"cle": "comptabilite"}, precedente) is None


def _pdf_de_test(texte):
    """Un vrai petit PDF avec du texte (sans dépendance supplémentaire)."""
    lignes = [texte[i:i + 90] for i in range(0, len(texte), 90)][:40]
    flux = "BT /F1 9 Tf 20 800 Td 11 TL " + " ".join(f"({l}) '" for l in lignes) + " ET"
    objets = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
              "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
              "/Resources << /Font << /F1 5 0 R >> >> >>",
              f"<< /Length {len(flux)} >>\nstream\n{flux}\nendstream",
              "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    sortie, positions = "%PDF-1.4\n", []
    for i, o in enumerate(objets, 1):
        positions.append(len(sortie.encode("latin-1")))
        sortie += f"{i} 0 obj\n{o}\nendobj\n"
    xref = len(sortie.encode("latin-1"))
    sortie += f"xref\n0 {len(objets) + 1}\n0000000000 65535 f \n" + "".join(f"{p:010d} 00000 n \n" for p in positions)
    sortie += f"trailer\n<< /Size {len(objets) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF"
    return sortie.encode("latin-1")


def test_ingestion_d_un_livre_pdf_sans_cle_api(labo, tmp_path, monkeypatch):
    import json
    import os
    import tempfile
    from ia_aissa.pensee import confirmation_ingestion, ingerer_pdf
    mem, _ = labo
    crees = []
    vrai = tempfile.NamedTemporaryFile
    monkeypatch.setattr(tempfile, "NamedTemporaryFile", lambda **kw: crees.append(vrai(**kw)) or crees[-1])
    texte = ARTICLE_LOCAL.replace("ô", "o").replace("é", "e").replace("è", "e")
    bilan = ingerer_pdf(mem, "cours.pdf", _pdf_de_test(texte), fichier_json=tmp_path / "data" / "aissa_memoire.json")
    assert bilan["concepts"] >= 2 and bilan["entier"]
    assert not os.path.exists(crees[0].name)                                          # fichier temporaire supprimé
    archive = json.loads((tmp_path / "data" / "aissa_memoire.json").read_text(encoding="utf-8"))
    assert archive[0]["source"] == "cours.pdf" and archive[0]["concepts"]
    assert mem.digestions()[0]["utilisateur"] == "Aissa"                              # jamais oublié par l'élagage
    message = confirmation_ingestion(bilan)
    assert "Klit lktab kamel" in message and "supprimer le fichier source" in message
    import io
    import zipfile
    epub = io.BytesIO()
    with zipfile.ZipFile(epub, "w") as z:
        z.writestr("chap1.xhtml", "<html><body>" + "".join(f"<p>{p}.</p>" for p in ARTICLE_LOCAL.split(". ")) + "</body></html>")
    assert ingerer_pdf(mem, "livre.epub", epub.getvalue(), fichier_json=tmp_path / "e.json")["concepts"] >= 2
    with pytest.raises(ValueError, match="iwelah.com/fr/ocr-pdf"):
        ingerer_pdf(mem, "scan.pdf", _pdf_de_test(" "), fichier_json=tmp_path / "x.json")


def test_les_documents_de_chacun_restent_les_siens(labo):
    import json
    from ia_aissa.bibliotheque import chercher
    mem, _ = labo
    fiche = lambda nom: json.dumps([{"nom": nom, "explication": f"{nom} : marge brute et budget de l'entreprise"}])
    mem.garder_digestion("Aissa", "bilan société A", "Sciences humaines et gestion", fiche("Marge confidentielle A"), "", .5)
    mem.garder_digestion("Karim", "bilan société B", "Sciences humaines et gestion", fiche("Marge confidentielle B"), "", .5)
    mem.garder_digestion("IA AISSA", "Wikipédia", "Sciences humaines et gestion", fiche("Marge brute"), "", .5)
    vus = {l["source"] for l in chercher(mem, "marge brute budget", utilisateur="Aissa")}
    assert "bilan société A" in vus and "Wikipédia" in vus and "bilan société B" not in vus


class _BrouteurFactice:
    """Un brouteur sans réseau : chaque URL renvoie le PDF prévu, ou un refus."""
    def __init__(self, fichiers):
        self.fichiers = fichiers

    def telecharger(self, url, chemin):
        from ia_aissa.bibliotheque import ErreurBroutage
        contenu = self.fichiers[url]
        if isinstance(contenu, Exception):
            raise contenu
        if contenu == "403":
            raise ErreurBroutage("site.org refuse l'accès aux robots (403) : IA AISSA cherche ailleurs.")
        open(chemin, "wb").write(contenu)
        return len(contenu)


def test_livres_libres_recommandation_et_droits(labo, monkeypatch):
    from ia_aissa import livres_libres as LL
    from ia_aissa.bibliotheque import ErreurBroutage
    from ia_aissa.espace import intention
    mem, _ = labo
    assert intention("recommande moi des sites de livres gratuits en pdf") == "livres_libres"
    texte = LL.recommander("comptabilité management")
    assert "OpenStax" in texte and "management.org" in texte and "jamais de sites piratés" in texte
    assert LL.site_refuse("http://livre21.com/pf613.html") and not LL.site_refuse("https://openstax.org/x.pdf")
    propre = ARTICLE_LOCAL.replace("ô", "o").replace("é", "e").replace("è", "e")
    pirate = "Ce document est la propriete exclusive de Quelqu'un - 13 Septembre 2010. " + propre
    b = _BrouteurFactice({"https://libre.org/cours.pdf": _pdf_de_test(propre),
                          "https://libre.org/vole.pdf": _pdf_de_test(pirate)})
    bilan = LL.manger_livre(mem, b, "https://libre.org/cours.pdf", "Cours libre")
    assert bilan["concepts"] >= 2 and LL.deja_lu(mem, "https://libre.org/cours.pdf")
    with pytest.raises(ErreurBroutage, match="non autorisée"):
        LL.manger_livre(mem, b, "https://libre.org/vole.pdf")
    with pytest.raises(ErreurBroutage, match="ce site"):
        LL.manger_livre(mem, b, "http://livre21.com/LIVREF/F34/F034040.pdf")


def test_si_le_site_refuse_elle_cherche_ailleurs(labo, monkeypatch):
    from ia_aissa import livres_libres as LL
    mem, _ = labo
    propre = ARTICLE_LOCAL.replace("ô", "o").replace("é", "e").replace("è", "e")
    monkeypatch.setattr(LL, "catalogue_openstax", lambda b: [("Principles of Accounting", "https://a.org/refus.pdf"),
                                                             ("Principles of Management", "https://a.org/ok.pdf")])
    b = _BrouteurFactice({"https://a.org/refus.pdf": "403", "https://a.org/ok.pdf": _pdf_de_test(propre)})
    bilan = LL.repas_de_livre(mem, b)
    assert bilan["source"] == "OpenStax — Principles of Management" and "403" in bilan["refus"][0]
    assert LL.repas_de_livre(mem, b)["source"] is None                       # tout est lu ou refusé : rien à refaire


CGI_2021 = ("Article 98. Taux normal. Le taux normal de la taxe sur la valeur ajoutee est fixe a 20% pour toutes les "
            "operations non soumises a un taux reduit. Article 99. Taux reduits. Sont soumises a la taxe sur la valeur "
            "ajoutee au taux reduit de 7% avec droit a deduction les ventes d'eau et les produits pharmaceutiques. "
            "Sont soumises au taux de 14% les prestations de transport et l'energie electrique. ")
CGI_2026 = ("Article 98. Taux normal. Le taux normal de la taxe sur la valeur ajoutee est fixe a 20%. Article 99. Taux "
            "reduit. Sont soumises a la taxe sur la valeur ajoutee au taux reduit de 10% avec droit a deduction "
            "l'eau et l'energie electrique. Les taux de 7% et de 14% sont supprimes a compter du 1er janvier 2026. ")


def test_elle_repond_avec_ce_qu_elle_a_lu_dans_le_cgi(labo, tmp_path):
    from ia_aissa.lecture import examen_lecture, historique_examens
    from ia_aissa.pensee import ingerer_pdf, penser
    mem, _ = labo
    for nom, texte in (("CGI_2021.pdf", CGI_2021 * 2), ("CGI_2026.pdf", CGI_2026 * 2)):
        bilan = ingerer_pdf(mem, nom, _pdf_de_test(texte), "Bibliothèque", fichier_json=tmp_path / "m.json")
        assert bilan["passages_gardes"] >= 1
    reponse, etapes, _ = penser("QU IL EST LEVOLUSTION DE TVA AU MAROC DE 2021 A 2026", mem, utilisateur="Visiteur x")
    assert reponse.startswith("D'après mes lectures") and "CGI_2021.pdf" in reponse and "CGI_2026.pdf" in reponse
    assert "Connaissance intégrée" not in reponse                                   # ses lectures d'abord
    seule = penser("quel est le taux de tva sur l'energie electrique en 2026 ?", mem, utilisateur="Visiteur x")[0]
    assert "CGI_2026.pdf" in seule and "CGI_2021.pdf" not in seule and "10" in seule
    assert "Connaissance intégrée" in penser("évolution de l'IS", mem)[0]           # rien lu sur l'IS : elle le dit
    bilan = examen_lecture(mem, n=10)
    assert bilan["questions"] > 0 and bilan["score"] >= 0.5 and historique_examens(mem)


def test_un_scan_est_envoye_a_l_ocr_d_iwelah_puis_lu_en_texte(labo, tmp_path):
    from ia_aissa.pensee import GUIDE_OCR, ingerer_pdf, penser
    mem, _ = labo
    assert "https://iwelah.com/fr/ocr-pdf/" in GUIDE_OCR and "Redépose-le moi" in GUIDE_OCR
    texte_ocr = (CGI_2026 * 2).encode("utf-8")                            # le .txt téléchargé depuis IWELAH
    bilan = ingerer_pdf(mem, "CGI_2026_ocr.txt", texte_ocr, "Bibliothèque", fichier_json=tmp_path / "m.json")
    assert bilan["passages_gardes"] >= 1
    assert "CGI_2026_ocr.txt" in penser("taux de tva sur l'energie electrique", mem)[0]


def test_revision_non_adoptee_pas_relancee_sans_nouvelle_correction(tmp_path, monkeypatch):
    from ia_aissa import corrections as C
    from ia_aissa.memoire import Memoire
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    appels = []
    monkeypatch.setattr(C, "reviser", lambda m, cle: appels.append(cle) or {"matiere": cle, "adoptee": False})
    mem.ajouter_correction("Aissa", "pcm", "facture d'eau", "6125 Achats non stockés de matières et fournitures",
                           "utilisateur")
    assert C.a_reviser(mem) == ["pcm"]
    C.reviser_tout(mem)
    assert appels == ["pcm"] and C.a_reviser(mem) == []          # non adoptée : pas relancée à chaque message
    C.reviser_tout(mem)
    assert appels == ["pcm"]
    mem.ajouter_correction("Aissa", "pcm", "loyer du local", "6131 Locations et charges locatives", "utilisateur")
    assert C.a_reviser(mem) == ["pcm"]                           # une nouvelle correction : nouvelle tentative
    C.reviser_tout(mem)
    assert appels == ["pcm", "pcm"]


def test_tva_au_taux_normal_vaut_20_pour_cent():
    """« au taux normal » ne doit jamais être pris pour un produit exonéré (erreur vue en ligne le 31/10/2026)."""
    from ia_aissa.pensee import penser
    for q in ("Combien fait la TVA sur 1000 dirhams au taux normal ?", "TVA au taux standard sur 1000 DH",
              "quelle est la TVA sur 1000 dh"):
        assert "TVA 200 DH" in penser(q, None)[0], q
    assert "TVA 100 DH" in penser("TVA 1000 DH taux 10%", None)[0]
    assert "taux de 0%" in penser("TVA sur 1000 dirhams de médicaments", None)[0]


def test_taux_is_et_tva_par_exercice_selon_les_notes_circulaires_dgi():
    """Taux recopiés des notes circulaires DGI n° 733 (IS, LF 2023) et n° 735 (TVA, LF 2024), lues le 04/11/2026."""
    from ia_aissa import taux_exercice as TE
    from ia_aissa.decortiqueur import taux_is_par_exercice, taux_tva_par_produit
    from ia_aissa.pensee import penser
    # IS : bénéfice ≤ 300 000 DH (10 % → 20 %), > 1 MDH et < 100 MDH (31 % → 20 %), ≥ 100 MDH (31 % → 35 %)
    assert [TE.taux_is(250_000, a)["taux"] for a in (2023, 2024, 2025, 2026)] == [.125, .15, .175, .20]
    assert [TE.taux_is(5_000_000, a)["taux"] for a in (2023, 2024, 2025, 2026)] == [.2825, .255, .2275, .20]
    assert [TE.taux_is(150_000_000, a)["taux"] for a in (2023, 2024, 2025, 2026)] == [.32, .33, .34, .35]
    assert TE.taux_is(500_000, 2024)["taux"] == .20                                    # 300 001 à 1 MDH : 20 %
    assert TE.taux_is(5_000_000, 2025, "industriel")["taux"] == .215
    assert TE.taux_is(5_000_000, 2025, "plafonné")["taux"] == .20                       # maintenu à 20 %
    assert TE.taux_is(150_000_000, 2024, "plafonné")["taux"] == .275
    assert TE.taux_is(1, 2025, "zai/cfc")["taux"] == .1875 and TE.taux_is(1, 2024, "crédit/assurance")["taux"] == .385
    assert TE.taux_is(1, 2019) is None                                                   # rien d'inventé
    # TVA : électricité 14 → 16 → 18 → 20 % ; transport urbain et routier 14 → 13 → 12 → 10 % ; eau domestique 0 %
    assert [TE.taux_tva("énergie électrique", a) for a in (2023, 2024, 2025, 2026)] == [.14, .16, .18, .20]
    assert TE.taux_tva(TE.produit_dans("transport urbain"), 2025) == .12
    assert TE.taux_tva(TE.produit_dans("eau potable"), 2024) == 0.0 and TE.taux_tva("inconnu", 2025) is None
    # La pensée propre répond par exercice, sans prendre l'année pour un montant
    assert "**18 %**" in penser("TVA sur 1000 dh d'électricité en 2025", None)[0]
    assert "TVA 180 DH" in penser("TVA sur 1000 dh d'électricité en 2025", None)[0]
    assert "**25,5 %**" in penser("taux IS 2024", None)[0] and "2 024 DH" not in penser("taux IS 2024", None)[0]
    assert "IS 1 275 000 DH" in penser("IS sur un bénéfice de 5 000 000 dh en 2024", None)[0]
    assert "12,5 %" in penser("chhal dariba 3la rb7 dyal charika 2023 200000 dh", None)[0]
    assert "38,5 %" in penser("IS banque 2024", None)[0]
    assert "IS" not in penser("what is the population in 2024", None)[0][:20]           # « is » anglais
    assert "taux de 20%" in penser("TVA sur 1000 dh en 2025", None)[0]                  # « en » n'est pas un produit
    # Tableaux du décortiqueur
    t = taux_is_par_exercice()
    assert list(t.columns) == ["Situation", "2022", "2023", "2024", "2025", "2026"] and t.iloc[0]["2023"] == "12,5 %"
    assert taux_tva_par_produit().iloc[0]["2025"] == "18 %"


def test_rappel_des_echeances_dans_le_chat_depuis_le_profil(tmp_path):
    """« Qu'est-ce que je dois payer ce mois-ci ? » : échéances du mois tirées du profil retenu (sinon, invitation)."""
    import datetime
    from ia_aissa import obligations as O
    from ia_aissa.espace import intention
    from ia_aissa.memoire import Memoire
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    assert "Retenir mon profil" in O.reponse_rappel(mem, "Aissa")[0]                    # pas de profil : on l'invite
    O.garder_profil(mem, "Aissa", {"forme": O.FORMES[0], "debut": datetime.date(2024, 1, 1), "ca": 1_500_000,
                                   "benefice": 200_000, "salaries": 2, "masse": 12_000, "is_precedent": 40_000,
                                   "tva_mensuelle": 10_000, "inutile": "pas gardé"})
    assert "inutile" not in O.profil_de(mem, "Aissa") and O.profil_de(mem, "Autre") is None
    texte, elements = O.reponse_rappel(mem, "Aissa", datetime.date(2026, 11, 5))
    assert "En novembre 2026" in texte and "**10/11** (dans 5 jour(s)) : CNSS" in texte
    assert "TVA du mois 10/2026" in texte and "Prochaine échéance : **10/11/2026**" in texte    # CA ≥ 1 MDH : mensuelle
    assert elements and elements[0]["type"] == "tableau"
    decembre = O.reponse_rappel(mem, "Aissa", datetime.date(2026, 12, 20))[0]
    assert "acompte provisionnel n° 4" in decembre and "déjà payée ?" in decembre
    for q in ("qu'est-ce que je dois payer ce mois-ci ?", "mes échéances", "chno khassni nkhalles had chhar",
              "que dois-je déclarer", "prochaine échéance"):
        assert intention(q) == "echeances", q
    assert intention("TVA sur 1000 dh") != "echeances"


def test_colonne_payee_du_calendrier_synchronisee_avec_le_chat(tmp_path, monkeypatch):
    """La colonne « ✅ Payée » du calendrier et « j'ai payé la CNSS » du chat partagent la même liste : une coche dite
    dans le chat apparaît cochée dans le calendrier, une coche du calendrier n'est plus rappelée dans le chat, une
    décoche la remet à payer ; la simulation s'affiche avec la colonne cochable."""
    import datetime
    from ia_aissa import obligations as O
    from ia_aissa.memoire import Memoire
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    j = datetime.date(2026, 11, 27)
    profil = {"forme": O.FORMES[0], "debut": datetime.date(2015, 1, 1), "ca": 3_000_000, "salaries": 3,
              "masse": 20_000, "is_precedent": 50_000, "tva_mensuelle": 0}
    O.garder_profil(mem, "Aissa", profil)
    cal = O.calendrier(O.FORMES[0], 2026, datetime.date(2015, 1, 1), 3_000_000, 3, 20_000, 50_000, 0, j)["tableau"]
    O.marquer_payee(mem, "Aissa", "j'ai payé la CNSS", j)                              # dans le chat
    t = O.avec_payees(cal, O.payees_de(mem, "Aissa"))
    cnss = (t["Date limite"] == "10/11/2026") & t["Obligation"].str.startswith("CNSS")
    assert t.loc[cnss, O.COLONNE_PAYEE].all() and t[O.COLONNE_PAYEE].sum() == 1        # cochée dans le calendrier
    assert O.enregistrer_coches(mem, "Aissa", t, j) == (0, 0)                           # rien changé : rien écrit
    # séance du 01/01/2027 : le résumé en tête, d'après la colonne « ✅ Payée »
    b = O.bilan_payees(t)
    montant = float(t.loc[cnss, "Montant estimé"].iloc[0])
    assert b["payees"] == 1 and b["total"] == len(t) and b["verse"] == round(montant, 2) and montant > 0
    assert round(b["verse"] + b["reste"], 2) == round(float(t["Montant estimé"].sum()), 2)
    assert b["phrase"].startswith(f"1 échéance payée sur {len(t)} cette année, ") and "déjà versés (estimés)" in b["phrase"]
    assert O.bilan_payees(O.avec_payees(cal, set()))["phrase"].startswith("0 échéance payée sur")
    tva = (t["Date limite"] == "30/11/2026") & t["Obligation"].str.startswith("TVA")
    t.loc[tva, O.COLONNE_PAYEE] = True                                                  # cochée dans le calendrier
    assert O.enregistrer_coches(mem, "Aissa", t, j) == (1, 0)
    mois = O.reponse_rappel(mem, "Aissa", j)[0]
    assert "✅ Déjà payé ce mois-ci : CNSS" in mois and "TVA du mois 10/2026" in mois.split("✅ Déjà payé")[1]
    assert "TVA du mois 10/2026" in O.annuler_dernier_paiement(mem, "Aissa")          # la dernière cochée, d'où qu'elle vienne
    t = O.avec_payees(cal, O.payees_de(mem, "Aissa"))
    t.loc[cnss, O.COLONNE_PAYEE] = False                                                # décochée dans le calendrier
    assert O.enregistrer_coches(mem, "Aissa", t, j) == (0, 1) and O.payees_de(mem, "Aissa") == set()
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")
    import ia_aissa.parole as P
    monkeypatch.setattr(P, "synthetiser", lambda t, l: b"ID3")
    from ia_aissa.partage import memoire
    try:
        at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "controle_gestion_ia.py"),
                               default_timeout=300).run()
        liste = at.sidebar.selectbox[0]
        liste.select(next(o for o in liste.options if o.endswith("Mes impôts et déclarations (calendrier)"))).run()
        assert not at.exception
        assert any(i.value.lstrip("✅ ").startswith("0 échéance payée sur ") for i in at.info)   # résumé en tête
        assert any("| Payées cette année | **0 sur " in m.value for m in at.markdown)          # en tête des résultats
        calendrier = next(e for e in at.dataframe if O.COLONNE_PAYEE in e.value.columns)
        assert calendrier.proto.editing_mode != calendrier.proto.EditingMode.READ_ONLY   # cochable (data_editor)
        assert calendrier.value[O.COLONNE_PAYEE].dtype == bool
    finally:
        memoire.clear()                     # la mémoire de l'application ne garde pas cette base pour les suivants


def test_echeance_payee_cochee_dans_le_chat_et_rappel_discret(tmp_path, monkeypatch):
    """« j'ai payé la CNSS » coche l'échéance courante (plus rappelée) ; « annule mon dernier paiement » la décoche ;
    à l'ouverture, une ligne discrète signale une échéance non payée à moins de 5 jours."""
    import datetime
    from ia_aissa import obligations as O
    from ia_aissa.espace import intention
    from ia_aissa.memoire import Memoire
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    j = datetime.date(2026, 11, 27)
    assert O.rappel_discret(mem, "Aissa", j) is None                                    # pas de profil : rien
    O.garder_profil(mem, "Aissa", {"forme": O.FORMES[0], "debut": datetime.date(2015, 1, 1), "ca": 3_000_000,
                                   "salaries": 3, "masse": 20_000, "is_precedent": 50_000, "tva_mensuelle": 0})
    assert "CNSS" in O.rappel_discret(mem, "Aissa", j) and "date passée" in O.rappel_discret(mem, "Aissa", j)
    texte, cochees = O.marquer_payee(mem, "Aissa", "j'ai payé la CNSS et la TVA", j)
    assert [e["Date limite"] for e in cochees] == ["10/11/2026", "30/11/2026"]           # celles du mois, pas septembre
    assert "C'est noté" in texte and "TVA du mois 10/2026" in texte
    assert O.rappel_discret(mem, "Aissa", j).startswith("⏰ IR sur salaires de 10/2026")
    mois = O.reponse_rappel(mem, "Aissa", j)[0]
    assert "✅ Déjà payé ce mois-ci : CNSS" in mois and "**10/11** (⚠️" not in mois
    O.marquer_payee(mem, "Aissa", "khallest l'IR", j)
    assert O.rappel_discret(mem, "Aissa", j) is None                                    # tout est réglé
    assert "IR sur salaires" in O.annuler_dernier_paiement(mem, "Aissa")
    assert O.rappel_discret(mem, "Aissa", j).startswith("⏰ IR")
    assert "Laquelle" in O.marquer_payee(mem, "Aissa", "j'ai payé", j)[0]
    assert O.rappel_discret(mem, "Aissa", datetime.date(2026, 11, 15)) is None         # rien à moins de 5 jours
    for q in ("j'ai payé la CNSS", "j'ai déjà réglé la TVA", "khallest l'IR"):
        assert intention(q) == "paiement_fait", q
    assert intention("annule mon dernier paiement") == "annuler_paiement"
    # Dans l'application : le chat coche l'échéance
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")
    import ia_aissa.parole as P
    monkeypatch.setattr(P, "synthetiser", lambda t, l: b"ID3")
    monkeypatch.setattr(O, "rappel_discret", lambda m, u, a=None: "⏰ Test du rappel discret")
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "controle_gestion_ia.py"),
                           default_timeout=300).run()
    assert any("Test du rappel discret" in c.value for c in at.caption)
    visiteur = at.session_state["utilisateur"]
    O.garder_profil(mem, visiteur, O.profil_de(mem, "Aissa"))
    at.chat_input[0].set_value("j'ai payé la CNSS").run()
    assert not at.exception
    assert any("C'est noté" in str(m.value) and "CNSS" in str(m.value) for m in at.markdown)
    assert len(O.payees_de(mem, visiteur)) == 1 and O.payees_de(mem, "Aissa") != O.payees_de(mem, visiteur)


def test_retenue_de_5_pour_cent_sur_loyers_verses_a_des_societes_grandes_entreprises(tmp_path):
    """LF 2026 (DGI, mesures du 01/07/2026, lu le 11/12/2026) : chiffre d'affaires ≥ 500 MDH → 5 % des loyers versés à
    des sociétés soumises à l'IS, dès les loyers payés en juillet 2026, versés avant la fin du mois suivant."""
    import datetime
    from ia_aissa import obligations as O
    from ia_aissa.memoire import Memoire
    debut, j = datetime.date(2010, 1, 1), datetime.date(2026, 12, 11)
    cal = lambda ca, annee=2026: O.calendrier(O.FORMES[0], annee, debut, ca, 0, 0, 0, 0, j, 0, 0, 200_000)["tableau"]
    lignes = cal(600_000_000)
    ras = lignes[lignes["Obligation"].str.contains("5 % sur loyers versés à des sociétés")]
    assert len(ras) == 6 and ras["Montant estimé"].eq(10_000).all()                     # juillet à décembre 2026
    assert ras["Date limite"].iloc[0] == "31/08/2026" and "07/2026" in ras["Obligation"].iloc[0]
    assert "247-XXXXVI" in ras["Base légale"].iloc[0] and "seuil de 500 MDH" in ras["Base légale"].iloc[0]
    # séance du 01/01/2027, relu dans le CGI 2026 (art. 157-I, 247-XXXXVI) : 500 MDH dès le 01/07/2026, 350 MDH dès
    # 2027, 200 MDH dès 2028 ; les honoraires versés à des sociétés aussi (art. 15 bis)
    assert [O.seuil_ras_societes(datetime.date(*d)) for d in [(2026, 6, 30), (2026, 7, 1), (2027, 1, 1), (2028, 3, 1)]] \
        == [None, 500_000_000, 350_000_000, 200_000_000]
    cinq = lambda ca, annee: O.calendrier(O.FORMES[0], annee, debut, ca, 0, 0, 0, 0, j, 0, 0, 100_000, 40_000)[
        "tableau"].query("Obligation.str.contains('5 % sur')", engine="python")
    assert len(cinq(400_000_000, 2026)) == 0 and len(cinq(400_000_000, 2027)) == 24                  # seuil 350 MDH
    assert len(cinq(250_000_000, 2027)) == 0 and len(cinq(250_000_000, 2028)) == 24                  # seuil 200 MDH
    hono = cinq(400_000_000, 2027).query("Obligation.str.contains('honoraires')", engine="python")
    assert len(hono) == 12 and hono["Montant estimé"].eq(2_000).all() and "seuil de 350 MDH" in hono["Base légale"].iloc[0]
    assert len(cal(600_000_000, 2027).query("Obligation.str.contains('5 % sur loyers')", engine="python")) == 12
    assert not cal(499_000_000)["Obligation"].str.contains("5 % sur loyers").any()          # sous le seuil
    assert not O.calendrier(O.FORMES[2], 2026, debut, 600_000_000, 0, 0, 0, 0, j, 0, 0, 200_000)[
        "tableau"]["Obligation"].str.contains("5 % sur loyers").any()                       # auto-entrepreneur : non
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    O.garder_profil(mem, "Aissa", {"forme": O.FORMES[0], "debut": debut, "ca": 600_000_000, "salaries": 0, "masse": 0,
                                   "is_precedent": 0, "tva_mensuelle": 0, "loyer_societe": 200_000})
    assert O.profil_de(mem, "Aissa")["loyer_societe"] == 200_000
    assert "5 % sur loyers versés à des sociétés de 11/2026" in O.reponse_rappel(mem, "Aissa", j)[0]
    cochees = O.marquer_payee(mem, "Aissa", "j'ai payé la retenue sur loyers", j)[1]
    assert [e["Obligation"] for e in cochees] == ["Retenue à la source de 5 % sur loyers versés à des sociétés de "
                                                  "11/2026 : versement"]


def test_retenues_a_la_source_sur_loyers_et_honoraires_dans_le_calendrier(tmp_path):
    """CGI 2026 (lu le 21/11/2026) : loyers à un particulier — dispense ≤ 40 000 DH/an, 10 % sous 120 000 DH, 15 % au-delà
    (art. 160 bis, 73-II) ; honoraires à des personnes physiques — 10 % HT (art. 157, 73-II-B-8°) ; versement avant la
    fin du mois suivant (art. 174) ; déclaration des loyers avant le 1er mars (art. 154 bis) ; rien pour l'auto-entrepreneur."""
    import datetime
    from ia_aissa import obligations as O
    from ia_aissa.memoire import Memoire
    assert (O.taux_ras_loyer(40_000), O.taux_ras_loyer(40_001), O.taux_ras_loyer(119_999),
            O.taux_ras_loyer(120_000)) == (0.0, 0.10, 0.10, 0.15)
    j = datetime.date(2026, 11, 21)
    t = O.calendrier(O.FORMES[0], 2026, datetime.date(2015, 1, 1), 3e6, 0, 0, 0, 0, j, 8_000, 5_000)["tableau"]
    loyers = t[t["Obligation"].str.startswith("Retenue à la source sur loyers")]
    hono = t[t["Obligation"].str.startswith("Retenue à la source sur honoraires")]
    assert len(loyers) == len(hono) == 12 and set(loyers["Montant estimé"]) == {800.0} and set(hono["Montant estimé"]) == {500.0}
    assert loyers.iloc[0]["Date limite"] == "28/02/2026" and "10 % du loyer brut" in loyers.iloc[0]["Obligation"]
    assert loyers.iloc[-1]["Date limite"] == "31/01/2027"                           # décembre : fin janvier
    assert "15 %" in O.calendrier(O.FORMES[0], 2026, datetime.date(2015, 1, 1), 3e6, 0, 0, 0, 0, j, 10_000)["tableau"][
        "Obligation"].str.cat()
    assert not O.calendrier(O.FORMES[0], 2026, datetime.date(2015, 1, 1), 3e6, 0, 0, 0, 0, j, 3_000)["tableau"][
        "Obligation"].str.contains("loyers").any()                                   # 36 000 DH/an : dispense
    assert any("avant le 1er mars" in o for o in t["Obligation"]) and any("art. 151" in b for b in t["Base légale"])
    assert not O.calendrier(O.FORMES[2], 2026, datetime.date(2015, 1, 1), 1e5, 0, 0, 0, 0, j, 8_000, 5_000)["tableau"][
        "Obligation"].str.contains("Retenue").any()                                  # auto-entrepreneur : non concerné
    # Profil, rappel et « j'ai payé la retenue sur loyers »
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    O.garder_profil(mem, "Aissa", {"forme": O.FORMES[0], "debut": datetime.date(2015, 1, 1), "ca": 3e6, "salaries": 0,
                                   "masse": 0, "is_precedent": 0, "tva_mensuelle": 0, "loyer": 8_000, "honoraires": 5_000})
    texte = O.reponse_rappel(mem, "Aissa", j)[0]
    assert "Retenue à la source sur loyers de 10/2026" in texte and "Retenue à la source sur honoraires de 10/2026" in texte
    cochees = O.marquer_payee(mem, "Aissa", "j'ai payé la retenue sur loyers", j)[1]
    assert [e["Obligation"][:45] for e in cochees] == ["Retenue à la source sur loyers de 10/2026 (10"]


def test_taxe_professionnelle_declarations_du_31_janvier_et_exoneration_de_5_ans(tmp_path):
    """Loi 47-06 (version consolidée du 03/07/2025, adala.justice.gov.ma, lue le 25/11/2026) : déclaration récapitulative
    des éléments imposables le 31 janvier de l'année qui suit le début d'activité, puis déclaration des modifications
    chaque 31 janvier (art. 13) ; exonération de 5 ans à compter de l'année du début (art. 6-II-1°) ; rien pour
    l'auto-entrepreneur ni l'année du début."""
    import datetime
    from ia_aissa import obligations as O
    from ia_aissa.memoire import Memoire
    j = datetime.date(2026, 11, 25)
    tp = lambda forme, debut, annee: [r for _, r in O.calendrier(forme, annee, debut, 1e6, 0, 0, 0, 0, j)["tableau"]
                                      .iterrows() if r["Obligation"].startswith("Taxe professionnelle")
                                      and "éléments imposables" in r["Obligation"]]     # art. 13 seulement
    premiere = tp(O.FORMES[0], datetime.date(2025, 6, 1), 2026)
    assert len(premiere) == 1 and premiere[0]["Date limite"] == "31/01/2026" and "récapitulative" in premiere[0][
        "Obligation"] and "art. 13" in premiere[0]["Base légale"]
    suite = tp(O.FORMES[1], datetime.date(2015, 1, 1), 2027)
    assert len(suite) == 1 and "modifications" in suite[0]["Obligation"] and "en 2026" in suite[0]["Obligation"]
    assert not tp(O.FORMES[0], datetime.date(2026, 3, 1), 2026) and not tp(O.FORMES[2], datetime.date(2015, 1, 1), 2026)
    ligne = lambda debut: O.ce_que_je_paie(O.FORMES[0], 1e6, 1e5, debut, 2026, 0, 0).set_index(
        "Impôt ou charge").loc["Taxe professionnelle"]
    assert "jusqu'en 2026" in ligne(datetime.date(2022, 12, 1))["Base légale"]           # 2022 à 2026
    assert "valeur locative" in ligne(datetime.date(2021, 12, 1))["Base légale"]         # exonération finie en 2025
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    O.garder_profil(mem, "Aissa", {"forme": O.FORMES[0], "debut": datetime.date(2015, 1, 1), "ca": 1e6, "salaries": 0,
                                   "masse": 0, "is_precedent": 0, "tva_mensuelle": 0})
    jan = datetime.date(2027, 1, 20)
    assert "31/01" in O.rappel_discret(mem, "Aissa", datetime.date(2027, 1, 28))   # avec la TVA de 12/2026 (même jour)
    assert "Taxe professionnelle" in O.reponse_rappel(mem, "Aissa", datetime.date(2027, 1, 28))[0]
    cochees = O.marquer_payee(mem, "Aissa", "j'ai fait la déclaration de taxe professionnelle", jan)[1]
    assert cochees and cochees[0]["Obligation"].startswith("Taxe professionnelle")


def test_sauvegarde_hebdomadaire_vers_un_stockage_objet_s3(tmp_path, monkeypatch):
    """Signature AWS Signature V4 conforme aux vecteurs officiels d'AWS (« get-vanilla » et l'exemple GET Object de la
    documentation S3) ; sauvegarde hebdomadaire : export, restauration de test, envoi seulement si elle réussit."""
    import datetime
    from ia_aissa import sauvegarde as SV
    from ia_aissa.memoire import Memoire
    vide = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    h = SV.signer_v4("GET", "https://example.amazonaws.com/", {}, vide, "AKIDEXAMPLE",
                     "wJalrXUtnFEMI/K7MDENG+bPxRfiCYEXAMPLEKEY", "us-east-1", service="service",
                     quand=datetime.datetime(2015, 8, 30, 12, 36, tzinfo=datetime.timezone.utc))
    assert h["authorization"].endswith("Signature=5fa00fa31553b73ebf1942676e86291e8372ff2a2260956d9b8aae1d763fbf31")
    h = SV.signer_v4("GET", "https://examplebucket.s3.amazonaws.com/test.txt", {"range": "bytes=0-9"}, vide,
                     "AKIAIOSFODNN7EXAMPLE", "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY", "us-east-1",
                     quand=datetime.datetime(2013, 5, 24, tzinfo=datetime.timezone.utc))
    assert h["authorization"].endswith("Signature=f0e8bdb87c964420e857bd35b5d6ed310bd44f0170aba48dd91039c6036bdb41")
    secrets = {"SAUVEGARDE_S3_ENDPOINT": "https://s3.example.com/", "SAUVEGARDE_S3_BUCKET": "sauvegardes",
               "SAUVEGARDE_S3_CLE": "AKIDTEST", "SAUVEGARDE_S3_SECRET": "secret-de-test"}
    assert SV.config_s3(lambda n: None) is None
    config = SV.config_s3(secrets.get)
    assert config["endpoint"] == "https://s3.example.com" and config["region"] == "us-east-1"
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    mem.ajouter_correction("Aissa", "tva", "nuitée d'hôtel", "10 %", "utilisateur")
    envois = []

    def envoyer(url, en_tetes, octets):
        envois.append((url, en_tetes, len(octets)))
        return 200
    lundi = datetime.datetime(2026, 11, 23, 10, tzinfo=datetime.timezone.utc)
    r = SV.sauvegarde_hebdomadaire(mem, config, lundi, envoyer)
    assert r["statut"] == "envoyée" and r["restauration_verifiee"] and r["lignes"] >= 1
    url, en_tetes, taille = envois[0]
    assert url == "https://s3.example.com/sauvegardes/ia_aissa/ia_aissa_2026-11-23.json.gz" and taille == r["octets"]
    assert en_tetes["authorization"].startswith("AWS4-HMAC-SHA256 Credential=AKIDTEST/") and "secret-de-test" not in str(
        en_tetes)
    assert SV.sauvegarde_hebdomadaire(mem, config, lundi + datetime.timedelta(days=6), envoyer) is None  # < 7 jours
    assert SV.sauvegarde_hebdomadaire(mem, config, lundi + datetime.timedelta(days=7), lambda *a: 403)["statut"] == \
        "refusée par le stockage (HTTP 403)"
    assert SV.sauvegarde_hebdomadaire(mem, config, lundi + datetime.timedelta(days=7), envoyer)["statut"] == "envoyée"
    monkeypatch.setattr(SV, "verifier_restauration", lambda o, b: (False, {}))          # restauration ratée : rien envoyé
    n = len(envois)
    r = SV.sauvegarde_hebdomadaire(mem, config, lundi + datetime.timedelta(days=30), envoyer)
    assert r["statut"].startswith("non envoyée") and len(envois) == n and SV.derniere_auto(mem) == r


def test_sauvegarde_complete_et_restauration_dans_une_base_vide(tmp_path):
    """Toute la mémoire exportée puis restaurée à l'identique dans une base vide ; refus si la base n'est pas vide."""
    import datetime
    import pytest
    from ia_aissa import sauvegarde as SV
    from ia_aissa.memoire import Memoire
    source = Memoire(f"sqlite:///{tmp_path / 'source.db'}")
    cid = source.nouvelle_conversation("Aissa", "Bonjour")
    source.ajouter_message("Aissa", cid, "user", "Bonjour")
    source.ajouter_correction("Aissa", "comptabilite", "loyer du dépôt", "6131 Locations et charges locatives",
                              "utilisateur")
    source.garder_passages("IA AISSA", "Livre", ["un passage", "un autre passage"])
    source.definir_reglage("cle", "valeur")
    source.sauver_media("avatar", b"\x89PNG\x00\xff", "image/png")
    octets, bilan = SV.exporter(source)
    assert bilan["passages"] == 2 and bilan["corrections"] == 1 and octets[:2] == b"\x1f\x8b"        # gzip
    assert SV.derniere_sauvegarde(source)["date"] == datetime.date.today().isoformat()
    cible = Memoire(f"sqlite:///{tmp_path / 'cible.db'}")
    restaure = SV.restaurer(cible, octets)
    assert restaure["passages"] == 2 and cible.reglage("cle") == "valeur"
    assert [p["texte"] for p in cible.passages()] == ["un passage", "un autre passage"]
    assert cible.media("avatar") == (b"\x89PNG\x00\xff", "image/png")                 # octets intacts
    assert cible.corrections_de()[0]["cree_le"] is not None
    with pytest.raises(ValueError, match="pas vide"):
        SV.restaurer(cible, octets)                                                    # rien n'est écrasé
    # Rappel : base persistante sans sauvegarde récente
    source.persistante = True
    assert SV.alerte_sauvegarde(source, datetime.date.today()) is None
    assert "il y a 10 jours" in SV.alerte_sauvegarde(source, datetime.date.today() + datetime.timedelta(days=10))
    s = SV.sante()
    assert s["memoire_totale_mo"] > 0 and s["disque_total_go"] > 0 and isinstance(s["modules_lourds"], dict)
    assert any("Disque libre" in l for l in SV.lignes_sante(s))


def test_coefficients_de_reevaluation_du_profit_foncier_2026():
    """Arrêté n° 230-26 du 6 février 2026 : tableau identique au Bulletin officiel n° 7488 (vérifié le 26/11/2026) et aux
    valeurs citées par Le Matin ; rien d'inventé hors du tableau."""
    from ia_aissa import coefficients_fonciers as CF
    from ia_aissa.pensee import penser
    assert len(CF.COEFFICIENTS_2026) == 80 and min(CF.COEFFICIENTS_2026) == 1946 and max(CF.COEFFICIENTS_2026) == 2025
    for annee, attendu in {1980: 4.646, 2000: 1.585, 2010: 1.296, 2022: 1.078, 2024: 1.008, 2025: 1.0}.items():
        assert CF.coefficient(annee) == attendu                         # les six valeurs citées par Le Matin
    assert CF.coefficient(1946) == 57.773 and CF.coefficient(2026) == 1.0
    assert round(sum(CF.COEFFICIENTS_2026.values()), 3) == 619.256                # somme des 80 valeurs du BO n° 7488
    assert CF.coefficient(1954) == 19.916 and CF.coefficient(1958) == CF.coefficient(1959) == 13.803   # telles quelles
    assert "7488" in CF.SOURCE and "230-26" in CF.SOURCE
    assert CF.coefficient(1940) is None and CF.coefficient(2010, 2027) is None   # avant 1946 / autre année de vente
    assert "**1,296**" in penser("quel est le coefficient de réévaluation pour un bien acheté en 2010 ?", None)[0]
    assert "pas de coefficient sûr" in penser("coefficient de réévaluation 1940", None)[0]


def test_loi_de_finances_nouveau_bareme_de_l_ir_propose_puis_valide(tmp_path):
    """Le barème de l'IR rédigé comme l'article 73-I (lu aussi sur le CGI 2026 officiel) est reconnu, ses sommes à
    déduire recalculées ; proposé seulement s'il change ; appliqué à l'année après validation. (Barème 2027 fictif.)"""
    from fpdf import FPDF
    from ia_aissa import baremes as B
    from ia_aissa import lecture_loi as L
    from ia_aissa.memoire import Memoire
    officiel = ("Article 73. I.- Bareme de calcul : - la tranche du revenu allant jusqu'a 40 000 dirhams est exoneree ; "
                "- 10% pour la tranche du revenu allant de 40.001 a 60.000 dirhams ; - 20% pour la tranche du revenu "
                "allant de 60.001 a 80.000 dirhams ; - 30% pour la tranche du revenu allant de 80.001 a 100.000 "
                "dirhams ; - 34% pour la tranche du revenu allant de 100.001 a 180.000 dirhams ; - 37% pour le surplus.")
    lu = L.bareme_ir(officiel)
    assert [t[2] for t in lu["tranches"]] == [0, 4_000, 10_000, 18_000, 22_000, 27_400]       # comme le CGI 2025-2026
    assert lu["tranches"][-1][0] is None and lu["article"] == "73"
    assert L.proposition_bareme(officiel, 2026) is None                                       # inchangé : rien
    assert L.bareme_ir("- 10% pour la tranche du revenu allant de 40.001 a 60.000 dirhams") is None   # incomplet
    nouveau = officiel.replace("40 000 dirhams est", "45 000 dirhams est").replace("40.001", "45.001")
    doc = FPDF()
    doc.add_page()
    doc.set_font("Helvetica", size=10)
    doc.multi_cell(0, 6, nouveau)
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    trouvees = [t for t in L.analyser(mem, bytes(doc.output()), "LF_2027.pdf", 2027) if t.get("type") == "bareme_ir"]
    assert len(trouvees) == 1 and trouvees[0]["valeur"][0][0] == 45_000 and trouvees[0]["valeur"][1][2] == 4_500
    assert B.periode("ir", 2027, mem) is None                                                  # pas avant validation
    index = next(i for i, p in enumerate(L.en_attente(mem)) if p.get("type") == "bareme_ir")
    L.decider(mem, index, True)
    r = B.ir_annee(120_000, 2027, mem)
    assert r["taux_marginal"] == 0.34 and r["ir_annuel"] == round(120_000 * 0.34 - r["somme_a_deduire"], 2)
    assert "73-I" in B.periode("ir", 2027, mem)["loi"] and not any(p.get("type") == "bareme_ir" for p in L.en_attente(mem))


def test_lecture_de_la_loi_de_finances_propose_les_taux_a_valider(tmp_path):
    """Loi de finances en PDF → propositions (article, extrait) ; rien n'est appliqué avant validation."""
    from fpdf import FPDF
    from ia_aissa import connaissances as K
    from ia_aissa import lecture_loi as L
    from ia_aissa import parametres as P
    from ia_aissa.memoire import Memoire
    doc = FPDF()
    doc.add_page()
    doc.set_font("Helvetica", size=10)
    texte = ("Article 6. Le montant de la cotisation minimale ne peut etre inferieur a quatre mille (4 000) dirhams. "
             "Le taux de la cotisation minimale est fixe a 0,30 % pour les operations courantes. "
             "Article 7. La deduction des frais professionnels est plafonnee a 40 000 dirhams par an. "
             "Article 8. Est exoneree la cession dont le montant n'excede pas 140 000 dirhams par an.")
    doc.multi_cell(0, 6, texte)
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    avant = K.MINIMUM_CM
    trouvees = L.analyser(mem, bytes(doc.output()), "LF_2027.pdf", 2027)
    par_cle = {(t["cle"], t["valeur"]): t for t in trouvees}
    assert ("minimum_cotisation_minimale", 4000.0) in par_cle and par_cle[("minimum_cotisation_minimale", 4000.0)][
        "article"] == "6"
    assert ("taux_cotisation_minimale", 0.003) in par_cle and ("plafond_frais_pro", 40000.0) in par_cle
    assert not any(t["cle"] == "seuil_petites_cessions" for t in trouvees)          # inchangé : rien à proposer
    assert K.MINIMUM_CM == avant                                                     # rien appliqué sans validation
    i = next(i for i, p in enumerate(L.en_attente(mem)) if p["cle"] == "minimum_cotisation_minimale")
    L.decider(mem, i, True)
    try:
        assert K.MINIMUM_CM == 4000
        h = P.historique(mem, "minimum_cotisation_minimale")[-1]
        assert h["texte_legal"] == "Loi de finances 2027, article 6" and "LF_2027.pdf" in h["source"]
        j = next(i for i, p in enumerate(L.en_attente(mem)) if p["cle"] == "plafond_frais_pro")
        L.decider(mem, j, False)                                                     # rejetée : rien ne change
        assert not any(p["cle"] == "plafond_frais_pro" for p in L.en_attente(mem))
        assert not P.historique(mem, "plafond_frais_pro")
    finally:
        P.appliquer(Memoire(f"sqlite:///{tmp_path / 'vide.db'}"))                  # valeurs d'origine rétablies
    assert K.MINIMUM_CM == avant


def test_loi_de_finances_ignore_les_exemples_et_les_anciennes_valeurs():
    from ia_aissa import lecture_loi as L
    actuelles = {"taux_cotisation_minimale": 0.0025, "minimum_cotisation_minimale": 3000}
    texte = ("Article 144. Le taux de la cotisation minimale est ramené de 0,50 % à 0,30 %. "
             "Exemple : CM due = CA HT x 4 % = 420 000 x 4 % = 16 800 DH. "
             "Le montant minimum de la cotisation minimale est fixé à 2 000 000 dirhams.")   # hors bornes
    r = L.propositions(texte, actuelles)
    assert [(x["cle"], x["valeur"]) for x in r] == [("taux_cotisation_minimale", 0.003)]
    assert r[0]["article"] == "144"
    assert "30 000" not in L.sans_ancienne_valeur("Le plafond est porté de trente mille (30 000) dirhams à 35 000 "
                                                 "dirhams.")
    assert [x["valeur"] for x in L.propositions("Le plafond des frais professionnels est porté de trente mille "
                                                "(30 000) dirhams à quarante mille (40 000) dirhams.", {})] == [40000]


def test_loi_de_finances_reconnait_les_deductions_de_l_ir(tmp_path):
    """Frais professionnels par tranche et réduction pour charges de famille (art. 74) : proposées, puis appliquées
    après validation (barème des frais professionnels recomposé)."""
    from fpdf import FPDF
    from ia_aissa import connaissances as K
    from ia_aissa import lecture_loi as L
    from ia_aissa import parametres as P
    from ia_aissa.memoire import Memoire
    doc = FPDF()
    doc.add_page()
    doc.set_font("Helvetica", size=10)
    doc.multi_cell(0, 6, "Article 7. La deduction afferente aux frais professionnels est fixee a : "
                   "- 35% pour les revenus bruts annuels imposables n'excedant pas 90.000 dirhams ; "
                   "- 20% pour les revenus bruts annuels imposables depassant 90.000 dirhams, sans que cette "
                   "deduction puisse exceder 40.000 dirhams. Article 8. Il est deduit du montant de l'impot une "
                   "somme de sept cents (700) dirhams par personne a charge du contribuable, sans que le montant "
                   "total des deductions puisse exceder quatre mille deux cents (4 200) dirhams.")
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    trouvees = {(t["cle"], t["valeur"]) for t in L.analyser(mem, bytes(doc.output()), "LF_2027.pdf", 2027)}
    assert {("seuil_frais_pro", 90000.0), ("taux_frais_pro_haut", 0.2), ("plafond_frais_pro", 40000.0),
            ("reduction_charge_famille", 700.0), ("plafond_charge_famille", 4200.0)} <= trouvees
    assert not any(c in ("taux_frais_pro_bas", "plafond_frais_pro") and v != 40000 for c, v in trouvees)
    assert K.REDUCTION_CHARGE_FAMILLE == 600                                         # rien sans validation
    try:
        for cle in ("reduction_charge_famille", "seuil_frais_pro"):
            L.decider(mem, next(i for i, p in enumerate(L.en_attente(mem)) if p["cle"] == cle), True)
        assert K.REDUCTION_CHARGE_FAMILLE == 700 and K.FRAIS_PRO[0] == (90000, 0.35)
    finally:
        P.appliquer(Memoire(f"sqlite:///{tmp_path / 'vide.db'}"))
    assert K.REDUCTION_CHARGE_FAMILLE == 600 and K.FRAIS_PRO[0] == (78000, 0.35)


def test_memoire_du_serveur_passages_et_index():
    """Administration : nombre de passages (web / donnés), mémoire de l'index, alerte au-delà du seuil, sans rien
    oublier."""
    from ia_aissa import sauvegarde as SV
    from ia_aissa.lecture import Index
    m = Memoire("sqlite://")
    m.garder_passages("IA AISSA", "Wikipédia — Koutoubia", ["La Koutoubia est une mosquée de Marrakech."] * 3)
    m.garder_passages("aissa", "Mon livre", ["Le bilan comptable résume la situation de l'entreprise."] * 2)
    etat = SV.etat_bibliotheque(m)
    assert (etat["total"], etat["web"], etat["autres"]) == (5, 3, 2)
    assert SV.alerte_passages(etat) is None
    alerte = SV.alerte_passages(etat, seuil=4)
    assert "5 passages" in alerte and "3 lus seule sur le web" in alerte and "jamais oubliés" in alerte
    assert SV.etat_bibliotheque(m)["total"] == 5                                    # l'alerte n'efface rien
    idx = Index([{"id": i, "utilisateur": "IA AISSA", "source": "s", "numero": i, "texte": f"mot{i} commun"}
                 for i in range(200)], lecteur=lambda ids: {})
    assert 0 < idx.memoire_mo() < 1
    s = SV.sante()
    assert "index_mo" in s


def test_articles_du_cgi_cites_existent_dans_l_edition_2026():
    """Chaque article du CGI cité par IA AISSA existe dans l'édition 2026 (PDF officiel lu le 21/11/2026) et n'est pas
    abrogé : l'article 98 (TVA) n'est plus cité pour 2024 et après, l'auto-entrepreneur renvoie à l'article 42 bis."""
    import re
    from pathlib import Path
    from ia_aissa import cgi_2026 as CGI
    cites = set()
    for f in Path("ia_aissa").glob("*.py"):
        s = f.read_text(encoding="utf-8")
        for m in re.finditer(r"CGI,? art(?:icle|\.)s? ?((?:\d+(?: bis| ter)?(?:-[IVXLC]+)?(?:-[A-Z]\d*°?)?[ ,]*(?:et |à )?)+)", s):
            cites |= {n.strip() for n in re.findall(r"\d+(?: bis| ter)?", m.group(1))}
        for m in re.finditer(r"article (\d+(?: bis)?)[-\w]* du CGI", s):
            cites.add(m.group(1))
    assert {"19", "73", "99", "144", "247", "42 bis"} <= cites
    assert not cites - set(CGI.ARTICLES) - CGI.ABROGES, cites - set(CGI.ARTICLES)
    for f in Path("ia_aissa").glob("*.py"):
        for ligne in f.read_text(encoding="utf-8").splitlines():
            if re.search(r"art\. 98\b", ligne):
                assert "avant la réforme" in ligne or "abrogé" in ligne, (f, ligne)
            assert "art. 41, 73-III" not in ligne
    assert "abrogé" in CGI.article("98") and CGI.livre_de("210") == "Livre II" and CGI.livre_de("42 bis") == "Livre premier"
    assert CGI.article("99").startswith("Article 99 du CGI (édition 2026, livre premier)")
    # séance du 31/12/2026 : intitulés ajoutés (relus dans le PDF officiel), datés ; « livre II » garde ses majuscules
    assert CGI.article("212") == "Article 212 du CGI (édition 2026, livre II) : Vérification de comptabilité."
    assert CGI.article("42 ter").endswith("Auto-entrepreneur : conditions d'application.")
    assert len(CGI.ARTICLES_VERIFIES_LE_31_12_2026) >= 30 and not set(CGI.ARTICLES_VERIFIES_LE_31_12_2026) & CGI.ABROGES
    texte, _ = CGI.reponse_article("que dit l'article 232 du CGI ?")
    assert "Dispositions générales relatives aux délais de prescription" in texte and "vérifié le 31/12/2026" in texte
    assert "vérifié le 21/11/2026" in CGI.reponse_article("article 99 du CGI")[0]
    from ia_aissa.decortiqueur import FICHES
    assert "ne leur prévoit plus de taux réduit" in str(FICHES)


def test_article_du_cgi_intitule_livre_lien_puis_texte_lu(tmp_path):
    """« Que dit l'article 99 du CGI ? » : intitulé, livre et lien du PDF officiel (vérifiés le 21/11/2026) avant tout
    moteur, puis l'article lui-même s'il est dans la bibliothèque ; rien d'inventé pour un article non vérifié."""
    from ia_aissa import cgi_2026 as CGI
    from ia_aissa import lecture
    from ia_aissa.espace import intention
    from ia_aissa.pensee import penser
    for q, n in [("que dit l'article 99 du CGI ?", "99"), ("CGI, art. 42 bis", "42 bis"), ("art 144 CGI", "144"),
                 ("article 157-I du code général des impôts", "157"), ("l'article 5 du code du travail", None)]:
        assert CGI.numero_dans(q) == n and (intention(q) == "article_cgi") == (n is not None), q
    r, sources = CGI.reponse_article("que dit l'article 99 du CGI ?")
    assert "Article 99 du CGI (édition 2026, livre premier) : Taux de la TVA" in r and CGI.ADRESSE in r
    assert "21/11/2026" in r and "dépose le PDF" in r and sources == [CGI.SOURCE]
    assert "abrogé" in CGI.reponse_article("que dit l'article 98 du CGI ?")[0]
    inconnu = CGI.reponse_article("que dit l'article 300 du CGI ?")[0]
    assert "pas encore vérifié" in inconnu and "livre" not in inconnu.split("PDF officiel")[0].replace("ni sa place", "")
    assert CGI.reponse_article("quel temps fait-il ?") is None
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    mem.garder_passages("IA AISSA", "CGI-2026-FR.pdf", [
        "Code général des impôts 2026. Article 99 bis.- Régime particulier (texte d'essai).",
        "Code général des impôts 2026. Article 99.- Taux normal. Le taux normal de la taxe634 sur la valeur ajoutée est "
        "fixé à 20 %636. Sont soumis au taux réduit de 10 % avec droit à déduction les opérations suivantes."])
    mem.garder_passages("IA AISSA", "Règlement du club", ["Article 99 du règlement intérieur : cotisations annuelles."])
    lecture._INDEX.clear()
    r, sources = CGI.reponse_article("que dit l'article 99 du CGI ?", mem, "IA AISSA")
    assert "> Article 99.- Taux normal. Le taux normal de la taxe sur" in r and "fixé à 20 %." in r
    assert "99 bis" not in r and "club" not in r and "634" not in r and "édition indiquée par la source" in r
    assert sources == ["CGI-2026-FR.pdf"] and "dépose le PDF" not in r
    reponse, etapes, confiance = penser("Que dit l'article 99 du CGI ?", mem, utilisateur="IA AISSA")
    assert reponse.startswith("**Article 99 du CGI") and confiance >= .9
    lecture._INDEX.clear()


def test_taux_de_l_annee_bareme_date_avant_la_lecture(tmp_path):
    """« Quels sont les taux de TVA en 2026 ? » recevait en ligne (21/11/2026) un passage du CGI sur le remboursement de
    TVA : le barème vérifié de l'année (20 % et 10 %, art. 99) passe désormais avant la lecture et tout moteur."""
    from ia_aissa import lecture
    from ia_aissa.baremes import reponse_taux
    from ia_aissa.espace import intention
    from ia_aissa.pensee import penser
    r, sources = reponse_taux("Quels sont les taux de TVA en 2026 ?")
    assert r.startswith("Taux de TVA au Maroc en 2026 : **20 %** (taux normal) et **10 %** (taux réduit).")
    assert "CGI, art. 99" in r and "vérifié le" in r and sources
    assert "**14 %**, **10 %**, **7 %**" in reponse_taux("taux de TVA 2022")[0]
    assert "pas de barème vérifié de la TVA pour 2019" in reponse_taux("taux de TVA en 2019")[0]
    ir = reponse_taux("barème IR 2026")[0]
    assert "jusqu'à 40 000 DH : **0 %**" in ir and "au-delà de 180 000 DH : **37 %**" in ir
    assert "0,25 % des produits, au moins 3 000 DH (CGI, art. 144)" in reponse_taux("taux IS 2026")[0]
    for q in ("TVA électricité 2025", "taux de TVA sur 1000 dh", "taux de l'impôt sur les sociétés en 2024",
              "quel taux pour un crédit", "quel est le taux de tva sur l'energie electrique en 2026 ?",
              "taux de TVA des hôtels"):
        assert reponse_taux(q) is None, q                    # produit, calcul, période transitoire : ailleurs
    assert intention("Quels sont les taux de TVA en 2026 ?") == "taux_bareme" and intention("this is it") is None
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    mem.garder_passages("IA AISSA", "cgi2025", [
        "Article 103.- Remboursement. Le remboursement de la taxe sur la valeur ajoutée est limité aux taux et aux "
        "opérations d'exportation ; les taux de TVA appliqués en 2026 ouvrent droit au remboursement."])
    lecture._INDEX.clear()
    reponse, etapes, confiance = penser("Quels sont les taux de TVA en 2026 ?", mem, utilisateur="IA AISSA")
    assert reponse.startswith("Taux de TVA au Maroc en 2026") and "Remboursement" not in reponse and confiance >= .9
    lecture._INDEX.clear()


def test_courbe_de_la_memoire_du_serveur_heure_par_heure(tmp_path):
    """Un point par heure (base lue au plus une fois par heure), 14 jours gardés ; l'alerte ne regarde que le processus
    actuel (depuis le dernier redémarrage) et prévient quand la pente mène à 85 % de la mémoire en moins de 48 h."""
    from ia_aissa import sauvegarde as SV
    from ia_aissa.memoire import Memoire
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    SV._DERNIER_POINT["t"] = 0.0
    mesure = lambda mo, age_h: {"processus_mo": mo, "processus_pic_mo": mo + 10, "memoire_disponible_mo": 2048 - mo,
                                "memoire_totale_mo": 2048, "age_s": age_h * 3600}
    t0 = 1_800_000_000.0
    assert SV.noter_memoire(mem, t0, mesure(400, 1))["processus_mo"] == 400
    assert SV.noter_memoire(mem, t0 + 1800, mesure(410, 1.5)) is None                  # moins d'une heure
    SV._DERNIER_POINT["t"] = 0.0                                                         # autre processus : la base suffit
    assert SV.noter_memoire(mem, t0 + 1800, mesure(410, 1.5)) is None
    for h in range(1, 10):                                                               # +100 Mo par heure
        SV.noter_memoire(mem, t0 + h * 3600, mesure(400 + 100 * h, 1 + h))
    points = SV.courbe_memoire(mem)
    assert len(points) == 10 and points[-1]["age_h"] == 10
    alerte = SV.alerte_memoire(points)
    assert alerte and "100 Mo par heure" in alerte and "502" in alerte                   # 1 300 → 1 741 Mo en ~4 h
    redemarre = points + [dict(points[-1], t=points[-1]["t"] + 3600 * k, processus_mo=300, age_h=k) for k in range(1, 4)]
    assert SV.depuis_le_redemarrage(redemarre)[0]["age_h"] == 1 and SV.alerte_memoire(redemarre) is None
    stable = [dict(p, processus_mo=500) for p in points]
    assert SV.alerte_memoire(stable) is None
    for h in range(10, 10 + SV.GARDER_POINTS):
        SV._DERNIER_POINT["t"] = 0.0
        SV.noter_memoire(mem, t0 + h * 3600, mesure(500, 1 + h))
    assert len(SV.courbe_memoire(mem)) == SV.GARDER_POINTS
    SV._DERNIER_POINT["t"] = 0.0


def test_tableau_annuel_des_coefficients_fonciers_ajoute_par_l_administrateur(tmp_path):
    """Le tableau d'une nouvelle année (arrêté de février) est collé avec sa source, vérifié, gardé en base, rechargé au
    démarrage ; le tableau 2026 reste pour les ventes de 2026. (Valeurs 2027 fictives : test seulement.)"""
    import pytest
    from ia_aissa import coefficients_fonciers as CF
    from ia_aissa.memoire import Memoire
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    try:
        texte = "\n".join(f"{a} : {str(round(c * 1.02, 3)).replace('.', ',')}" for a, c in CF.COEFFICIENTS_2026.items())
        texte += "\n2026 : 1,000"
        with pytest.raises(ValueError, match="source"):
            CF.enregistrer_tableau(mem, 2027, texte, "")
        with pytest.raises(ValueError, match="manquante"):
            CF.lire_tableau(texte.replace("1980 : ", "1980 ; x "), 2027)
        with pytest.raises(ValueError, match="inférieur à 1"):
            CF.lire_tableau(texte.replace("2026 : 1,000", "2026 : 0,5"), 2027)
        with pytest.raises(ValueError, match="hors du tableau"):
            CF.lire_tableau(texte + "\n2027 : 1,0", 2027)
        assert CF.enregistrer_tableau(mem, 2027, texte, "Arrêté du … février 2027 (test)") == 81
        assert CF.annees_disponibles() == [2026, 2027] and CF.derniere_annee() == 2027
        assert CF.coefficient(1980, 2027) == round(4.646 * 1.02, 3) and CF.coefficient(1980, 2026) == 4.646
        assert CF.coefficient(2026, 2027) == 1.0 and CF.coefficient(1940, 2027) is None
        assert CF.source(2027).startswith("Arrêté du") and CF.coefficient(1980, 2028) is None
        from ia_aissa.pensee import penser
        assert "vendu en 2027" in penser("coefficient de réévaluation d'un bien acheté en 1980")[0]
        del CF._TABLEAUX[2027]                                            # redémarrage : relu en base
        assert CF.charger(mem) == [2026, 2027] and CF.coefficient(1980, 2027) == round(4.646 * 1.02, 3)
    finally:
        CF._TABLEAUX.pop(2027, None)
    assert CF.derniere_annee() == 2026 and CF.coefficient(1980) == 4.646


def test_loi_de_finances_scannee_lue_par_ocr(tmp_path, monkeypatch):
    """Un PDF fait d'une image (scan) : lu par Tesseract si le serveur l'a, sinon message clair avec un OCR en ligne."""
    import shutil
    import pytest
    from fpdf import FPDF
    from PIL import Image, ImageDraw, ImageFont
    from ia_aissa import lecture_loi as L
    from ia_aissa.memoire import Memoire
    police = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    image = Image.new("L", (2000, 420), 255)
    dessin = ImageDraw.Draw(image)
    fonte = ImageFont.truetype(police, 40) if Path(police).exists() else ImageFont.load_default()
    for i, ligne in enumerate(["Article 7. La deduction des frais professionnels",
                               "est plafonnee a 40 000 dirhams par an."]):
        dessin.text((40, 60 + 90 * i), ligne, fill=0, font=fonte)
    image.save(tmp_path / "scan.png")
    doc = FPDF()
    doc.add_page()
    doc.image(str(tmp_path / "scan.png"), x=5, y=10, w=200)
    octets = bytes(doc.output())
    assert len(L.texte_du_pdf(octets).strip()) < L.CARACTERES_PAR_PAGE                 # aucun texte : un scan
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    monkeypatch.setattr(L, "ocr_disponible", lambda: False)
    with pytest.raises(L.PdfScanne, match="iwelah.com/fr/ocr-pdf"):
        L.analyser(mem, octets, "LF_scannee.pdf", 2027)
    monkeypatch.undo()
    if shutil.which("tesseract") is None:
        pytest.skip("Tesseract absent : la lecture OCR est testée là où il est installé (packages.txt)")
    lu = L.lire_pdf(octets)
    assert lu["ocr"] and lu["pages_lues"] == 1 and "plafonn" in lu["texte"]
    trouvees = L.analyser(mem, octets, "LF_scannee.pdf", 2027)
    frais = [t for t in trouvees if t["cle"] == "plafond_frais_pro"]
    assert frais and frais[0]["valeur"] == 40_000 and frais[0]["ocr"] and frais[0]["article"] == "7"


def test_loi_scannee_longue_seules_les_pages_d_impots_relues(tmp_path):
    """Loi scannée de plus de 10 pages : une passe rapide en basse résolution trouve les pages qui parlent d'impôts,
    seules relues en pleine résolution ; la passe de tri s'arrête au bout de DUREE_MAX_TRI."""
    import shutil
    import pytest
    from fpdf import FPDF
    from PIL import Image, ImageDraw, ImageFont
    from ia_aissa import lecture_loi as L
    assert L.plages([3, 4, 5, 9]) == "3–5, 9" and L.plages([]) == ""
    vues = []

    class PageVide:                                                       # page sans image : rien à lire
        @property
        def images(self):
            vues.append(1)
            return []
    secondes = iter(range(0, 10_000, 100))                                # chaque page « prend » 100 s
    assert L.pages_fiscales([PageVide()] * 50, str(tmp_path), horloge=lambda: next(secondes)) == []
    assert len(vues) == 2                                                 # arrêt après DUREE_MAX_TRI (240 s)
    if shutil.which("tesseract") is None:
        pytest.skip("Tesseract absent : la lecture OCR est testée là où il est installé (packages.txt)")
    police = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    fonte = ImageFont.truetype(police, 40) if Path(police).exists() else ImageFont.load_default()
    doc = FPDF()
    fiscales = {4: ["Article 7. La deduction des frais professionnels", "est plafonnee a 40 000 dirhams par an."],
                9: ["Article 12. Le code general des impots", "est complete ainsi qu'il suit."]}
    for n in range(1, 13):
        image = Image.new("L", (2000, 420), 255)
        dessin = ImageDraw.Draw(image)
        lignes = fiscales.get(n, [f"Chapitre {n}. Les credits ouverts au budget", "general de l'Etat sont arretes."])
        for i, ligne in enumerate(lignes):
            dessin.text((40, 60 + 90 * i), ligne, fill=0, font=fonte)
        image.save(tmp_path / f"p{n}.png")
        doc.add_page()
        doc.image(str(tmp_path / f"p{n}.png"), x=5, y=10, w=200)
    lu = L.lire_pdf(bytes(doc.output()))
    assert lu["ocr"] and lu["pages"] == 12 and lu["numeros"] == [4, 9] and lu["pages_lues"] == 2
    assert "plafonn" in lu["texte"] and "credits ouverts" not in lu["texte"]


def test_moins_de_reveils_de_la_base_neon(labo):
    """Quota Neon dépassé le 29/11/2026 : les requêtes sont comptées (administration), les crises synthétiques passent
    toutes les 6 heures et ne gardent qu'une ligne glissante (20 passages) au lieu d'une ligne nouvelle à chaque fois."""
    import numpy as np
    from ia_aissa import autodidacte as A
    from ia_aissa import broutage
    mem, _ = labo
    avant = mem.requetes()
    mem.definir_reglage("essai", "1")
    mem.reglage("essai")
    assert mem.requetes() >= avant + 2 and mem.requetes(86_400) >= mem.requetes()
    assert broutage.INTERVALLE_CRISES_S == 6 * 3600
    for i in range(A.GARDER_CRISES + 3):
        A.resoudre_crises(mem, n=1, rng=np.random.default_rng(i))
    lignes = mem.reglages("crises:")
    assert list(lignes) == [A.CLE_CRISES]                                          # une seule ligne de réglage
    import json
    assert len(json.loads(lignes[A.CLE_CRISES])) == A.GARDER_CRISES


def test_bibliotheque_un_point_par_jour_et_date_du_seuil(tmp_path):
    """Un point par jour (passages, lus sur le web, mémoire de l'index) ; date prévue du seuil au rythme récent."""
    import datetime
    from ia_aissa import sauvegarde as SV
    from ia_aissa.memoire import Memoire
    SV._DERNIER_JOUR["jour"] = None
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    mem.garder_passages("IA AISSA", "page web", ["un", "deux", "trois"])
    mem.garder_passages("Aissa", "livre", ["quatre"])
    jour = datetime.date(2026, 12, 9)
    point = SV.noter_bibliotheque(mem, jour, index_mo=12.5)
    assert point == {"jour": "2026-12-09", "passages": 4, "web": 3, "index_mo": 12.5}
    assert SV.noter_bibliotheque(mem, jour, index_mo=13) is None                 # une fois par jour
    SV._DERNIER_JOUR["jour"] = None
    assert SV.noter_bibliotheque(mem, jour, index_mo=13) is None                 # même noté par un autre processus
    assert len(SV.courbe_bibliotheque(mem)) == 1
    points = [{"jour": (jour + datetime.timedelta(days=i)).isoformat(), "passages": 50_000 + 1_000 * i, "web": 0,
               "index_mo": None} for i in range(5)]
    assert SV.prevision_seuil(points) == ("Au rythme des 30 derniers jours (+1 000 passages par jour), le seuil de "
                                          "60 000 passages serait atteint vers le 19/12/2026.")   # 54 000 le 13/12
    assert SV.prevision_seuil(points[:2]) is None                                  # trop peu de jours
    assert "ne grandit pas" in SV.prevision_seuil([{**p, "passages": 50_000} for p in points])
    assert "déjà atteint" in SV.prevision_seuil([{**points[-1], "passages": 61_000}])
    # séance du 30/12/2026 : avertissement jaune quand le seuil est prévu à moins de 30 jours (ici 6 jours)
    assert SV.jours_avant_seuil(points) == 6 and SV.jours_avant_seuil(points[:2]) is None
    assert SV.avertissement_seuil(points) == ("⚠️ Mémoire du serveur : au rythme actuel, le seuil de 60 000 passages "
                                              "sera atteint dans 6 jours. Pensez à borner la bibliothèque avant (voir "
                                              "« Santé du serveur »).")
    lent = [{**p, "passages": 10_000 + 100 * i} for i, p in enumerate(points)]         # 496 jours : pas d'alerte
    assert SV.jours_avant_seuil(lent) > 30 and SV.avertissement_seuil(lent) is None
    assert "est atteint" in SV.avertissement_seuil([{**points[-1], "passages": 61_000}])
    assert SV.avertissement_seuil([{**p, "passages": 50_000} for p in points]) is None   # ne grandit pas


def test_stockage_garde_8_sauvegardes_et_relecture_mensuelle(tmp_path):
    """Stockage objet : au-delà de 8 sauvegardes, les plus anciennes sont supprimées (DELETE signé, retenté si refusé) ;
    une fois par mois, la dernière est relue dans le stockage et restaurée dans une base de test."""
    import datetime
    from ia_aissa import sauvegarde as SV
    from ia_aissa.memoire import Memoire
    config = {"endpoint": "https://s3.example.com", "bucket": "b", "cle": "AKIDTEST", "secret": "s", "region": "us-east-1"}
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    mem.ajouter_correction("Aissa", "tva", "nuitée d'hôtel", "10 %", "utilisateur")
    stockage, appels = {}, []

    def envoyer(url, en_tetes, octets):
        stockage[url] = octets
        return 200

    def transport(methode, url, en_tetes):
        appels.append((methode, url))
        assert en_tetes["authorization"].startswith("AWS4-HMAC-SHA256 Credential=AKIDTEST/")
        if methode == "DELETE":
            return (204, b"") if stockage.pop(url, None) is not None else (404, b"")
        return (200, stockage[url]) if url in stockage else (404, b"")
    lundi = datetime.datetime(2026, 1, 5, 10, tzinfo=datetime.timezone.utc)
    assert SV.tester_depuis_le_stockage(mem, config, lundi, transport) is None          # rien d'envoyé encore
    for semaine in range(10):
        quand = lundi + datetime.timedelta(days=7 * semaine)
        assert SV.sauvegarde_hebdomadaire(mem, config, quand, envoyer)["statut"] == "envoyée"
        SV.elaguer_stockage(mem, config, transport)
    assert len(SV.fichiers_envoyes(mem)) == 8 and len(stockage) == 8
    assert SV.fichiers_envoyes(mem)[0] == "ia_aissa/ia_aissa_2026-01-19.json.gz"           # les 2 premières supprimées
    assert [m for m, _ in appels] == ["DELETE", "DELETE"]
    t = SV.tester_depuis_le_stockage(mem, config, lundi + datetime.timedelta(days=63), transport)
    assert t["reussi"] and t["statut"] == "restauration depuis le stockage réussie" and t["fichier"].endswith("03-09.json.gz")
    assert SV.tester_depuis_le_stockage(mem, config, lundi + datetime.timedelta(days=80), transport) is None   # < 30 j
    stockage.clear()                                                                       # le stockage a perdu le fichier
    t = SV.tester_depuis_le_stockage(mem, config, lundi + datetime.timedelta(days=93), transport)
    assert not t["reussi"] and "HTTP 404" in t["statut"] and SV.dernier_test_stockage(mem) == t
    refus = lambda m, u, h: (403, b"")                                                     # suppression refusée : gardée
    mem.definir_reglage(SV.CLE_FICHIERS, '["a", "b", "c"]')
    assert SV.elaguer_stockage(mem, config, refus, garder=1) == [] and SV.fichiers_envoyes(mem) == ["a", "b", "c"]


def test_alerte_memoire_libere_d_abord_ce_qui_se_reconstruit(tmp_path, monkeypatch):
    """Alerte 📈 : les cerveaux les moins utilisés partent d'abord, puis l'index de lecture, puis les autres caches ;
    on s'arrête dès que la mémoire est sous la cible, et le compte rendu est gardé pour l'administration."""
    from ia_aissa import ecole, lecture, pensee
    from ia_aissa import sauvegarde as SV
    from ia_aissa.memoire import Memoire
    monkeypatch.setattr(ecole, "_CACHE", {f"c{i}": (None, []) for i in range(12)})
    monkeypatch.setattr(ecole, "_USAGE", {f"c{i}": i for i in range(12)})
    ecole._USAGE["c0"] = 99                                          # c0 vient de servir : gardé
    assert ecole.liberer_cerveaux(garder=8) == 4
    assert set(ecole._CACHE) == {"c0", *(f"c{i}" for i in range(5, 12))}
    monkeypatch.setattr(lecture, "_INDEX", {"cle": 1, "index": object()})
    assert lecture.liberer_index() and not lecture.liberer_index()
    monkeypatch.setattr(lecture, "_INDEX", {"cle": 1, "index": object()})
    ecole._CACHE.update({f"n{i}": (None, []) for i in range(4)})     # 12 cerveaux chargés de nouveau
    lectures = iter([500, 450, 450, 380, 380])                       # cerveaux, index, puis sous la cible : arrêt
    etapes = pensee.liberer_par_etapes(mesure=lambda: next(lectures), cible_mo=400)
    assert [e["etape"] for e in etapes] == ["cerveaux les moins utilisés", "index de lecture"]
    assert etapes[1] == {"etape": "index de lecture", "avant": 450, "apres": 380} and len(ecole._CACHE) == 8
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    assert SV.liberer_si_alerte(mem, liberer=lambda: 1 / 0) is None   # pas d'alerte : rien n'est touché
    points = [{"t": 1_800_000_000 + h * 3600, "processus_mo": 300 + 20 * h, "pic_mo": 0, "libre_mo": 100,
               "total_mo": 1000, "age_h": h} for h in range(8)]
    mem.definir_reglage(SV.CLE_COURBE, __import__("json").dumps(points))
    assert SV.alerte_memoire(points).startswith("📈")
    c = SV.liberer_si_alerte(mem, 1_800_030_000, liberer=lambda: [{"etape": "index de lecture", "avant": 440,
                                                                     "apres": 360}])
    assert c["gagne_mo"] == 80 and SV.derniere_liberation(mem) == c
    assert "index de lecture (440 → 360 Mo)" in SV.phrase_liberation(c) and "80 Mo rendus" in SV.phrase_liberation(c)
    assert "redémarrage conseillé" in SV.phrase_liberation({"t": 1_800_030_000, "etapes": [], "gagne_mo": 0})


def test_tableau_de_bord_avertit_du_seuil_proche(tmp_path, monkeypatch):
    """Séance du 30/12/2026 : le tableau de bord montre l'avertissement jaune quand le seuil de passages est prévu à
    moins de 30 jours, et ouvre « Santé du serveur »."""
    import datetime
    from streamlit.testing.v1 import AppTest
    from ia_aissa import sauvegarde as SV
    jour = datetime.date(2026, 12, 9)
    points = [{"jour": (jour + datetime.timedelta(days=i)).isoformat(), "passages": 50_000 + 1_000 * i, "web": 0,
               "index_mo": None} for i in range(5)]
    monkeypatch.setattr(SV, "courbe_bibliotheque", lambda mem: points)
    monkeypatch.setenv("URL_TEST_SEUIL", f"sqlite:///{tmp_path / 'm.db'}")
    from ia_aissa import lecture
    monkeypatch.setattr(lecture, "DEMARRAGE_INDEX", {"mode": "relu", "duree_s": 0.8, "passages": 40_000, "chemin": None})

    def page():
        import os
        from ia_aissa.espace_admin import tableau_de_bord
        from ia_aissa.memoire import Memoire
        tableau_de_bord(Memoire(os.environ["URL_TEST_SEUIL"]))
    at = AppTest.from_function(page, default_timeout=120).run()
    assert not at.exception
    assert any("sera atteint dans 6 jours" in w.value for w in at.warning)
    sante = [e for e in at.expander if e.label == "🩺 Santé du serveur"]
    assert sante and sante[0].proto.expanded
    assert any("Index de lecture au démarrage : relu du disque en 0,8 s (40 000 passages" in m.value
               for m in sante[0].markdown)                                    # séance du 30/12/2026


def test_article_du_code_du_travail_place_lien_puis_texte_lu(tmp_path):
    """Séance du 31/12/2026 : « que dit l'article 53 du Code du travail ? » reçoit sa place dans le code (livre,
    titre, chapitre, section ; les articles n'ont pas d'intitulé propre), relevée dans la version consolidée du
    ministère de la Justice, le lien officiel, puis l'article lu s'il est dans la bibliothèque."""
    from ia_aissa import code_travail as CT
    from ia_aissa import lecture
    from ia_aissa.espace import intention
    from ia_aissa.memoire import Memoire
    from ia_aissa.pensee import penser
    for q, n in [("que dit l'article 53 du Code du travail ?", 53), ("article premier du code du travail", 1),
                 ("Code du travail, art. 184", 184), ("art 350 du code du travail", 350), ("article 99 du CGI", None)]:
        assert CT.numero_dans(q) == n and (intention(q) == "article_code_travail") == (n is not None), q
    # repères connus : préavis 43, indemnité 52-53, durée 184, congé 231, ancienneté 350, SMIG 356, dernier 589
    assert CT.place(43)[-1] == "Section III : Du délai de préavis"
    assert CT.place(53)[-1] == "Section IV : De l'indemnité de licenciement"
    assert CT.place(184)[1:] == ["Titre III : De la durée du travail", "Chapitre premier : De la durée normale du travail",
                                 "Section I : Fixation de la durée"]
    assert CT.place(231)[-1] == "Section I : De la durée du congé annuel payé"
    assert CT.place(356)[-1] == "Section II : Du salaire minimum légal" and CT.place(350)[1] == "Titre V : Du salaire"
    assert CT.place(589) == ["Livre VII : Dispositions finales"] and CT.place(590) == [] and CT.place(0) == []
    assert all(t[0].isupper() and len(t) < 160 for _, _, t in CT.PLAN)
    assert [p for p, _, _ in CT.PLAN] == sorted(p for p, _, _ in CT.PLAN)
    r, sources = CT.reponse_article("que dit l'article 53 du Code du travail ?")
    assert r.startswith("**Article 53 du Code du travail (loi n° 65-99)**") and "- Livre premier : Des conventions" in r
    assert CT.ADRESSE in r and "31/12/2026" in r and "dépose le Code du travail" in r and sources == [CT.SOURCE]
    assert "compte 589 articles" in CT.reponse_article("article 700 du code du travail")[0]
    assert CT.reponse_article("que dit l'article 99 du CGI ?") is None
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    mem.garder_passages("IA AISSA", "code-du-travail.pdf", [
        "Code du travail. Article 53 Le salarié a droit à une indemnité de licenciement calculée selon la durée.",
        "Code du travail. Article 530 Les inspecteurs du travail sont chargés de veiller à l'application."])
    mem.garder_passages("IA AISSA", "Statuts", ["Article 53 des statuts : assemblée générale annuelle."])
    lecture._INDEX.clear()
    r, sources = CT.reponse_article("que dit l'article 53 du Code du travail ?", mem, "IA AISSA")
    assert "> Article 53 Le salarié a droit à une indemnité de licenciement" in r and "530" not in r
    assert "statuts" not in r.lower() and sources == ["code-du-travail.pdf"]
    reponse, etapes, confiance = penser("Que dit l'article 53 du Code du travail ?", mem, utilisateur="IA AISSA")
    assert reponse.startswith("**Article 53 du Code du travail") and confiance >= .9
    lecture._INDEX.clear()


def test_taux_de_l_is_d_un_exercice_en_tableau():
    """Séance du 01/01/2027 : « taux de l'IS en 2024 » reçoit le tableau des taux par tranche de bénéfice de
    l'exercice (note circulaire n° 733), entre l'exercice précédent et le suivant, sans passer par le moteur."""
    from ia_aissa.pensee import penser
    from ia_aissa.assistant import SEUIL_REPONSE_PROPRE
    from ia_aissa.taux_exercice import tableau_is
    reponse, _, confiance = penser("taux de l'IS en 2024", None)
    assert confiance >= SEUIL_REPONSE_PROPRE                       # la pensée propre répond avant le grand moteur
    assert reponse.startswith("**Taux de l'IS pour l'exercice 2024** — sociétés de droit commun")
    assert "| Bénéfice net fiscal | 2023 | **2024** | 2025 |" in reponse
    assert "| ≤ 300 000 DH | 12,5 % | **15 %** | 17,5 % |" in reponse
    assert "| > 1 MDH et < 100 MDH | 28,25 % | **25,5 %** | 22,75 % |" in reponse
    assert "| ≥ 100 MDH | 32 % | **33 %** | 34 % |" in reponse and "période transitoire" in reponse
    assert "0,25 % des produits" in reponse and "note circulaire n° 733" in reponse
    banque = tableau_is(2026, "crédit/assurance")
    assert "| Bénéfice net fiscal | 2025 | **2026** |" in banque and "**40 %**" in banque and "Bank Al-Maghrib" in banque
    assert "| Bénéfice net fiscal | **2022** | 2023 |" in tableau_is(2022)
    assert "industrielles" in penser("taux de l'IS 2025 pour une société industrielle", None)[0]


def test_chaque_demarrage_a_froid_garde_en_base(tmp_path):
    """Séance du 02/01/2027 : chaque démarrage à froid (date du Maroc, secondes, pré-chauffage) est gardé en base, une
    fois par processus et après le pré-chauffage, pour tracer son évolution dans l'administration."""
    from ia_aissa import chrono
    from ia_aissa.memoire import Memoire
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    chrono.reinitialiser()
    t0 = 1_798_761_600.0                                                     # 01/01/2027 00:00 UTC
    assert chrono.garder_demarrage(mem, {}, ("edge_tts",), t0) is None                  # rien mesuré
    chrono._DEMARRAGE.update(secondes=14.26, page="page")
    assert chrono.garder_demarrage(mem, {}, ("edge_tts", "openai"), t0) is None         # pré-chauffage en cours
    e = chrono.garder_demarrage(mem, {"edge_tts": 3.9, "openai": None}, ("edge_tts", "openai"), t0 + 5)
    assert e == {"quand": "2027-01-01 00:00", "secondes": 14.3, "page": "page",
                 "prechauffage": {"edge_tts": 3.9, "openai": None}}       # heure du Maroc (GMT depuis le 20/09/2026)
    assert chrono.garder_demarrage(mem, {"edge_tts": 1}, ("edge_tts",), t0 + 60) is None  # une fois par processus
    chrono.reinitialiser()                                                   # nouveau processus, pré-chauffage bloqué
    chrono._DEMARRAGE.update(secondes=9.0, page="page")
    assert chrono.garder_demarrage(mem, {}, ("edge_tts",), t0 + 3600) is None
    assert chrono.garder_demarrage(mem, {}, ("edge_tts",), t0 + 3600 + chrono.ATTENTE_PRECHAUFFAGE_S)["secondes"] == 9.0
    assert [d["secondes"] for d in chrono.demarrages(mem)] == [14.3, 9.0]
    lignes = chrono.tableau_demarrages(mem)
    assert lignes[0]["Démarrage à froid (s)"] == 9.0 and lignes[0]["Échecs du pré-chauffage"] == "edge_tts"
    assert lignes[1]["Pré-chauffage (s)"] == 3.9 and lignes[1]["Échecs du pré-chauffage"] == "openai"
    for i in range(chrono.GARDER_DEMARRAGES + 5):                           # les 60 derniers seulement
        chrono.reinitialiser()
        chrono._DEMARRAGE.update(secondes=float(i), page="page")
        chrono.garder_demarrage(mem, {}, (), t0 + 7200 + i)
    assert len(chrono.demarrages(mem)) == chrono.GARDER_DEMARRAGES and chrono.demarrages(mem)[-1]["secondes"] == 64.0
    chrono.reinitialiser()


def test_quel_jour_tombe_une_date_et_delai_d_une_echeance(tmp_path):
    """Séance du 02/01/2027 : « quel jour tombe le 31 décembre ? » (jour de la semaine et écart depuis la date du
    Maroc) et « dans combien de jours est l'échéance de la TVA ? » (prochaine échéance non payée du profil). En
    janvier, les échéances de décembre (CNSS du 10, IR et TVA du 31) ne doivent plus manquer au rappel du mois."""
    import datetime
    from ia_aissa import chrono, obligations as O
    from ia_aissa.espace import intention
    from ia_aissa.memoire import Memoire
    t = 1_798_848_000.0                                                      # samedi 02/01/2027 00:00 (GMT)
    assert "**vendredi** — dans **363 jours**" in chrono.reponse_date("quel jour tombe le 31 décembre ?", t)
    assert "1er mai 2027 tombe un **samedi**" in chrono.reponse_date("le 1er mai 2027 c'est quel jour ?", t)
    assert "25 mars 2027 tombe un **jeudi** — dans **82 jours**" in chrono.reponse_date("dans combien de jours est le 25/03 ?", t)
    assert "tombait un **jeudi** — il y a **366 jours**" in chrono.reponse_date("quel jour tombe le 1er janvier 2026", t)
    assert "c'est **aujourd'hui**" in chrono.reponse_date("quel jour tombe le 2 janvier", t)
    assert chrono.reponse_date("quel jour tombe le 30 février", t) is None and chrono.reponse_date("31 décembre", t) is None
    assert intention("quel jour tombe le 31 décembre ?") == "date_jour"
    assert intention("dans combien de jours est l'échéance de la TVA ?") == "delai_echeance"
    assert intention("quelle heure est-il") == "heure"
    j = datetime.date(2027, 1, 2)
    profil = {"forme": O.FORMES[0], "debut": datetime.date(2015, 1, 1), "ca": 3e6, "salaries": 3, "masse": 30_000,
              "is_precedent": 40_000, "tva_mensuelle": 10_000}
    assert O.rappel({**profil, "debut": "2015-01-01"}, j)["ce_mois"]["Date limite"].tolist().count("10/01/2027") == 1
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    assert "j'ai besoin de ton profil" in O.reponse_delai(mem, "Aissa", "quand tombe la CNSS ?", j)
    O.garder_profil(mem, "Aissa", profil)
    tva = O.reponse_delai(mem, "Aissa", "dans combien de jours est l'échéance de la TVA ?", j)
    assert "TVA du mois 12/2026" in tva and "**dimanche 31/01/2027**, dans **29 jours**" in tva and "10 000 DH" in tva
    assert "salaires de 12/2026" in O.reponse_delai(mem, "Aissa", "quand tombe la CNSS ?", j)
    O.marquer_payee(mem, "Aissa", "j'ai payé la CNSS", j)
    assert "salaires de 01/2027" in O.reponse_delai(mem, "Aissa", "quand tombe la CNSS ?", j)      # payée : la suivante
    assert "acompte provisionnel n° 1" in O.reponse_delai(mem, "Aissa", "c'est quand l'acompte d'IS ?", j)
    assert O.reponse_delai(mem, "Aissa", "quel temps fait-il ?", j) is None
