import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ia_aissa import reconnaissance as R  # noqa: E402
from ia_aissa.avatar import avatar  # noqa: E402
from ia_aissa.memoire import Memoire  # noqa: E402
from ia_aissa.visage import SALUTATIONS  # noqa: E402


def test_moment_de_la_journee_heure_du_maroc():
    f = R.FUSEAU
    assert [R.moment_de_la_journee(datetime(2026, 1, 5, h, tzinfo=f)) for h in (8, 14, 20, 23, 3)] == \
        ["matin", "apres_midi", "soir", "nuit", "nuit"]
    assert all(set(v) == {"matin", "apres_midi", "soir", "nuit"} for v in SALUTATIONS.values())


def test_qui_est_ce_et_memoire_des_visages(tmp_path):
    rng = np.random.default_rng(0)
    aissa, autre = rng.normal(size=128), rng.normal(size=128)
    mem = Memoire(f"sqlite:///{tmp_path / 'v.db'}")
    mem.ajouter_visage("Aissa", aissa / np.linalg.norm(aissa))
    proche = aissa + rng.normal(scale=0.3, size=128)
    assert R.qui_est_ce(proche / np.linalg.norm(proche), mem.visages_connus())[0] == "Aissa"
    assert R.qui_est_ce(autre / np.linalg.norm(autre), mem.visages_connus())[0] is None
    mem.oublier_visage("Aissa")
    assert mem.visages_connus() == {}


@pytest.mark.skipif(not (R.DOSSIER_MODELES / "face_recognition_sface_2021dec.onnx").exists(),
                    reason="modèles de vision non téléchargés")
def test_photo_sans_visage():
    import cv2
    noir = cv2.imencode(".jpg", np.zeros((200, 200, 3), np.uint8))[1].tobytes()
    assert R.Yeux().empreinte(noir) is None


def test_avatar_echappe_le_texte_et_porte_l_audio():
    h = avatar("<script>alert(1)</script> Bonjour", audio=b"ID3abc", code_voix="ar-MA")
    assert "<script>alert(1)</script>" not in h and "data:audio/mpeg;base64," in h and "Bonjour" in h
    assert 'src="data:image/png;base64,' in avatar("Salut", image=b"\x89PNG")


def test_suivi_de_la_prononciation_en_darija(tmp_path):
    from ia_aissa.langues import PHRASES_PRO_DARIJA
    from ia_aissa.memoire import Memoire
    from ia_aissa.voix import ATELIER_JS, noter_prononciation, suivi_prononciation
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    phrase = PHRASES_PRO_DARIJA[0][0]
    assert noter_prononciation(mem, "Aissa", "Darija", {"score": 62, "phrase": phrase, "quand": 1000})
    assert not noter_prononciation(mem, "Aissa", "Darija", {"score": 62, "phrase": phrase, "quand": 1000})  # une seule fois
    noter_prononciation(mem, "Aissa", "Darija", {"score": 81, "phrase": phrase, "quand": 2000})
    assert [e["score"] for e in suivi_prononciation(mem, "Aissa")] == [62, 81]
    assert suivi_prononciation(mem, "Autre") == []
    assert "setTriggerValue('score'" in ATELIER_JS and len(PHRASES_PRO_DARIJA) >= 30          # banque, administration, douane


def test_bulle_une_ligne_par_langue_et_remontee_au_premier_affichage():
    h = avatar("مسا الخير، كيداير؟ — Bon après-midi ! Je suis IA AISSA.", lecture_auto=False, en_haut=True)
    assert '<p dir="auto">مسا الخير، كيداير؟</p><p dir="auto">Bon après-midi ! Je suis IA AISSA.</p>' in h
    assert "stAppScrollToBottomContainer" in h and "stAppScrollToBottomContainer" not in avatar("x", lecture_auto=False)


