"""
Étude autonome : IA AISSA développe ses compétences de sa propre initiative.

1. Elle repère ses lacunes : toute question à laquelle son cerveau d'école n'a pas su répondre avec assurance.
2. Quand des lacunes s'accumulent, elle les étudie seule : elle demande à son moteur de conversation
   (Claude, GPT-4o ou MiniMax) de classer chaque question dans la bonne matière et la bonne réponse,
   transforme ces réponses en corrections, puis révise (avec la règle de Dalio contre les régressions).
3. Plus on lui parle, plus elle a de matière à apprendre : son apprentissage s'accélère avec l'usage.
"""

import json
import re
from datetime import datetime, timedelta, timezone

from .corrections import ORIENTATION, corriger, reviser_tout
from .ecole import PAR_CLE, SEUIL_CONFIANCE, repondre_automatiquement

SEUIL_ETUDE = 3                 # nombre de lacunes à partir duquel IA AISSA étudie d'elle-même
MATIERES_ETUDIABLES = [m for m in PAR_CLE.values() if m.texte and m.cle not in (ORIENTATION, "langues")]
# Une vraie question hors programme (« comment se forme un séisme ? ») reste ouverte jusqu'à ce que la relecture de la
# bibliothèque y réponde ; le moteur payant ne la revoit qu'une fois par semaine au plus (séance du 20/12/2026).
CLE_ETUDE = "etude_lacune:"
DELAI_ETUDE = timedelta(days=7)


def noter_si_lacune(memoire, question, propositions=None):
    """Note la question comme lacune si IA AISSA n'est pas sûre de sa réponse. Renvoie True si c'est le cas."""
    question = " ".join(str(question).split())
    if not 3 <= len(question) <= 300:
        return False
    propositions = propositions or repondre_automatiquement(question)
    meilleure = propositions[0]
    if meilleure["confiance"] >= SEUIL_CONFIANCE:
        return False
    memoire.ajouter_lacune(question, meilleure["cle"], meilleure["confiance"])
    return True


def consigne_etude(lacunes):
    programme = "\n".join(f"- {m.cle} ({m.nom}) : " + " | ".join(m.actions) for m in MATIERES_ETUDIABLES)
    questions = "\n".join(f"{l['id']}. {l['question']}" for l in lacunes)
    return (
        "Tu aides IA AISSA, une petite IA marocaine, à apprendre. Pour chaque question ci-dessous, indique la "
        "matière de son programme qui permet d'y répondre et la bonne réponse, en recopiant EXACTEMENT un des "
        "libellés proposés. Si aucune matière ne convient (salutation, question générale, hors programme), "
        "mets null. Ne devine pas : en cas de doute, mets null. Quand tu mets null, indique dans \"a_chercher\" "
        "si c'est une vraie question de connaissance qui mérite d'être cherchée dans des lectures (true) ou une "
        "salutation, une question personnelle ou un message sans objet (false).\n\n"
        f"Programme (clé (nom) : réponses possibles) :\n{programme}\n\nQuestions :\n{questions}\n\n"
        'Réponds uniquement par un tableau JSON : [{"id": 1, "matiere": "cle" ou null, "reponse": "libellé" ou null, '
        '"a_chercher": true ou false}]'
    )


def demander(moteur_config, client, consigne):
    """Une question simple au moteur de conversation, réponse en texte."""
    if moteur_config["type"] == "anthropic":
        r = client.messages.create(model=moteur_config["modele"], max_tokens=8000,
                                   output_config={"effort": "low"},
                                   messages=[{"role": "user", "content": consigne}])
        return "".join(b.text for b in r.content if b.type == "text")
    r = client.chat.completions.create(model=moteur_config["modele"], extra_body=moteur_config.get("extra_body"),
                                       messages=[{"role": "user", "content": consigne}])
    return re.sub(r"<think>.*?</think>", "", r.choices[0].message.content or "", flags=re.S)


def lire_json(texte):
    debut, fin = texte.find("["), texte.rfind("]")
    return json.loads(texte[debut:fin + 1]) if debut >= 0 and fin > debut else []


def par_progres(memoire, lacunes):
    """Curiosité guidée par le progrès : les lacunes des matières où IA AISSA progresse le plus passent d'abord."""
    from .croissance import vitesse_apprentissage
    vitesses = vitesse_apprentissage(memoire)
    rang = {cle: i for i, cle in enumerate(vitesses["matiere"])} if not vitesses.empty else {}
    return sorted(lacunes, key=lambda l: (rang.get(l.get("matiere_devinee"), len(rang)), l["id"]))


CLE_OUBLIEE = "lacune_oubliee:"


