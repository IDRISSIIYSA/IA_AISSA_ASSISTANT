import json
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ia_aissa import corrections as C  # noqa: E402
from ia_aissa import ecole  # noqa: E402
from ia_aissa.assistant import converser  # noqa: E402
from ia_aissa.espace import analyser_controle, detecter_role, intention, reponse_locale, urls  # noqa: E402
from ia_aissa.memoire import Memoire  # noqa: E402

RACINE = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("texte,fichiers,role", [
    ("écris une fonction python qui trie une liste", (), "programmeur"),
    ("invente un système pour réduire les retards de paiement", (), "inventeur"),
    ("analyse l'écart entre budget et réalisé", (), "controleur"),
    ("qu'est-ce que la photosynthèse ?", (), "savant"),
    ("voici mes chiffres", ("ventes.xlsx",), "controleur"),
    ("résume ce livre", ("livre.pdf",), "lecteur"),
    ("lis https://fr.wikipedia.org/wiki/Maroc", (), "lecteur"),
    ("bonjour, ça va ?", (), "compagnon"),
])
def test_role_choisi_selon_la_demande(texte, fichiers, role):
    assert detecter_role(texte, fichiers) == role


def test_intentions_et_liens():
    assert intention("montre-moi ton bulletin") == "bulletin"
    assert intention("qu'as-tu lu cette semaine ?") == "bibliotheque"
    assert intention("apprends-moi à prononcer en darija") == "prononciation"
    assert intention("bonjour") is None
    assert urls("voir https://exemple.ma/page et http://a.b/c.") == ["https://exemple.ma/page", "http://a.b/c."]


def test_reponse_locale_sans_cle():
    assert "Souss-Massa" in reponse_locale("agadir")[0]
    reponse, etapes, confiance = reponse_locale("zzz qwerty xyz")
    assert "pas sûre de comprendre" in reponse and confiance < 0.3 and etapes


def test_ia_aissa_pense_avec_son_propre_cerveau():
    from ia_aissa.pensee import MemoireAssociative, calculer, nombres, penser
    assert nombres("8 000 dh et 1.234.567 puis 12,5 et 8k") == [8000.0, 1234567.0, 12.5, 8000.0]
    assert "87" in penser("combien font 12*7+3 ?")[0]
    assert "7 273.65" in penser("salaire brut 8000 dh")[0]                     # paie marocaine
    assert "18 800" in penser("ir sur 10000 dh par mois")[0]                    # IR annuel (×12)
    assert "1 979.87" in penser("crédit 300000 dh à 5% sur 20 ans")[0]
    assert calculer("__import__('os').system('ls')") is None                     # jamais d'exécution de code
    reponse, etapes, confiance = penser("chkoun li bna lkoutoubia")
    assert "Almohades" in reponse and confiance > 0.8 and any("Mémoire associative" in e for e in etapes)
    m = MemoireAssociative([("achat d'un camion", "comptabilite", "2340 Matériel de transport")])
    assert m.chercher("chrit camion")[0]["reponse"] == "2340 Matériel de transport"


def test_les_corrections_nourrissent_la_memoire_associative(tmp_path):
    from ia_aissa.memoire import Memoire
    from ia_aissa.pensee import memoire_associative
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    avant = len(memoire_associative(mem).souvenirs)
    mem.ajouter_correction("Aissa", "comptabilite", "chrit camion l charika", "2340 Matériel de transport", "utilisateur")
    assert len(memoire_associative(mem).souvenirs) == avant + 1


def test_controleur_de_gestion_sur_un_fichier_brut():
    resume, elements, precision = analyser_controle(
        "suivi_budgetaire_2024.xlsx", (RACINE / "exemples" / "suivi_budgetaire_2024.xlsx").read_bytes(), n_episodes=8)
    assert "4 centre(s)" in resume and "écart global" in resume
    assert {e["type"] for e in elements} >= {"metriques", "graphique", "tableau", "telechargement", "liste"}
    assert 0 <= precision <= 1


def test_programmeur_execute_le_code_dans_le_bac_a_sable():
    appels = []

    def creer(**kw):
        appels.append([t["type"] for t in kw["tools"] if "type" in t])
        if len(appels) == 1:
            return NS(stop_reason="pause_turn", content=[
                NS(type="server_tool_use", id="s1", name="bash_code_execution", input={"command": "python t.py"})])
        return NS(stop_reason="end_turn", content=[
            NS(type="bash_code_execution_tool_result", tool_use_id="s1",
               content=NS(type="bash_code_execution_result", stdout="[1, 2, 3]\n", stderr="", return_code=0)),
            NS(type="text", text="Trié : [1, 2, 3].")])
    journal = []
    texte = converser(NS(beta=NS(messages=NS(create=creer))), [{"role": "user", "content": "trie"}],
                      journal=journal, execution_code=True)
    assert texte == "Trié : [1, 2, 3]." and appels[0] == ["code_execution_20260521"]
    assert journal == [{"outil": "exécution de code", "entree": {"command": "python t.py"}, "resultat": "[1, 2, 3]"}]
    sans = []
    converser(NS(beta=NS(messages=NS(create=lambda **kw: sans.append(kw["tools"]) or NS(
        stop_reason="end_turn", content=[NS(type="text", text="ok")])))), [{"role": "user", "content": "x"}])
    assert not any(t.get("type") == "code_execution_20260521" for t in sans[0])     # pas de bac à sable par défaut


def test_espace_unique_s_ouvre_et_repond_sans_cle(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    dossier = tmp_path / "cerveaux"
    shutil.copytree(ecole.DOSSIER_CERVEAUX, dossier)
    monkeypatch.setattr(ecole, "DOSSIER_CERVEAUX", dossier)
    for cle in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "MINIMAX_API_KEY"):
        monkeypatch.delenv(cle, raising=False)
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")
    import ia_aissa.parole as P
    monkeypatch.setattr(P, "synthetiser", lambda t, l: b"ID3")
    at = AppTest.from_file(str(RACINE / "controle_gestion_ia.py"), default_timeout=300).run()
    assert not at.exception and any("alien3d" in str(e.proto) for e in at.get("iframe"))
    at.chat_input[0].set_value("agadir").run()
    assert not at.exception and "Souss-Massa" in at.chat_message[-1].markdown[1].value
    ecole.STOCKAGE = None
    ecole._CACHE.clear()


def test_barre_de_conversation_ergonomique():
    from ia_aissa.interface import STYLE
    for regle in ("stChatInputMicButton", "stChatInputApproveButton", "stChatInputCancelButton", "micro-respire",
                  ":has([data-testid=\"stChatInputApproveButton\"])", "Enregistrement", "prefers-reduced-motion"):
        assert regle in STYLE


def test_cle_api_gardee_dans_le_coffre_de_l_appareil(monkeypatch):
    import ia_aissa.interface as I
    from ia_aissa import coffre
    nom = I.nom_cookie("ANTHROPIC_API_KEY")
    assert nom == "ia_aissa_anthropic_api_key"
    monkeypatch.setattr(coffre.st, "session_state", {"coffre_valeurs": {nom: "sk-ant-test"}})
    assert I.lire_cle_cookie(nom) == "sk-ant-test"                    # relue depuis le stockage local
    I.ecrire_cookie(nom, None)                                        # « oublier »
    assert I.lire_cle_cookie(nom) is None
    assert coffre.st.session_state["coffre_ecritures"] == [(nom, None)]   # effacée du navigateur au prochain affichage


def test_le_compte_administrateur_est_le_compte_du_proprietaire(tmp_path):
    from ia_aissa import admin
    from ia_aissa.memoire import Memoire
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    admin.creer_admin(mem, "motdepasse-solide", "Aissa")
    assert admin.proprietaire(mem) == "Aissa"
    assert admin.verifier_utilisateur(mem, "aissa", "motdepasse-solide") == "Aissa"   # même compte pour entrer
    jeton = admin.ouvrir_session(mem, "Aissa")
    assert admin.session(mem, jeton) == "Aissa"                        # connexion retenue sur l'appareil
    admin.fermer_session(mem, jeton)
    assert admin.session(mem, jeton) is None


def test_la_bibliotheque_n_ajoute_que_des_lectures_pertinentes(tmp_path):
    import json
    from ia_aissa.memoire import Memoire
    from ia_aissa.pensee import penser
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    mem.garder_digestion("Aissa", "wikipedia", "Sciences humaines", json.dumps(
        [{"nom": "7 World Trade Center", "explication": "La tour a été inaugurée le 18 mai 2006."}]), "", 0.8)
    assert "World Trade" not in penser("chkoun li bna lkoutoubia", mem)[0]


def test_roles_de_conseil_et_ecoute_securisee():
    from ia_aissa.ecoute import SECURITE, ecoute_locale, en_detresse
    attendus = {"je me sens triste et seul": "psy", "mon employeur veut me licencier sans préavis": "social",
                "comment passer l'écriture d'une facture": "comptable", "je veux un prêt pour investir": "financier",
                "mon wifi ne marche plus": "technicien", "mon voisin ne paie pas, quel tribunal": "juriste"}
    for question, role in attendus.items():
        assert detecter_role(question) == role, question
    for phrase in ("je veux en finir", "bghit nmout", "j'ai envie de mourir"):
        assert en_detresse(phrase) and ecoute_locale(phrase) == SECURITE
    assert "141" in SECURITE and "19" in SECURITE
    assert not en_detresse("je suis stressé par mon examen") and "pas un psychologue" in ecoute_locale("je suis stressé")


def test_evolutions_fiscales_et_annees_qui_ne_sont_pas_des_montants():
    from ia_aissa.pensee import penser
    r = penser("QU IL EST LEVOLUSTION DE TVA AU MAROC DE 2021 A 2026")[0]
    assert "Évolution de la TVA" in r and "20 %" in r and "10 %" in r and "TTC" not in r
    assert "Évolution de l'IS" in penser("évolution de l'IS")[0]
    assert "405.20" in penser("tva sur 2026 dh ht")[0]                        # un vrai montant reste un montant


def test_corrections_des_visiteurs_attendent_l_admin(tmp_path):
    from ia_aissa.memoire import Memoire
    from ia_aissa.pensee import correction_dans_la_conversation, propositions
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    merci = correction_dans_la_conversation("non, c'est 6145", mem, {"cle": "comptabilite"},
                                            "paiement de la facture maroc telecom", valider=False, auteur="Visiteur ab12")
    assert "administrateur la vérifiera" in merci and not mem.corrections_de()           # rien d'appris sans l'admin
    (cle, p), = propositions(mem)
    assert p["reponse"].startswith("6145") and p["auteur"] == "Visiteur ab12"