def test_atelier_repetition_espacee_et_ecriture_arabe():
    """L'atelier redonne la phrase au score le plus faible (pas celle qu'on vient d'essayer) et l'écrit en arabe."""
    import random
    from ia_aissa.langues import ECRITURE_ARABE, PHRASES_PRO_DARIJA, SCORE_INCONNU, phrase_a_travailler
    assert set(ECRITURE_ARABE) == {p for p, _ in PHRASES_PRO_DARIJA}            # chaque phrase a son écriture arabe
    assert all(any("؀" <= c <= "ۿ" for c in a) for a in ECRITURE_ARABE.values())
    phrases = PHRASES_PRO_DARIJA[:3]
    (a, _), (b, _), (c, _) = phrases
    essais = [{"phrase": a, "score": 40}, {"phrase": b, "score": 90}, {"phrase": c, "score": 75}]
    assert phrase_a_travailler(essais, phrases, random.Random(0))[:1] == (a,)    # la plus faible (40)
    essais.append({"phrase": a, "score": 45})                                   # on vient de la travailler
    assert phrase_a_travailler(essais, phrases, random.Random(0))[0] == c       # elle attend : ensuite la plus faible
    assert phrase_a_travailler([], phrases, random.Random(1))[2] is None        # rien d'essayé : au hasard
    jamais = [{"phrase": b, "score": 90}, {"phrase": c, "score": 95}]
    assert phrase_a_travailler(jamais, phrases, random.Random(0))[0] == a and SCORE_INCONNU < 90


def test_mobile_360_paysage_et_bouton_remonter_a_l_alien():
    """Petits Android et paysage : règles dédiées ; bouton « remonter à l'alien » au-delà de SEUIL_REMONTER messages,
    dont la cible existe au-dessus de l'alien (vérifié aussi au navigateur : 360×740 et 740×360, sans débordement)."""
    import inspect
    from ia_aissa import interface
    source = inspect.getsource(interface)
    assert "@media (max-width: 380px)" in source and "@media (orientation: landscape) and (max-height: 500px)" in source
    assert interface.SEUIL_REMONTER == 6
    assert 'class="remonter-alien" href="#alien"' in source and '<div id="alien"></div>' in source
    assert "a.remonter-alien { position: fixed" in source and "prefers-reduced-motion" in source


def test_prononciation_notee_contre_les_deux_ecritures(tmp_path):
    """Le darija est transcrit en écriture arabe (ar-MA) : la note compare aux deux écritures (la meilleure compte),
    l'écriture lue est gardée, et les moyennes par écriture se comparent."""
    from ia_aissa.memoire import Memoire
    from ia_aissa.voix import ATELIER_JS, comparer_ecritures, noter_prononciation, suivi_prononciation
    assert "data.arabe" in ATELIER_JS and "score_arabe" in ATELIER_JS and "ecriture" in ATELIER_JS
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    noter_prononciation(mem, "Aissa", "Darija", {"score": 60, "phrase": "lclient ba9i ma khlsch", "quand": 1,
                                                 "ecriture": "latine"})
    noter_prononciation(mem, "Aissa", "Darija", {"score": 95, "phrase": "lclient ba9i ma khlsch", "quand": 2,
                                                 "ecriture": "arabe"})
    noter_prononciation(mem, "Aissa", "Darija", {"score": 85, "phrase": "lclient ba9i ma khlsch", "quand": 3,
                                                 "ecriture": "arabe"})
    noter_prononciation(mem, "Aissa", "Darija", {"score": 70, "phrase": "x", "quand": 4})   # ancien essai : latine
    essais = suivi_prononciation(mem, "Aissa")
    assert [e["ecriture"] for e in essais] == ["latine", "arabe", "arabe", "latine"]
    assert comparer_ecritures(essais) == {"latine": (65, 2), "arabe": (90, 2)}


