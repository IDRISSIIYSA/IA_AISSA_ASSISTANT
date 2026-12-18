"""
Le banc d'essai permanent : des questions libres (français, darija en lettres latines et arabes), jamais vues telles
quelles, posées à IA AISSA à chaque séance de développement.

Deux niveaux sont mesurés :
- les cerveaux d'école seuls (aiguilleur + matière), pour suivre leur généralisation ;
- sa pensée propre (analogie, fiches, calculs et cerveaux), c'est-à-dire ce qu'un visiteur reçoit sans clé API.

Chaque question ratée par les cerveaux d'école reçoit de nouvelles formulations (même sens, autres mots), pour
vérifier qu'une réussite n'est pas due à une phrase apprise par cœur. L'historique des séances est gardé dans
data/banc_historique.json (versionné avec le code) et, depuis l'administration, dans la base.
"""

import datetime
import json
from pathlib import Path

HISTORIQUE = Path(__file__).resolve().parent.parent / "data" / "banc_historique.json"

QUESTIONS = [
    ("achat de 3 ordinateurs pour le bureau", "2355 Matériel informatique"),
    ("paiement de la facture maroc telecom", "6145 Frais postaux et de télécommunications"),
    ("qui a construit la koutoubia ?", "Almohades (1121-1269)"),
    ("le vendeur paie le fret et l'assurance jusqu'au port", "CIF (coût assurance fret)"),
    ("je dois prouver l'origine pour l'union européenne", "Certificat d'origine (EUR.1)"),
    ("l'employeur peut-il renvoyer un employé sans motif", "Code du travail (loi 65-99)"),
    ("mon ami veut faire un prêt immobilier", "Crédit"),
    ("paiement du loyer du dépôt", "6131 Locations et charges locatives"),
    ("règlement de la consommation d'électricité du magasin", "6125 Achats non stockés de matières et fournitures"),
    ("la force se mesure en ?", "Newton (N)"),
    ("fatoura dyal dow w lma", "6125 Achats non stockés de matières et fournitures"),
    ("khlast lkra dyal lmahal", "6131 Locations et charges locatives"),
    ("chrit pc jdid l charika", "2355 Matériel informatique"),
    ("chkoun li bna lkoutoubia", "Almohades (1121-1269)"),
    ("lkhdam bgha ytred mn lkhdma", "Code du travail (loi 65-99)"),
    ("tva dyal dwa", "Exonéré"),
    ("bghit nakhod kredi dyal dar", "Crédit"),
    ("dariba 3la rb7 dyal charika", "IS (impôt sur les sociétés)"),
    ("خلصت الكرا ديال المحل", "6131 Locations et charges locatives"),
    ("شريت طوموبيل للشركة", "2340 Matériel de transport"),
]

# Nouvelles formulations des questions ratées par les cerveaux d'école (séance du 31/10/2026) : même sens, autres mots
NOUVELLES_FORMULATIONS = [
    ("j'ai réglé l'abonnement internet du bureau", "6145 Frais postaux et de télécommunications"),
    ("khlast fatoura dyal telephone dyal charika", "6145 Frais postaux et de télécommunications"),
    ("je veux emprunter pour acheter un appartement", "Crédit"),
    ("bghit nakhod kredi l tomobil", "Crédit"),
    ("payer la location du local commercial", "6131 Locations et charges locatives"),
    ("khlast l kra dyal lmagasin", "6131 Locations et charges locatives"),
    ("achat d'un ordinateur portable pour la société", "2355 Matériel informatique"),
    ("chrit ordinateur l bureau", "2355 Matériel informatique"),
    ("mon employeur menace de me mettre à la porte", "Code du travail (loi 65-99)"),
    ("wach ymken lpatron ytredni bla sbab", "Code du travail (loi 65-99)"),
    ("tva sur les médicaments", "Exonéré"),
    ("combien d'impôt paie une entreprise sur ses profits", "IS (impôt sur les sociétés)"),
    ("chhal dariba 3la arbah charika", "IS (impôt sur les sociétés)"),
    ("acquisition d'un véhicule de service pour la société", "2340 Matériel de transport"),
    ("chrit tomobil l charika", "2340 Matériel de transport"),
]
# Questions de situation (séance du 11/11/2026) : le chat doit orienter vers la bonne simulation
QUESTIONS_SIMULATIONS = [
    ("je vais céder un terrain hérité, combien d'impôt", "Plus-value immobilière (profit foncier)"),
    ("bghit nbi3 lbo9 dyali f casa", "Plus-value immobilière (profit foncier)"),
    ("vaut-il mieux une SARL ou rester personne physique ?", "Choisir son statut (comparaison)"),
    ("quel statut juridique choisir pour ouvrir un salon de coiffure", "Choisir son statut (comparaison)"),
    ("j'ai démissionné, combien je vais toucher au départ", "Solde de tout compte"),
    ("chhal nakhod ila khrejt mn lkhdma b démission", "Solde de tout compte"),
    ("combien vaut l'indemnité de licenciement après 8 ans d'ancienneté", "Indemnité de licenciement"),
    ("je veux solder mon prêt immobilier plus tôt", "Remboursement anticipé d'un crédit"),
    ("je prépare une étude de faisabilité pour une boulangerie", "Business plan sur 5 ans"),
    ("avec mon salaire, combien puis-je emprunter pour une maison", "Capacité d'emprunt"),
]
TOUTES = QUESTIONS + NOUVELLES_FORMULATIONS + QUESTIONS_SIMULATIONS
# Le 04/12/2026, 5 questions qui figuraient mot pour mot dans les exemples d'entraînement (« facture d'électricité »,
# « mon patron veut me licencier »…) ont été remplacées par d'autres formulations : le banc mesure la compréhension,
# pas la mémoire. Les scores d'avant cette date ne se comparent donc pas tout à fait à ceux d'après.
FICHIERS_EXEMPLES = ("connaissances.py", "ecole.py")

