"""
Définitions de gestion (« c'est quoi le seuil de rentabilité ? », « chno howa l BFR ? ») : une réponse courte et juste,
avec la formule et la simulation qui fait le calcul, au lieu d'une étiquette devinée par un cerveau d'école (« TRI »).

Les définitions suivent le plan comptable marocain (CGNC : bilan, CPC, ESG, bilan fonctionnel) ; elles ne contiennent
aucun taux ni montant daté. Séance du 19/12/2026.
"""

import re

DEFINIR = re.compile(r"c'?\s?est quoi|qu'?est[- ]ce (que|qu)|que (veut dire|signifie)|[àa] quoi (sert|correspond)|"
                     r"d[ée]finition|d[ée]finis|\b(chno|chnou|chnu|ach|achno) (hiya|howa|huwa|hia|houa|ma3na|kat3ni)\b|"
                     r"\bma3na\b|ما هو|ما هي|ما معنى|شنو هو|شنو هي|اش هو", re.I)

# (motif, titre, définition, simulation qui fait le calcul ou None). L'ordre compte : le plus précis d'abord.
DEFINITIONS = [
    (r"point mort",
     "Point mort",
     "Le **point mort** est la **date** de l'exercice à laquelle le chiffre d'affaires cumulé atteint le seuil de "
     "rentabilité : à partir de ce jour, l'entreprise fait du bénéfice.\n\n"
     "**Formule** : point mort = seuil de rentabilité ÷ chiffre d'affaires annuel × 12 mois (ou × 360 jours), si "
     "l'activité est régulière. Dans l'usage, on dit souvent « point mort » pour le seuil lui-même.",
     "Seuil de rentabilité"),
    (r"seuil de rentabilit|\bsr\b.{0,15}rentab|rentabilit[ée] seuil",
     "Seuil de rentabilité",
     "Le **seuil de rentabilité** est le **chiffre d'affaires** pour lequel le résultat est nul : les ventes couvrent "
     "exactement les charges variables et les charges fixes. Au-dessus, l'entreprise gagne ; en dessous, elle perd.\n\n"
     "**Formule** : seuil de rentabilité = charges fixes ÷ taux de marge sur coût variable, avec taux de marge = "
     "(chiffre d'affaires − charges variables) ÷ chiffre d'affaires. En quantité : charges fixes ÷ marge par unité.",
     "Seuil de rentabilité"),
    (r"marge sur co[ûu]ts? variables?|\bl?mcv\b",
     "Marge sur coût variable",
     "La **marge sur coût variable** est ce qui reste du chiffre d'affaires une fois payées les charges qui varient "
     "avec l'activité (achats consommés, commissions, transport…) : c'est elle qui doit couvrir les charges fixes.\n\n"
     "**Formule** : marge sur coût variable = chiffre d'affaires − charges variables ; taux de marge = marge ÷ "
     "chiffre d'affaires.",
     "Seuil de rentabilité"),
    (r"amortissement|amortir",
     "Amortissement",
     "L'**amortissement** constate chaque année la perte de valeur d'une immobilisation (machine, véhicule, "
     "ordinateur, local) due à l'usage et au temps : son coût est réparti sur sa durée d'utilisation au lieu d'être "
     "passé en charge d'un coup.\n\n"
     "**En pratique** : linéaire (même dotation chaque année) ou dégressif ; écriture « Débit 619x Dotations aux "
     "amortissements / Crédit 28xx Amortissements ». Fiscalement, il est déductible dans les conditions du CGI, "
     "art. 10. À ne pas confondre avec le tableau d'amortissement d'un crédit (le remboursement du capital).",
     "Amortissement"),
    (r"besoin en fonds de roulement|\bl?bfr\b",
     "Besoin en fonds de roulement (BFR)",
     "Le **BFR** est l'argent immobilisé par le cycle d'exploitation : les stocks et les créances clients à "
     "financer, diminués des dettes fournisseurs (et fiscales, sociales) qui ne sont pas encore payées.\n\n"
     "**Formule** (bilan fonctionnel) : BFR = actif circulant hors trésorerie − passif circulant hors trésorerie.",
     "Besoin en fonds de roulement (BFR)"),
    (r"fonds? de roulement|\bfrf?\b.{0,10}(fonctionnel|bilan)",
     "Fonds de roulement",
     "Le **fonds de roulement** est la part des ressources stables (capitaux propres, dettes de financement) qui "
     "reste après avoir financé les immobilisations : il sert à couvrir le besoin en fonds de roulement.\n\n"
     "**Formule** (bilan fonctionnel du CGNC) : fonds de roulement = financement permanent − actif immobilisé.",
     "Besoin en fonds de roulement (BFR)"),
    (r"tr[ée]sorerie nette",
     "Trésorerie nette",
     "La **trésorerie nette** est ce qui reste quand le fonds de roulement a financé le besoin en fonds de "
     "roulement.\n\n**Formule** : trésorerie nette = fonds de roulement − BFR = trésorerie-actif − trésorerie-passif.",
     "Trésorerie sur 12 mois"),
    (r"capacit[ée] d.autofinancement|\bl?caf\b",
     "Capacité d'autofinancement (CAF)",
     "La **CAF** est l'argent que l'activité de l'exercice laisse à l'entreprise pour investir, rembourser ses "
     "emprunts ou distribuer des dividendes.\n\n"
     "**Formule** (état des soldes de gestion, ESG, du CGNC) : résultat net + dotations (hors actif circulant et "
     "trésorerie) − reprises, corrigé des cessions d'immobilisations (− produits de cession + valeur nette des "
     "immobilisations cédées).",
     None),
    (r"\bl?van\b|valeur actuelle nette",
     "Valeur actuelle nette (VAN)",
     "La **VAN** d'un investissement est la somme de ses flux de trésorerie futurs ramenés à aujourd'hui "
     "(actualisés) moins la dépense de départ. VAN > 0 : le projet rapporte plus que le taux exigé.\n\n"
     "**Formule** : VAN = Σ flux de l'année t ÷ (1 + taux)^t − investissement initial.",
     "Investissement (VAN, TRI)"),
    (r"\bl?tri\b|taux de rentabilit[ée] interne|taux interne de rentabilit",
     "Taux de rentabilité interne (TRI)",
     "Le **TRI** est le taux d'actualisation pour lequel la VAN d'un projet est nulle : c'est le rendement propre "
     "du projet. On l'accepte s'il dépasse le coût du financement (ou le taux exigé).",
     "Investissement (VAN, TRI)"),
    (r"\bl?cpc\b|compte de produits et charges",
     "Compte de produits et charges (CPC)",
     "Le **CPC** est, dans le plan comptable marocain (CGNC), l'équivalent du compte de résultat : il récapitule les "
     "produits et les charges de l'exercice, en exploitation, financier et non courant, puis l'impôt sur les "
     "résultats, jusqu'au résultat net.",
     None),
    (r"\bl?bilan\b(?!.{0,15}(carbone|sant[ée]|comp[ée]tences))",
     "Bilan",
     "Le **bilan** est la photographie du patrimoine de l'entreprise à la date de clôture : à l'actif ce qu'elle "
     "possède (immobilisations, stocks, créances, trésorerie), au passif ce qui le finance (capitaux propres, "
     "dettes). Dans le CGNC, c'est l'un des cinq états de synthèse, avec le CPC, l'ESG, le tableau de financement et "
     "l'ETIC.",
     "Ratios financiers (bilan)"),
]
_COMPILEES = [(re.compile(m, re.I), t, d, s) for m, t, d, s in DEFINITIONS]