def test_mot_rate_en_ecriture_arabe_avec_sa_forme_latine():
    """Lu en écriture arabe, chaque mot raté porte sa forme latine (« الخدمة — l'khedma ») : les deux écritures des 30
    phrases de l'atelier s'alignent mot à mot ; les hamzas (إ، ئ) ne coupent plus un mot en deux."""
    from ia_aissa.langues import ECRITURE_ARABE
    from ia_aissa.voix import ATELIER_JS, formes_latines, normaliser_mots
    assert normaliser_mots("إمتى الوثائق") == ["امتى", "الوثايق"]
    assert all(formes_latines(l, a) for l, a in ECRITURE_ARABE.items())
    assert formes_latines("chokran 3la l'khedma dyalkom", ECRITURE_ARABE["chokran 3la l'khedma dyalkom"]) == {
        "شكرا": "chokran", "على": "3la", "الخدمة": "l'khedma", "ديالكم": "dyalkom"}
    assert formes_latines("l'marchandise wslat f lw9t", ECRITURE_ARABE["l'marchandise wslat f lw9t"])["فالوقت"] == \
        "f lw9t"
    assert formes_latines("bghit ndir virement", None) == {} and formes_latines("a b c", "ا ب") == {}
    assert "data.latin" in ATELIER_JS and "s.dataset.mot" in ATELIER_JS and "\\u064B-\\u0655" in ATELIER_JS


def test_mots_difficiles_gardes_et_serie_proposee(tmp_path, monkeypatch):
    """Les mots ratés de chaque essai sont gardés ; les plus souvent ratés (un mot réussi depuis perd une occurrence)
    forment la série « vos mots difficiles », dans une seule écriture, demandée dans le chat."""
    from ia_aissa import interface
    from ia_aissa.espace import intention
    from ia_aissa.memoire import Memoire
    from ia_aissa.voix import mots_difficiles, noter_prononciation, normaliser_mots, serie_difficile, suivi_prononciation
    assert normaliser_mots("khassni carnet dyal chèque, l'marchandise") == ["khassni", "carnet", "dyal", "cheque", "l",
                                                                          "marchandise"]
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    assert serie_difficile([]) is None
    for quand, phrase, rates in [(1, "bghit ndir virement", ["ndir", "virement"]),
                                 (2, "bghit ndir virement", ["virement"]),           # « ndir » réussi : -1
                                 (3, "wach lflous wslo", ["wslo", "واش"]),
                                 (4, "bghit n7el compte f lbanka", ["n7el", "lbanka"])]:
        noter_prononciation(mem, "Aissa", "Darija", {"score": 50, "phrase": phrase, "quand": quand, "rates": rates})
    essais = suivi_prononciation(mem, "Aissa")
    assert essais[0]["rates"] == ["ndir", "virement"]
    difficiles = mots_difficiles(essais)
    assert difficiles[0] == ("virement", 2) and "ndir" not in dict(difficiles) and ("واش", 1) in difficiles
    phrase, mots = serie_difficile(essais)
    assert mots[0] == "virement" and "واش" not in mots and phrase == " ".join(mots)   # écriture latine seulement
    assert intention("mes mots difficiles") == "prononciation"
    monkeypatch.setattr(interface, "memoire", lambda: mem)
    r = {"niveau": None, "moteur": "", "cle_api": "", "config": {"local": True}}
    texte, elements, *_ = interface.traiter(r, "Aissa", "mes mots difficiles", [])
    assert "mots difficiles" in texte and elements[0]["phrase"] == phrase and elements[0]["suivi"]
    texte, elements, *_ = interface.traiter(r, "Autre", "mes mots difficiles", [])
    assert "pas encore de mot raté" in texte and not elements


def test_invite_courte_de_la_barre_de_saisie_sur_telephone():
    """Sous 480 px, la longue invite (385 px dans un champ de 136 px à 360 px de large, mesuré au navigateur) est
    cachée et remplacée par « Écris ou parle… » tant que le champ est vide ; l'ordinateur garde l'invite complète."""
    from ia_aissa import interface
    regle = interface.STYLE.split("@media (max-width: 480px) {\n    [data-testid=\"stChatInputTextArea\"]::placeholder")
    assert len(regle) == 2 and "color: transparent" in regle[1].split("}")[0]
    assert ':placeholder-shown)::before' in regle[1] and 'content: "Écris ou parle…"' in regle[1]
    assert "pointer-events: none" in regle[1].split("} }")[0]
