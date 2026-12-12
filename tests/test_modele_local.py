"""Le modèle local (Ollama) : même API que OpenAI, servie par son propre serveur, sans clé payante."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from ia_aissa.assistant import MOTEURS, adresse_ollama, client_moteur, converser_moteur

LOCAL = "Modèle local (Ollama)"


class FauxOllama(BaseHTTPRequestHandler):
    """Répond comme Ollama sur /v1/chat/completions (API compatible OpenAI)."""
    requetes = []
    reponse = "Tokyo"

    def do_POST(self):
        corps = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FauxOllama.requetes.append({"chemin": self.path, "auth": self.headers.get("Authorization"), **corps})
        reponse = {"id": "x", "object": "chat.completion", "created": 0, "model": corps["model"],
                   "choices": [{"index": 0, "message": {"role": "assistant", "content": FauxOllama.reponse},
                                "finish_reason": "stop"}],
                   "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}}
        donnees = json.dumps(reponse).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(donnees)))
        self.end_headers()
        self.wfile.write(donnees)

    def log_message(self, *a):
        pass


@pytest.fixture
def serveur():
    FauxOllama.requetes = []
    s = HTTPServer(("127.0.0.1", 0), FauxOllama)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"127.0.0.1:{s.server_port}"
    s.shutdown()


def test_adresse_du_serveur_ollama():
    assert adresse_ollama("http://ollama:11434") == "http://ollama:11434/v1"
    assert adresse_ollama("localhost:11434/") == "http://localhost:11434/v1"
    assert adresse_ollama("https://ia.iwelah.com/v1") == "https://ia.iwelah.com/v1"
    assert adresse_ollama(None) == "http://localhost:11434/v1"


def test_ses_faits_surs_priment_le_modele_local_ne_fait_que_parler(serveur):
    from ia_aissa.assistant import nombres_non_sources, preparer_local
    assert list(MOTEURS)[0] == LOCAL and MOTEURS[LOCAL]["local"]
    sure, _ = preparer_local("Calcule mon IR annuel au Maroc pour un revenu net imposable de 120000 DH.")
    assert sure and "18 800" in sure                                    # calcul exact, sans le petit modèle
    sure, sources = preparer_local("Quelle est la capitale du Japon ?")
    assert sure is None
    journal, messages = [], [{"role": "user", "content": "Quelle est la capitale du Japon ?"}]
    FauxOllama.reponse = "Tokyo"
    texte = converser_moteur(LOCAL, client_moteur(LOCAL, serveur), messages, journal=journal, contexte=sources)
    assert texte == "Tokyo" and messages[-1] == {"role": "assistant", "content": "Tokyo"}
    r = FauxOllama.requetes[-1]
    assert r["chemin"] == "/v1/chat/completions" and r["model"] == MOTEURS[LOCAL]["modele"]
    assert r["auth"] == "Bearer ollama" and "tools" not in r                # pas de clé payante, pas d'outils
    assert "n'inventes aucun fait" in r["messages"][0]["content"]
    # Garde-fou : un chiffre absent des sources est signalé
    FauxOllama.reponse = "Casablanca compte environ 3 millions d'habitants."
    texte = converser_moteur(LOCAL, client_moteur(LOCAL, serveur),
                             [{"role": "user", "content": "Combien d'habitants à Casablanca ?"}], contexte="")
    assert "⚠️" in texte and "Chiffres non vérifiés (3)" in texte
    assert nombres_non_sources("1. Réviser son CV\n2. Se préparer", "") == []
    assert nombres_non_sources("IR 18 800 DH", "IR annuel 18 800 DH") == []


def test_visiteurs_servis_par_le_modele_local_sans_quota(tmp_path, monkeypatch, serveur):
    monkeypatch.setenv("MEMOIRE_URL", f"sqlite:///{tmp_path / 'm.db'}")
    monkeypatch.setenv("OLLAMA_URL", serveur)
    from ia_aissa.interface import moteur_pour_visiteur
    moteur, config, cle, restants = moteur_pour_visiteur("Visiteur 1")
    assert moteur == LOCAL and cle == serveur and restants == 999


def test_appel_d_outil_ecrit_en_texte_reconnu():
    from ia_aissa.assistant import appel_outil_en_texte
    nom, arguments = appel_outil_en_texte('{"name": "calculer_ir", "arguments": {"revenu_net_imposable_annuel": 120000}}')
    assert nom == "calculer_ir" and json.loads(arguments) == {"revenu_net_imposable_annuel": 120000}
    assert appel_outil_en_texte('```json\n{"name": "calculer_tva", "parameters": {"montant": 100}}\n```')[0] == "calculer_tva"
    assert appel_outil_en_texte("Bonjour !") is None and appel_outil_en_texte('{"name": "outil_inconnu"}') is None


def test_jeu_d_affinage_lora_et_mesure_des_chiffres_non_sources(tmp_path):
    """Corrections validées → exemples au format du modèle local, sans aucun chiffre inventé ; refus inclus ;
    mesure du taux de réponses avec un chiffre non sourcé (avant / après l'affinage)."""
    import json
    from ia_aissa import affinage as A
    from ia_aissa.memoire import Memoire
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    mem.ajouter_correction("Aissa", "comptabilite", "paiement du loyer du dépôt", "6131 Locations et charges locatives",
                           "utilisateur")
    mem.ajouter_correction("Aissa", "comptabilite", "paiement du loyer du dépôt", "6131 Locations et charges locatives",
                           "utilisateur")                                     # doublon : un seul exemple
    exemples, ecartes = A.jeu_affinage(mem)
    assert len(exemples) == 1 + len(A.QUESTIONS_SANS_SOURCE) and not ecartes
    systeme, question, reponse = (m["content"] for m in exemples[0]["messages"])
    assert "SOURCES" in systeme and "6131" in systeme and reponse.startswith("6131 Locations")
    for e in exemples:                                                       # aucune cible n'invente un chiffre
        s, q, r = (m["content"] for m in e["messages"])
        assert not A.nombres_non_sources(r, f"{s} {q}")
    assert exemples[-1]["messages"][2]["content"] == A.REFUS
    bilan = A.exporter(mem, tmp_path / "affinage.jsonl")
    lignes = (tmp_path / "affinage.jsonl").read_text(encoding="utf-8").splitlines()
    assert bilan["exemples"] == len(lignes) and json.loads(lignes[0])["messages"][1]["content"] == question

    def invente(q):
        return "Le taux est de 27 % depuis 2019.", ""                       # chiffres sortis de nulle part

    def honnete(q):
        return A.REFUS, ""
    avant, apres = A.mesurer(invente), A.mesurer(honnete)
    assert avant["taux"] == 1.0 and apres["taux"] == 0.0 and avant["questions"] == len(A.QUESTIONS_MESURE)
    assert "27" in avant["details"][0]["chiffres_non_sources"]


def test_tableau_de_bord_de_l_affinage_jsonl_et_mesures_avant_apres(tmp_path):
    """Administration : corrections utilisables sur le seuil de 20, jeu JSONL téléchargeable, mesures gardées AVANT et
    APRÈS l'affinage et leur écart en points."""
    import json
    import pytest
    from ia_aissa import affinage as A
    from ia_aissa.memoire import Memoire
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    e = A.etat_affinage(mem)
    assert (e["corrections"], e["seuil"], e["pret"], e["mesures"]) == (0, 20, False, [])
    for i in range(20):
        mem.ajouter_correction("Aissa", "comptabilite", f"loyer du dépôt numéro {i}", "6131 Locations et charges "
                               "locatives", "utilisateur")
    e = A.etat_affinage(mem)
    assert e["corrections"] == 20 and e["pret"]
    lignes = A.jsonl(mem).decode("utf-8").splitlines()
    assert len(lignes) == 20 + len(A.QUESTIONS_SANS_SOURCE) and json.loads(lignes[0])["messages"][2]["role"] == "assistant"
    bilan = lambda taux: {"questions": 13, "avec_chiffre_non_source": round(13 * taux), "taux": taux}
    A.garder_mesure(mem, "qwen2.5:3b", bilan(0.385), "avant")
    assert A.comparaison(A.mesures(mem))[2] is None                                 # pas encore d'APRÈS
    A.garder_mesure(mem, "ia-aissa-local", bilan(0.077), "apres")
    avant, apres, ecart = A.comparaison(A.mesures(mem))
    assert avant["modele"] == "qwen2.5:3b" and apres["moment"] == "après" and ecart == -30.8
    with pytest.raises(ValueError):
        A.garder_mesure(mem, "x", bilan(0.1), "pendant")
    for i in range(60):
        A.garder_mesure(mem, "x", bilan(0.1), "avant")
    assert len(A.mesures(mem)) == 50


def test_grand_moteur_mesure_sur_le_meme_jeu_comme_reference(tmp_path):
    """Le grand moteur reçoit la même consigne et les mêmes sources que le modèle local ; sa mesure est gardée comme
    « référence » et le modèle local est situé par rapport à elle, en points."""
    from types import SimpleNamespace
    from ia_aissa import affinage as A
    from ia_aissa.memoire import Memoire
    recus = []

    def creer(**k):
        recus.append(k)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text="Le taux est de 37 %.")])
    claude = SimpleNamespace(messages=SimpleNamespace(create=creer))
    repondre = A.repondre_avec_grand_moteur("Claude Opus 5.5 (Anthropic)", "sk-test", None, client=claude)
    bilan = A.mesurer(repondre, ["Quel sera le taux de TVA sur les yachts en 2031 ?"])
    assert bilan["avec_chiffre_non_source"] == 1 and bilan["details"][0]["chiffres_non_sources"]
    assert recus[0]["max_tokens"] == 400 and recus[0]["system"].startswith(A.CONSIGNE_REFORMULATION)
    assert "tools" not in recus[0] and "thinking" not in recus[0]                   # comme le modèle local
    gpt = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **k: recus.append(k) or
        SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=A.REFUS))]))))
    bilan = A.mesurer(A.repondre_avec_grand_moteur("GPT-4o (OpenAI)", "sk-test", None, client=gpt),
                      A.QUESTIONS_SANS_SOURCE)
    assert bilan["taux"] == 0.0 and recus[-1]["messages"][0]["role"] == "system"
    mem = Memoire(f"sqlite:///{tmp_path / 'm.db'}")
    mesure = lambda taux: {"questions": 13, "avec_chiffre_non_source": round(13 * taux), "taux": taux}
    assert A.situer(None, None) == (None, None)
    A.garder_mesure(mem, "qwen2.5:3b", mesure(0.385), "avant")
    A.garder_mesure(mem, "Claude Opus 5.5 (Anthropic)", mesure(0.077), "reference")
    ref = A.reference(A.mesures(mem))
    assert ref["moment"] == "référence" and A.comparaison(A.mesures(mem))[1] is None   # pas un APRÈS
    ecart, phrase = A.situer(A.comparaison(A.mesures(mem))[0], ref)
    assert ecart == 30.8 and phrase == "30.8 points au-dessus du grand moteur (plus de chiffres non sourcés)"
    assert A.situer({"taux": 0.077}, ref)[1] == "aussi honnête que le grand moteur"
