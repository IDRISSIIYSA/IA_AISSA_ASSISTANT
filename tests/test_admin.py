import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ia_aissa import admin  # noqa: E402
from ia_aissa.memoire import Memoire  # noqa: E402


@pytest.fixture
def mem(tmp_path):
    return Memoire(f"sqlite:///{tmp_path / 'a.db'}")


def test_mots_de_passe_jamais_en_clair():
    e = admin.empreinte("secret-123")
    assert "secret-123" not in e and e.startswith("pbkdf2$")
    assert admin.verifier("secret-123", e) and not admin.verifier("autre", e) and not admin.verifier("x", None)


def test_premier_administrateur_puis_connexion(mem):
    assert not admin.admin_existe(mem)
    with pytest.raises(ValueError):
        admin.creer_admin(mem, "court")
    jeton = admin.creer_admin(mem, "motdepasse-aissa")
    assert admin.jeton_valide(mem, jeton) and not admin.jeton_valide(mem, "faux")
    with pytest.raises(PermissionError):
        admin.creer_admin(mem, "un-intrus-123")                 # un seul administrateur
    assert admin.connexion_admin(mem, "mauvais") is None
    nouveau = admin.connexion_admin(mem, "motdepasse-aissa")
    assert admin.jeton_valide(mem, nouveau) and not admin.jeton_valide(mem, jeton)   # l'ancien jeton expire
    admin.deconnexion(mem)
    assert not admin.jeton_valide(mem, nouveau)
    admin.changer_mot_de_passe(mem, "motdepasse-aissa", "nouveau-mdp-99")
    assert admin.connexion_admin(mem, "nouveau-mdp-99")


def test_cles_de_l_application_et_personnes_autorisees(mem):
    admin.definir_valeur_app(mem, "ANTHROPIC_API_KEY", " sk-ant-abcdefghijklmnop ")
    assert admin.valeur_app(mem, "ANTHROPIC_API_KEY") == "sk-ant-abcdefghijklmnop"
    assert admin.masquer("sk-ant-abcdefghijklmnop") == "sk-ant-…mnop"
    with pytest.raises(KeyError):
        admin.definir_valeur_app(mem, "MEMOIRE_URL", "x")      # seules les clés prévues sont réglables
    admin.definir_valeur_app(mem, "ANTHROPIC_API_KEY", None)
    assert admin.valeur_app(mem, "ANTHROPIC_API_KEY") is None
    admin.ajouter_utilisateur(mem, "Karim", "karim-123")
    assert admin.verifier_utilisateur(mem, "karim", "karim-123") == "Karim"
    assert admin.verifier_utilisateur(mem, "Karim", "faux") is None
    admin.retirer_utilisateur(mem, "Karim")
    assert admin.utilisateurs(mem) == {}


def test_repas_du_jour_montre_le_chemin_et_la_raison(tmp_path, monkeypatch):
    """Administration : pour le dernier repas, le chemin suivi (titres, article, articles liés) et la raison d'un
    échec ; les anciens repas, sans chemin noté, s'affichent sans erreur."""
    import json
    from streamlit.testing.v1 import AppTest
    from ia_aissa.memoire import Memoire
    url = f"sqlite:///{tmp_path / 'm.db'}"
    mem = Memoire(url)
    mem.definir_reglage("nourri:2026-12-01", json.dumps({"date": "2026-12-01", "lacune": "ancienne", "source": None,
                                                          "concepts": 0, "resolue": False, "moteur_utilise": False,
                                                          "essais": []}))
    mem.definir_reglage("nourri:2026-12-02", json.dumps(
        {"date": "2026-12-02", "lacune": "seisme magnitude", "source": "Wikipédia — Richter", "concepts": 3,
         "resolue": False, "moteur_utilise": False, "essais": [],
         "chemin": ["article « Séisme » : introuvable (absent)",
                    "article « Richter » : lu, la relecture ne retrouve pas la réponse"],
         "raison": "pas encore la réponse ; demain, l'article lié « Magnitude d'un séisme »"}, ensure_ascii=False))
    monkeypatch.setenv("MEMOIRE_URL", url)

    def page():
        from ia_aissa.espace_admin import repas_du_jour_admin
        from ia_aissa.partage import memoire
        repas_du_jour_admin(memoire())

    from ia_aissa.partage import memoire
    try:
        at = AppTest.from_function(page, default_timeout=120).run()
        assert not at.exception
        tableau = at.dataframe[0].value
        assert "Raison" in tableau.columns and tableau["Raison"].iloc[0].startswith("pas encore la réponse")
        assert any("1. article « Séisme » : introuvable" in m.value for m in at.markdown)
        assert any("Pourquoi ce n'est pas résolu : pas encore la réponse ; demain" in c.value for c in at.caption)
    finally:
        memoire.clear()                     # la mémoire de l'application ne garde pas cette base pour les tests suivants