def demande_de_definition(texte):
    """Vrai pour « c'est quoi… », « qu'est-ce que… », « chno howa… », « ما هو… »."""
    return bool(DEFINIR.search(texte or ""))


def definition(texte):
    """(titre, définition, simulation ou None) du premier terme reconnu dans une demande de définition ; sinon None."""
    if not demande_de_definition(texte):
        return None
    texte = re.sub(r"ال(?=[A-Za-z])", " ", texte)        # « شنو هو الBFR » : l'article arabe collé au sigle
    for motif, titre, texte_def, simulation in _COMPILEES:
        if motif.search(texte):
            return titre, texte_def, simulation
    return None


def reponse_definition(texte):
    """(réponse, étapes) pour la pensée propre, ou None. La phrase « la bonne simulation est **« … »** » fait
    apparaître le bouton qui ouvre le calcul (orientation_simulations.bouton_simulation)."""
    trouve = definition(texte)
    if not trouve:
        return None
    titre, texte_def, simulation = trouve
    reponse = f"## 📘 {titre}\n\n{texte_def}"
    if simulation:
        reponse += f"\n\nPour faire le calcul avec tes chiffres, la bonne simulation est **« {simulation} »**."
    return reponse, [f"Tu demandes une définition : « {titre} » fait partie de mes définitions de gestion."]