# Second jeu, par matière, pour juger un nouvel entraînement (séance du 18/12/2026) : 17 questions ne suffisaient pas
# (une graine à 17/17 ratait « paiement de la fibre du bureau »). Ce sont les formulations libres des tests de l'école,
# jamais apprises (ni dans les exemples, ni dans le banc) ; la réponse est donnée par son début (« 6145 »).
LIBRES = {
    "comptabilite": [
        ("abonnement wifi de l'agence", "6145"), ("paiement de la fibre du bureau", "6145"),
        ("ordinateur portable", "2355"), ("chrit laptop l charika", "2355"),
        ("خلصت الكرا ديال المكتب هاد الشهر", "6131"), ("شريت كاميون للشركة", "2340"),
        ("achat d'un iphone pour le directeur commercial", "2352"), ("achat d'une imprimante photocopieuse", "2352"),
        ("khlast lassurance dyal lmagasin", "6134"),
    ],
}


def libres_de(cle):
    """Le second jeu de la matière, avec la réponse complète de la matière (« 6145 Frais postaux… »)."""
    from .ecole import PAR_CLE
    actions = PAR_CLE[cle].actions
    return [(q, next(a for a in actions if a.startswith(debut))) for q, debut in LIBRES.get(cle, [])]


def apprises_par_coeur(questions=TOUTES):
    """Les questions du banc qui figurent telles quelles parmi les exemples d'entraînement (elles ne mesurent que la
    mémoire)."""
    import re
    dossier = Path(__file__).resolve().parent
    exemples = "\n".join((dossier / f).read_text(encoding="utf-8") for f in FICHIERS_EXEMPLES).lower()
    return [q for q, _ in questions if re.search(r"[\"']" + re.escape(q.lower()) + r"[\"']", exemples)]


def evaluer(questions=TOUTES, memoire=None):
    """Pose chaque question aux deux niveaux. Renvoie les lignes détaillées et les scores."""
    from .ecole import repondre_automatiquement
    from .pensee import penser
    lignes = []
    for question, attendu in questions:
        ecole = repondre_automatiquement(question)[0]
        pensee = penser(question, memoire)[0]
        lignes.append({"question": question, "attendu": attendu, "ecole": ecole["reponse"],
                       "confiance_ecole": round(float(ecole["confiance"]), 3), "ecole_juste": ecole["reponse"] == attendu,
                       "pensee_juste": attendu in pensee})
    n = len(lignes)
    return {"date": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M"), "questions": n,
            "ecole": sum(l["ecole_juste"] for l in lignes), "pensee": sum(l["pensee_juste"] for l in lignes),
            "ratees_ecole": [l["question"] for l in lignes if not l["ecole_juste"]],
            "ratees_pensee": [l["question"] for l in lignes if not l["pensee_juste"]], "lignes": lignes}


def resume(resultat):
    return {k: v for k, v in resultat.items() if k != "lignes"}


def historique(memoire=None):
    """Les séances passées : celles du fichier versionné, puis celles lancées depuis l'administration."""
    seances = json.loads(HISTORIQUE.read_text(encoding="utf-8")) if HISTORIQUE.exists() else []
    if memoire is not None:
        seances += [json.loads(v) for _, v in sorted(memoire.reglages("banc:").items())]
    return sorted(seances, key=lambda s: s["date"])