def oublier_lacune(memoire, lacune_id, qui="Aissa", quand=None):
    """« Oublier cette lacune » (administration) : une question qu'aucune source ouverte ne pourra résoudre
    (question personnelle, salutation) n'est plus étudiée ni nourrie. Rien n'est effacé : la lacune est fermée et
    l'oubli noté (qui, quand) ; ses marques d'étude et de repas sont retirées. Renvoie True si elle était ouverte."""
    from .nourrir import PREFIXE_SUITE
    if not any(l["id"] == lacune_id for l in memoire.lacunes_ouvertes(1000)):
        return False
    memoire.resoudre_lacune(lacune_id)
    memoire.definir_reglage(f"{CLE_OUBLIEE}{lacune_id}", json.dumps(
        {"qui": qui, "quand": _maintenant(quand).isoformat()}, ensure_ascii=False))
    for cle in (f"{CLE_ETUDE}{lacune_id}", f"{PREFIXE_SUITE}{lacune_id}"):
        memoire.supprimer_reglage(cle)
    return True


def lacunes_oubliees(memoire):
    """{id de la lacune: {qui, quand}} des lacunes oubliées depuis l'administration."""
    return {int(k[len(CLE_OUBLIEE):]): json.loads(v) for k, v in memoire.reglages(CLE_OUBLIEE).items()}


def _maintenant(quand=None):
    return quand or datetime.now(timezone.utc)


def lacunes_a_etudier(memoire, limite=100, quand=None):
    """Les lacunes ouvertes que le moteur n'a pas étudiées depuis moins d'une semaine. Les marques des lacunes
    fermées entre-temps (par la relecture, le repas du jour) sont oubliées."""
    ouvertes = memoire.lacunes_ouvertes(max(limite, 200))
    marques = memoire.reglages(CLE_ETUDE)
    ids = {str(l["id"]) for l in ouvertes}
    if len(ouvertes) < max(limite, 200):                  # liste complète : on peut nettoyer sans risque
        for cle in marques:
            if cle[len(CLE_ETUDE):] not in ids:
                memoire.supprimer_reglage(cle)
    seuil = _maintenant(quand) - DELAI_ETUDE

    def libre(l):
        marque = marques.get(f"{CLE_ETUDE}{l['id']}")
        return not marque or datetime.fromisoformat(marque) <= seuil
    return [l for l in ouvertes if libre(l)][:limite]


def etudier_seule(memoire, moteur_config, client, limite=25, explorer=True, quand=None):
    """Étudie les lacunes ouvertes, enregistre les corrections et révise. Ce qui sort du programme de l'école
    n'est pas abandonné : IA AISSA part l'explorer sur Wikipédia et le digère (un sujet par cycle), et la question
    reste ouverte (étudiée de nouveau dans une semaine au plus tôt) tant que la relecture n'y répond pas."""
    lacunes = par_progres(memoire, lacunes_a_etudier(memoire, limite * 4, quand))[:limite]
    if not lacunes:
        return {"etudiees": 0, "apprises": 0, "hors_programme": 0, "revisions": [], "gardees": 0}
    reponses = {r.get("id"): r for r in lire_json(demander(moteur_config, client, consigne_etude(lacunes)))
                if isinstance(r, dict)}
    apprises = hors_programme = gardees = 0
    a_explorer = []
    for l in lacunes:
        r = reponses.get(l["id"], {})
        if r.get("matiere") and r.get("reponse") and r["matiere"] in PAR_CLE:
            try:
                corriger(memoire, "IA AISSA", r["matiere"], l["question"], r["reponse"], source="étude autonome")
                apprises += 1
                memoire.resoudre_lacune(l["id"])
                continue
            except ValueError:
                pass
        hors_programme += 1
        if r.get("a_chercher") is not False and len(l["question"]) >= 12:   # assez précis (pas « bonjour »)
            a_explorer.append(l["question"])
        if r.get("a_chercher") is True and len(l["question"]) >= 12:
            # Une vraie question : ouverte pour la relecture et le repas du jour, revue par le moteur dans 7 jours.
            memoire.definir_reglage(f"{CLE_ETUDE}{l['id']}", _maintenant(quand).isoformat())
            gardees += 1
        else:
            memoire.resoudre_lacune(l["id"])
    bilan = {"etudiees": len(lacunes), "apprises": apprises, "hors_programme": hors_programme, "gardees": gardees,
             "revisions": reviser_tout(memoire) if apprises else [], "explorations": []}
    if explorer and a_explorer:
        from .bibliotheque import explorer_lacunes
        bilan["explorations"] = explorer_lacunes(memoire, moteur_config, client, sujets=a_explorer[:1])
    return bilan