def test_espace_administrateur_s_affiche(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")

    def page():
        import streamlit as st
        st.session_state["admin"] = True
        from ia_aissa.espace_admin import espace_admin
        espace_admin()

    at = AppTest.from_function(page, default_timeout=300).run()
    assert not at.exception
    assert [t.label for t in at.tabs] == ["📊 Tableau de bord", "📈 Apprentissage", "📚 Livres", "🕹️ Commandes",
                                          "👥 Visiteurs et accès", "🔑 Clés et sécurité"]
    assert any(m.label == "Corrections à valider" for m in at.metric)
    assert any(e.label.startswith("🎯 Affinage LoRA du modèle local — ") and e.label.endswith("/20 corrections")
               for e in at.expander), [e.label for e in at.expander]


def test_creation_de_l_admin_exige_le_code_des_secrets(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")
    monkeypatch.delenv("ADMIN_CODE", raising=False)

    def page():
        from ia_aissa.espace_admin import espace_admin
        espace_admin()

    at = AppTest.from_function(page, default_timeout=300).run()
    assert not at.exception and "ADMIN_CODE" in at.error[0].value and not at.button      # bloqué sans code
    monkeypatch.setenv("ADMIN_CODE", "code-secret-123")
    at = AppTest.from_function(page, default_timeout=300).run()
    at.text_input(key="adm_code").set_value("mauvais")
    at.text_input(key="adm_new").set_value("motdepasse-solide")
    at.text_input(key="adm_new2").set_value("motdepasse-solide")
    at.button[0].click().run()
    assert "incorrect" in at.error[-1].value


def test_parle_de_tva_au_maroc_donne_une_vraie_fiche():
    from ia_aissa.pensee import nombres, penser
    r = penser("PARLE DE TVA AU MAROC")[0]
    assert "La TVA au Maroc" in r and "20 %" in r and "10 %" in r and "Exonéré" in r and "crédit de TVA" in r
    assert "La TVA au Maroc" in penser("TVA ?")[0] and "impôt sur les sociétés" in penser("c'est quoi l'IS")[0]
    assert "Almohades" in penser("parle des dynasties du maroc")[0]
    assert "Exonéré" in penser("tva dyal dwa")[0] and "La TVA au Maroc" not in penser("tva dyal dwa")[0]
    assert "TVA 200 DH" in penser("tva sur 1000 dh")[0]                           # aucun produit : taux normal
    assert nombres("dariba 3la rb7 dyal charika") == [] and nombres("khlast 3000dh") == [3000.0]
    assert "IS (impôt sur les sociétés)" in penser("dariba 3la rb7 dyal charika")[0]


def test_impots_budget_de_l_etat_et_balance_commerciale():
    from ia_aissa.pensee import penser
    q = ("ARLE MOI BIEVEMENT DES IMPOTS AU MAROC ET SUR LES RECTTES ET DEPENSE DE LETAT MAROCAIN ET LA BALANCE "
         "COMMERICALE")
    r = penser(q)[0]
    assert "Les impôts au Maroc" in r and "Recettes et dépenses de l'État" in r and "balance commerciale" in r
    assert "432.8" in r and "57.2 %" in r and "Plan Comptable" not in r                  # plus la mauvaise fiche
    assert "## 🎓 Imputation" not in penser("parle du maroc")[0]                       # pas la fiche du plan comptable
    assert "La TVA au Maroc" in penser("parle des impôts : la TVA")[0]


def test_un_extrait_de_lecture_doit_partager_plusieurs_vrais_mots(tmp_path):
    from ia_aissa.lecture import repondre_par_lecture
    from ia_aissa.memoire import Memoire
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    mem.garder_passages("IA AISSA", "OpenStax — Principles of Management", [
        "Finding the optimal balance between organizational and personal control is not an easy task for managers."])
    assert repondre_par_lecture("la balance commerciale du Maroc", mem) is None             # « balance » seul : non


def test_toutes_les_simulations(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    from ia_aissa import simulations as S
    from ia_aissa.pensee import nombres, penser
    e = S.echeancier_credit(200_000, 0.05, 120)
    assert e["mensualite"] == 2121.31 and e["tableau"]["Capital restant dû"].iloc[-1] == 0
    assert S.epargne(500, 0.04, 10)["capital_final"] == 73624.9
    assert S.amortissement(100_000, 5, "degressif")["tableau"]["Dotation"].tolist() == [40000, 24000, 14400, 10800, 10800]
    r = S.rentabilite_investissement(100_000, [30_000, 40_000, 50_000, 20_000], 0.08)
    assert r["van"] > 0 and abs(r["tri"] - 0.1532) < 0.001 and r["delai_recuperation_ans"] == 2.6
    assert S.prix_de_vente(80, taux_de_marque=0.2)["prix_ht"] == 100
    assert S.tresorerie(10_000, [20_000] * 3, [25_000, 26_000, 10_000])["premier_mois_a_decouvert"] == 2
    assert 0 < S.risque_monte_carlo(800_000, 1_200_000, 0.55, 0.7, 350_000)["probabilite_de_perte"] < 1
    assert nombres("flux 30000 40000 50000 20000") == [30000, 40000, 50000, 20000]
    assert nombres("6 459,87 et 1.234,56") == [6459.87, 1234.56]
    assert "TRI 15.3%" in penser("TRI investissement 100000 flux 30000 40000 50000 20000 à 8%")[0]
    assert "2 121.31" in penser("échéancier crédit 200000 dh à 5% sur 10 ans")[0]
    assert "Monte-Carlo" in penser("quelles simulations sais-tu faire ?")[0]
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")

    def page():
        import streamlit as st
        from ia_aissa.espace_simulations import afficher
        from ia_aissa.partage import memoire
        afficher(st.session_state["simulation"], memoire())

    from ia_aissa.espace_simulations import CATEGORIES
    for noms in CATEGORIES.values():
        for nom in noms:
            at = AppTest.from_function(page, default_timeout=300)
            at.session_state["simulation"] = nom
            at.run()
            assert not at.exception, nom
            assert any("Méthode et justification" in m.value for m in at.markdown), nom
            assert any("Références" in m.value for m in at.markdown), nom


def test_secrets_ranges_dans_une_section_et_adresse_neon_copiee_avec_psql(monkeypatch):
    from ia_aissa import partage
    from ia_aissa.memoire import normaliser_url
    monkeypatch.setattr(partage.st, "secrets", {"general": {"ADMIN_CODE": " code-1 "}, "memoire_url": "sqlite://"})
    assert partage.secret("ADMIN_CODE") == "code-1" and partage.secret("MEMOIRE_URL") == "sqlite://"
    assert partage.noms_des_secrets() == ["ADMIN_CODE", "memoire_url"]
    assert normaliser_url("psql 'postgresql://u:p@h.neon.tech/db?sslmode=require'") == \
        "postgresql+psycopg://u:p@h.neon.tech/db?sslmode=require"


def test_diagnostic_des_secrets_sur_la_page_admin(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.delenv("ADMIN_CODE", raising=False)
    monkeypatch.delenv("MEMOIRE_URL", raising=False)

    def page():
        from ia_aissa.espace_admin import espace_admin
        espace_admin()

    at = AppTest.from_function(page, default_timeout=300).run()
    texte = " ".join(i.value for i in at.info)
    assert "Diagnostic des Secrets" in texte and "❌ `ADMIN_CODE`" in texte and "❌ `MEMOIRE_URL (ou DATABASE_URL)`" in texte



def test_rapports_justifies_traces_et_pdf(tmp_path):
    from ia_aissa import baremes as B
    from ia_aissa.memoire import Memoire
    from ia_aissa.rapports import journal, journaliser, pdf, rapport, verifier
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    assert B.ir_annee(120_000, 2024)["ir_annuel"] == 120_000 * 0.34 - 17_200        # barème LF 2010 (38 % max)
    assert B.ir_annee(120_000, 2026)["ir_annuel"] == 18_800
    with pytest.raises(ValueError, match="non vérifié"):
        B.ir_annee(120_000, 1996)                                                       # jamais inventé
    B.ajouter_bareme_ir(mem, 1996, 1996, "Loi de finances 1996 (exemple de test)", "Bulletin officiel (test)",
                        [(20_000, 0.0, 0), (None, 0.4, 8_000)])
    assert B.ir_annee(100_000, 1996, mem)["ir_annuel"] == 32_000 and 1996 in B.annees_couvertes("ir", mem)
    with pytest.raises(ValueError, match="obligatoires"):
        B.ajouter_bareme_ir(mem, 1990, 1990, "", "", [(None, 0.4, 0)])
    r = rapport("IR (impôt sur le revenu)", "🧾 Fiscalité", {"Revenu": "120 000 DH"}, {"IR": "18 800 DH"},
                ["IR = revenu × taux − somme à déduire."], ["CGI, art. 73-I"], 2026)
    contenu = pdf(r)
    assert contenu.startswith(b"%PDF") and len(contenu) > 1000
    journaliser(mem, r)
    assert journal(mem)[0]["numero"] == r["numero"] and verifier(mem, r["numero"], r["empreinte"])
    assert not verifier(mem, r["numero"], "0" * 64)


def test_paie_complete_conseils_et_barre_repliable():
    from ia_aissa import connaissances as K
    from ia_aissa import simulations as S
    from ia_aissa.espace_simulations import CATEGORIES
    p = S.paie_complete(8000, 6, 2, 500)
    assert p["prime_anciennete"] == 800 and p["brut"] == 8800                         # 10 % après 5 ans (art. 350)
    assert p["deduction_famille"] == round(2 * 500 / 12, 2) and p["ir"] < p["ir_avant_famille"]
    assert set(p["patronal"]) == {"CNSS (prestations, plafonnée)", "Allocations familiales", "AMO",
                                  "Formation professionnelle"}
    assert S.paie_complete(3000)["sous_smig"] and not S.paie_complete(4000)["sous_smig"]  # 17,92 × 191 = 3 422,72
    assert K.taux_prime_anciennete(1) == 0 and K.taux_prime_anciennete(25) == 0.25
    assert len(CATEGORIES) >= 10 and sum(len(v) for v in CATEGORIES.values()) >= 28


def test_echeancier_date_amortissement_prorata_et_paie_a_l_envers():
    import datetime
    from ia_aissa import simulations as S
    e = S.echeancier_credit(200_000, 0.05, 120, datetime.date(2026, 1, 31))
    assert e["tableau"]["Échéance"].iloc[0] == "28/02/2026" and e["derniere_echeance"] == "31/01/2036"
    assert e["mensualite"] == 2121.31 and e["par_annee"]["Année"].iloc[0] == 2026
    d = S.echeancier_credit(100_000, 0.06, 24, datetime.date(2026, 1, 1), differe_mois=3)
    assert d["tableau"]["Capital remboursé"].iloc[:3].sum() == 0 and d["tableau"]["Capital restant dû"].iloc[-1] == 0
    a = S.amortissement(100_000, 5, "lineaire", 7, 2026)["tableau"]
    assert a["Dotation"].iloc[0] == 10_000 and a["Exercice"].iloc[-1] == 2031 and a["Dotation"].sum() == 100_000
    assert S.amortissement(100_000, 5, "degressif")["tableau"]["Dotation"].tolist() == [40000, 24000, 14400, 10800, 10800]
    base = S.base_pour_net(7_000, 6, 2)
    assert abs(S.paie_complete(base, 6, 2)["net"] - 7_000) <= 0.01
    assert S.retenue_dividendes(100_000, 2026)["taux"] == 0.1125 and S.RAS_DIVIDENDES[2027] == 0.10


def test_business_plan_obligations_et_impots_decortiques():
    import datetime
    from ia_aissa import decortiqueur as D, obligations as O, projets as P
    p = dict(ca_annee1=1_200_000, croissance_ca=0.10, taux_couts_variables=0.45, charges_fixes=450_000,
             hausse_charges_fixes=0.03, investissement=500_000, duree_amortissement=5, apport=200_000, emprunt=400_000,
             taux_emprunt=0.06, duree_emprunt_ans=5, delai_clients_jours=60, delai_fournisseurs_jours=30, stock_jours=30,
             taux_actualisation=0.10, annee_debut=2026, mois_debut=3)
    bp = P.business_plan(**p)
    cr = bp["compte_de_resultat"]
    assert cr["Exercice"].tolist() == [2026, 2027, 2028, 2029, 2030]
    assert cr["Chiffre d'affaires"].iloc[0] == 1_000_000                  # 10 mois sur 12 la 1re année
    assert cr["IS"].iloc[0] == round(cr["Résultat avant impôt"].iloc[0] * 0.20, 2)   # < 36 mois : pas de CM
    assert bp["van"] > 0 and 0 < bp["tri"] < 1 and bp["dscr_min"] > 1.2
    s = P.sensibilite(p)
    assert 0 < s["baisse_critique_des_ventes"] < 0.5 and len(s["tableau"]) == len(P.SCENARIOS)
    cal = O.calendrier(O.FORMES[0], 2026, datetime.date(2022, 1, 1), 2_000_000, 3, 24_000, 80_000, 30_000,
                       datetime.date(2026, 10, 30))
    t = cal["tableau"]
    assert (t["Obligation"].str.contains("acompte provisionnel").sum() == 4
            and t["Obligation"].str.contains("TVA du mois").sum() == 12
            and t["Obligation"].str.contains("9421").sum() == 1)
    assert cal["prochaine"]["Date limite"] == "31/10/2026"
    ae = O.calendrier(O.FORMES[2], 2026, datetime.date(2025, 1, 1), 150_000, 0, 0, 0)["tableau"]
    assert len(ae) == 4 and not ae["Obligation"].str.contains("TVA").any()
    f = D.revenus_fonciers(96_000, 120_000, 2026)
    assert f["net_foncier"] == 57_600 and f["taux_ras"] == 0.10 and f["ras"] == 9_600 and f["option_20"] == 19_200
    assert D.revenus_fonciers(30_000, 0, 2026)["dispense"]
    e = D.etat_9421([("A", 96_000, 5_370, 2, 0)], 2026)
    assert e["ecarts"] == ["A"] and e["total_brut"] == 96_000
    assert {"IR décortiqué", "IS décortiqué", "TVA décortiquée", "Documents et attestations de régularité"} <= set(D.FICHES)


def test_choix_entre_chat_et_simulations(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")
    from ia_aissa.espace_simulations import CATEGORIES, MODES
    assert len(CATEGORIES) >= 13 and sum(len(v) for v in CATEGORIES.values()) >= 60
    import ia_aissa.parole as P
    monkeypatch.setattr(P, "synthetiser", lambda t, l: b"ID3")
    at = AppTest.from_file(str(RACINE / "controle_gestion_ia.py"), default_timeout=300)
    at.run()
    assert not at.exception and at.session_state["mode_visiteur"] == MODES[0] and len(at.chat_input) == 1
    at.session_state["mode_visiteur"] = MODES[1]
    at.session_state["simulation"] = "Business plan sur 5 ans"
    at.run()
    assert not at.exception and len(at.chat_input) == 0
    assert any("Compte de résultat prévisionnel" in m.value for m in at.markdown)


def test_temps_d_ouverture_des_pages_sous_3_secondes(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    from ia_aissa import chrono
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")
    import ia_aissa.parole as P
    monkeypatch.setattr(P, "synthetiser", lambda t, l: b"ID3")
    chrono.reinitialiser()
    at = AppTest.from_file(str(RACINE / "controle_gestion_ia.py"), default_timeout=300)
    at.run()                                             # premier affichage (imports déjà faits par les tests)
    at.run()
    at.session_state["mode_visiteur"] = "🧮 Simulations et guides"
    at.session_state["simulation"] = "Crédit (échéancier)"
    at.run()
    at.run()
    t = chrono.tableau().set_index("Page")
    assert {"Visiteurs — 💬 Chat avec IA AISSA", "Visiteurs — 🧮 Simulations et guides"} <= set(t.index)
    assert (t["Médiane (s)"] < chrono.OBJECTIF_S).all(), t
    assert chrono.age_du_processus() is None or chrono.age_du_processus() > 0


def test_adresse_de_la_memoire_donnee_par_neon(tmp_path, monkeypatch):
    from ia_aissa import partage
    monkeypatch.delenv("MEMOIRE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@ep-x.eu-central-1.aws.neon.tech/neondb")
    assert partage.adresse_memoire().endswith("/neondb")              # le nom donné par Neon suffit
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")
    assert partage.adresse_memoire().startswith("sqlite")               # MEMOIRE_URL reste prioritaire
    (tmp_path / ".env.local").write_text('# neon deploy\nDATABASE_URL="postgresql://a:b@h/db"\nexport X=1\n')
    monkeypatch.setattr(partage, "RACINE", str(tmp_path))
    assert partage.fichier_env() == {}                                  # jamais pendant les tests
    monkeypatch.delenv("IA_AISSA_TESTS")
    assert partage.fichier_env() == {"DATABASE_URL": "postgresql://a:b@h/db", "X": "1"}


def test_simulations_dans_une_seule_liste_deroulante(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    from ia_aissa.espace_simulations import CATEGORIES
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")
    import ia_aissa.parole as P
    monkeypatch.setattr(P, "synthetiser", lambda t, l: b"ID3")
    at = AppTest.from_file(str(RACINE / "controle_gestion_ia.py"), default_timeout=300).run()
    liste = at.sidebar.selectbox[0]
    assert len(at.sidebar.selectbox) == 1 and liste.value is None and not at.sidebar.expander
    assert len(liste.options) == sum(len(v) for v in CATEGORIES.values())
    heure = at.sidebar.caption[0].value                   # séance du 02/01/2027 : l'heure du Maroc, en petit, en haut
    assert heure.startswith("🕐 Au Maroc : **") and "(GMT" in heure and "heure du Maroc" in heure
    liste.select("👥 Bulletin de paie complet").run()
    assert not at.exception and at.session_state["simulation"] == "Bulletin de paie complet"
    assert any(m.value == "### Bulletin de paie complet" for m in at.markdown) and len(at.chat_input) == 0
    at.sidebar.button[0].click().run()                    # ✖ Fermer : retour au chat
    assert "simulation" not in at.session_state and len(at.chat_input) == 1


def test_profit_foncier_solde_de_tout_compte_remboursement_anticipe_et_excel():
    import io
    import openpyxl
    from ia_aissa import simulations as S
    from ia_aissa.espace_simulations import excel
    from ia_aissa.rapports import rapport
    # Profit foncier : max(20 % du profit net, 3 % du prix), forfait de 15 %, exonérations
    x = S.profit_foncier(1_500_000, 20_000, 800_000, 0, 100_000, 1.30)
    assert x["frais_acquisition"] == 120_000 and x["profit_net"] == 154_000 and x["tpi"] == 45_000   # 3 % > 20 %
    assert S.profit_foncier(900_000, 0, 800_000, 0, 0, 1.0)["tpi"] == 27_000                        # dû sans profit
    assert S.profit_foncier(3_000_000, 0, 500_000, 0, 0, 1.2)["tpi"] == round((3_000_000 - 690_000) * 0.2, 2)
    assert S.profit_foncier(130_000, 0, 50_000, 0, 0, 1.0)["tpi"] == 0                              # ≤ 140 000 DH
    assert S.profit_foncier(2_000_000, 0, 500_000, 0, 0, 1.0, True)["tpi"] == 0                     # résidence 5 ans
    assert S.profit_foncier(5_000_000, 0, 500_000, 0, 0, 1.0, True)["tpi"] == 30_000                # 3 % > 4 MDH
    # Préavis (décret 2-04-469) et solde de tout compte
    assert S.preavis("Employé ou ouvrier", 0.5)[0] == "8 jours" and S.preavis("Cadre ou assimilé", 7)[0] == "3 mois"
    s = S.solde_de_tout_compte(8_000, "Cadre ou assimilé", 7, "Licenciement (hors faute grave)", False, 13, 13)
    assert s["imposable"] == 4_000 + 4_000 + 24_000 and s["exonere"] > 0
    assert len(S.solde_de_tout_compte(8_000, "Cadre ou assimilé", 7, "Démission", False, 13, 0)["tableau"]) == 2
    # Remboursement anticipé
    d = S.remboursement_anticipe(500_000, 0.05, 240, 60, 100_000, 1, "la durée")
    m = S.remboursement_anticipe(500_000, 0.05, 240, 60, 100_000, 1, "la mensualité")
    assert d["economie"] > m["economie"] > 0 and d["nouveaux_mois"] < 180 and m["nouvelle_mensualite"] < d["mensualite"]
    assert d["indemnite"] == round(100_000 * 0.05 / 12, 2)
    assert S.remboursement_anticipe(500_000, 0.05, 240, 60, 10**7)["nouveaux_mois"] == 0
    # Classeur Excel : synthèse et tableau
    r = rapport("Test", "🧾 Fiscalité", {"A": 1}, {"B": 2}, ["m"], ["CGI"], 2026, tableau=d and S.ferraillage([(12, 2, 6)])["tableau"])
    r["annexes"] = {"Compte de résultat": S.ferraillage([(10, 1, 1)])["tableau"]}
    classeur = openpyxl.load_workbook(io.BytesIO(excel(r)))
    assert classeur.sheetnames == ["Synthèse", "Tableau", "Compte de résultat"]
    valeurs = [c.value for c in classeur["Synthèse"]["B"]]
    assert "Test" in valeurs and r["empreinte"] in valeurs


def test_chaque_simulation_a_ses_propres_cles_de_saisie():
    import re
    proprietaires = {}
    for f in ("ia_aissa/espace_simulations.py", "ia_aissa/espace_simulations_plus.py"):
        courante = None
        for ligne in (RACINE / f).read_text(encoding="utf-8").splitlines():
            m = re.search(r'if nom == "([^"]+)"', ligne) or re.search(r"if nom in (.+):", ligne)
            courante = m.group(1) if m else courante
            for cle in re.findall(r'key="([^"{]+)"', ligne):
                proprietaires.setdefault(cle, set()).add(courante)
    assert not {k: v for k, v in proprietaires.items() if len(v) > 1}


def test_registre_des_taux_et_mises_a_jour(tmp_path):
    import datetime
    import pytest
    from ia_aissa import connaissances as K, parametres as P, simulations as S
    from ia_aissa.memoire import Memoire
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    avant = S.paie_complete(3_500)["sous_smig"]
    assert not avant and len(P.registre(mem)) == len(P.PARAMETRES)
    with pytest.raises(ValueError, match="source"):
        P.mettre_a_jour(mem, "smig_horaire", 19.0, "01/01/2027", "décret …", "")
    with pytest.raises(ValueError, match="décimal"):
        P.mettre_a_jour(mem, "cnss_salarie", 4.48, "01/01/2027", "décret", "BO")
    try:
        P.mettre_a_jour(mem, "smig_horaire", 19.0, "01/01/2027", "Décret de revalorisation 2027", "BO n° …")
        assert K.SMIG_HORAIRE_2026 == 19.0 and S.paie_complete(3_500)["sous_smig"]     # appliqué aux calculs
        ligne = P.registre(mem).set_index("Clé").loc["smig_horaire"]
        assert ligne["Valeur"] == "19 DH/heure" and ligne["Statut"].startswith("🛠️")
        P.annuler(mem, "smig_horaire")
        assert K.SMIG_HORAIRE_2026 == 17.92 and not P.historique(mem, "smig_horaire")
    finally:
        P.annuler(mem, "smig_horaire")
        P.appliquer(None)
    assert P.alertes(mem, datetime.date(2026, 10, 30)) == []
    nouvelle = P.alertes(mem, datetime.date(2027, 1, 15))
    assert any("Loi de finances 2027" in a for a in nouvelle) and any("revérifier" in a for a in nouvelle)


def test_voix_dans_la_langue_de_la_reponse_et_lecture_au_choix(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    from ia_aissa.langues import detecter_langue, partie_dans_la_langue
    assert detecter_langue("Revenu net imposable **120 000 DH** : taux marginal 34 %, somme à déduire") == "Français"
    assert detecter_langue("La TVA au Maroc : la taxe sur la valeur ajoutée est un impôt") == "Français"
    assert detecter_langue("Salam ! Labas 3lik ? Je suis là. Pose-moi une question") == "Français"
    assert detecter_langue("The capital of Japan is Tokyo.") == "English"
    assert detecter_langue("El impuesto sobre la renta es progresivo") == "Español"
    assert detecter_langue("كيداير لاباس عليك؟ واش بغيتي تحسب الضريبة") == "Darija"
    assert detecter_langue("ما هي نسبة الضريبة على القيمة المضافة") == "Arabe"
    mixte = "مسا الخير، كيف داز نهارك؟\nBonsoir ! Je suis IA AISSA."
    assert partie_dans_la_langue(mixte, "Français") == "Bonsoir ! Je suis IA AISSA."
    assert partie_dans_la_langue(mixte, "Darija") == "مسا الخير، كيف داز نهارك؟"
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")
    import ia_aissa.parole as P
    dites = []
    monkeypatch.setattr(P, "synthetiser", lambda t, l: dites.append(l) or b"ID3")
    import ia_aissa.interface as I
    monkeypatch.setattr(I, "synthetiser", lambda t, l: dites.append((l, t)) or b"ID3")
    I._VOIX_GARDEES.clear()                                               # voix gardées par un test précédent
    monkeypatch.setattr(I, "_PANNE_VOIX", {"echecs": 0, "jusqu_a": 0.0})   # ni panne laissée par un autre test
    at = AppTest.from_file(str(RACINE / "controle_gestion_ia.py"), default_timeout=300).run()
    assert at.toggle(key="lecture_voix").value is True
    assert sorted(l for l, _ in dites) == ["Darija", "Français"]         # salut : chaque partie avec sa voix (faites en parallèle)
    dites.clear()
    at.chat_input[0].set_value("Calcule mon IR pour un revenu net imposable de 120000 DH").run()
    assert dites and dites[-1][0] == "Français"                           # une réponse en français : voix française
    dites.clear()
    I._dire("Bonjour", "Français")
    I._dire("Bonjour", "Français")
    assert dites == [("Français", "Bonjour")]                             # une phrase déjà dite n'est pas refabriquée
    at.toggle(key="lecture_voix").set_value(False).run()
    dites.clear()
    at.chat_input[0].set_value("agadir").run()
    assert not at.exception and dites == []                               # lecture coupée : rien n'est lu


def test_banc_d_essai_permanent(tmp_path, monkeypatch):
    from ia_aissa import banc
    from ia_aissa.memoire import Memoire
    assert len(banc.TOUTES) >= 35 and len({q for q, _ in banc.TOUTES}) == len(banc.TOUTES)
    assert banc.apprises_par_coeur() == []                    # aucune question copiée des exemples d'entraînement
    assert banc.apprises_par_coeur([("facture d'électricité", "6125")]) == ["facture d'électricité"]
    r = banc.evaluer()
    assert r["pensee"] >= 0.95 * r["questions"], r["ratees_pensee"]       # ce que reçoit un visiteur sans clé
    assert r["ecole"] >= 0.45 * r["questions"]                             # les cerveaux d'école seuls ne régressent pas
    monkeypatch.setattr(banc, "HISTORIQUE", tmp_path / "h.json")
    banc.garder(r)
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    banc.garder(r, mem)
    seances = banc.historique(mem)
    assert len(seances) == 2 and "lignes" not in seances[0] and seances[0]["pensee"] == r["pensee"]


def test_grand_moteur_trop_lent_la_pensee_propre_prend_le_relais(tmp_path, monkeypatch):
    import json
    import anthropic
    import httpx2
    from streamlit.testing.v1 import AppTest
    from ia_aissa import assistant
    assert assistant.DELAI_MOTEUR_S <= 120                                 # plus d'attente de 10 minutes
    assert assistant.client_anthropic("sk-test").timeout == assistant.DELAI_MOTEUR_S
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    import ia_aissa.parole as P
    monkeypatch.setattr(P, "synthetiser", lambda t, l: b"ID3")
    import ia_aissa.interface as I
    monkeypatch.setattr(I, "synthetiser", lambda t, l: b"ID3")

    def trop_lent(*a, **k):
        raise anthropic.APITimeoutError(request=httpx2.Request("POST", "https://api.anthropic.com/v1/messages"))
    monkeypatch.setattr(I, "converser_moteur", trop_lent)
    at = AppTest.from_file(str(RACINE / "controle_gestion_ia.py"), default_timeout=300).run()
    at.chat_input[0].set_value("Quelle est la capitale du Japon ?").run()
    texte = at.chat_message[-1].markdown[1].value
    assert not at.exception and "trop de temps" in texte                            # une réponse quand même
    from ia_aissa.partage import memoire
    assert json.loads(memoire().reglage("moteur:dernier_appel"))["statut"] == "délai dépassé"


def test_pensee_propre_sure_repond_sans_api_et_source_affichee(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    import ia_aissa.parole as P
    monkeypatch.setattr(P, "synthetiser", lambda t, l: b"ID3")
    import ia_aissa.interface as I
    monkeypatch.setattr(I, "synthetiser", lambda t, l: b"ID3")
    appels = []
    monkeypatch.setattr(I, "converser_moteur", lambda *a, **k: appels.append(1) or "La capitale du Japon est Tokyo.")
    at = AppTest.from_file(str(RACINE / "controle_gestion_ia.py"), default_timeout=300).run()
    from ia_aissa.chrono import aujourdhui_au_maroc
    from ia_aissa.partage import memoire
    quota = f"quota:{aujourdhui_au_maroc().isoformat()}:{at.session_state['utilisateur']}"
    avant = memoire().reglage(quota)
    at.chat_input[0].set_value("Calcule mon IR pour un revenu net imposable de 120000 DH").run()
    assert not appels and "18 800" in at.chat_message[-1].markdown[1].value          # sa pensée propre, sans API
    assert "pensée propre" in at.chat_message[-1].caption[0].value
    assert memoire().reglage(quota) == avant                                        # quota non entamé
    at.chat_input[0].set_value("Quelle est la capitale du Japon ?").run()
    assert appels and "Tokyo" in at.chat_message[-1].markdown[1].value              # le grand moteur, et il le dit
    assert "grand moteur" in at.chat_message[-1].caption[0].value
    assert int(memoire().reglage(quota) or 0) == int(avant or 0) + 1               # le moteur, lui, compte


def test_nourrir_ia_aissa_chaque_jour_avec_une_lacune(tmp_path):
    import datetime
    from ia_aissa import nourrir
    from ia_aissa.bibliotheque import ErreurBroutage
    from ia_aissa.memoire import Memoire
    assert nourrir.titres_candidats("Quelle est la capitale du Japon ?")[0] == "Japon"
    assert nourrir.titres_candidats("Parle-moi de Ibn Khaldoun")[0] == "Ibn Khaldoun"
    assert nourrir.titres_candidats("qui a construit la koutoubia ?") == ["koutoubia"]

    class FauxBrouteur:
        def __init__(self):
            self.demandes = []

        def wikipedia(self, titre):
            self.demandes.append(titre)
            if titre != "Japon":
                raise ErreurBroutage(f"Pas d'article « {titre} »")
            return "Wikipédia — Japon", ("Le Japon est un pays insulaire d'Asie de l'Est. Sa capitale est Tokyo, "
                                         "la plus grande ville du pays. ") * 20

    class FauxClient:                           # le grand moteur, appelé au plus une fois par jour
        appels = 0

        class messages:
            @staticmethod
            def create(**k):
                from types import SimpleNamespace
                FauxClient.appels += 1
                return SimpleNamespace(content=[SimpleNamespace(type="text", text="Japon")])

    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    mem.ajouter_lacune("Quelle est la capitale du Japon ?", "geographie", 0.2)
    mem.ajouter_lacune("Parle-moi de Ibn Khaldoun", "histoire", 0.2)
    b = FauxBrouteur()
    jour = datetime.date(2026, 10, 31)
    r = nourrir.nourrir_du_jour(mem, {"type": "anthropic", "modele": "claude-opus-5-5"}, FauxClient, b, jour)
    assert r["source"] == "Wikipédia — Japon" and r["resolue"] and r["moteur_utilise"] and FauxClient.appels == 1
    assert b.demandes == ["Japon"] and r["raison"] is None
    assert r["chemin"] == ["« Quelle est la capitale du Japon ? » : le grand moteur propose « Japon »",
                           "article « Japon » : réponse retrouvée ✅"]
    assert [l["question"] for l in mem.lacunes_ouvertes()] == ["Parle-moi de Ibn Khaldoun"]   # lacune résolue
    from ia_aissa.lecture import repondre_par_lecture
    assert "Tokyo" in repondre_par_lecture("Quelle est la capitale du Japon ?", mem)["reponse"]
    deja = nourrir.nourrir_du_jour(mem, {"type": "anthropic", "modele": "x"}, FauxClient, b, jour)
    assert deja["deja"] and FauxClient.appels == 1                                       # une fois par jour
    lendemain = nourrir.nourrir_du_jour(mem, None, None, b, jour + datetime.timedelta(days=1))
    assert lendemain["source"] is None and "Ibn Khaldoun" in " ".join(lendemain["essais"])   # sans moteur ni article
    assert "aucun article de Wikipédia trouvé" in lendemain["raison"]
    assert lendemain["chemin"][0].startswith("article « Ibn Khaldoun » : introuvable")
    assert len(nourrir.historique(mem)) == 2


def test_etude_autonome_en_arriere_plan_sans_bloquer(tmp_path, monkeypatch):
    import threading
    import time
    import ia_aissa.interface as I
    from ia_aissa.memoire import Memoire
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    feu = threading.Event()
    monkeypatch.setattr(I, "SYNCHRONE", False)                                  # comme en ligne
    monkeypatch.setattr(I, "etudier_seule", lambda *a, **k: feu.wait(5))       # une étude qui dure
    monkeypatch.setattr(I, "client_moteur", lambda *a, **k: object())
    debut = time.time()
    assert I.etude_en_arriere_plan(mem, "GPT-4o (OpenAI)", {"type": "openai"}, "sk-test") is True
    assert time.time() - debut < 0.5                                            # la page n'attend pas
    assert I.etude_en_arriere_plan(mem, "GPT-4o (OpenAI)", {"type": "openai"}, "sk-test") is False   # une à la fois
    feu.set()
    for _ in range(50):
        if "etude" not in I._EN_COURS:
            break
        time.sleep(0.05)
    assert "etude" not in I._EN_COURS


def test_service_vocal_en_panne_ne_fait_plus_attendre(monkeypatch):
    import time
    import ia_aissa.interface as I
    appels = []
    monkeypatch.setattr(I, "synthetiser", lambda t, l: appels.append(t) or (_ for _ in ()).throw(OSError("panne")))
    monkeypatch.setattr(I, "_PANNE_VOIX", {"echecs": 0, "jusqu_a": 0.0})
    I._VOIX_GARDEES.clear()
    assert I._dire("un", "Français") is None and I._dire("deux", "Français") is None
    debut = time.time()
    assert I._dire("trois", "Français") is None and appels == ["un", "deux"]     # suspendu : pas d'attente
    assert time.time() - debut < 0.1 and I._PANNE_VOIX["jusqu_a"] > time.time() + 500


def test_donnees_ouvertes_banque_mondiale_dans_sa_memoire_de_lecture(tmp_path):
    import datetime
    import json
    from ia_aissa import donnees_ouvertes as D
    from ia_aissa.bibliotheque import AGENT
    from ia_aissa.memoire import Memoire
    from ia_aissa.pensee import penser
    assert AGENT.isascii()                                   # un en-tête accentué est rejeté (403) par certains sites

    class FauxBrouteur:
        visites = 0

        def visiter(self, url, params=None):
            FauxBrouteur.visites += 1
            assert url.startswith("https://api.worldbank.org/v2/country/MAR/indicator/") and params["format"] == "json"
            lignes = [{"indicator": {"id": "FP.CPI.TOTL.ZG"}, "date": "2025", "value": 0.7},
                      {"indicator": {"id": "FP.CPI.TOTL.ZG"}, "date": "2024", "value": 0.9},
                      {"indicator": {"id": "SL.UEM.TOTL.ZS"}, "date": "2025", "value": 9.0},
                      {"indicator": {"id": "NY.GDP.MKTP.CD"}, "date": "2025", "value": 182374250612.28},
                      {"indicator": {"id": "SP.POP.TOTL"}, "date": "2025", "value": None}]
            return json.dumps([{"lastupdated": "2026-10-08"}, lignes])

    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    jour = datetime.date(2026, 10, 31)
    b = D.repas_donnees_ouvertes(mem, FauxBrouteur(), jour)
    assert b["indicateurs"] == 3 and b["annee_la_plus_recente"] == 2025
    reponse, _, confiance = penser("Quelle est l'inflation au Maroc ?", mem)
    assert confiance >= 0.85 and "0,7 % en 2025" in reponse and "Banque mondiale" in reponse
    assert "182,4 milliards de dollars" in " ".join(p["texte"] for p in mem.passages())
    assert D.repas_donnees_ouvertes(mem, FauxBrouteur(), jour + datetime.timedelta(days=3))["deja"]   # une fois par semaine
    assert FauxBrouteur.visites == 1
    D.repas_donnees_ouvertes(mem, FauxBrouteur(), jour + datetime.timedelta(days=8))
    assert FauxBrouteur.visites == 2


def test_donnees_officielles_marocaines_data_gov_ma(tmp_path):
    import datetime
    import json
    import openpyxl
    from ia_aissa import donnees_maroc as D
    from ia_aissa.memoire import Memoire
    from ia_aissa.pensee import penser

    def classeur(chemin):
        w = openpyxl.Workbook()
        f = w.active
        f.append(["Taux de chômage selon les Provinces/Préfectures et le Milieu (POURCENTAGE)"])
        f.append(["Milieu de résidence", "Province", 2025, 2024, 2023])
        f.append(["National", "Casablanca", 17.7, 18.1, 17.9])
        f.append(["National", "Agadir Ida-Ou-Tanane", 15.2, 16.0, 15.4])
        f.append(["Total", 9879.86173017, 188312.98])                    # un en-tête numérique ne fait pas étiquette
        w.save(chemin)

    class FauxBrouteur:
        def visiter(self, url, params=None):
            assert url == D.API and params["fq"].startswith("organization:")
            if params["fq"] != "organization:haut-commissariat-au-plan":
                return json.dumps({"result": {"results": []}})
            return json.dumps({"result": {"results": [
                {"name": "data_i1", "title": "Taux de chômage selon les Provinces/Préfectures et le Milieu",
                 "metadata_modified": "2026-10-30T10:00:00", "license_title": "Open Data Commons Open Database License (ODbL)",
                 "notes": "BDS en ligne", "resources": [
                     {"format": "XLSX", "url": "https://data.gov.ma/x/i_i1_metadata.xlsx"},
                     {"format": "XLSX", "url": "https://data.gov.ma/x/i_i1_data.xlsx"}]},
                {"name": "data_i2", "title": "Population légale des communes", "metadata_modified": "2026-10-30",
                 "license_title": "ODbL", "resources": []}]}})

        def telecharger(self, url, chemin, max_octets=None):
            assert "metadata" not in url                                  # le fichier de données, pas les métadonnées
            classeur(chemin)
            return 1

    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    b = D.repas_donnees_maroc(mem, FauxBrouteur(), datetime.date(2026, 10, 31))
    assert b["catalogues"]["HCP"] == 2 and b["tableaux"][0]["lignes"] == 3
    textes = " ".join(p["texte"] for p in mem.passages())
    assert "Casablanca : dernier chiffre publié : 17,7 (2025) ; avant : 18,1 (2024)" in textes and "9879" not in textes.split("Total :")[1][:40]
    assert "data.gov.ma/data/fr/dataset/data_i2" in textes                # le catalogue indique où trouver la donnée
    reponse, _, confiance = penser("taux de chômage à Casablanca", mem)
    assert confiance >= 0.85 and "17,7 (2025)" in reponse and "HCP" in reponse and "ODbL" in reponse
    assert D.repas_donnees_maroc(mem, FauxBrouteur(), datetime.date(2026, 11, 2))["deja"]   # une fois par semaine
    assert len(b["catalogues"]) == len(D.INSTITUTIONS) == 7                # HCP, BAM, CNSS, ACAPS, CMR, CNRA, CNOPS
    assert "www.oc.gov.ma" in textes and "je ne recopie pas" in textes    # sources sans licence : un lien, pas de copie
    assert D.ressource_donnees({"resources": [{"format": "XLS", "url": "a.xls"}]}) is None   # l'ancien XLS : ignoré
    assert D.rang_theme("Cotisations des régimes de retraite") is not None


def test_donnees_maroc_rotation_et_ligne_nationale(tmp_path):
    """Chaque semaine des tableaux différents jusqu'à couvrir le catalogue ; sans région nommée, la ligne d'ensemble."""
    import datetime
    import json
    import openpyxl
    from ia_aissa import donnees_maroc as D
    from ia_aissa.lecture import agregation, repondre_par_lecture
    from ia_aissa.memoire import Memoire

    titres = ["Taux de chômage par sexe", "Indice des prix", "Population des communes", "Taux de chômage par région"]

    class FauxBrouteur:
        lus = []

        def visiter(self, url, params=None):
            if params["fq"] != "organization:haut-commissariat-au-plan":
                return json.dumps({"result": {"results": []}})
            return json.dumps({"result": {"results": [
                {"name": f"jeu{i}", "title": t, "license_title": "ODbL",
                 "resources": [{"format": "XLSX", "url": f"https://data.gov.ma/x/jeu{i}.xlsx"}]}
                for i, t in enumerate(titres)]}})

        def telecharger(self, url, chemin, max_octets=None):
            self.lus.append(url.rsplit("/", 1)[1])
            w = openpyxl.Workbook()
            f = w.active
            f.append(["Taux de chômage (%)"])
            f.append(["Milieu", "Région", 2025, 2024])
            f.append(["National", "Casablanca", 17.7, 18.1])
            f.append(["Ensemble", "Total", 12.9, 13.3])
            f.append(["National", "Fès", 15.0, 15.5])
            w.save(chemin)

    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    b = FauxBrouteur()
    premiere = D.repas_donnees_maroc(mem, b, datetime.date(2026, 11, 1), max_tableaux=2)
    assert b.lus == ["jeu0.xlsx", "jeu3.xlsx"]                          # les thèmes demandés d'abord (chômage)
    assert premiere["couverture"] == {"lus": 2, "total": 4}
    D.repas_donnees_maroc(mem, b, datetime.date(2026, 11, 8), max_tableaux=2)
    assert b.lus[2:] == ["jeu1.xlsx", "jeu2.xlsx"]                      # la semaine suivante : les autres
    D.repas_donnees_maroc(mem, b, datetime.date(2026, 11, 15), max_tableaux=2)
    assert b.lus[4:] == ["jeu0.xlsx", "jeu3.xlsx"]                      # puis les plus anciennement lus
    assert agregation("HCP — T — Ensemble, Total : 12,9 (2025).") == 1
    assert agregation("HCP — T — National, Casablanca : 17,7 (2025).") == 0.5 and agregation("texte libre") == 0
    sans_region = repondre_par_lecture("taux de chômage par sexe", mem)["reponse"]
    assert "Ensemble, Total : dernier chiffre publié : 12,9" in sans_region and "Casablanca" not in sans_region
    assert "Casablanca : dernier chiffre publié : 17,7" in repondre_par_lecture("taux de chômage par sexe à Casablanca", mem)["reponse"]


def test_index_de_lecture_compact_donne_les_memes_resultats():
    """L'index inversé compact (moins de mémoire sur le serveur) classe exactement comme un BM25 naïf."""
    import collections
    import math
    import random
    from ia_aissa.lecture import Index, jetons
    r = random.Random(3)
    vocab = ["impôt", "taux", "société", "bénéfice", "casablanca", "chômage", "salaire", "retraite", "exonération",
             "dirhams", "2025", "province", "crédit", "banque", "facture", "loyer"]
    lignes = [{"id": i, "utilisateur": "IA AISSA", "source": f"s{i % 7}", "numero": i,
               "texte": " ".join(r.choice(vocab) for _ in range(r.randint(5, 40)))} for i in range(300)]
    idx = Index(lignes)
    assert not hasattr(idx, "docs") and len(idx) == 300
    docs = [collections.Counter(jetons(l["texte"])) for l in lignes]
    moyenne = sum(sum(d.values()) for d in docs) / len(docs)
    for question in ["impôt sur le bénéfice de la société", "taux de chômage à casablanca en 2025", "loyer facture"]:
        q = [t for t in set(jetons(question)) if t in idx.idf]
        naif = {}
        for i, d in enumerate(docs):
            s = sum(idx.idf[t] * d[t] * 2.4 / (d[t] + 1.4 * (0.25 + 0.75 * sum(d.values()) / moyenne)) for t in q if d[t])
            if s:
                naif[i] = s
        attendus = sorted(naif, key=lambda i: (-round(naif[i], 4), i))[:10]
        obtenus = idx.chercher(question, n=10)
        assert [o["id"] for o in obtenus] == attendus
        assert all(abs(o["score"] - round(naif[o["id"]], 3)) < 2e-3 for o in obtenus)
        assert all(0 < o["mots_trouves"] <= 1 for o in obtenus)
    assert idx.chercher("mot inconnu du vocabulaire") == []


def test_alerte_quand_le_95e_centile_d_une_page_depasse_3_s_sur_une_journee():
    from ia_aissa import chrono
    chrono.reinitialiser()
    maintenant = 1_800_000_000.0
    for i in range(20):                                   # page lente aujourd'hui : 5 ouvertures sur 20 à 6 s
        chrono.enregistrer("Lente", 6.0 if i % 4 == 0 else 1.0, maintenant - i * 600)
    for i in range(20):                                   # lente hier seulement (hors des 24 heures)
        chrono.enregistrer("Hier", 9.0, maintenant - 2 * 86_400 - i)
    for i in range(3):                                    # trop peu de mesures pour conclure
        chrono.enregistrer("Rare", 9.0, maintenant - i)
    for i in range(10):                                   # les réponses (réflexion d'IA AISSA) ne comptent pas
        chrono.enregistrer("Chat" + chrono.SUFFIXE_REPONSE, 12.0, maintenant - i)
    alertes = chrono.alertes(maintenant)
    assert len(alertes) == 1 and "« Lente »" in alertes[0] and "6.0 s" in alertes[0]
    t = chrono.tableau().set_index("Page")
    assert t.loc["Chat" + chrono.SUFFIXE_REPONSE, "Objectif"] == "✅ < 15 s"        # 12 s : sous les 15 s
    assert t.loc["Lente", "Objectif"] == "⚠️ < 3 s"
    for i in range(10):                                   # réponses lentes : leur propre alerte, à 15 s
        chrono.enregistrer("Lent" + chrono.SUFFIXE_REPONSE, 20.0 if i % 2 else 8.0, maintenant - i)
    reponses = [a for a in chrono.alertes(maintenant) if a.startswith("🐌")]
    assert len(reponses) == 1 and "« Lent »" in reponses[0] and "20.0 s" in reponses[0] and "< 15 s" in reponses[0]
    with chrono.Chrono("Page") as c:                      # un message envoyé : l'affichage est compté comme réponse
        chrono.marquer_reponse()
    assert "Page" + chrono.SUFFIXE_REPONSE in set(chrono.tableau()["Page"])
    chrono.reinitialiser()


def test_comparer_deux_scenarios_cote_a_cote(tmp_path, monkeypatch):
    """Garder un crédit comme scénario A, changer le capital : A et B côte à côte, écarts calculés, rapport exportable."""
    from streamlit.testing.v1 import AppTest
    from ia_aissa.scenarios import comparer, ecart, rapport_comparaison, valeur
    assert valeur("1 500 000 DH") == (1_500_000.0, "DH") and valeur("20,5 %") == (20.5, "%")
    assert ecart("1 000 DH", "1 250,50 DH") == "+250,50 DH" and ecart("20 %", "17,5 %") == "-2,50 point(s)"
    assert ecart("oui", "non") == "différent" and ecart("5 ans", "5 ans") == "="
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")

    def page():
        import streamlit as st
        from ia_aissa.espace_simulations import afficher
        from ia_aissa.partage import memoire
        afficher("Crédit (échéancier)", memoire())

    at = AppTest.from_function(page, default_timeout=300).run()
    garder = next(b for b in at.button if b.key == "garder_A_Crédit (échéancier)")
    garder.click().run()
    assert at.session_state["scenario_A_Crédit (échéancier)"] is not None
    assert any("Changez vos chiffres" in c.value for c in at.caption)
    at.number_input(key="cr_cap").set_value(300_000.0).run()
    assert not at.exception
    assert any("Scénario A ou scénario B" in m.value for m in at.markdown)
    t = at.dataframe[-1].value
    capital = t[t["Rubrique"].str.contains("Capital", case=False)].iloc[0]
    assert capital["Écart (B − A)"] == "+100 000 DH"
    # verdict : emprunter moins coûte moins cher au total → A (200 000 DH) plus avantageux que B (300 000 DH)
    assert any("Le scénario A est le plus avantageux selon le total remboursé" in m.value for m in at.success), [
        m.value for m in at.success]
    a = at.session_state["scenario_A_Crédit (échéancier)"]
    from ia_aissa.espace_simulations import construire  # noqa: F401 (le rapport B vient de la même simulation)
    rc = rapport_comparaison("Crédit (échéancier)", a, {**a, "numero": "B", "entrees": {**a["entrees"],
                                                                                         "Capital": "300 000 DH"}})
    assert rc["tableau"] is not None and "Scénario A (rapport)" in rc["entrees"]
    assert list(comparer(a, a)["Écart (B − A)"].unique()) in (["="], ["=", ""], ["", "="], [""])
    from ia_aissa.scenarios import verdict
    sc = lambda r: {"resultats": r}
    assert verdict("Investissement (VAN, TRI)", sc({"VAN": "120 000 DH"}), sc({"VAN": "150 000 DH"})).startswith(
        "🏆 Le scénario B est le plus avantageux selon la valeur actuelle nette (VAN) : 150 000 DH contre 120 000 DH")
    v = verdict("IS (impôt sur les sociétés)", sc({"IS dû": "80 000 DH"}), sc({"IS dû": "95 000 DH"}))
    assert "scénario A" in v and "+15 000 DH" in v and "le plus bas possible" in v
    assert verdict("IR (impôt sur le revenu)", sc({"IR annuel": "10 000 DH"}), sc({"IR annuel": "10 000 DH"})).startswith(
        "⚖️ Égalité")
    assert verdict("Acheter ou louer", sc({}), sc({})) is None                    # pas de critère unique
    assert verdict("IS (impôt sur les sociétés)", sc({"IS dû": "80 000 DH"}), sc({"IS dû": "—"})) is None
    assert "Le plus avantageux" in rapport_comparaison("Investissement (VAN, TRI)", {**a, "resultats": {"VAN": "1 DH"}},
                                                       {**a, "numero": "B", "resultats": {"VAN": "2 DH"}})["resultats"]


def test_voix_reponse_mixte_phrase_par_phrase(monkeypatch):
    """Une réponse mixte est lue phrase par phrase, chacune avec la voix de sa langue ; voix manquante : repli."""
    from ia_aissa.langues import segments_par_langue
    import ia_aissa.interface as I
    assert segments_par_langue("مسا الخير، كيف داز نهارك؟ — Bonsoir ! Je suis IA AISSA.", "Français") == [
        ("Darija", "مسا الخير، كيف داز نهارك؟"), ("Français", "Bonsoir ! Je suis IA AISSA.")]
    assert [l for l, _ in segments_par_langue("La TVA est de 20 %. The standard VAT rate in Morocco is 20 "
                                              "percent. El impuesto sobre la renta es progresivo.", "Français")] == [
        "Français", "English", "Español"]
    assert segments_par_langue("Bonjour, voici le calcul : IR annuel 12 000 DH.", "Français") == [
        ("Français", "Bonjour, voici le calcul : IR annuel 12 000 DH.")]
    assert len(segments_par_langue(" ".join(["Hello there my friend." if i % 2 else "Bonjour à toi mon ami."
                                             for i in range(20)]), "Français")) <= 6
    dites = []
    monkeypatch.setattr(I, "synthetiser", lambda t, l: dites.append((l, t)) or f"<{l}>".encode())
    monkeypatch.setattr(I, "_PANNE_VOIX", {"echecs": 0, "jusqu_a": 0.0})
    I._VOIX_GARDEES.clear()
    audio = I._dire_mixte("La TVA est de 20 %. The standard VAT rate in Morocco is 20 percent.", "Français")
    from ia_aissa.parole import SILENCE_MP3, pause_apres, silence
    assert audio == b"<Fran\xc3\xa7ais>" + silence(20) + b"<English>" and {l for l, _ in dites} == {"Français",
                                                                                                    "English"}
    # pause selon la ponctuation : ~0,48 s après un point, ~0,24 s après une virgule, ~0,36 s sinon
    assert len(pause_apres("Fin.")) == 20 * 144 and len(pause_apres("Bon,")) == 10 * 144
    assert pause_apres("مرحبا؟") == silence(20) and pause_apres("sans ponctuation") == silence(15) == SILENCE_MP3
    # silence : ~0,3 s de trames MP3 au format des voix edge-tts (24 kHz, mono), sans en-tête ID3
    assert SILENCE_MP3[:2] == b"\xff\xf3" and SILENCE_MP3[2] >> 4 == 6 and 1_500 < len(SILENCE_MP3) < 3_000
    dites.clear()
    I._VOIX_GARDEES.clear()
    monkeypatch.setattr(I, "synthetiser", lambda t, l: None if l == "English" else dites.append((l, t)) or b"<fr>")
    audio = I._dire_mixte("La TVA est de 20 %. The standard VAT rate in Morocco is 20 percent.", "Français")
    assert audio == b"<fr>"                                        # une voix manque : lecture habituelle en français
    I._VOIX_GARDEES.clear()


def test_le_chat_oriente_vers_la_bonne_simulation():
    """Une situation de la vie courante → la bonne simulation (et un bouton pour l'ouvrir) ; les calculs, les fiches
    et les questions de droit ne sont pas détournés."""
    from ia_aissa.banc import QUESTIONS_SIMULATIONS
    from ia_aissa.espace_simulations import CATEGORIES
    from ia_aissa.orientation_simulations import PISTES, orienter
    from ia_aissa.pensee import penser
    toutes = {n for noms in CATEGORIES.values() for n in noms}
    assert all(nom in toutes for _, nom, _ in PISTES)                       # chaque piste mène à une vraie simulation
    for question, attendu in QUESTIONS_SIMULATIONS:
        assert f"**« {attendu} »**" in penser(question, None)[0], question
    assert orienter("wach ndir sarl wla auto-entrepreneur")[0] == "Choisir son statut (comparaison)"
    assert "Code du travail" in penser("mon patron veut me licencier", None)[0]      # question de droit : la loi
    assert "TVA 200 DH" in penser("TVA sur 1000 dh", None)[0]                      # un calcul reste un calcul
    assert "La TVA au Maroc" in penser("parle de la TVA", None)[0]                # une fiche reste une fiche


def test_repas_du_jour_lendemain_article_lie(tmp_path):
    """L'article ne suffit pas : le lendemain, un article lié (liens internes de la page, choisis d'après la
    question) avant de passer à une autre lacune ; une fois les liens épuisés, les autres lacunes passent avant."""
    import datetime
    from ia_aissa import nourrir
    from ia_aissa.bibliotheque import ErreurBroutage
    from ia_aissa.broutage import liens_wikipedia
    from ia_aissa.memoire import Memoire
    html = ('<div id="mw-content-text"><a href="/wiki/Volcan">v</a><a href="/wiki/Fichier:X.jpg">f</a>'
            '<a href="/wiki/Plaque_tectonique">p</a><a href="/wiki/Volcan#Types">v2</a>'
            '<a href="./S%C3%A9isme">s</a><a href="./Aide:Accueil">a</a>'
            '<a href="https://fr.wikipedia.org/wiki/Faille">f</a></div>')
    assert liens_wikipedia(html, "Terre") == ["Volcan", "Plaque tectonique", "Séisme", "Faille"]
    assert nourrir.liens_utiles("Comment se forme un séisme ?", ["Volcan", "Plaque tectonique", "Séisme"])[0] == "Séisme"

    class FauxBrouteur:
        def __init__(self):
            self.demandes = []

        def wikipedia_et_liens(self, titre):
            self.demandes.append(titre)
            if titre != "Richter":
                raise ErreurBroutage("absent")
            return ("Wikipédia — Richter", "Charles Richter est né en Ohio en 1900 et a grandi à Los Angeles avec sa famille. " * 20,
                    ["Californie", "Volcan", "Magnitude d'un séisme", "Géologie"])

        def wikipedia(self, titre):
            self.demandes.append(titre)
            if titre == "Magnitude d'un séisme":
                return ("Wikipédia — Magnitude d'un séisme",
                        "La magnitude d'un séisme se mesure avec l'échelle de Richter, qui mesure l'énergie libérée. " * 20)
            raise ErreurBroutage("absent")

    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    mem.ajouter_lacune("seisme magnitude echelle Richter mesure", "physique", 0.2)
    b = FauxBrouteur()
    jour = datetime.date(2026, 11, 11)
    premier = nourrir.nourrir_du_jour(mem, None, None, b, jour)
    assert premier["source"] == "Wikipédia — Richter" and not premier["resolue"]
    assert premier["raison"] == "pas encore la réponse ; demain, l'article lié « Magnitude d'un séisme »"
    assert premier["chemin"][-1] == "article « Richter » : lu, la relecture ne retrouve pas la réponse"
    suite = json_suite = __import__("json").loads(mem.reglage(f"{nourrir.PREFIXE_SUITE}{mem.lacunes_ouvertes()[0]['id']}"))
    assert json_suite["liens"][0] == "Magnitude d'un séisme" and suite["depuis"] == "Richter"
    lendemain = nourrir.nourrir_du_jour(mem, None, None, b, jour + datetime.timedelta(days=1))
    assert lendemain["source"] == "Wikipédia — Magnitude d'un séisme" and lendemain["resolue"]
    assert "lié depuis" in lendemain["article_lie"] and not mem.lacunes_ouvertes()
    assert lendemain["chemin"] == ["article « Richter » (lu, sans la réponse)",
                                   "article lié « Magnitude d'un séisme » : réponse retrouvée ✅"]
    assert lendemain["raison"] is None


def test_repas_du_jour_essaie_une_autre_source_ouverte(tmp_path):
    """Séance du 23/12/2026 : l'article de Wikipédia n'a pas la réponse ni de lien utile ; le lendemain, une autre
    source ouverte, une seule fois : data.gov.ma pour un chiffre marocain, sinon Wikipédia en anglais (arXiv ferme sa
    recherche aux robots)."""
    import datetime
    import json
    from ia_aissa import nourrir
    from ia_aissa.bibliotheque import ErreurBroutage
    from ia_aissa.memoire import Memoire
    assert nourrir.autre_source("taux de chômage au Maroc en 2024")[0] == "data.gov.ma"
    assert nourrir.autre_source("combien d'habitants au Maroc")[0] == "data.gov.ma"
    assert nourrir.autre_source("comment se forme un séisme sous la mer")[0] == "Wikipédia en anglais"

    class FauxBrouteur:
        def __init__(self):
            self.anglais = []

        def wikipedia_et_liens(self, titre):
            if titre != "Séisme":
                raise ErreurBroutage("absent")
            return "Wikipédia — Séisme", "Un séisme est une secousse du sol ressentie par les habitants. " * 20, []

        def wikipedia_anglais(self, sujet):
            self.anglais.append(sujet)
            if sujet != "Séisme":
                raise ErreurBroutage("absent")
            return ("Wikipédia en anglais — Earthquake",
                    "Un séisme sous la mer se forme par la rupture d'une faille de subduction entre deux plaques. " * 10)

    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    mem.ajouter_lacune("Séisme sous la mer : rupture de faille et subduction", "physique", 0.2)
    b, jour = FauxBrouteur(), datetime.date(2026, 12, 23)
    premier = nourrir.nourrir_du_jour(mem, None, None, b, jour)
    assert premier["source"] == "Wikipédia — Séisme" and not premier["resolue"]
    assert premier["raison"].endswith("demain, Wikipédia en anglais")
    lendemain = nourrir.nourrir_du_jour(mem, None, None, b, jour + datetime.timedelta(days=1))
    assert lendemain["autre_source"] == "Wikipédia en anglais" and lendemain["source"].endswith("Earthquake")
    assert lendemain["resolue"] and not mem.lacunes_ouvertes() and "Séisme" in b.anglais
    assert lendemain["chemin"][0] == "article « Séisme » (lu, sans la réponse)"
    # un chiffre marocain, mais ce brouteur ne sait pas lire data.gov.ma : marqué essayé, jamais redemandé
    mem.ajouter_lacune("taux de chômage au Maroc en 2025", "economie", 0.2)
    id_ = mem.lacunes_ouvertes()[0]["id"]
    mem.definir_reglage(f"{nourrir.PREFIXE_SUITE}{id_}", json.dumps({"depuis": "Chômage", "liens": [],
                                                                    "essayes": [], "epuise": True}))
    troisieme = nourrir.nourrir_du_jour(mem, None, None, b, jour + datetime.timedelta(days=2))
    assert "autre_source" not in troisieme
    assert json.loads(mem.reglage(f"{nourrir.PREFIXE_SUITE}{id_}"))["autre_source"] == "data.gov.ma"


def test_voix_fabriquee_apres_l_affichage(tmp_path, monkeypatch):
    """En ligne, la page n'attend jamais la voix : elle est fabriquée en arrière-plan et lue à la relance suivante."""
    import time
    from streamlit.testing.v1 import AppTest
    import ia_aissa.interface as I
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")
    monkeypatch.setattr(I, "SYNCHRONE", False)                                    # comme en ligne
    monkeypatch.setattr(I, "_PANNE_VOIX", {"echecs": 0, "jusqu_a": 0.0})
    I._VOIX_GARDEES.clear()

    def lente(texte, langue):
        time.sleep(2)
        return b"ID3-voix"
    monkeypatch.setattr(I, "synthetiser", lente)
    at = AppTest.from_file(str(RACINE / "controle_gestion_ia.py"), default_timeout=300).run()
    debut = time.time()
    at.chat_input[0].set_value("TVA sur 1000 dh").run()
    parole = at.session_state["parole"]
    assert parole.get("voix_jeton") and parole["audio"] is None and parole["nouveau"] is False   # pas encore lue
    jeton = parole["voix_jeton"]
    assert any(c.value == "🔊 La voix arrive…" for c in at.caption)                # l'indicateur sous l'alien
    assert I.indicateur_voix(1.5) == "🔊 La voix arrive…"
    assert I.indicateur_voix(5) == f"🔊 La voix arrive… (5 s ; au plus {I.ATTENTE_MAX_VOIX_S - 5} s encore)"
    while not I._VOIX_EN_COURS[jeton]["fini"] and time.time() - debut < 20:
        time.sleep(0.2)
    assert I._VOIX_EN_COURS[jeton]["audio"] == b"ID3-voix"
    at.run()                                                                       # la relance qui lit la voix
    assert not at.exception
    assert "voix_jeton" not in at.session_state["parole"] and jeton not in I._VOIX_EN_COURS
    assert not any("La voix arrive" in c.value for c in at.caption)               # lue : l'indicateur disparaît
    I._VOIX_GARDEES.clear()


def test_bouton_ne_pas_attendre_la_voix(tmp_path, monkeypatch):
    """Séance du 23/12/2026 : à côté de « 🔊 La voix arrive… », le bouton « ⏹ Ne pas attendre » fait lire la réponse
    tout de suite par la voix du navigateur ; la voix neuronale, finie plus tard, n'est plus lue pour cette réponse."""
    import time
    from streamlit.testing.v1 import AppTest
    import ia_aissa.interface as I
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")
    monkeypatch.setattr(I, "SYNCHRONE", False)
    monkeypatch.setattr(I, "_PANNE_VOIX", {"echecs": 0, "jusqu_a": 0.0})
    I._VOIX_GARDEES.clear()

    def lente(texte, langue):
        if "TVA" in texte:             # la réponse : jamais finie pendant la relance, même sur une machine chargée
            time.sleep(8)              # (le salut d'accueil, lui, ne doit pas échouer : deux échecs = « panne »)
        return b"ID3-voix"
    monkeypatch.setattr(I, "synthetiser", lente)
    at = AppTest.from_file(str(RACINE / "controle_gestion_ia.py"), default_timeout=300).run()
    at.chat_input[0].set_value("TVA sur 1000 dh").run()
    jeton = at.session_state["parole"]["voix_jeton"]
    bouton = [b for b in at.button if b.label == "⏹ Ne pas attendre"]
    assert len(bouton) == 1
    bouton[0].click().run()
    assert not at.exception
    parole = at.session_state["parole"]
    assert "voix_jeton" not in parole and parole["audio"] is None and jeton not in I._VOIX_EN_COURS
    assert not any(b.label == "⏹ Ne pas attendre" for b in at.button)
    assert not any("La voix arrive" in c.value for c in at.caption)
    I._VOIX_GARDEES.clear()


def test_donnees_maroc_dernier_chiffre_publie_en_premier(tmp_path):
    """Une série qui commence en 2012 (ACAPS) : la réponse annonce d'abord le dernier chiffre publié."""
    import openpyxl
    from ia_aissa import donnees_maroc as D
    assert D.date_de("2025") == (2025, 0) and D.date_de("T4-2025") == (2025, 4) and D.date_de("Région") is None
    chemin = tmp_path / "acaps.xlsx"
    w = openpyxl.Workbook()
    f = w.active
    f.append(["Cotisations des régimes de retraite (millions de DH)"])
    f.append(["Régime", *range(2012, 2024)])
    f.append(["Régimes complémentaires", *[5000.0 + 100 * i for i in range(12)]])
    w.save(chemin)
    phrase = D.tableau_en_phrases(chemin, "ACAPS", "Cotisations")[0]
    assert "Régimes complémentaires : dernier chiffre publié : 6 100 (2023) ; avant : 6 000 (2022)" in phrase
    assert "(2012)" not in phrase                                          # les 6 plus récentes seulement
    trimestres = tmp_path / "t.xlsx"
    w = openpyxl.Workbook()
    f = w.active
    f.append(["Taux de chômage trimestriel"])
    f.append(["Milieu", "Sexe", "T1-2025", "T4-2024", "T4-2025"])
    f.append(["Ensemble", "Total", 13.3, 12.8, 12.9])
    w.save(trimestres)
    assert "dernier chiffre publié : 12,9 (T4-2025) ; avant : 13,3 (T1-2025) ; 12,8 (T4-2024)" in \
        D.tableau_en_phrases(trimestres, "HCP", "Chômage")[0]


def test_donnees_maroc_ligne_d_ensemble_au_dela_de_la_limite_et_avertissement(tmp_path):
    """La ligne « Total » d'un long tableau est gardée même au-delà de la limite ; un chiffre d'une seule province
    que la question ne nomme pas est signalé comme tel."""
    import openpyxl
    from ia_aissa import donnees_maroc as D
    from ia_aissa.lecture import avertissement_partiel, repondre_par_lecture
    from ia_aissa.memoire import Memoire
    chemin = tmp_path / "long.xlsx"
    w = openpyxl.Workbook()
    f = w.active
    f.append(["Taux d'activité par province (%)"])
    f.append(["Milieu", "Province", 2025, 2024])
    for i in range(300):
        f.append(["National", f"Province {i}", 40.0 + i % 10, 41.0])
    f.append(["Ensemble", "Total", 43.5, 44.0])
    w.save(chemin)
    phrases = D.tableau_en_phrases(chemin, "HCP", "Activité", max_lignes=50)
    assert len(phrases) == 51 and "Ensemble, Total : dernier chiffre publié : 43,5 (2025)" in phrases[-1]
    assert "Taza" in avertissement_partiel("HCP — T — National, Taza : 9 (2025).", "taux de chômage")
    assert avertissement_partiel("HCP — T — National, Taza : 9 (2025).", "taux de chômage à Taza") == ""
    assert avertissement_partiel("HCP — T — Ensemble, Total : 9 (2025).", "taux de chômage") == ""
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    mem.garder_passages("IA AISSA", "HCP — Chômage par province", [
        "HCP — Taux de chômage par province — National, Taza : dernier chiffre publié : 9 (2025).",
        "HCP — Taux de chômage par province — National, Fès : dernier chiffre publié : 15 (2025)."])
    reponse = repondre_par_lecture("taux de chômage par province", mem)["reponse"]
    assert "attention : ce chiffre ne concerne que" in reponse


def test_donnees_maroc_comparer_deux_annees(tmp_path):
    """« chômage 2024 contre 2025 » : l'écart calculé sur la ligne trouvée (points pour un taux) ; année absente : dit."""
    from ia_aissa.lecture import comparaison_annees, repondre_par_lecture
    from ia_aissa.memoire import Memoire
    ligne = ("HCP — Taux de chômage (POURCENTAGE) — Ensemble, Total : dernier chiffre publié : 12,9 (2025) ; "
             "avant : 13,3 (2024) ; 13 (2023).")
    assert comparaison_annees(ligne, "chômage 2024 contre 2025") == " → **de 2024 à 2025 : -0,4 point(s)**"
    assert "pas de valeur pour 2019" in comparaison_annees(ligne, "chômage 2019 et 2025")
    assert comparaison_annees(ligne, "chômage en 2025") == ""
    assert comparaison_annees("CNSS — Masse salariale — Total : dernier chiffre publié : 1 200 000 (2023) ; "
                              "avant : 1 000 000 (2022).", "masse salariale 2022 vs 2023") == \
        " → **de 2022 à 2023 : +200 000 (+20 %)**"
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    mem.garder_passages("IA AISSA", "HCP — Chômage", [ligne])
    assert "-0,4 point(s)" in repondre_par_lecture("taux de chômage total 2024 contre 2025", mem)["reponse"]


def test_donnees_maroc_evolution_sur_un_an(tmp_path):
    """Sans année demandée : l'évolution par rapport à l'année d'avant (même trimestre pour une série trimestrielle)."""
    from ia_aissa.lecture import evolution_sur_un_an, repondre_par_lecture
    from ia_aissa.memoire import Memoire
    ligne = ("HCP — Taux de chômage (POURCENTAGE) — Ensemble, Total : dernier chiffre publié : 12,9 (2025) ; "
             "avant : 13,3 (2024) ; 13 (2023).")
    assert evolution_sur_un_an(ligne, "taux de chômage") == " → **-0,4 point(s) par rapport à 2024**"
    assert evolution_sur_un_an(ligne, "taux de chômage en 2025") != ""
    assert evolution_sur_un_an(ligne, "taux de chômage en 2023") == ""             # une autre année demandée
    assert evolution_sur_un_an("HCP — Taux de chômage (%) — Total : dernier chiffre publié : 12,9 (T4-2025) ; "
                               "avant : 13,3 (T1-2025) ; 12,8 (T4-2024).", "chômage") == \
        " → **+0,1 point(s) par rapport à T4-2024**"
    assert evolution_sur_un_an("CNSS — Masse salariale — Total : dernier chiffre publié : 1 200 000 (2023) ; "
                               "avant : 1 000 000 (2022).", "masse salariale") == " → **+200 000 (+20 %) par rapport à 2022**"
    assert evolution_sur_un_an("HCP — X — Total : dernier chiffre publié : 5 (2023) ; avant : 4 (2021).", "x") == ""
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    mem.garder_passages("IA AISSA", "HCP — Chômage", [ligne])
    reponse = repondre_par_lecture("taux de chômage total", mem)["reponse"]
    assert "-0,4 point(s) par rapport à 2024" in reponse
    assert "par rapport à" not in repondre_par_lecture("taux de chômage total 2024 contre 2025", mem)["reponse"]


def test_donnees_maroc_question_nationale_prefere_le_tableau_d_ensemble(tmp_path):
    """Sans région nommée : le tableau qui a une ligne « Ensemble, Total » répond, pas le tableau par province ;
    avec une région nommée, sa ligne passe en tête."""
    from ia_aissa.lecture import repondre_par_lecture
    from ia_aissa.memoire import Memoire
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    mem.garder_passages("IA AISSA", "HCP — Taux de chômage par province", [
        "HCP — Taux de chômage par province — National, Taza : dernier chiffre publié : 9 (2025).",
        "HCP — Taux de chômage par province — National, Fès : dernier chiffre publié : 15 (2025)."])
    mem.garder_passages("IA AISSA", "HCP — Taux de chômage selon le sexe", [
        "HCP — Taux de chômage selon le sexe — Ensemble, Total : dernier chiffre publié : 12,9 (2025).",
        "HCP — Taux de chômage selon le sexe — Femmes, Total : dernier chiffre publié : 19,4 (2025)."])
    national = repondre_par_lecture("taux de chômage", mem)["reponse"]
    assert "Ensemble, Total : dernier chiffre publié : 12,9" in national and "province" not in national
    fes = repondre_par_lecture("taux de chômage à Fès", mem)["reponse"]
    assert fes.index("Fès : dernier chiffre publié : 15") < fes.index("Ensemble, Total")


def test_donnees_maroc_comparer_deux_regions_la_meme_annee(tmp_path):
    """« chômage Casablanca contre Fès en 2025 » : deux lignes du même tableau comparées la même année."""
    from ia_aissa.lecture import repondre_par_lecture
    from ia_aissa.memoire import Memoire
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    mem.garder_passages("IA AISSA", "HCP — Taux de chômage par région", [
        "HCP — Taux de chômage (%) — National, Casablanca : dernier chiffre publié : 17,7 (2025) ; avant : 18,1 (2024).",
        "HCP — Taux de chômage (%) — Ensemble, Total : dernier chiffre publié : 12,9 (2025) ; avant : 13,3 (2024).",
        "HCP — Taux de chômage (%) — National, Fès : dernier chiffre publié : 15 (2025) ; avant : 15,5 (2024)."])
    r = repondre_par_lecture("chômage Casablanca contre Fès en 2025", mem)["reponse"]
    assert r.startswith("**HCP — Taux de chômage par région** : Casablanca 17,7 contre Fès 15 (2025) → "
                        "**Casablanca : +2,7 point(s) par rapport à Fès**")
    assert "Fès 15,5 contre Casablanca 18,1 (2024)" in repondre_par_lecture("taux de chômage Fès ou Casablanca en 2024",
                                                                             mem)["reponse"]
    assert "contre" not in repondre_par_lecture("chômage Casablanca contre Fès en 2019", mem)["reponse"]   # année absente
    assert "contre" not in repondre_par_lecture("taux de chômage à Casablanca", mem)["reponse"]          # une seule région
    # séance du 25/12/2026 : une région face à la ligne « Ensemble, Total » du même tableau
    r = repondre_par_lecture("chômage à Casablanca par rapport à la moyenne nationale", mem)["reponse"]
    assert r.startswith("**HCP — Taux de chômage par région** : Casablanca 17,7 contre l'ensemble du pays 12,9 (2025) → "
                        "**Casablanca : +4,8 point(s) par rapport à l'ensemble du pays**")
    assert "Fès 15,5 contre l'ensemble du pays 13,3 (2024)" in \
        repondre_par_lecture("taux de chômage à Fès comparé au niveau national en 2024", mem)["reponse"]
    assert "Casablanca 17,7 contre Fès 15" in repondre_par_lecture("chômage Casablanca contre Fès en 2025", mem)["reponse"]


def test_taches_de_fond_repoussees_apres_le_demarrage(monkeypatch):
    """Au démarrage du serveur, ni travailleur autonome ni repas du jour : la première page passe d'abord."""
    from ia_aissa import chrono, partage
    monkeypatch.delenv("IA_AISSA_TESTS", raising=False)
    monkeypatch.setattr(chrono, "age_du_processus", lambda: 12.0)              # serveur démarré il y a 12 s
    appels = []
    monkeypatch.setattr("ia_aissa.nourrir.nourrir_en_arriere_plan", lambda *a, **k: appels.append("repas") or True)
    monkeypatch.setattr("ia_aissa.broutage.demarrer", lambda *a, **k: appels.append("broutage") or {})
    assert partage.serveur_tout_juste_demarre()
    assert partage.repas_du_jour() is False
    partage.broutage_autonome()
    assert appels == []
    monkeypatch.setattr(chrono, "age_du_processus", lambda: partage.DELAI_TACHES_S + 1.0)
    assert not partage.serveur_tout_juste_demarre()
    monkeypatch.setattr(chrono, "age_du_processus", lambda: None)            # âge inconnu : pas de délai
    assert not partage.serveur_tout_juste_demarre()


def test_index_sans_textes_en_memoire_memes_resultats(tmp_path):
    """Les textes ne restent pas dans l'index : relus dans la base pour les meilleurs résultats, mêmes réponses."""
    from ia_aissa import lecture
    from ia_aissa.memoire import Memoire
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    mem.garder_passages("IA AISSA", "Livre", ["La capitale du Japon est Tokyo, grande ville d'Asie.",
                                               "Le Maroc a pour capitale Rabat, au bord de l'Atlantique.",
                                               "La Koutoubia de Marrakech a été construite par les Almohades."])
    lecture._INDEX.clear()
    idx = lecture.index(mem)
    assert idx.lecteur is not None and idx._textes == []                       # rien en mémoire
    r = idx.chercher("capitale du Maroc", n=2)
    assert "Rabat" in r[0]["texte"] and r[0]["mots_trouves"] > 0
    assert "Rabat" in lecture.repondre_par_lecture("quelle est la capitale du Maroc", mem)["reponse"]
    assert lecture.examen_lecture(mem, n=3)["questions"] >= 0
    lecture._INDEX.clear()


def test_index_garde_sur_disque_relu_apres_redemarrage(tmp_path, monkeypatch):
    """Base persistante : l'index est enregistré dans le dossier temporaire, relu après un redémarrage (sans rien
    recompter), puis rattrapé des passages ajoutés ou supprimés entre-temps ; mêmes résultats qu'un index refait."""
    import tempfile
    from ia_aissa import lecture
    from ia_aissa.memoire import Memoire
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setattr(lecture, "_sauver_en_fond", lambda idx, chemin, cle: idx.sauver(chemin, cle))
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    mem.persistante = True
    for i in range(30):
        mem.garder_passages("IA AISSA", f"Livre {i}", [f"Chapitre {i} : la ville numéro {i} et son souk."])
    mem.garder_passages("IA AISSA", "Maroc", ["Le Maroc a pour capitale Rabat, au bord de l'Atlantique."])
    lecture._INDEX.clear()
    lecture.DEMARRAGE_INDEX.clear()
    lecture.index(mem)
    chemin, cle = lecture.fichier_index(mem, None)
    assert chemin.startswith(str(tmp_path)) and "sqlite" not in chemin and Path(chemin).exists()
    # séance du 30/12/2026 : « Santé du serveur » dit comment l'index a été obtenu au démarrage
    ligne = lecture.ligne_index_au_demarrage()
    assert ligne.startswith("Index de lecture au démarrage : rebâti (aucun fichier valable sur le disque) en ")
    assert "(31 passages, fichier de " in ligne and ligne.endswith(" Mo).")
    lecture.index(mem)
    assert lecture.ligne_index_au_demarrage() == ligne                         # noté une seule fois par démarrage
    lecture._INDEX.clear()                                                     # redémarrage du serveur
    lecture.DEMARRAGE_INDEX.clear()
    mem.garder_passages("IA AISSA", "Koutoubia", ["La Koutoubia de Marrakech a été construite par les Almohades."])
    mem.garder_passages("IA AISSA", "Livre 3", ["Chapitre relu sur les tanneries de Fès."])
    idx = lecture.index(mem)
    assert idx.sauve_a == 31 and len(idx) == 32 and len(idx.morts) == 1        # relu (31) puis rattrapé, pas rebâti
    assert lecture.ligne_index_au_demarrage().startswith("Index de lecture au démarrage : relu du disque en ")
    assert lecture.ligne_index_au_demarrage({}) is None
    assert lecture.ligne_index_au_demarrage({"mode": "rebati", "duree_s": 2.5, "passages": 12000, "chemin": None}) == \
        "Index de lecture au démarrage : rebâti (aucun fichier valable sur le disque) en 2,5 s (12 000 passages, sans " \
        "fichier (pas de base persistante))."
    neuf = lecture.Index(mem.iter_passages(), lecteur=mem.textes_passages)
    for q in ["capitale du Maroc", "Koutoubia Almohades", "tanneries Fès", "souk numéro 7"]:
        assert [r["id"] for r in idx.chercher(q, n=5)] == [r["id"] for r in neuf.chercher(q, n=5)]
    assert lecture.Index.charger(chemin, "autre clé", lecteur=mem.textes_passages) is None
    Path(chemin).write_bytes(b"abime")
    assert lecture.Index.charger(chemin, cle, lecteur=mem.textes_passages) is None
    mem.persistante = False                                                    # base locale : rien sur disque
    assert lecture.fichier_index(mem, None) == (None, "")
    lecture._INDEX.clear()


def test_index_enrichi_des_nouveaux_passages_sans_tout_relire(tmp_path):
    """L'index est bâti une fois puis enrichi : mêmes résultats qu'un index refait, passages supprimés masqués,
    document relu (même nombre de passages) pris en compte, reconstruction au-delà de 20 % de passages supprimés."""
    from ia_aissa import lecture
    from ia_aissa.memoire import Memoire
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    mem.garder_passages("IA AISSA", "Japon", ["La capitale du Japon est Tokyo, grande ville d'Asie."])
    mem.garder_passages("IA AISSA", "Maroc", ["Le Maroc a pour capitale Rabat, au bord de l'Atlantique."])
    for i in range(20):
        mem.garder_passages("IA AISSA", f"Remplissage {i}", [f"Texte sans rapport numéro {i} sur la cuisine."])
    lecture._INDEX.clear()
    idx = lecture.index(mem)
    assert len(idx) == 22
    mem.garder_passages("IA AISSA", "Koutoubia", ["La Koutoubia de Marrakech a été construite par les Almohades."])
    assert lecture.index(mem) is idx and len(idx) == 23                       # enrichi, pas refait
    assert "Almohades" in idx.chercher("qui a construit la Koutoubia", n=1)[0]["texte"]
    neuf = lecture.Index(mem.iter_passages(), lecteur=mem.textes_passages)
    for q in ["capitale du Maroc", "Koutoubia Almohades", "cuisine numéro 3"]:
        assert [r["id"] for r in idx.chercher(q, n=5)] == [r["id"] for r in neuf.chercher(q, n=5)]
    mem.garder_passages("IA AISSA", "Maroc", ["Rabat est la capitale administrative du Royaume du Maroc."])
    assert lecture.index(mem) is idx and len(idx) == 23                       # relu : l'ancien passage est masqué
    r = idx.chercher("capitale du Maroc", n=3)
    assert "administrative" in r[0]["texte"] and all(x["texte"] for x in r)
    for i in range(6):                                                         # 6 documents relus sur 23 : > 20 %
        mem.garder_passages("IA AISSA", f"Remplissage {i}", [f"Nouveau texte {i} sur la cuisine marocaine."])
    assert lecture.index(mem) is not idx and len(lecture.index(mem)) == 23 and not lecture.index(mem).morts
    lecture._INDEX.clear()


def test_bulle_de_l_alien_sans_markdown_brut():
    """La bulle met en gras et en italique au lieu d'afficher « **…** » ; la voix ne lit pas les étoiles."""
    from ia_aissa.avatar import avatar, markdown_en_html, sans_markdown
    assert markdown_en_html("Les **Almohades** — _Histoire_") == "Les <b>Almohades</b> — <i>Histoire</i>"
    assert markdown_en_html("*confiance* et ***très***") == "<i>confiance</i> et <b><i>très</i></b>"
    assert markdown_en_html("<script>**x**</script>") == "&lt;script&gt;<b>x</b>&lt;/script&gt;"   # rien ne passe
    assert markdown_en_html("taux_is et 2 * 3 = 6") == "taux_is et 2 * 3 = 6"
    assert markdown_en_html("### Voir [la DGI](https://www.tax.gov.ma)") == "Voir la DGI"
    assert markdown_en_html("**Almohades") == "Almohades"                                      # gras coupé
    assert sans_markdown("Les **Almohades** (1121-1269), *confiance* 99 %") == "Les Almohades (1121-1269), confiance 99 %"
    page = avatar("La Koutoubia a été construite par les **Almohades** — _Histoire_", en_3d=False)
    assert "<b>Almohades</b>" in page and "<i>Histoire</i>" in page and "**Almohades**" not in page


def test_bulle_coupee_a_la_fin_d_une_phrase_et_suite_proposee():
    """La bulle de l'alien s'arrête à une fin de phrase (jamais au milieu d'un mot) ; la suite est rendue à part."""
    from ia_aissa.avatar import LIMITE_BULLE, extrait_bulle
    assert extrait_bulle("Salam ! Labas ?") == ("Salam ! Labas ?", "")
    phrases = ["Le taux normal de TVA au Maroc est de 20 %."] * 8 + ["Le taux réduit de 10 % vise la restauration."] * 4
    texte = " ".join(phrases)
    debut, suite = extrait_bulle(texte)
    assert len(debut) <= LIMITE_BULLE and debut.endswith("restauration.") and suite.startswith("Le taux")
    assert f"{debut} {suite}" == texte                                          # rien de perdu ni de répété
    debut, _ = extrait_bulle("Une liste :\n" + "\n".join(f"- ligne {i} du calendrier fiscal" for i in range(30)))
    assert debut.endswith("calendrier fiscal") and "\n- ligne" in debut          # coupée en fin de ligne
    debut, suite = extrait_bulle("anticonstitutionnellement " * 40)              # aucune phrase : fin d'un mot
    assert debut.endswith("anticonstitutionnellement …") and suite.startswith("anticonstitutionnellement")
    debut, suite = extrait_bulle("Voir l'article **99 du CGI**. " * 20)
    assert debut.endswith("**.") and debut.count("**") % 2 == 0                 # le gras n'est pas coupé en deux


def test_barre_de_saisie_lisible_contraste_au_moins_4_5():
    """Texte saisi, invite longue et invite courte du téléphone : contraste ≥ 4,5:1 sur le champ blanc et sur le fond
    de la page. Le thème clair est imposé (.streamlit/config.toml) et le champ garde ses couleurs (!important) : le
    mode sombre du téléphone ne les change pas (vérifié dans Chromium, 390 px, le 10/12/2026)."""
    import re as _re
    from ia_aissa.interface import STYLE, contraste
    assert round(contraste("#94a3b8", "#ffffff"), 2) == 2.56 and round(contraste("#000000", "#ffffff")) == 21
    texte = _re.search(r'stChatInputTextArea"\] \{ color: (#[0-9a-f]{6})', STYLE).group(1)
    invite = _re.search(r'::placeholder \{ color: (#[0-9a-f]{6})', STYLE).group(1)
    courte = _re.search(r'content: "Écris ou parle…";[^}]*?color: (#[0-9a-f]{6})', STYLE).group(1)
    for couleur in (texte, invite, courte):
        assert min(contraste(couleur, "#ffffff"), contraste(couleur, "#f7f9ff")) >= 4.5, couleur
    assert 'base = "light"' in (RACINE / ".streamlit" / "config.toml").read_text()


def test_cotisation_minimale_exercice_par_exercice_2020_a_2026(tmp_path, monkeypatch):
    """CGI art. 144-I-D : LF 2020 (0,50 % / 0,60 %), LF 2022 (0,40 % si RCHA positif), LF 2023 (0,25 %, 0,15 %, 4 %),
    inchangé jusqu'en 2026 (CGI 2026 lu le 21/11/2026) ; chat et simulation IS prennent le taux de l'exercice."""
    from ia_aissa import taux_exercice as T
    assert T.taux_cm(2020) == T.taux_cm(2021) == .005 and T.taux_cm(2021, rcha_negatif_2_exercices=True) == .006
    assert T.taux_cm(2021, rcha_positif=True) == .005 and T.taux_cm(2022, rcha_positif=True) == .004
    assert T.taux_cm(2022, rcha_negatif_2_exercices=True) == .006
    assert {T.taux_cm(a, rcha_negatif_2_exercices=True) for a in range(2023, 2027)} == {.0025}
    assert T.taux_cm(2022, "produits de base") == .0025 and T.taux_cm(2023, "produits de base") == .0015
    assert T.taux_cm(2022, "professions libérales") == .06 and T.taux_cm(2026, "professions libérales") == .04
    assert T.taux_cm(2018) is None and T.taux_cm(2027) is None                       # rien d'inventé
    assert T.cotisation_minimale(400_000, 2025)["montant"] == 3_000                    # minimum légal IS
    assert T.cotisation_minimale(400_000, 2025, "IR", cas="professions libérales")["montant"] == 16_000
    assert len(T.historique_cm()) == 7 and "LF 2022" in T.historique_cm()[2]
    from ia_aissa.pensee import penser
    r = penser("cotisation minimale 2021 sur 2 000 000 dh de chiffre d'affaires")[0]
    assert "10 000 DH" in r and "0,6 %" in r and "art. 144-I-D" in r
    assert "0,4 %" in penser("quel est le taux de la cotisation minimale en 2022")[0]
    assert "4 %" in penser("cotisation minimale 2024 pour un médecin")[0]
    assert "0,75 %" in penser("cotisation minimale 2019")[0]
    # Simulation IS : taux réduit des produits de base
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")
    import ia_aissa.parole as P
    monkeypatch.setattr(P, "synthetiser", lambda t, l: b"ID3")
    at = AppTest.from_file(str(RACINE / "controle_gestion_ia.py"), default_timeout=300).run()
    liste = at.sidebar.selectbox[0]
    liste.select(next(o for o in liste.options if o.endswith("IS (impôt sur les sociétés)"))).run()
    at.number_input(key="is_ben").set_value(-50_000.0).run()
    at.number_input(key="is_prod").set_value(4_000_000.0).run()
    texte = lambda: " ".join(str(getattr(e, "value", "")) for e in list(at.markdown) + list(at.caption) + list(at.table)
                             + list(at.dataframe))
    assert not at.exception and "10 000 DH" in texte().replace(" ", " ")         # 0,25 % × 4 MDH
    at.checkbox(key="is_base").check().run()
    assert not at.exception and "6 000 DH" in texte().replace(" ", " ")          # 0,15 % × 4 MDH
    # Exercice 2022 : le résultat courant hors amortissement (RCHA) de l'exercice et du précédent fixe le taux
    at.checkbox(key="is_base").uncheck().run()
    assert not any(n.key == "is_rcha" for n in at.number_input)                  # 2026 : sans effet, pas demandé
    at.selectbox(key="is_ex").select(2022).run()
    assert not at.exception and "24 000 DH" in texte().replace(" ", " ")         # négatif deux fois : 0,6 % × 4 MDH
    assert "négatif deux exercices de suite → 0,6 %" in texte()
    at.number_input(key="is_rcha").set_value(200_000.0).run()
    assert not at.exception and "16 000 DH" in texte().replace(" ", " ")         # positif : 0,4 % × 4 MDH
    at.number_input(key="is_rcha").set_value(-10_000.0).run()
    at.number_input(key="is_rcha_prec").set_value(30_000.0).run()
    assert not at.exception and "20 000 DH" in texte().replace(" ", " ")         # négatif une fois : 0,5 %
    from ia_aissa import taux_exercice as TE
    assert TE.cas_rcha(2023, -1, -1) == ({}, "") and TE.cas_rcha(2021, 5, 5)[1].endswith("0,5 %")


def test_cerveau_quantifie_en_int8_repond_comme_les_autres():
    """Un cerveau quantifié en int8 (weight devient une méthode) reçoit son entrée en float32 et rend des scores en
    float32 : la réponse ne change pas de forme (l'int8 n'est pas utilisé, plus lent ici : voir ecole.DEMI_PRECISION)."""
    import copy
    import warnings
    import torch
    from ia_aissa import ecole as E
    m = E.PAR_CLE["ohm"]
    c32 = E.Cerveau(m.dim, len(m.actions))
    c32.load_state_dict(torch.load(E.DOSSIER_CERVEAUX / "ohm.pt", weights_only=True)["etat"])
    c32.eval()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        q = torch.ao.quantization.quantize_dynamic(copy.deepcopy(c32), {torch.nn.Linear}, dtype=torch.qint8)
    epreuve = E.examen(m, n=50)
    with torch.no_grad():
        assert q(epreuve[0]).dtype == torch.float32
    assert E.precision(q, epreuve) >= 0.9 and E.precision(copy.deepcopy(c32).half(), epreuve) >= 0.9


def test_prechauffage_charge_la_voix_en_premier_et_note_les_durees(monkeypatch):
    """Au démarrage, la voix (edge-tts, plusieurs secondes d'import à froid) est chargée en arrière-plan avant les SDK
    des moteurs : la première voix d'accueil ne l'attend pas. Chaque durée est notée pour l'administration ; un
    module absent est noté « échec » sans rien bloquer."""
    import sys
    import time
    from ia_aissa import assistant as A
    assert A.MODULES_PRECHAUFFES[0] == "edge_tts"
    monkeypatch.setattr(A, "MODULES_PRECHAUFFES", ("edge_tts", "module_qui_n_existe_pas"))
    monkeypatch.setattr(A, "PRECHAUFFAGE", {})
    A.prechauffer()
    debut = time.time()
    while len(A.PRECHAUFFAGE) < 2 and time.time() - debut < 60:
        time.sleep(0.05)
    assert list(A.PRECHAUFFAGE) == ["edge_tts", "module_qui_n_existe_pas"] and "edge_tts" in sys.modules
    assert A.PRECHAUFFAGE["edge_tts"] >= 0 and A.PRECHAUFFAGE["module_qui_n_existe_pas"] is None


def test_accueil_sans_pandas_et_temps_d_import_mesures(tmp_path):
    """L'accueil s'ouvre sans importer pandas ni pyarrow (0,3 s à chaud, plusieurs secondes à froid sur le serveur) :
    ils arrivent au premier tableau. Le temps d'import des gros modules est mesuré pour l'administration."""
    import subprocess
    import sys
    script = f"""
import os, sys
os.environ["MEMOIRE_URL"] = "sqlite:///{tmp_path / 'm.db'}"
sys.path.insert(0, {str(RACINE)!r})
from streamlit.testing.v1 import AppTest
at = AppTest.from_file({str(RACINE / 'controle_gestion_ia.py')!r}, default_timeout=300).run()
from ia_aissa import chrono
etats = {{l["Module"]: l for l in chrono.temps_imports()}}
print("RESULTAT", bool(at.exception), "pandas" in sys.modules, "pyarrow" in sys.modules,
      etats["pandas"]["État"].startswith("💤"), etats["sqlalchemy"]["Import (s)"] is not None)
"""
    sortie = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=600, cwd=tmp_path)
    ligne = next(l for l in sortie.stdout.splitlines() if l.startswith("RESULTAT"))
    assert ligne == "RESULTAT False False False True True", sortie.stdout[-2000:] + sortie.stderr[-2000:]
    from ia_aissa import chrono, obligations
    assert obligations.pd.DataFrame({"a": [1]}).shape == (1, 1)                       # le proxy se comporte comme pandas
    assert {l["Module"] for l in chrono.temps_imports()} == set(chrono.SURVEILLES)


def test_cerveaux_charges_en_float16_sans_baisse_a_l_examen():
    """Les cerveaux d'école sont gardés en mémoire en float16 (moitié moins de mémoire) ; l'examen est le même qu'en
    float32 (mesuré sur les 74 matières le 22/11/2026 : 99,60 % contre 99,59 %), la sortie reste en float32."""
    import copy
    import torch
    from ia_aissa import ecole as E
    for cle in ("orientation", "derivee", "credit", "ir", "tva"):
        cerveau, _ = E.charger(cle)
        assert next(cerveau.parameters()).dtype == torch.float16
        epreuve = E.examen(E.PAR_CLE[cle], n=200)
        plein = copy.deepcopy(cerveau).float()
        assert abs(E.precision(cerveau, epreuve) - E.precision(plein, epreuve)) <= 0.01, cle
        assert cerveau(epreuve[0][:2]).dtype == torch.float32
    assert E.repondre("tva", "nuitée d'hôtel")[0]["reponse"] == "10 %"


def test_resume_du_soir_des_temps_garde_en_base(tmp_path):
    """Le soir (après 20 h, heure du Maroc), une fois par jour : médiane, 95e centile et maximum par page gardés en base,
    sur 90 jours au plus ; rien avant 20 h ni sans mesure ; la tendance se lit d'un redémarrage à l'autre."""
    import datetime
    import json
    from ia_aissa import chrono
    from ia_aissa.memoire import Memoire
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    chrono.reinitialiser()
    utc = datetime.timezone.utc
    # heure légale : GMT+1 jusqu'au 20/09/2026 à 2 h, puis GMT (décret 2.26.530), même si la base des fuseaux l'ignore
    assert chrono.heure_du_maroc(datetime.datetime(2026, 6, 1, 12, tzinfo=utc).timestamp()).hour == 13
    assert chrono.heure_du_maroc(datetime.datetime(2026, 9, 20, 0, 59, tzinfo=utc).timestamp()).hour == 1
    assert chrono.heure_du_maroc(datetime.datetime(2026, 9, 20, 1, 0, tzinfo=utc).timestamp()).hour == 1
    assert chrono.heure_du_maroc(datetime.datetime(2026, 11, 25, 12, tzinfo=utc).timestamp()).hour == 12
    soir = datetime.datetime(2026, 11, 25, 21, 30, tzinfo=utc).timestamp()
    assert chrono.garder_resume_du_soir(mem, soir) is None                             # rien de mesuré
    for i, d in enumerate([1.0, 2.0, 3.0, 4.0, 10.0]):
        chrono.enregistrer("page", d, soir - 3600 + i)
    chrono.enregistrer("page" + chrono.SUFFIXE_REPONSE, 12.0, soir - 60)
    chrono._PARTS["page" + chrono.SUFFIXE_REPONSE] = [(soir - 60, 12.0, 9.0), (soir - 30, 4.0, 1.0),
                                                       (soir - 3 * 86_400, 50.0, 50.0)]      # la dernière : trop vieille
    chrono.enregistrer("page", 99.0, soir - 2 * 86_400)                                  # hors des 24 h
    matin = soir - 13 * 3600
    assert chrono.heure_du_maroc(matin).hour == 8 and chrono.garder_resume_du_soir(mem, matin) is None
    assert chrono.garder_resume_du_soir(mem, soir) == "2026-11-25"
    assert chrono.garder_resume_du_soir(mem, soir + 600) is None                         # une fois par jour
    r = chrono.resumes(mem)["2026-11-25"]["pages"]
    assert r["page"] == {"n": 5, "mediane": 3.0, "p95": 10.0, "max": 10.0} and r["page — réponse"]["n"] == 1
    lignes = chrono.tendance(mem)
    assert {l["Page"] for l in lignes} == {"page", "page — réponse"} and lignes[0]["Jour"] == "2026-11-25"
    # séance du 02/01/2027 : la part du grand moteur des réponses gardée chaque soir (10 s sur 16 s = 62 %)
    assert r["page — réponse"]["part_moteur"] == 0.625 and r["page — réponse"]["moteur_p95"] == 9.0
    rep = next(l for l in lignes if l["Page"] == "page — réponse")
    assert rep["Part du grand moteur (%)"] == 62 and rep["Pensée propre p95 (s)"] == 3.0
    assert next(l for l in lignes if l["Page"] == "page")["Part du grand moteur (%)"] is None
    vieux = {f"2026-{m:02d}-{j:02d}": {"pages": {}} for m in range(5, 9) for j in range(1, 29)}
    mem.definir_reglage(chrono.CLE_RESUMES, json.dumps(vieux))
    assert chrono.garder_resume_du_soir(mem, soir) == "2026-11-25"
    assert len(chrono.resumes(mem)) == chrono.GARDER_JOURS and "2026-11-25" in chrono.resumes(mem)
    chrono.reinitialiser()


def test_trois_scenarios_cote_a_cote_avec_verdict_et_graphique(tmp_path, monkeypatch):
    """A, puis B gardés ; le résultat courant devient C : tableau à trois colonnes, verdict parmi les trois, graphique
    des résultats en DH, rapport de comparaison des trois."""
    from streamlit.testing.v1 import AppTest
    from ia_aissa.scenarios import donnees_graphique, rapport_comparaison, verdict_plusieurs
    sc = lambda v: {"resultats": {"VAN": v, "TRI": "12 %"}, "entrees": {}, "numero": v, "categorie": "x",
                    "references": [], "annee": 2026}
    trois = [("A", sc("100 DH")), ("B", sc("300 DH")), ("C", sc("200 DH"))]
    v = verdict_plusieurs("Investissement (VAN, TRI)", trois)
    assert v.startswith("🏆 Le scénario B est le plus avantageux selon la valeur actuelle nette (VAN) : 300 DH")
    assert "A : 100 DH ; C : 200 DH" in v
    assert verdict_plusieurs("Investissement (VAN, TRI)", [("A", sc("3 DH")), ("B", sc("3 DH")), ("C", sc("1 DH"))]
                             ).startswith("⚖️ Égalité en tête")
    g = donnees_graphique("Investissement (VAN, TRI)", trois)
    assert list(g.index) == ["VAN"] and list(g.columns) == ["Scénario A", "Scénario B", "Scénario C"]  # TRI : en %
    r3 = rapport_comparaison("Investissement (VAN, TRI)", *(s for _, s in trois))
    assert r3["titre"].startswith("Comparaison de trois scénarios") and "Scénario C (rapport)" in r3["entrees"]
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")

    def page():
        from ia_aissa.espace_simulations import afficher
        from ia_aissa.partage import memoire
        afficher("Crédit (échéancier)", memoire())

    at = AppTest.from_function(page, default_timeout=300).run()
    next(b for b in at.button if b.key == "garder_A_Crédit (échéancier)").click().run()
    at.number_input(key="cr_cap").set_value(300_000.0).run()
    next(b for b in at.button if b.key == "garder_B_Crédit (échéancier)").click().run()
    assert any("scénario C" in c.value for c in at.caption)                       # B gardé : on attend C
    at.number_input(key="cr_cap").set_value(150_000.0).run()
    assert not at.exception and any("Scénarios A, B ou C" in m.value for m in at.markdown)
    t = at.dataframe[-1].value
    assert {"Scénario A", "Scénario B", "Scénario C", "Écart (C − A)"} <= set(t.columns)
    assert any("Le scénario C est le plus avantageux selon le total remboursé" in m.value for m in at.success)
    next(b for b in at.button if b.key == "oublier_A_Crédit (échéancier)").click().run()
    assert "scenario_A_Crédit (échéancier)" not in at.session_state
    assert "scenario_B_Crédit (échéancier)" not in at.session_state


def test_voix_marocaine_pour_le_darija_en_ecriture_arabe():
    """Le darija écrit en arabe prend la voix marocaine (mots propres au darija, négation « ما…ش » en un mot) ; l'arabe
    standard garde la sienne, même avec des mots communs aux deux (عندك، كيف، خدمة…)."""
    from ia_aissa.langues import ECRITURE_ARABE, detecter_langue
    for darija in ("شكون نتا؟", "ماعرفتش شنو نقول ليك", "راه مزيانة بزاف", "فين خدام دابا؟", "ديالكم هادشي؟",
                   "صيفط ليا الدوفي عافاك", "بغيتي شي حاجة؟"):
        assert detecter_langue(darija) == "Darija", darija
    for standard in ("هل عندك سؤال؟", "مرحبا بكم في موقعنا، كيف حالكم اليوم؟", "ما يعيش فيه الإنسان",
                     "الضريبة على القيمة المضافة في المغرب", "ماذا تريد أن تعرف عن الخدمة؟", "سير العمل جيد"):
        assert detecter_langue(standard) == "Arabe", standard
    reconnues = sum(detecter_langue(a) == "Darija" for a in ECRITURE_ARABE.values())
    assert reconnues >= 29, reconnues                       # les phrases de l'atelier de prononciation
    # « ف + ال » collés devant un lieu ou un moment : darija ; ailleurs, « فال… » reste de l'arabe standard
    assert detecter_langue("السلعة فالبور") == detecter_langue("كنت فالدار") == "Darija"
    assert detecter_langue("فالحل هو الحوار") == detecter_langue("فالضريبة تحسب على الدخل") == "Arabe"


def test_vitesse_de_la_voix_choisie_par_le_visiteur(monkeypatch):
    """La vitesse choisie (−30 % à +30 %) va jusqu'à edge-tts (paramètre rate) ; vitesse normale : appel inchangé."""
    import ia_aissa.interface as I
    import ia_aissa.parole as P
    appels = []
    monkeypatch.setattr(I, "synthetiser", lambda t, l, *v: appels.append((l, v)) or b"<v>")
    monkeypatch.setattr(I, "_VOIX_GARDEES", {})
    assert I._dire_mixte("Bonjour à toi.", "Français", vitesse=20) == b"<v>" and appels[-1] == ("Français", (20,))
    I._dire_mixte("Bonjour encore.", "Français")
    assert appels[-1] == ("Français", ())                                          # normale : comme avant
    vus = {}

    class Communication:
        def __init__(self, texte, voix, rate="+0%"):
            vus.update(voix=voix, rate=rate)

        async def stream(self):
            yield {"type": "audio", "data": b"mp3"}
    import types
    monkeypatch.setitem(__import__("sys").modules, "edge_tts", types.SimpleNamespace(Communicate=Communication))
    assert P.synthetiser("Salut", "Français", 50) == b"mp3" and vus["rate"] == "+30%"     # borné à +30 %
    assert P.synthetiser("Salut", "Français", -10) == b"mp3" and vus["rate"] == "-10%"



def test_voyelles_breves_ignorees_et_voyellation_standard_reconnue():
    """Les voyelles brèves ne cachent plus un mot darija (« وَاشْ » = « واش ») ; une phrase voyellée comme l'arabe
    standard (tanwin, terminaisons casuelles) garde la voix de l'arabe standard même avec un mot comme « مشيت »."""
    from ia_aissa import langues as L
    assert L.detecter_langue("وَاشْ كَايْنْ شِي جْدِيدْ") == "Darija"                 # darija voyellée : soukoun final
    assert L.detecter_langue("مَشِيتْ لِلسُّوقْ") == "Darija"
    assert L.detecter_langue("هَلْ مَشَيْتَ إِلَى السُّوقِ؟") == "Arabe"             # terminaisons casuelles
    assert L.detecter_langue("عِنْدَكَ كِتَابٌ جَدِيدٌ") == "Arabe"                    # tanwin
    assert L.detecter_langue("وَاشْ مَشَيْتَ إِلَى السُّوقِ؟") == "Darija"           # deux mots darija : darija
    assert L.detecter_langue("مشيت إلى السوق") == "Darija" and L.detecter_langue("ماعرفتش؟") == "Darija"
    assert L.voyelle_a_la_standard(["كِتَابٌ"]) and not L.voyelle_a_la_standard(["وَاشْ", "كَايْنْ"])


def test_mots_darija_integres_aussi_standard_ecartes_ou_gardes(tmp_path):
    """Administration : les mots intégrés aussi employés en arabe standard (« مشيت », « شي », « هادي »…) sont listés ;
    écarté, un mot ne fait plus choisir la voix marocaine (gardé en base, relu au démarrage), puis peut être remis."""
    import pytest
    from ia_aissa import langues as L
    from ia_aissa.memoire import Memoire
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    try:
        communs = L.integres_aussi_standard()
        mots = [m for m, *_ in communs]
        assert {"مشيت", "شي", "هادي"} <= set(mots) and "واش" not in mots
        assert [n for _, n, _ in communs] == sorted((n for _, n, _ in communs), reverse=True)
        assert L.detecter_langue("مشيت إلى المدرسة") == "Darija"
        L.ecarter_mot_integre(mem, "مشيت")
        assert L.detecter_langue("مشيت إلى المدرسة") == "Arabe" and ("مشيت", L.aussi_standard("مشيت"), True) in \
            L.integres_aussi_standard()
        assert L.detecter_langue("واش مشيت للسوق") == "Darija"                         # « واش » suffit
        L.MOTS_ECARTES.clear()                                                         # redémarrage : relu en base
        L.charger_mots_darija(mem)
        assert L.MOTS_ECARTES == {"مشيت"}
        with pytest.raises(ValueError):
            L.ecarter_mot_integre(mem, "زعما")                                         # pas un mot intégré
        L.ecarter_mot_integre(mem, "مشيت", ecarter=False)
        assert L.detecter_langue("مشيت إلى المدرسة") == "Darija" and L.charger_mots_darija(mem) == 0
        assert not L.MOTS_ECARTES
    finally:
        L.MOTS_ECARTES.clear()


def test_mots_darija_ajoutes_depuis_l_administration(tmp_path):
    """L'administratrice ajoute des mots darija (gardés en base, rechargés au démarrage) : la voix marocaine les
    reconnaît ; un mot hors écriture arabe est refusé ; un mot retiré n'est plus reconnu."""
    from ia_aissa import langues as L
    from ia_aissa.memoire import Memoire
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    try:
        assert L.charger_mots_darija(mem) == 0
        assert L.detecter_langue("زعما الحساب مفهوم") == "Arabe"                     # « زعما » pas encore connu
        ajoutes, refuses, connus, standard = L.ajouter_mots_darija(mem, "زعما، bezzaf, دابا ;  ا خدمة")
        assert ajoutes == ["زعما"] and refuses == ["bezzaf", "ا"] and connus == ["دابا"]
        # « خدمة » est aussi de l'arabe standard (CGI 2026 en arabe) : mis de côté, sauf si on insiste
        assert list(standard) == ["خدمة"] and standard["خدمة"] > 0 and "خدمة" not in L.MOTS_AJOUTES
        assert L.ajouter_mots_darija(mem, "خدمة", forcer={"خدمة"})[0] == ["خدمة"]
        L.retirer_mot_darija(mem, "خدمة")
        assert L.aussi_standard("صافي") > 0 and "صافي" not in L.DARIJA_ARABE           # « صافي » : « net » en standard
        assert "CGI" in L.reference_standard()["source"] and len(L.reference_standard()["mots"]) > 10_000
        # langue de tous les jours (Tatoeba) : « عندك » et « كيف » sont aussi standard, même avec leurs voyelles
        assert "Tatoeba" in L.reference_standard()["source"] and len(L.reference_standard()["sources"]) == 2
        assert all(L.aussi_standard(m) for m in ("عندك", "كيف", "عِنْدَكَ"))
        assert not any(L.aussi_standard(m) for m in ("زعما", "بزاف", "واش", "دابا"))  # darija pure : pas en standard
        assert L.detecter_langue("زعما الحساب مفهوم") == "Darija"
        L.MOTS_AJOUTES.clear()                                                         # redémarrage : relu en base
        assert L.charger_mots_darija(mem) == 1 and L.detecter_langue("زعما الحساب مفهوم") == "Darija"
        L.retirer_mot_darija(mem, "زعما")
        assert L.detecter_langue("زعما الحساب مفهوم") == "Arabe" and L.charger_mots_darija(mem) == 0
    finally:
        L.MOTS_AJOUTES.clear()


def test_vitesse_appliquee_aussi_a_la_voix_du_navigateur():
    """Quand la voix neuronale manque, la voix du navigateur lit à la vitesse choisie (rate 0,7 à 1,3)."""
    from ia_aissa.avatar import avatar
    assert "VITESSE = 1.2" in avatar("Bonjour", en_3d=False, vitesse=20) and "u.rate = VITESSE" in avatar("Bonjour")
    assert "VITESSE = 1.0" in avatar("Bonjour", en_3d=False)                          # normale par défaut
    assert "VITESSE = 0.7" in avatar("Bonjour", en_3d=False, vitesse=-90)             # bornée à −30 %


def test_vitesse_choisie_dans_l_atelier_de_prononciation(monkeypatch):
    """L'atelier suit la vitesse du visiteur : « IA AISSA prononce » (0,9) et « 🐢 Lentement » (0,6) multipliés par
    le facteur (+20 % → ×1,2) ; même chose pour le bouton « Écouter »."""
    from ia_aissa import voix as V
    assert (V.facteur_vitesse(0), V.facteur_vitesse(20), V.facteur_vitesse(-90)) == (1.0, 1.2, 0.7)
    assert "parseFloat(b.dataset.v) * F" in V.ATELIER_JS and "data.facteur" in V.ATELIER_JS
    # score bas : les mots ratés sont relus un par un, lentement, à la vitesse du visiteur ; l'essai garde la liste
    js = V.atelier_js()
    assert "__SEUIL__" not in js and "__LENT__" not in js and f"score < {V.SEUIL_MOT_PAR_MOT}" in js
    assert f"dire(m, {V.LENT_MOT_PAR_MOT} * F)" in js and "rates, quand" in js and "Mot par mot" in js
    assert V.LENT_MOT_PAR_MOT < 0.6 < 0.9 and 50 <= V.SEUIL_MOT_PAR_MOT < 90                  # plus lent que « 🐢 »
    page = V.atelier_prononciation("bghit nkhelles", "ar-MA")
    assert f"SEUIL = {V.SEUIL_MOT_PAR_MOT}" in page and "motParMot(rates, VOIX, LENT)" in page
    envoye = {}

    class Composant:
        def __call__(self, key, data, on_score_change):
            envoye.update(data)
            return {"score": None}

    monkeypatch.setattr(V, "_atelier", Composant())
    V.atelier_suivi(None, "salam", "ar-MA", vitesse=20)
    assert envoye["facteur"] == 1.2
    page = V.bouton_ecouter("Bonjour", "fr-FR", vitesse=-30)
    assert "parler(TEXTE, VOIX, 0.7)" in page and "parler(TEXTE, VOIX, 0.49)" in page


def test_base_injoignable_le_visiteur_est_prevenu_et_la_connexion_est_retentee(tmp_path, monkeypatch):
    """Quota Neon dépassé ou panne : une ligne discrète prévient le visiteur ; un fil réessaie la connexion au plus tous
    les quarts d'heure et, si la base répond, la mémoire temporaire est abandonnée (sans redémarrer l'application)."""
    from ia_aissa import partage as P

    class Faux:
        erreur, efface = None, 0

        def __call__(self):
            return self

        def clear(self):
            self.efface += 1

    class Ecran:
        def __init__(self):
            self.lignes = []

        def caption(self, t):
            self.lignes.append(t)

    faux, ecran = Faux(), Ecran()
    monkeypatch.setattr(P, "memoire", faux)
    monkeypatch.setitem(P._RETENTATIVE, "quand", None)
    monkeypatch.setitem(P._RETENTATIVE, "fil", None)
    assert P.ligne_memoire_visiteur(ecran) is False and ecran.lignes == []           # base joignable : rien
    assert P.retenter_memoire(attendre=True) is False
    faux.erreur = "OperationalError : quota dépassé"
    assert P.ligne_memoire_visiteur(ecran) is True and "recopiées à son retour" in ecran.lignes[0]
    monkeypatch.setattr(P, "adresse_memoire", lambda: "postgresql://x:y@127.0.0.1:1/z?connect_timeout=1")
    assert P.retenter_memoire(attendre=True) is True                                 # toujours injoignable
    assert faux.efface == 0 and P._RETENTATIVE["cause"]
    assert P.retenter_memoire(attendre=True) is False                                # pas avant 15 min
    monkeypatch.setitem(P._RETENTATIVE, "quand", P._RETENTATIVE["quand"] - P.RETENTER_BASE_S)
    monkeypatch.setattr(P, "adresse_memoire", lambda: f"sqlite:///{tmp_path / 'revenue.db'}")
    assert P.retenter_memoire(attendre=True) is True and faux.efface == 1            # revenue : on s'y reconnecte
    assert P._RETENTATIVE["cause"] is None


def test_conversations_de_la_panne_recopiees_quand_la_base_revient(tmp_path, monkeypatch):
    """Base revenue après une panne : les conversations écrites pendant la mémoire temporaire sont recopiées dans la
    base durable (dates comprises), sans doublon à la recopie suivante ; seuls les nouveaux messages s'ajoutent ; une
    conversation supprimée depuis dans la base durable n'est pas recréée."""
    from ia_aissa import partage as P
    from ia_aissa.memoire import Memoire
    temporaire = Memoire(f"sqlite:///{tmp_path / 'temporaire.db'}")
    durable = Memoire(f"sqlite:///{tmp_path / 'durable.db'}")
    durable.ajouter_message("Aissa", durable.nouvelle_conversation("Aissa", "avant la panne"), "user", "avant")
    a = temporaire.nouvelle_conversation("Aissa", "Mon bilan pendant la panne")
    temporaire.ajouter_message("Aissa", a, "user", "Mon bilan ?")
    temporaire.ajouter_message("Aissa", a, "assistant", "Voici…")
    b = temporaire.nouvelle_conversation("Karim", "Salam")
    temporaire.ajouter_message("Karim", b, "user", "Salam")
    assert temporaire.recopier_conversations(durable) == (2, 3)
    convs = durable.lister_conversations("Aissa")
    assert [c["titre"] for c in convs] == ["Mon bilan pendant la panne", "avant la panne"]
    assert [m["texte"] for m in durable.messages_de("Aissa", convs[0]["id"])] == ["Mon bilan ?", "Voici…"]
    assert temporaire.recopier_conversations(durable) == (0, 0)                     # pas de doublon
    temporaire.ajouter_message("Aissa", a, "user", "Et la TVA ?")                   # nouvelle panne, même conversation
    assert temporaire.recopier_conversations(durable) == (0, 1)
    assert len(durable.messages_de("Aissa", convs[0]["id"])) == 3 and len(durable.lister_conversations("Aissa")) == 2
    karim = durable.lister_conversations("Karim")[0]["id"]
    durable.supprimer_conversation("Karim", karim)                                   # supprimée par Karim ensuite
    temporaire.ajouter_message("Karim", b, "user", "Encore là ?")
    assert temporaire.recopier_conversations(durable) == (0, 0) and not durable.lister_conversations("Karim")
    # le fil de reconnexion recopie avant d'abandonner la mémoire temporaire
    c = temporaire.nouvelle_conversation("Aissa", "Troisième")
    temporaire.ajouter_message("Aissa", c, "user", "x")
    temporaire.erreur = "OperationalError : quota dépassé"
    efface = []
    faux = lambda: temporaire                                                       # noqa: E731
    faux.clear = lambda: efface.append(1)
    monkeypatch.setattr(P, "memoire", faux)
    monkeypatch.setattr(P, "adresse_memoire", lambda: f"sqlite:///{tmp_path / 'durable.db'}")
    for k, v in {"quand": None, "fil": None, "cause": None, "recopie": None}.items():
        monkeypatch.setitem(P._RETENTATIVE, k, v)
    assert P.retenter_memoire(attendre=True) is True and efface == [1]
    assert P._RETENTATIVE["recopie"] == (1, 1) and len(durable.lister_conversations("Aissa")) == 3

    # la panne est notée dans la base revenue (début, fin, cause, recopie) et résumée dans l'administration
    pannes = P.historique_pannes(durable)
    assert len(pannes) == 1 and pannes[0]["cause"] == "OperationalError : quota dépassé"
    assert pannes[0]["recopie"] == [1, 1] and pannes[0]["fin"] >= pannes[0]["debut"]


def test_historique_des_pannes_de_la_base():
    from datetime import datetime, timedelta, timezone
    from ia_aissa import partage as P
    from ia_aissa.memoire import Memoire
    mem = Memoire("sqlite://")
    t = datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc)
    assert P.resume_pannes([], t).startswith("Aucune panne")
    P.noter_panne(mem, t, t + timedelta(minutes=95), "OperationalError : project has exceeded the compute time quota",
                  (2, 5))
    P.noter_panne(mem, t + timedelta(days=3), t + timedelta(days=3, minutes=20), "OperationalError : timeout")
    P.noter_panne(mem, t - timedelta(days=60), t - timedelta(days=60) + timedelta(minutes=5), "ancienne")
    pannes = P.historique_pannes(mem)
    assert [p["duree_min"] for p in pannes] == [20, 95, 5] and pannes[1]["recopie"] == [2, 5]
    assert P.resume_pannes(pannes, t + timedelta(days=4)) == ("2 panne(s) de la base sur les 30 derniers jours, "
                                                              "1 h 55 min en tout, dont 1 pour un quota dépassé.")
    P.noter_panne(mem, None, t, "sans début")                                         # début inconnu : durée nulle
    assert P.historique_pannes(mem)[1]["duree_min"] == 0
    for i in range(P.GARDER_PANNES + 5):                                               # les 50 dernières seulement
        P.noter_panne(mem, t + timedelta(days=10, minutes=i), t + timedelta(days=10, minutes=i + 1), "x")
    assert len(P.historique_pannes(mem)) == P.GARDER_PANNES


def test_orientation_preremplit_la_simulation_avec_les_chiffres_de_la_question(tmp_path, monkeypatch):
    """« Je vends à 1 500 000 DH un appartement acheté 800 000 en 2010 » : la simulation ouverte depuis le chat reprend
    ces chiffres (une seule fois : la saisie du visiteur ensuite n'est plus écrasée)."""
    from streamlit.testing.v1 import AppTest
    from ia_aissa.orientation_simulations import extraire_valeurs, montants, reponse_orientation
    q = "je vends à 1 500 000 DH un appartement acheté 800 000 en 2010"
    pf = "Plus-value immobilière (profit foncier)"
    assert extraire_valeurs(pf, q) == {"pf_pv": 1_500_000, "pf_pa": 800_000, "pf_aa": 2010}
    assert extraire_valeurs(pf, "bghit nbi3 dar chritha b 600.000 f 2008 db nbi3ha b 1,2 million") == \
        {"pf_pa": 600_000, "pf_pv": 1_200_000, "pf_aa": 2008}
    assert extraire_valeurs(pf, "je vais céder un terrain hérité, combien d'impôt") == {}
    assert extraire_valeurs("Capacité d'emprunt", "avec mon salaire de 12 000 DH, combien puis-je emprunter sur 25 ans") \
        == {"ce_r": 12_000, "ce_a": 25}
    assert extraire_valeurs("Indemnité de licenciement",
                            "combien vaut l'indemnité de licenciement après 8 ans d'ancienneté") == {"il_a": 8}
    assert [v for v, *_ in montants("800k, 1.500.000 et 2010")] == [800_000, 1_500_000]       # 2010 : une année
    assert "préremplie avec tes chiffres (prix de vente 1 500 000 DH" in reponse_orientation(q)[0]
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")

    def page():
        import streamlit as st
        from ia_aissa.espace_simulations import afficher, naviguer
        from ia_aissa.partage import memoire
        if st.session_state.pop("ouvrir", None):
            naviguer(st.session_state["nom"], None, st.session_state["valeurs"])
        afficher(st.session_state["simulation"], memoire())

    at = AppTest.from_function(page, default_timeout=300)
    at.session_state["nom"], at.session_state["valeurs"], at.session_state["ouvrir"] = pf, extraire_valeurs(pf, q), 1
    at.session_state["simulation"] = pf
    at.session_state["pf_pv"] = 999.0                                  # ancienne saisie : remplacée par la question
    at.run()
    assert not at.exception
    assert at.number_input(key="pf_pv").value == 1_500_000 and at.number_input(key="pf_pa").value == 800_000
    assert at.number_input(key="pf_aa").value == 2010
    at.number_input(key="pf_pv").set_value(1_600_000).run()            # le visiteur corrige : on ne l'écrase plus
    assert at.number_input(key="pf_pv").value == 1_600_000 and at.number_input(key="pf_aa").value == 2010


def test_orientation_preremplit_solde_de_tout_compte_et_remboursement_anticipe(tmp_path, monkeypatch):
    """Séance du 19/12/2026 : salaire, ancienneté et motif du départ ; capital, taux, durée (en mois) et montant
    remboursé par avance sont repris de la question et préremplissent les deux simulations."""
    from streamlit.testing.v1 import AppTest
    from ia_aissa.orientation_simulations import extraire_valeurs, orienter, reponse_orientation
    stc, ra = "Solde de tout compte", "Remboursement anticipé d'un crédit"
    q1 = "chhal nakhod ila khrejt mn lkhdma b démission, salaire 9000, 6 ans"
    assert orienter(q1)[0] == stc
    assert extraire_valeurs(stc, q1) == {"stc_s": 9_000, "stc_a": 6, "stc_m": "Démission"}
    assert extraire_valeurs(stc, "salaire 10 000 DH, licencié pour faute grave après 3,5 ans d'ancienneté") == \
        {"stc_s": 10_000, "stc_a": 3.5, "stc_m": "Faute grave"}
    assert extraire_valeurs(stc, "solde de tout compte, 2 ans ou 3 ans ?") == {}          # deux durées : on n'y touche pas
    q2 = "remboursement anticipé de mon crédit de 600 000 DH à 4,5 % sur 20 ans, rembourser 150 000 par avance"
    assert extraire_valeurs(ra, q2) == {"ra_c": 600_000, "ra_m": 150_000, "ra_t": 4.5, "ra_d": 240}
    assert extraire_valeurs(ra, "bghit nkhles lkredi kamel, kredi 300.000 b 6% f 120 mois") == \
        {"ra_c": 300_000, "ra_t": 6, "ra_d": 120}
    assert "taux 4,5 %, durée 240 mois" in reponse_orientation(q2)[0]
    assert "ancienneté 6 ans, motif démission" in reponse_orientation(q1)[0]
    from ia_aissa.pensee import penser
    reponse = penser(q1)[0]                       # le calcul rapide (net du salaire) ne passe plus devant la simulation
    assert reponse.startswith("Pour cela, la bonne simulation est **« Solde de tout compte »**")
    assert "premier calcul rapide" in reponse
    assert "la bonne simulation" not in penser("salaire brut 9000 chhal net")[0]
    from ia_aissa.orientation_simulations import bouton_simulation
    moteur = "Selon le Code du travail, en cas de démission vous percevez le salaire dû et les congés non pris…"
    assert bouton_simulation(moteur, q1) == {"type": "ouvrir_simulation", "nom": stc,        # le grand moteur répond :
                                             "valeurs": {"stc_s": 9_000, "stc_a": 6, "stc_m": "Démission"}}  # bouton
    assert bouton_simulation(reponse, q1)["nom"] == stc                                     # la pensée propre aussi
    assert bouton_simulation("Bonjour !", "salam labas") is None
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")

    def page():
        import streamlit as st
        from ia_aissa.espace_simulations import afficher, naviguer
        from ia_aissa.partage import memoire
        if st.session_state.pop("ouvrir", None):
            naviguer(st.session_state["nom"], None, st.session_state["valeurs"])
        afficher(st.session_state["simulation"], memoire())

    for nom, q in ((stc, q1), (ra, q2)):
        at = AppTest.from_function(page, default_timeout=300)
        at.session_state["nom"], at.session_state["valeurs"], at.session_state["ouvrir"] = nom, extraire_valeurs(nom, q), 1
        at.session_state["simulation"] = nom
        at.run()
        assert not at.exception
        if nom == stc:
            assert at.number_input(key="stc_s").value == 9_000 and at.number_input(key="stc_a").value == 6
            assert at.selectbox(key="stc_m").value == "Démission"
        else:
            assert at.number_input(key="ra_c").value == 600_000 and at.number_input(key="ra_t").value == 4.5
            assert at.number_input(key="ra_d").value == 240 and at.number_input(key="ra_m").value == 150_000


def test_orientation_preremplit_seuil_de_rentabilite_et_tva_due(tmp_path, monkeypatch):
    """Séance du 19/12/2026 : prix, coût variable et charges fixes ; TVA collectée et déductible (chaque montant va au
    mot le plus proche devant lui). Un taux donné (« ventes de 100 000 DH à 20 % ») : des bases, rien n'est prérempli."""
    from streamlit.testing.v1 import AppTest
    from ia_aissa.orientation_simulations import extraire_valeurs, orienter
    from ia_aissa.pensee import penser
    sr, tva = "Seuil de rentabilité", "TVA due ou crédit de TVA"
    q1 = "calcule mon seuil de rentabilité : je vends à 150 DH, le coût variable est de 90 DH et mes charges fixes 240 000 DH"
    q2 = "TVA à payer : TVA collectée 80 000 et TVA déductible 30 000"
    assert orienter(q1)[0] == sr and orienter(q2)[0] == tva
    assert extraire_valeurs(sr, q1) == {"sr_p": 150, "sr_cv": 90, "sr_cf": 240_000}
    assert extraire_valeurs(sr, "mn chhal ghadi nrbe7 ila kanbi3 b 50 dh o kaykellefni 30 dh, masarif 60000") == \
        {"sr_p": 50, "sr_cv": 30, "sr_cf": 60_000}
    assert extraire_valeurs(tva, q2) == {"tva_coll": 80_000, "tva_ded": 30_000}
    assert extraire_valeurs(tva, "chhal dyal tva khassni nkhelles had chhar, lbi3 tva 12 000 o chrit tva 5 000") == \
        {"tva_coll": 12_000, "tva_ded": 5_000}
    assert extraire_valeurs(tva, "combien de TVA à payer sur mes ventes de 100 000 DH à 20 %") == {}
    assert "TVA collectée 80 000 DH, TVA déductible 30 000 DH" in penser(q2)[0]
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")

    def page():
        import streamlit as st
        from ia_aissa.espace_simulations import afficher, naviguer
        from ia_aissa.partage import memoire
        if st.session_state.pop("ouvrir", None):
            naviguer(st.session_state["nom"], None, st.session_state["valeurs"])
        afficher(st.session_state["simulation"], memoire())

    for nom, q in ((sr, q1), (tva, q2)):
        at = AppTest.from_function(page, default_timeout=300)
        at.session_state["nom"], at.session_state["valeurs"], at.session_state["ouvrir"] = nom, extraire_valeurs(nom, q), 1
        at.session_state["simulation"] = nom
        at.run()
        assert not at.exception
        for cle, v in extraire_valeurs(nom, q).items():
            assert at.number_input(key=cle).value == v, cle


def test_les_definitions_de_gestion_passent_avant_les_cerveaux_d_ecole():
    """« c'est quoi le seuil de rentabilité ? » recevait « TRI », « c'est quoi le point mort » « Nietzsche » : une
    demande de définition reçoit la définition (et le bouton du calcul), sinon un aveu plutôt qu'une étiquette devinée."""
    from ia_aissa.definitions import DEFINITIONS, definition
    from ia_aissa.espace_simulations import CATEGORIES
    from ia_aissa.orientation_simulations import bouton_simulation
    from ia_aissa.pensee import penser
    toutes = {n for noms in CATEGORIES.values() for n in noms}
    assert all(s in toutes for *_, s in DEFINITIONS if s)                 # chaque bouton mène à une vraie simulation
    reponse = penser("c'est quoi le seuil de rentabilité ?")[0]
    assert reponse.startswith("## 📘 Seuil de rentabilité") and "charges fixes ÷ taux de marge" in reponse
    assert bouton_simulation(reponse, "c'est quoi le seuil de rentabilité ?")["nom"] == "Seuil de rentabilité"
    assert penser("c est quoi le point mort")[0].startswith("## 📘 Point mort")
    attendus = {"chno howa lbfr": "Besoin en fonds de roulement (BFR)", "شنو هو الBFR": "Besoin en fonds de roulement (BFR)",
                "qu'est-ce que l'amortissement ?": "Amortissement", "c'est quoi le fonds de roulement": "Fonds de roulement",
                "ach kat3ni lvan": "Valeur actuelle nette (VAN)", "qu'est-ce que le bilan comptable": "Bilan"}
    for question, titre in attendus.items():
        assert definition(question)[0] == titre, question
    assert definition("tableau d'amortissement de mon crédit") is None            # pas une demande de définition
    assert definition("c'est quoi le bilan carbone") is None
    assert "La TVA au Maroc" in penser("c'est quoi la TVA ?")[0]                    # les fiches restent les fiches
    assert "Biologie" in penser("qu'est-ce que la photosynthèse ?")[0]             # cerveau quasi sûr : il répond
    aveu = penser("c'est quoi un acide")[0]
    assert aveu.startswith("Je n'ai pas encore de définition sûre") and "pistes" not in aveu


def test_orientation_paie_tva_seuil_et_amortissement_en_darija():
    """Pistes du 01/12/2026 : une question de calcul (français ou darija) mène à la simulation ; une demande
    d'explication ou le tableau d'amortissement d'un crédit n'est pas détournée."""
    from ia_aissa.orientation_simulations import extraire_valeurs, orienter
    attendus = {"bghit ndir lpaie dyal lkhdama": "Bulletin de paie complet",
                "je dois faire le bulletin de paie de ma secrétaire": "Bulletin de paie complet",
                "chhal dyal tva khassni nkhelles had chhar": "TVA due ou crédit de TVA",
                "combien de TVA à payer ce trimestre": "TVA due ou crédit de TVA",
                "mn chhal ghadi nrbe7 f lmahal": "Seuil de rentabilité",
                "chhal khassni nbi3 bach nghetti lmasarif": "Seuil de rentabilité",
                "calculer mon seuil de rentabilité": "Seuil de rentabilité",
                "kifach namorti tomobil dyal charika": "Amortissement",
                "comment amortir un camion acheté 400 000 DH sur 5 ans": "Amortissement"}
    for question, nom in attendus.items():
        assert (orienter(question) or (None,))[0] == nom, question
    for question in ["c'est quoi le seuil de rentabilité ?", "parle-moi de l'amortissement", "définition de la TVA",
                     "tableau d'amortissement de mon crédit immobilier", "qu'est-ce que le point mort",
                     "tva sur les médicaments"]:
        assert orienter(question) is None, question
    assert extraire_valeurs("Amortissement", "comment amortir un camion acheté 400 000 DH sur 5 ans") == \
        {"am_v": 400_000, "am_n": 5}


def test_premiere_phrase_lue_pendant_que_la_suite_se_fabrique(tmp_path, monkeypatch):
    """La première phrase est fabriquée et lue d'abord ; la suite, fabriquée pendant ce temps, n'est lancée qu'une fois
    la première dite (durée tirée de la taille du MP3 : 144 octets = 24 ms)."""
    import time
    from streamlit.testing.v1 import AppTest
    import ia_aissa.interface as I
    from ia_aissa.parole import duree_mp3, premiere_phrase
    assert premiere_phrase("Bonjour Aissa, voici la réponse. La TVA est de 20 % sur ce montant précis.") == \
        ("Bonjour Aissa, voici la réponse.", "La TVA est de 20 % sur ce montant précis.")
    assert premiere_phrase("Une seule phrase ici.") == ("Une seule phrase ici.", "")
    assert premiere_phrase("Ok. Très court.")[1] == ""                              # suite trop courte : d'un bloc
    assert abs(duree_mp3(b"x" * 1440) - 0.24) < 1e-9
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")
    monkeypatch.setattr(I, "SYNCHRONE", False)
    monkeypatch.setattr(I, "_PANNE_VOIX", {"echecs": 0, "jusqu_a": 0.0})
    I._VOIX_GARDEES.clear()
    import ia_aissa.parole as P
    fabriques, coupe = [], {}
    vraie_coupe = P.premiere_phrase

    def couper(texte):
        coupe["debut"], suite = vraie_coupe(texte)
        return coupe["debut"], suite
    monkeypatch.setattr(P, "premiere_phrase", couper)

    def synthese(texte, langue):
        fabriques.append(texte)
        time.sleep(0.5)
        return b"P" * 1440 if texte in coupe.get("debut", "") else b"S" * 144    # 0,24 s, puis la suite
    monkeypatch.setattr(I, "synthetiser", synthese)
    at = AppTest.from_file(str(RACINE / "controle_gestion_ia.py"), default_timeout=300).run()
    at.chat_input[0].set_value("cotisation minimale 2021 sur 2 000 000 dh").run()
    jeton = at.session_state["parole"]["voix_jeton"]
    etat = I._VOIX_EN_COURS[jeton]
    debut = time.time()
    while not etat["premiere"] and time.time() - debut < 20:
        time.sleep(0.1)
    assert b"P" in etat["premiere"] and b"S" not in etat["premiere"]
    at.run()                                                         # la première phrase est lue tout de suite
    assert not at.exception
    parole = at.session_state["parole"]
    assert parole["audio"] == etat["premiere"] and parole.get("voix_jeton") == jeton   # la suite est attendue
    assert not any("La voix arrive" in c.value for c in at.caption)                 # l'alien parle déjà
    while not etat["fini"] and time.time() - debut < 20:
        time.sleep(0.1)
    at.run()        # suite prête : confiée à la file de sons de l'alien (séance du 24/12/2026), sans recharger son cadre
    assert not at.exception
    parole = at.session_state["parole"]
    assert parole["audio"] == etat["premiere"] and parole.get("voix_jeton") == jeton  # l'alien n'est pas redessiné
    from ia_aissa.avatar import passer_son
    assert passer_son(etat["audio"]) in [f.proto.srcdoc for f in at.get("iframe")]
    assert "ajouterSon" in passer_son(b"S") and "window.ajouterSon" in I.avatar("Bonjour", b"P")
    time.sleep(3.1)
    at.run()                                                         # rangé : « Écouter » relira toute la réponse
    parole = at.session_state["parole"]
    assert parole["audio"] == etat["premiere"] + etat["audio"] and not parole["nouveau"]
    assert "voix_jeton" not in parole and jeton not in I._VOIX_EN_COURS and len(fabriques) >= 2
    I._VOIX_GARDEES.clear()


def test_suite_trop_tardive_lue_par_la_voix_du_navigateur(tmp_path, monkeypatch):
    """Séance du 24/12/2026 : la première phrase est dite, mais la voix neuronale de la suite n'arrive pas à temps ;
    le texte de la suite seul (pas la première phrase) est confié à l'alien, lu par la voix du navigateur."""
    import time
    from streamlit.testing.v1 import AppTest
    import ia_aissa.interface as I
    import ia_aissa.parole as P
    from ia_aissa.avatar import passer_son
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")
    monkeypatch.setattr(I, "SYNCHRONE", False)
    monkeypatch.setattr(I, "_PANNE_VOIX", {"echecs": 0, "jusqu_a": 0.0})
    monkeypatch.setattr(I, "ATTENTE_MAX_VOIX_S", 3)                    # attente raccourcie pour le test
    I._VOIX_GARDEES.clear()
    coupe, vraie_coupe = {}, P.premiere_phrase

    def couper(texte):
        coupe["debut"], coupe["suite"] = vraie_coupe(texte)
        return coupe["debut"], coupe["suite"]
    monkeypatch.setattr(P, "premiere_phrase", couper)

    def synthese(texte, langue):
        if coupe.get("suite") and texte in coupe["suite"]:
            time.sleep(8)                                            # la suite : bien trop lente
            return b"S" * 144
        return b"P" * 144                                            # le salut et la première phrase : tout de suite
    monkeypatch.setattr(I, "synthetiser", synthese)
    at = AppTest.from_file(str(RACINE / "controle_gestion_ia.py"), default_timeout=300).run()
    at.chat_input[0].set_value("cotisation minimale 2021 sur 2 000 000 dh").run()
    jeton = at.session_state["parole"]["voix_jeton"]
    etat = I._VOIX_EN_COURS[jeton]
    debut = time.time()
    while not etat["premiere"] and time.time() - debut < 10:
        time.sleep(0.05)
    at.run()                                                         # la première phrase est lue
    while time.time() < etat["fin_premiere"] + I.ATTENTE_MAX_VOIX_S + 1.2 and not etat["fini"]:
        time.sleep(0.1)
    at.run()                                                         # trop tard : le texte de la suite
    assert not at.exception and etat.get("suite_neuronale") is False
    cadres = [f.proto.srcdoc for f in at.get("iframe")]
    assert passer_son(texte=etat["suite_texte"]) in cadres and etat["suite_texte"] == coupe["suite"]
    assert coupe["debut"] not in etat["suite_texte"]                                   # sans relire le début
    assert '"texte:' in passer_son(texte="La suite.") and "speechSynthesis" in I.avatar("Bonjour", b"P")
    time.sleep(3.1)
    at.run()
    parole = at.session_state["parole"]
    assert "voix_jeton" not in parole and parole["audio"] == etat["premiere"] and jeton not in I._VOIX_EN_COURS
    I._VOIX_GARDEES.clear()


def test_la_suite_a_le_temps_que_dure_la_premiere_phrase(monkeypatch):
    """En ligne, une suite longue dépassait les 12 s de fabrication et n'était jamais lue : elle a désormais en plus
    tout le temps que dure la première phrase."""
    import time
    import ia_aissa.interface as I
    from ia_aissa.parole import duree_mp3
    monkeypatch.setattr(I, "SYNCHRONE", False)
    attentes = []

    def dire(texte, langue, attente=0, vitesse=0, **k):
        attentes.append((texte[:12], attente))
        return b"P" * 14400 if not attentes[1:] else b"S" * 144            # première phrase : 2,4 s
    monkeypatch.setattr(I, "_dire_mixte", dire)
    jeton = I.lancer_voix("Première phrase assez longue. Puis toute la suite de la réponse, bien plus longue.", "Français")
    debut = time.time()
    while not I._VOIX_EN_COURS[jeton]["fini"] and time.time() - debut < 5:
        time.sleep(0.05)
    assert attentes == [("Première phr", I.ATTENTE_MAX_VOIX_S),
                        ("Puis toute l", I.ATTENTE_MAX_VOIX_S + duree_mp3(b"P" * 14400))]
    I._VOIX_EN_COURS.pop(jeton, None)


def test_temps_d_arrivee_de_la_voix_mesure_et_resume(monkeypatch):
    """Séance du 23/12/2026 : chaque voix lancée note son temps jusqu'au premier son (ou « manquée ») ; l'administration
    résume le jour (moyenne, médiane, pire cas, manquées) pour régler ATTENTE_MAX_VOIX_S d'après les vrais temps."""
    import time
    from datetime import datetime, timezone
    import ia_aissa.interface as I
    from ia_aissa import temps_voix as V
    monkeypatch.setattr(V, "MESURES", V.deque(maxlen=500))
    monkeypatch.setattr(I, "SYNCHRONE", False)
    monkeypatch.setattr(I, "_dire_mixte", lambda texte, langue, **k: b"P" * 1440)
    jeton = I.lancer_voix("Une seule phrase courte.", "Français")
    debut = time.time()
    while not I._VOIX_EN_COURS[jeton]["fini"] and time.time() - debut < 5:
        time.sleep(0.05)
    I._VOIX_EN_COURS.pop(jeton, None)
    assert len(V.MESURES) == 1 and V.MESURES[0][1] < 2 and V.MESURES[0][2] == "Français"
    V.MESURES.clear()
    midi = datetime(2026, 12, 23, 12, tzinfo=timezone.utc).timestamp()
    for s in (2.0, 3.0, 4.0, 10.0, None):
        V.noter(s, "Darija", midi)
    V.noter(1.0, "Français", midi - 86_400)                                  # la veille : pas compté aujourd'hui
    r = V.resume_du_jour(midi, attente_max=12)
    assert (r["nombre"], r["arrivees"], r["manquees"], r["moyenne"], r["mediane"], r["pire"], r["au_dela"]) == \
        (5, 4, 1, 4.8, 4.0, 10.0, 1)
    texte = V.phrase(r, 12)
    assert "5 voix demandée(s), 4 arrivée(s)" in texte and "pire cas 10.0 s" in texte and "allonger" in texte
    assert V.phrase(None, 12).startswith("Pas encore de voix") and I.ATTENTE_MAX_VOIX_S == V.ATTENTE_MAX_VOIX_S


def test_tendance_sur_cinq_ans_quand_les_annees_vont_dans_le_meme_sens():
    """Séance du 25/12/2026 : cinq années de suite dans le même sens → « (en baisse depuis 2021) » ; un sens qui
    change, une année stable ou manquante → rien."""
    from ia_aissa.lecture import evolution_sur_un_an
    baisse = ("HCP — Taux de chômage (%) — Ensemble, Total : dernier chiffre publié : 12,9 (2025) ; avant : 13,3 (2024) ; "
              "13,6 (2023) ; 14 (2022) ; 14,2 (2021) ; 11 (2020) (lu le 24/12/2026).")
    assert evolution_sur_un_an(baisse, "taux de chômage") == \
        " → **-0,4 point(s) par rapport à 2024** (en baisse depuis 2021)"
    hausse = "CNSS — Salariés — Total : dernier chiffre publié : 5 (2025) ; avant : 4 (2024) ; 3 (2023) ; 2 (2022) ; 1 (2021)."
    assert evolution_sur_un_an(hausse, "salariés").endswith("(en hausse depuis 2021)")
    trimestres = ("HCP — Chômage (%) — Total : dernier chiffre publié : 12 (T4-2025) ; avant : 13 (T4-2024) ; 14 (T4-2023) ; "
                  "15 (T4-2022) ; 16 (T4-2021) ; 9 (T3-2025).")
    assert evolution_sur_un_an(trimestres, "chômage").endswith("(en baisse depuis T4-2021)")
    for autre in ["13 (2023) ; 14 (2022) ; 12 (2021)", "13,3 (2023) ; 14 (2022) ; 14,2 (2021)", "13,6 (2023) ; 14,2 (2021)"]:
        ligne = f"HCP — Taux (%) — Total : dernier chiffre publié : 12,9 (2025) ; avant : 13,3 (2024) ; {autre}."
        assert evolution_sur_un_an(ligne, "taux") == " → **-0,4 point(s) par rapport à 2024**", autre


def test_donnees_maroc_signale_les_jeux_sans_fichier_xlsx(tmp_path):
    """Séance du 24/12/2026 : les jeux du catalogue sans XLSX (ancien XLS, PDF, aucun fichier) sont comptés et
    nommés dans le bilan, et l'administration les montre."""
    import datetime
    import json
    import openpyxl
    from streamlit.testing.v1 import AppTest
    from ia_aissa import donnees_maroc as D
    from ia_aissa.memoire import Memoire

    class FauxBrouteur:
        def visiter(self, url, params=None):
            if params["fq"] != "organization:haut-commissariat-au-plan":
                return json.dumps({"result": {"results": []}})
            return json.dumps({"result": {"results": [
                {"name": "lisible", "title": "Population", "resources": [{"format": "XLSX", "url": "https://x/a.xlsx"}]},
                {"name": "vieux", "title": "Emploi 2010", "resources": [{"format": "xls", "url": "https://x/b.xls"},
                                                                       {"format": "PDF", "url": "https://x/b.pdf"}]},
                {"name": "meta", "title": "Prix", "resources": [{"format": "XLSX", "url": "https://x/metadata.xlsx"}]},
                {"name": "vide", "title": "Logement", "resources": []}]}})

        def telecharger(self, url, chemin, max_octets=None):
            w = openpyxl.Workbook()
            w.active.append(["Région", "Milieu", 2025, 2024])
            w.active.append(["Ensemble", "Total", 10, 9])
            w.save(chemin)

    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    bilan = D.repas_donnees_maroc(mem, FauxBrouteur(), datetime.date(2026, 12, 24))
    assert bilan["nb_sans_xlsx"] == 3 and len(bilan["tableaux"]) == 1
    assert {"institution": "HCP", "titre": "Emploi 2010", "formats": "PDF, XLS"} in bilan["sans_xlsx"]
    assert {"institution": "HCP", "titre": "Logement", "formats": "aucun fichier"} in bilan["sans_xlsx"]

    def page():
        import streamlit as st
        from ia_aissa.espace_admin import jeux_sans_xlsx
        jeux_sans_xlsx(st.session_state["bilan"])
    at = AppTest.from_function(page, default_timeout=60)    # le premier import de pandas peut être lent
    at.session_state["bilan"] = {**bilan, "nb_sans_xlsx": 70}
    at.run()
    assert not at.exception
    assert at.expander[0].label == "📄 Jeux du catalogue sans fichier XLSX, donc non lus (70)"
    assert "Les 3 premiers sur 70." in [c.value for c in at.caption]


def test_donnees_maroc_relit_une_fois_les_tableaux_de_l_ancien_format(tmp_path):
    """Les tableaux lus avant le format « dernier chiffre publié » sont relus une fois, en plus de la rotation."""
    import datetime
    import json
    import openpyxl
    from ia_aissa import donnees_maroc as D
    from ia_aissa.memoire import Memoire

    class FauxBrouteur:
        lus = []

        def visiter(self, url, params=None):
            if params["fq"] != "organization:haut-commissariat-au-plan":
                return json.dumps({"result": {"results": []}})
            return json.dumps({"result": {"results": [
                {"name": f"jeu{i}", "title": f"Population {i}", "license_title": "ODbL",
                 "resources": [{"format": "XLSX", "url": f"https://data.gov.ma/x/jeu{i}.xlsx"}]} for i in range(5)]}})

        def telecharger(self, url, chemin, max_octets=None):
            self.lus.append(url.rsplit("/", 1)[1])
            w = openpyxl.Workbook()
            w.active.append(["Région", "Milieu", 2025, 2024])
            w.active.append(["Ensemble", "Total", 10, 9])
            w.save(chemin)

    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    ancien = "HCP — Population 1 — Ensemble, Total : 9 (2024) ; 10 (2025)."
    mem.garder_passages("IA AISSA", f"HCP — Population 1 ({D.LICENCE})", [ancien])
    mem.definir_reglage("donnees_maroc:lus", json.dumps({"jeu1": "2026-11-01", "jeu2": "2026-11-01",
                                                         "jeu3": "2026-11-20", "disparu": "2026-11-01"}))
    b = FauxBrouteur()
    bilan = D.repas_donnees_maroc(mem, b, datetime.date(2026, 12, 3), max_tableaux=1)
    assert b.lus == ["jeu0.xlsx", "jeu1.xlsx", "jeu2.xlsx"]          # la rotation (jamais lu), puis les anciens
    assert bilan["reformates"] == 2 and bilan["a_reformater"] == 0     # jeu3, lu après le changement : pas relu
    textes = [p["texte"] for p in mem.passages()]
    assert ancien not in textes and any("Population 1" in t and "dernier chiffre publié : 10 (2025)" in t
                                        for t in textes)
    b.lus.clear()
    D.repas_donnees_maroc(mem, b, datetime.date(2026, 12, 10), max_tableaux=1)
    assert b.lus == ["jeu4.xlsx"]                                       # une seule fois
    from ia_aissa.lecture import comparaison_annees, repondre_par_lecture
    date = [t for t in textes if "Population 1" in t and "dernier chiffre" in t][0]   # séance du 24/12/2026
    assert date.endswith("avant : 9 (2024) (lu le 03/12/2026).")       # la date de lecture, à la fin de la ligne
    assert "de 2024 à 2025 : +1" in comparaison_annees(date, "population 1 en 2025 par rapport à 2024")
    reponse = repondre_par_lecture("population 4 ensemble total", mem)["reponse"]
    assert "avant : 9 (2024) (lu le 10/12/2026)" in reponse          # la ligne entière, jusqu'à sa date de lecture
    from ia_aissa.lecture import phrases_utiles
    assert phrases_utiles("Le taux est fixé par la loi ; il change chaque année selon le budget voté.", "taux")[0] \
        == "Le taux est fixé par la loi ;"                               # une phrase ordinaire : toujours coupée


def test_heure_du_maroc_dans_le_chat_et_date_du_jour_marocaine():
    """« Quelle heure est-il ? » : l'heure légale du Maroc avec son fuseau, jamais l'horloge UTC du serveur."""
    import datetime
    from ia_aissa import chrono
    from ia_aissa.espace import intention
    from ia_aissa.pensee import penser
    utc = datetime.timezone.utc
    ete = datetime.datetime(2026, 6, 1, 23, 30, tzinfo=utc).timestamp()      # GMT+1 : déjà le 2 juin au Maroc
    hiver = datetime.datetime(2026, 12, 1, 9, 5, tzinfo=utc).timestamp()
    assert chrono.aujourdhui_au_maroc(ete) == datetime.date(2026, 6, 2)
    assert chrono.reponse_heure("quelle heure est-il ?", ete) == \
        "Il est **00:30**, heure du Maroc (GMT+1) — nous sommes le mardi 2 juin 2026."
    assert chrono.reponse_heure("Il est quelle heure ?", hiver) == \
        "Il est **09:05**, heure du Maroc (GMT) — nous sommes le mardi 1er décembre 2026."
    assert chrono.reponse_heure("à quelle heure ferme la CNSS ?", hiver) is None
    assert chrono.reponse_heure("quelle heure pour 3 rendez-vous ?", hiver) is None
    assert chrono.reponse_heure("bonjour", hiver) is None
    assert intention("quelle heure est-il ?") == "heure"
    assert "heure du Maroc" in penser("quelle heure est-il ?")[0]


def test_temps_de_reponse_separe_le_grand_moteur_de_la_pensee_propre():
    """Dans une réponse, l'attente du grand moteur est comptée à part : l'alerte 🐌 dit qui ralentit."""
    import time
    from ia_aissa import chrono
    chrono.reinitialiser()
    try:
        with chrono.Chrono("Chat") as c:
            chrono.marquer_reponse()
            with chrono.appel_moteur():
                time.sleep(0.05)
        assert c.moteur >= 0.04
        p = chrono.parts("Chat" + chrono.SUFFIXE_REPONSE)
        assert p["n"] == 1 and p["moteur_p95"] >= 0.04 and p["part_moteur"] > 0.5
        with chrono.appel_moteur():                           # hors d'une réponse : rien à compter, pas d'erreur
            pass
        chrono.reinitialiser()
        maintenant = 1_800_000_000.0
        for i in range(10):                                   # 20 s dont 18 s de grand moteur
            chrono.enregistrer("Lent" + chrono.SUFFIXE_REPONSE, 20.0, maintenant - i)
            chrono._PARTS.setdefault("Lent" + chrono.SUFFIXE_REPONSE, __import__("collections").deque()).append(
                (maintenant - i, 20.0, 18.0))
        alerte = next(a for a in chrono.alertes(maintenant) if a.startswith("🐌"))
        assert "Grand moteur : 18.0 s, pensée propre : 2.0 s" in alerte and "90 %" in alerte
        assert "c'est le grand moteur (appel réseau) qui ralentit" in alerte
        assert chrono.coupable({"part_moteur": 0.2}).startswith("la pensée propre")
        t = chrono.tableau().set_index("Page")
        assert t.loc["Lent" + chrono.SUFFIXE_REPONSE, "Part du grand moteur"] == "90 %"
    finally:
        chrono.reinitialiser()


def test_calendrier_inscription_taxe_professionnelle_et_chomage_d_etablissement():
    """Loi 47-06 : inscription à la taxe professionnelle dans les 30 jours (art. 12) la première année, puis chaque
    31 janvier la déclaration de chômage d'établissement (art. 15, TP et TSC), seulement en cas de chômage."""
    import datetime
    from ia_aissa.obligations import calendrier
    debut = datetime.date(2026, 3, 15)
    t = calendrier("Société (SARL)", 2026, debut, 1_000_000, 0, 0, 0,
                   aujourdhui=datetime.date(2026, 3, 16))["tableau"]
    inscription = t[t["Obligation"].str.contains("déclaration d'inscription")]
    assert list(inscription["Date limite"]) == ["14/04/2026"]
    assert "art. 12" in inscription.iloc[0]["Base légale"]
    assert not t["Obligation"].str.contains("chômage").any()            # pas d'année précédente à déclarer
    t = calendrier("Société (SARL)", 2027, debut, 1_000_000, 0, 0, 0,
                   aujourdhui=datetime.date(2027, 1, 2))["tableau"]
    chomage = t[t["Obligation"].str.contains("chômage d'établissement")]
    assert list(chomage["Date limite"]) == ["31/01/2027"]
    assert "ADC180" in chomage.iloc[0]["Obligation"] and "en 2026" in chomage.iloc[0]["Obligation"]
    assert "art. 15" in chomage.iloc[0]["Base légale"]
    assert not t["Obligation"].str.contains("déclaration d'inscription").any()
    ae = calendrier("Personne physique — auto-entrepreneur", 2027, debut, 100_000, 0, 0, 0,
                    aujourdhui=datetime.date(2027, 1, 2))["tableau"]
    assert not ae["Obligation"].str.contains("chômage|inscription").any()


def test_rappel_du_tableau_du_profit_foncier_des_mars(tmp_path):
    """L'arrêté des coefficients de réévaluation paraît en février : dès mars, l'administration rappelle d'ajouter le
    tableau des ventes de l'année tant qu'il manque ; plus de rappel une fois ajouté."""
    import datetime
    from ia_aissa import coefficients_fonciers as CF
    from ia_aissa import parametres as P
    from ia_aissa.memoire import Memoire
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    assert CF.alerte(mem, datetime.date(2026, 3, 1)) is None                 # tableau 2026 dans le code
    assert CF.alerte(mem, datetime.date(2027, 2, 27)) is None                # février : l'arrêté peut encore paraître
    rappel = CF.alerte(mem, datetime.date(2027, 3, 1))
    assert "ventes de 2027" in rappel and "celui de 2026" in rappel
    assert rappel in P.alertes(mem, datetime.date(2027, 3, 1))
    tableau = "\n".join(f"{a} {CF.COEFFICIENTS_2026.get(a, 1.0) * 1.01:.3f}" for a in range(1946, 2027))
    try:
        CF.enregistrer_tableau(mem, 2027, tableau, "Arrêté de test")
        assert CF.alerte(mem, datetime.date(2027, 3, 1)) is None
    finally:
        CF._TABLEAUX.pop(2027, None)


def test_interets_des_comptes_courants_d_associes_taux_de_l_annee(tmp_path, monkeypatch):
    """Arrêté n° 231-26 (BO n° 7488, p. 259) : 2,15 % pour 2026. Capital entièrement libéré, sommes plafonnées au
    capital ; l'excédent est réintégré au résultat fiscal. Une année non lue : rien d'inventé."""
    from ia_aissa import taux_exercice as TE
    from ia_aissa.espace import intention
    from ia_aissa.pensee import penser
    r = TE.interets_comptes_courants(2_000_000, 0.05, 2026, 1_000_000)
    assert (r["verses"], r["deductibles"], r["reintegres"]) == (100_000, 21_500, 78_500)
    assert r["pourquoi"] == "sommes plafonnées au capital social ; taux ramené à 2,15 %"
    assert TE.interets_comptes_courants(500_000, 0.02, 2026, 1_000_000)["reintegres"] == 0
    assert TE.interets_comptes_courants(500_000, 0.02, 2026, 1_000_000, capital_libere=False)["reintegres"] == 10_000
    assert TE.interets_comptes_courants(500_000, 0.02, 2019, 1_000_000) is None
    assert intention("taux des comptes courants d'associés 2026 ?") == "comptes_courants"
    reponse = penser("quel est le taux des intérêts des comptes courants d'associés en 2026 ?")[0]
    assert "2,15 %" in reponse and "231-26" in reponse and "entièrement libéré" in reponse
    assert "pas encore lu l'arrêté qui fixe le taux de 2024" in penser("compte courant d associé 2024")[0]
    from streamlit.testing.v1 import AppTest
    from ia_aissa.partage import memoire
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")
    import ia_aissa.parole as P
    monkeypatch.setattr(P, "synthetiser", lambda t, l: b"ID3")
    try:
        at = AppTest.from_file(str(RACINE / "controle_gestion_ia.py"), default_timeout=300).run()
        liste = at.sidebar.selectbox[0]
        liste.select(next(o for o in liste.options if o.endswith("IS (impôt sur les sociétés)"))).run()
        at.number_input(key="is_ben").set_value(1_000_000.0).run()
        at.number_input(key="is_cca_capital").set_value(1_000_000.0).run()
        at.number_input(key="is_cca_taux").set_value(5.0).run()
        at.number_input(key="is_cca_avances").set_value(2_000_000.0).run()
        texte = " ".join(str(getattr(e, "value", "")) for e in list(at.markdown) + list(at.table) + list(at.dataframe))
        texte = texte.replace(" ", " ").replace("\xa0", " ")
        assert not at.exception and "78 500 DH" in texte and "1 078 500 DH" in texte
        at.selectbox(key="is_ex").select(2025).run()
        assert not at.exception and not any(n.key == "is_cca_avances" for n in at.number_input)
    finally:
        memoire.clear()


def test_scenarios_a_arbitrage_montrent_les_deux_criteres_opposes():
    """Acheter ou louer, masse salariale : pas de verdict unique ; le gagnant de chacun des deux critères, et l'aveu
    qu'ils s'opposent quand ce n'est pas le même scénario."""
    from ia_aissa.scenarios import ARBITRAGES, rapport_comparaison, verdict, verdict_plusieurs
    a = {"resultats": {"Mensualité": "5 000 DH", "Patrimoine du propriétaire après 20 ans": "1 800 000 DH"}}
    b = {"resultats": {"Mensualité": "6 000 DH", "Patrimoine du propriétaire après 20 ans": "2 000 000 DH"}}
    phrase = verdict("Acheter ou louer", a, b)
    assert phrase.startswith("⚖️ Deux critères s'opposent")
    assert "l'effort mensuel (mensualité du crédit), le scénario A" in phrase
    assert "le patrimoine du propriétaire à la fin, le scénario B" in phrase
    m = lambda surcout, gain: {"resultats": {"Surcoût pour l'entreprise": f"{surcout} DH",
                                             "Gain net annuel par salarié": f"{gain} DH"}}
    trois = [("A", m("100 000", "5 000")), ("B", m("80 000", "6 000")), ("C", m("90 000", "5 500"))]
    assert verdict_plusieurs("Masse salariale et augmentation", trois).startswith(
        "🏆 Le scénario B l'emporte sur les deux critères")
    egal = verdict("Masse salariale et augmentation", m("80 000", "5 000"), m("80 000", "6 000"))
    assert "égalité" in egal and "le gain net de chaque salarié, le scénario B" in egal
    assert verdict("Masse salariale et augmentation", m("80 000", "5 000"), {"resultats": {}}) is None
    assert set(ARBITRAGES) == {"Masse salariale et augmentation", "Acheter ou louer"}
    base = {"categorie": "Immobilier", "numero": "R-1", "entrees": {"Prix": "1 000 000 DH"}, "references": ["x"],
            "annee": 2026}
    rc = rapport_comparaison("Acheter ou louer", {**base, **a}, {**base, **b, "numero": "R-2"})
    assert rc["resultats"]["Arbitrage"].startswith("Deux critères s'opposent")


def test_scenarios_nommes_et_gardes_d_une_visite_a_l_autre(tmp_path, monkeypatch):
    """« banque X », « banque Y » au lieu de A et B ; les scénarios gardés reviennent à la visite suivante (même
    personne), et « Oublier » les efface aussi de la base."""
    from streamlit.testing.v1 import AppTest
    from ia_aissa.scenarios import a_garder, charger_scenarios, etiquettes, verdict
    assert etiquettes([{"nom_scenario": "banque X"}, {"nom_scenario": ""}, {"nom_scenario": "banque X"}]) == \
        ["A", "B", "C"]                                                             # deux fois le même nom : lettres
    assert etiquettes([{"nom_scenario": " banque X "}, {}]) == ["banque X", "B"]
    assert "tableau" not in a_garder({"numero": "1", "tableau": object()}, "x" * 50) and \
        len(a_garder({}, "x" * 50)["nom_scenario"]) == 30
    sc = lambda v: {"resultats": {"Total remboursé": v}}
    assert verdict("Crédit (échéancier)", sc("10 DH"), sc("8 DH"), ("banque X", "banque Y")).startswith(
        "🏆 Le scénario banque Y est le plus avantageux")
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")

    def page():
        import streamlit as st
        from ia_aissa.espace_simulations import afficher
        from ia_aissa.partage import memoire
        st.session_state["utilisateur"] = "Visiteur test"
        afficher("Crédit (échéancier)", memoire())

    from ia_aissa.partage import memoire
    try:
        at = AppTest.from_function(page, default_timeout=300).run()
        at.text_input(key="nom_scenario_Crédit (échéancier)_0").input("banque X").run()
        next(b for b in at.button if b.key == "garder_A_Crédit (échéancier)").click().run()
        at.number_input(key="cr_cap").set_value(300_000.0).run()
        at.text_input(key="nom_scenario_Crédit (échéancier)_1").input("banque Y").run()
        assert not at.exception and any("Scénario banque X ou scénario banque Y" in m.value for m in at.markdown)
        t = at.dataframe[-1].value
        assert {"Scénario banque X", "Scénario banque Y", "Écart (banque Y − banque X)"} <= set(t.columns)
        assert any("Le scénario banque X est le plus avantageux" in m.value for m in at.success)
        gardes = charger_scenarios(memoire(), "Visiteur test", "Crédit (échéancier)")
        assert [g["nom_scenario"] for g in gardes] == ["banque X"]
        suivante = AppTest.from_function(page, default_timeout=300).run()          # nouvelle visite
        assert suivante.session_state["scenario_A_Crédit (échéancier)"]["nom_scenario"] == "banque X"
        next(b for b in suivante.button if b.key == "oublier_A_Crédit (échéancier)").click().run()
        assert charger_scenarios(memoire(), "Visiteur test", "Crédit (échéancier)") == []
    finally:
        memoire.clear()


def test_une_lecture_qui_n_a_qu_un_mot_commun_ne_repond_pas(tmp_path):
    """Séance du 29/12/2026 : « l'employeur peut-il renvoyer un employé sans motif » ne reçoit plus un passage sur les
    pourboires qui ne partage que la famille « employ- » ; les cerveaux reprennent la main (Code du travail)."""
    import json
    from ia_aissa.lecture import repondre_par_lecture, une_seule_famille
    from ia_aissa.memoire import Memoire
    from ia_aissa.pensee import penser
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    mem.garder_passages("IA AISSA", "Code général des impôts — exemple", [
        "Sont exonérés les pourboires que l'employé reçoit de la clientèle sans passer par la paie de l'employeur ; "
        "les indemnités de déplacement versées par l'employeur sont également exonérées dans la limite des frais réels."])
    question = "l'employeur peut-il renvoyer un employé sans motif"
    assert une_seule_famille(question, mem.passages()[0]["texte"])
    assert repondre_par_lecture(question, mem) is None
    reponse = penser(question, mem)[0]
    assert "pourboires" not in reponse and "Code du travail" in reponse
    # deux familles en commun : la lecture répond toujours
    assert repondre_par_lecture("indemnités de déplacement de l'employé", mem) is not None
    assert not une_seule_famille("pourboires", "rien")                     # question d'une ou deux familles : pas jugée
    # le bloc « 📚 » de la bibliothèque suit la même règle (vu en ligne le 29/12/2026 : « Employeur : … le voyageur,
    # représentant et placier lié à un seul employeur … »)
    mem.garder_digestion("IA AISSA", "Code général des impôts — exemple", "fiscalite",
                         json.dumps([{"nom": "Employeur", "explication": "Le représentant lié à un seul employeur peut "
                                                                         "demander à être imposé suivant le barème."}]),
                         "", 0.9)
    assert "représentant" not in penser(question, mem)[0]


def test_l_eleve_choisit_sa_phrase_a_travailler(tmp_path, monkeypatch):
    """Séance du 29/12/2026 : « apprends-moi à dire : … » ouvre l'atelier noté sur la phrase de l'élève, dans la langue
    nommée ou reconnue, lue par voix_de_la_phrase ; sans « : » ni guillemets, rien ne change (une traduction)."""
    from streamlit.testing.v1 import AppTest
    from ia_aissa.espace import intention
    from ia_aissa.langues import phrase_choisie, voix_de_la_phrase
    assert phrase_choisie("apprends-moi à dire : wach kayn chi bank 9rib ?") == ("wach kayn chi bank 9rib", "Darija")
    assert phrase_choisie("Apprends-moi à dire en anglais : I would like to open an account") == \
        ("I would like to open an account", "English")
    assert phrase_choisie("comment prononcer « مرحبا بكم في المكتب »") == ("مرحبا بكم في المكتب", "Arabe")
    assert phrase_choisie("je veux dire : bonjour, je voudrais payer ma facture") == \
        ("bonjour, je voudrais payer ma facture", "Français")
    for sans in ["apprends-moi à dire bonjour en anglais", "apprends-moi à parler darija", "apprends-moi à dire :",
                 "apprends-moi à dire : " + "x " * 150]:
        assert phrase_choisie(sans) is None, sans
    for texte in ["je veux dire : 3afak 3tini lfactura", "comment dire « thank you very much »", "kifach ngoul shukran"]:
        assert intention(texte) == "prononciation", texte
    assert voix_de_la_phrase("I would like to open an account", "English") == "en-US"
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")
    at = AppTest.from_file(str(RACINE / "controle_gestion_ia.py"), default_timeout=300).run()
    at.chat_input[0].set_value("apprends-moi à dire : wach kayn chi bank 9rib ?").run()
    assert not at.exception
    dernier = at.session_state["affichage"][-1]
    atelier = [e for e in dernier.get("elements", []) if e.get("type") == "atelier"]
    assert atelier and atelier[0]["phrase"] == "wach kayn chi bank 9rib" and atelier[0]["langue"] == "Darija"
    assert atelier[0]["suivi"] and dernier["texte"].startswith("Ta phrase, en Darija")


def test_atelier_affiche_la_moyenne_par_theme(tmp_path, monkeypatch):
    """Séance du 30/12/2026 : sous l'atelier noté, la moyenne par thème et le thème à travailler."""
    import json
    from streamlit.testing.v1 import AppTest
    from ia_aissa.langues import phrases_du_theme
    from ia_aissa.memoire import Memoire
    from ia_aissa import partage
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")
    partage.memoire.clear()             # mémoire mise en cache par un test précédent : l'appli lira bien celle-ci
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    for i, (theme, score) in enumerate([("banque", 70), ("banque", 74), ("douane", 45)]):
        mem.definir_reglage(f"prononciation:Aissa:{1_700_000_000_000 + i}", json.dumps(
            {"langue": "Darija", "score": score, "phrase": phrases_du_theme(theme)[i % 2][0]}))
    at = AppTest.from_file(str(RACINE / "controle_gestion_ia.py"), default_timeout=300)
    at.session_state["utilisateur"] = at.session_state["authentifie"] = "Aissa"
    at.run()
    at.chat_input[0].set_value("apprends-moi le darija").run()
    assert not at.exception
    ligne = [c.value for c in at.caption if c.value.startswith("Par thème")]
    assert ligne == ["Par thème (derniers essais) : douane 45/100 (1 essai) · banque 72/100 (2 essais) — à travailler : "
                     "douane (« apprends-moi le darija de la douane »)."]


def test_nettoyer_les_fichiers_d_index_inutilises(tmp_path, monkeypatch):
    """Séance du 30/12/2026 : les fichiers d'index qui n'ont servi depuis 7 jours (autre base, autre visibilité,
    enregistrement interrompu) sont effacés, une fois par jour ; celui qui sert et les autres fichiers restent."""
    import os
    import tempfile
    import time
    from ia_aissa import lecture
    from ia_aissa.memoire import Memoire
    dossier = tmp_path / "ia_aissa_index"
    dossier.mkdir()
    vieux = time.time() - 8 * 86400
    for nom in ["index_ancienne_base.npz", "index_visiteur_parti.npz", "index_x.npz.123.tmp.npz",
                "index_recent.npz", "autre_fichier.txt"]:
        (dossier / nom).write_bytes(b"x")
    for nom in ["index_ancienne_base.npz", "index_visiteur_parti.npz", "index_x.npz.123.tmp.npz", "autre_fichier.txt"]:
        os.utime(dossier / nom, (vieux, vieux))
    assert sorted(lecture.nettoyer_index(str(dossier))) == ["index_ancienne_base.npz", "index_visiteur_parti.npz",
                                                            "index_x.npz.123.tmp.npz"]
    assert sorted(os.listdir(dossier)) == ["autre_fichier.txt", "index_recent.npz"]
    assert lecture.nettoyer_index(str(dossier / "absent")) == []
    # dans fichier_index : le fichier qui sert est rafraîchi, jamais effacé ; le nettoyage passe une fois par jour
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(tmp_path))
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    mem.persistante = True
    chemin, _ = lecture.fichier_index(mem, None)
    open(chemin, "wb").write(b"x")
    os.utime(chemin, (vieux, vieux))
    (dossier / "index_oublie.npz").write_bytes(b"x")
    os.utime(dossier / "index_oublie.npz", (vieux, vieux))
    lecture._NETTOYAGE.clear()
    assert lecture.fichier_index(mem, None)[0] == chemin
    assert os.path.exists(chemin) and time.time() - os.path.getmtime(chemin) < 60
    assert lecture._NETTOYAGE["effaces"] == ["index_oublie.npz"]
    (dossier / "index_demain.npz").write_bytes(b"x")
    os.utime(dossier / "index_demain.npz", (vieux, vieux))
    lecture.fichier_index(mem, None)
    assert (dossier / "index_demain.npz").exists()                    # déjà nettoyé aujourd'hui
    lecture._NETTOYAGE.clear()


def test_la_voix_dit_la_bulle_et_ecouter_la_suite(tmp_path, monkeypatch):
    """Séance du 31/12/2026 : la voix dit la même partie que la bulle (extrait_bulle) ; sous « 📖 Lire la suite »,
    « 🔊 Écouter la suite » fait dire la suite à l'alien sans changer sa bulle."""
    from streamlit.testing.v1 import AppTest
    import ia_aissa.interface as I
    from ia_aissa.avatar import extrait_bulle
    from ia_aissa.parole import extrait_a_lire
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")
    monkeypatch.setattr(I, "_PANNE_VOIX", {"echecs": 0, "jusqu_a": 0.0})
    I._VOIX_GARDEES.clear()
    dits = []

    def synthese(texte, langue):
        dits.append(texte)
        return b"ID3-" + str(len(dits)).encode()
    monkeypatch.setattr(I, "synthetiser", synthese)
    at = AppTest.from_file(str(RACINE / "controle_gestion_ia.py"), default_timeout=300).run()
    dits.clear()                                                         # le salut d'accueil
    at.chat_input[0].set_value("cotisation minimale 2021 sur 2 000 000 dh").run()
    assert not at.exception
    parole = at.session_state["parole"]
    bulle, suite = extrait_bulle(parole["texte"])
    assert suite                                                         # une réponse plus longue que la bulle
    entendu = " ".join(dits)
    assert entendu.split()[:4] == extrait_a_lire(bulle).split()[:4]
    assert extrait_a_lire(suite).split()[-3] not in " ".join(entendu.split()[-3:])   # la voix s'arrête avec la bulle
    dits.clear()
    bouton = [b for b in at.button if b.label == "🔊 Écouter la suite"]
    assert len(bouton) == 1
    bouton[0].click().run()
    assert not at.exception
    assert " ".join(dits).split()[:3] == extrait_a_lire(suite).split()[:3]       # la suite, cette fois
    assert at.session_state["parole"]["texte"] == parole["texte"]              # la bulle ne change pas
    I._VOIX_GARDEES.clear()


def test_legendes_pilules_et_boutons_contraste_au_moins_4_5():
    """Séance du 31/12/2026, mesuré dans Chromium (1200 et 390 px) : légendes #475569 (6,5:1 et plus), pilule du rôle
    #0369a1 (5,2:1), indicateur de méta-conscience #0f172a (16:1). Corrigés : la pilule active « 💬 Chat avec IA
    AISSA » (couleur principale #0284c7 : 3,4:1) et le texte blanc de « 🔊 Écouter IA AISSA » sur le haut clair de son
    dégradé (#38bdf8 : 2,1:1)."""
    import re as _re
    from ia_aissa.avatar import avatar
    from ia_aissa.interface import STYLE, contraste
    from ia_aissa import voix
    fonds = ("#ffffff", "#f7f9ff", "#e6f2fa")                  # champ blanc, page, teinte bleue des pilules
    principale = _re.search(r'primaryColor = "(#[0-9a-f]{6})"', (RACINE / ".streamlit" / "config.toml").read_text())
    legende = _re.search(r'stCaptionContainer"\] \{ color: (#[0-9a-f]{6})', STYLE).group(1)
    role = _re.search(r'\.role \{[^}]*?color:(#[0-9a-f]{6})', STYLE).group(1)
    for couleur in (principale.group(1), legende, role):
        assert min(contraste(couleur, f) for f in fonds) >= 4.5, couleur
    assert contraste("#ffffff", principale.group(1)) >= 4.5                # texte blanc des boutons principaux
    page = avatar("Bonjour", None, "fr-FR", None, "image/png")
    degrades = [d for source in (page, open(voix.__file__, encoding="utf-8").read()) for d in _re.findall(
        r"linear-gradient\(180deg, ?(#[0-9a-f]{6}), ?(#[0-9a-f]{6})\)[^\"]*?color: ?#fff", source)]
    assert len(degrades) == 2                                              # « Écouter IA AISSA » et l'atelier de voix
    for degrade in degrades:
        assert min(contraste("#ffffff", c) for c in degrade) >= 4.5, degrade
    assert _re.search(r'id="ecouter"[^>]*linear-gradient\(180deg,(#[0-9a-f]{6})', page).group(1) == "#0369a1"


def test_simulation_is_2020_2021_bareme_progressif(tmp_path, monkeypatch):
    """Séance du 01/01/2027 : exercices 2020 et 2021, barème progressif du CGI 2021 (art. 19-I, LF 70-19 : exercices
    ouverts à compter du 1er janvier 2020), calculé tranche par tranche et non en taux unique."""
    from ia_aissa import taux_exercice as TE
    r = TE.is_par_tranches(5_000_000, 2020)
    assert r["is"] == 30_000 + 140_000 + 1_240_000 and round(r["taux"], 3) == .282       # 10 %, 20 %, 31 %
    assert [t[0] for t in r["tranches"]] == ["jusqu'à 300 000 DH", "300 001 DH à 1 000 000 DH",
                                             "au-delà de 1 000 000 DH"]
    assert TE.is_par_tranches(800_000, 2021)["is"] == 130_000
    assert TE.is_par_tranches(5_000_000, 2021, "industriel")["is"] == 170_000 + 4_000_000 * .28
    assert TE.is_par_tranches(150_000_000, 2021, "industriel")["tranches"][-1][2] == .31   # ≥ 100 MDH : 31 %
    assert TE.is_par_tranches(5_000_000, 2020, "plafonné")["is"] == 170_000 + 4_000_000 * .20
    assert TE.is_par_tranches(1_000_000, 2020, "crédit/assurance")["is"] == 370_000
    assert "2021" in TE.is_par_tranches(1_000_000, 2020, "zai/cfc")["regle"]              # ZAI : dès 2021
    assert TE.is_par_tranches(1_000_000, 2022) is None and TE.is_par_tranches(1_000_000, 2019) is None
    assert TE.is_par_tranches(0, 2020)["is"] == 0
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")
    import ia_aissa.parole as P
    monkeypatch.setattr(P, "synthetiser", lambda t, l: b"ID3")
    at = AppTest.from_file(str(RACINE / "controle_gestion_ia.py"), default_timeout=300).run()
    liste = at.sidebar.selectbox[0]
    liste.select(next(o for o in liste.options if o.endswith("IS (impôt sur les sociétés)"))).run()
    at.selectbox(key="is_ex").select(2020).run()
    at.number_input(key="is_ben").set_value(5_000_000.0).run()
    texte = " ".join(str(getattr(e, "value", "")) for e in list(at.markdown) + list(at.caption) + list(at.table)
                     + list(at.dataframe)).replace(" ", " ")
    assert not at.exception
    assert "1 410 000 DH" in texte and "28,2 %" in texte
    assert "Tranche au-delà de 1 000 000 DH : 4 000 000 DH × 31 % = 1 240 000 DH" in texte
    assert "cgi2021-fr.pdf" in texte and "contribution sociale de solidarité" in texte