def garder(resultat, memoire=None):
    """Ajoute la séance à l'historique : dans la base si elle est donnée, sinon dans le fichier versionné."""
    r = resume(resultat)
    if memoire is not None:
        memoire.definir_reglage(f"banc:{r['date']}", json.dumps(r, ensure_ascii=False))
        return
    seances = json.loads(HISTORIQUE.read_text(encoding="utf-8")) if HISTORIQUE.exists() else []
    seances.append(r)
    HISTORIQUE.write_text(json.dumps(seances, ensure_ascii=False, indent=1), encoding="utf-8")


# ==========================================
# Plusieurs graines avant d'adopter un nouveau cerveau d'école
# ==========================================
GRAINES = (0, 1, 2)          # trois entraînements, graines différentes
TOLERANCE_EXAMEN = 0.01      # la moyenne à l'examen peut perdre au plus 1 point (bruit) si le banc ne recule pas


def questions_de(cle, questions=TOUTES):
    """Les questions du banc dont la réponse attendue est une réponse de cette matière."""
    from .ecole import PAR_CLE
    actions = set(PAR_CLE[cle].actions)
    return [(q, a) for q, a in questions if a in actions]


def score_matiere(cle, cerveau, questions):
    """Questions du banc réussies par ce cerveau de la matière seule (sans l'aiguilleur)."""
    from .ecole import repondre
    return sum(repondre(cle, q, cerveau=cerveau, top=1)[0]["reponse"] == a for q, a in questions)


def cerveau_d_origine(cle):
    """Le cerveau d'école actuel (le fichier versionné, jamais une révision), en pleine précision ; None s'il manque
    ou s'il ne répond plus aux mêmes réponses que la matière (un compte ajouté : rien à comparer)."""
    import torch
    from .ecole import DOSSIER_CERVEAUX, PAR_CLE, Cerveau
    chemin = DOSSIER_CERVEAUX / f"{cle}.pt"
    if not chemin.exists():
        return None
    m = PAR_CLE[cle]
    cerveau = Cerveau(m.dim, len(m.actions))
    try:
        cerveau.load_state_dict(torch.load(chemin, weights_only=True)["etat"])
    except RuntimeError:                  # réponses ajoutées à la matière (nouveau compte) : plus comparable
        return None
    return cerveau.float().eval()


def comparer_graines(matiere, graines=GRAINES, **options):
    """Entraîne la matière une fois par graine et compare chaque essai au cerveau actuel (examen et questions du banc
    de cette matière). Un seul entraînement peut être chanceux ou malchanceux : le nouveau cerveau n'est adopté que
    si la MOYENNE des essais ne recule pas au banc et ne perd pas plus de TOLERANCE_EXAMEN à l'examen ; on garde
    alors le meilleur essai à l'examen (le banc ne sert qu'à la moyenne : choisir l'essai sur le banc reviendrait à
    l'apprendre par cœur). Le second jeu (LIBRES) ne doit pas reculer non plus, en moyenne.
    Renvoie {"actuel", "essais", "moyenne", "ecart_banc", "adopter", "meilleur", "questions", "libres"}."""
    from . import ecole
    qs = questions_de(matiere.cle)
    libres = libres_de(matiere.cle)
    epreuve = ecole.examen(matiere)
    actuel = cerveau_d_origine(matiere.cle)

    def mesurer(cerveau):
        return {"examen": ecole.precision(cerveau, epreuve), "banc": score_matiere(matiere.cle, cerveau, qs),
                "libres": score_matiere(matiere.cle, cerveau, libres)}
    ref = mesurer(actuel) if actuel is not None else None
    essais = []
    for g in graines:
        cerveau, historique = ecole.entrainer(matiere, seed=g, **options)
        essais.append({"graine": g, "cerveau": cerveau, "historique": historique, **mesurer(cerveau)})
    moyenne = {k: sum(e[k] for e in essais) / len(essais) for k in ("examen", "banc", "libres")}
    adopter = ref is None or (moyenne["banc"] >= ref["banc"] and moyenne["libres"] >= ref["libres"]
                              and moyenne["examen"] >= ref["examen"] - TOLERANCE_EXAMEN)
    return {"actuel": ref, "essais": essais, "moyenne": moyenne,
            "ecart_banc": max(e["banc"] for e in essais) - min(e["banc"] for e in essais),
            "adopter": adopter, "meilleur": max(essais, key=lambda e: (e["examen"], e["banc"])),
            "questions": len(qs), "libres": len(libres)}
