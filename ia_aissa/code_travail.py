"""
Code du travail (loi n° 65-99, dahir n° 1-03-194 du 11 septembre 2003, BO n° 5210 du 6 mai 2004) : place de chaque
article dans le code (livre, titre, chapitre, section), relevée le 31/12/2026 dans la version consolidée publiée par le
ministère de la Justice (adala.justice.gov.ma, version consolidée en date du 26 octobre 2011, 201 pages, articles 1 à
589).

Les articles du Code du travail n'ont pas d'intitulé propre : la réponse exacte à « que dit l'article 53 du Code du
travail ? » est donc sa place dans le code, puis les passages lus si le texte est dans la bibliothèque. Des lois
postérieures à 2011 ont modifié le contenu de certains articles (pas leur numérotation) : la réponse le rappelle.
"""

import re

ADRESSE = "https://adala.justice.gov.ma/api/uploads/2024/04/30/code%20du%20travail-1714463246806.pdf"
SOURCE = ("Code du travail (loi n° 65-99), version consolidée au 26/10/2011, ministère de la Justice "
          "(adala.justice.gov.ma)")
VERIFIE_LE = "31/12/2026"
DERNIER_ARTICLE = 589
NIVEAUX = ("livre", "titre", "chapitre", "section", "sous-section")
# (premier article sous l'intitulé, niveau 0 à 4, intitulé tel qu'il est écrit dans le texte consolidé)
PLAN = [
    (1, 0, 'Livre préliminaire'),
    (1, 1, "Titre premier : Champ d'application"),
    (6, 1, 'Titre II : Définitions'),
    (9, 1, 'Titre III : Dispositions générales'),
    (13, 0, 'Livre premier : Des conventions relatives au travail'),
    (13, 1, 'Titre premier : Du contrat de travail'),
    (13, 2, "Chapitre premier : De la période d'essai"),
    (15, 2, 'Chapitre II : De la formation du contrat de travail'),
    (20, 2, "Chapitre III : Des obligations du salarié et de l'employeur"),
    (26, 2, 'Chapitre IV : Du cautionnement'),
    (32, 2, 'Chapitre V : De la suspension et de la cessation du contrat de travail'),
    (32, 3, 'Section I : De la suspension du contrat de travail'),
    (33, 3, 'Section II : Des modes de cessation du contrat de travail'),
    (43, 3, 'Section III : Du délai de préavis'),
    (52, 3, "Section IV : De l'indemnité de licenciement"),
    (61, 3, 'Section V : Du licenciement par mesure disciplinaire'),
    (66, 3, 'Section VI : Du licenciement pour motifs technologiques structurels ou économiques et de la fermeture des entreprises'),
    (72, 3, 'Section VII : Du certificat de travail'),
    (73, 3, 'Section VIII : Du reçu pour solde de tout compte'),
    (77, 3, 'Section IX : Du logement du salarié en raison de son travail'),
    (78, 3, 'Section X : Dispositions pénales'),
    (79, 2, "Chapitre VI : Du voyageur, représentant ou placier de commerce et d'industrie"),
    (86, 1, 'Titre II : Du contrat de sous-entreprise'),
    (92, 1, 'Titre III : De la négociation collective'),
    (104, 1, 'Titre IV : De la convention collective de travail'),
    (104, 2, 'Chapitre premier : Définition et forme'),
    (108, 2, 'Chapitre II : Conclusion - Parties à la convention – Adhésion'),
    (111, 2, "Chapitre III : Champ d'application et entrée en vigueur de la convention collective de travail"),
    (115, 2, "Chapitre IV : Durée d'application - Dénonciation"),
    (122, 2, 'Chapitre V : Exécution'),
    (130, 2, 'Chapitre VI : Dispositions diverses'),
    (133, 2, 'Chapitre VII : Extension et cessation de la convention collective de travail'),
    (135, 0, 'Livre II : Des conditions de travail et de la rémunération du salarié'),
    (135, 1, 'Titre premier : Dispositions générales'),
    (135, 2, "Chapitre premier : De l'ouverture des entreprises"),
    (138, 2, 'Chapitre II : Du règlement intérieur'),
    (143, 1, 'Titre II : De la protection du mineur et de la femme'),
    (143, 2, "Chapitre premier : De l'âge d'admission au travail"),
    (152, 2, 'Chapitre II : De la protection de la maternité'),
    (166, 2, 'Chapitre III : Dispositions particulières au travail et à la protection des handicapés'),
    (172, 2, 'Chapitre IV : Du travail de nuit des femmes et des mineurs'),
    (179, 2, 'Chapitre V : Des travaux interdits aux femmes et aux mineurs et des dispositions spéciales au travail des femmes et des mineurs'),
    (184, 1, 'Titre III : De la durée du travail'),
    (184, 2, 'Chapitre premier : De la durée normale du travail'),
    (184, 3, 'Section I : Fixation de la durée'),
    (196, 3, 'Section II : Des heures supplémentaires'),
    (203, 3, 'Section III : Dispositions pénales'),
    (205, 2, 'Chapitre II : Du repos hebdomadaire'),
    (217, 2, 'Chapitre III : Du repos des jours de fêtes payés et jours fériés'),
    (231, 2, 'Chapitre IV : Du congé annuel payé'),
    (231, 3, 'Section I : De la durée du congé annuel payé'),
    (244, 3, 'Section II : Période et organisation du congé annuel payé'),
    (247, 3, 'Section III : Conditions de fermeture des établissements pendant la période des congés annuels payés'),
    (249, 3, "Section IV : De l'indemnité du congé annuel payé et de l'indemnité compensatrice du congé annuel payé en cas de résiliation du contrat"),
    (259, 3, 'Section V : Du paiement et du privilège de garantie des indemnités du congé annuel payé'),
    (262, 3, "Section VI : De l'interdiction d'occuper des salariés en congé annuel payé"),
    (264, 3, "Section VII : Dispositions relatives au salarié travaillant à domicile, au voyageur, représentant et placier de commerce et d'industrie"),
    (265, 3, "Section VIII : Dispositions concernant les salariés victimes d'un accident du travail ou d'une maladie professionnelle"),
    (268, 3, 'Section IX : Dispositions pénales'),
    (269, 2, "Chapitre V : Des congés spéciaux à l'occasion de certains événements et des congés pour convenances personnelles"),
    (269, 3, "Section I : Congé à l'occasion de la naissance"),
    (271, 3, 'Section II : Du congé de maladie'),
    (274, 3, 'Section III : Des absences diverses'),
    (278, 3, 'Section IV : Dispositions pénales'),
    (279, 2, 'Chapitre VI : Du contrôle'),
    (281, 1, "Titre IV : De l'hygiène et de la sécurité des salariés"),
    (281, 2, 'Chapitre premier : Dispositions générales'),
    (302, 2, "Chapitre II : Des dispositions relatives au transport des colis d'un poids supérieur à une tonne"),
    (304, 2, 'Chapitre III : Des services médicaux du travail'),
    (332, 2, 'Chapitre IV : Le conseil de médecine du travail et de prévention des risques professionnels'),
    (336, 2, "Chapitre V : Des comités de sécurité et d'hygiène"),
    (345, 1, 'Titre V : Du salaire'),
    (345, 2, 'Chapitre premier : De la détermination et du paiement du salaire'),
    (345, 3, 'Section I : Dispositions générales'),
    (356, 3, 'Section II : Du salaire minimum légal'),
    (361, 3, 'Section III : Dispositions pénales'),
    (362, 2, 'Chapitre II : Du paiement des salaires'),
    (376, 2, 'Chapitre III : De la répartition et du contrôle des pourboires'),
    (382, 2, 'Chapitre IV : Des garanties de paiement du salaire'),
    (382, 3, "Section I : Des privilèges garantissant le paiement du salaire et de l'indemnité de licenciement"),
    (385, 3, 'Section II : Des retenues sur salaire'),
    (387, 3, 'Section III : De la saisie-arrêt et de la cession des salaires'),
    (392, 2, 'Chapitre V : Des économats'),
    (395, 2, 'Chapitre VI : De la prescription des actions découlant des relations de travail'),
    (396, 0, "Livre III : Des syndicats professionnels, des délégués des salariés, du comité d'entreprise et des représentants des syndicats dans l'entreprise"),
    (396, 1, 'Titre premier : Des syndicats professionnels'),
    (396, 2, 'Chapitre premier : Dispositions générales'),
    (403, 2, 'Chapitre II : De la personnalité morale des syndicats professionnels'),
    (414, 2, 'Chapitre III : Constitution et administration des syndicats professionnels'),
    (420, 2, 'Chapitre IV : Des unions des syndicats professionnels'),
    (425, 2, "Chapitre V : L'Organisation syndicale la plus représentative"),
    (426, 2, 'Chapitre VI : Dispositions pénales'),
    (430, 1, 'Titre II : Des délégués des salariés'),
    (430, 2, 'Chapitre premier : Mission des délégués des salariés'),
    (434, 2, 'Chapitre II : Election des délégués des salariés'),
    (434, 3, 'Section I : Mandat des délégués'),
    (437, 3, 'Section II : Electorat et éligibilité'),
    (440, 3, 'Section III : Procédure électorale'),
    (440, 4, 'Sous-section I : Listes électorales'),
    (444, 4, 'Sous-section II : Listes de candidature et commission électorale'),
    (447, 4, 'Sous-section III : Opérations électorales'),
    (451, 4, 'Sous-section IV : Elections partielles'),
    (453, 4, 'Sous-section V : Contentieux des élections'),
    (455, 2, 'Chapitre III : Exercice des fonctions des délégués des salariés'),
    (462, 2, 'Chapitre IV : Dispositions pénales'),
    (464, 1, "Titre III : Le comité d'entreprise"),
    (470, 1, "Titre IV : Les représentants des syndicats dans l'entreprise"),
    (475, 0, "Livre IV : De l'intermédiation en matière de recrutement et d'embauchage"),
    (475, 2, "Chapitre premier : De l'intermédiation en matière de recrutement"),
    (475, 3, 'Section I : Dispositions générales'),
    (492, 3, 'Section II : Des agences artistiques'),
    (495, 2, "Chapitre II : Dispositions relatives aux entreprises d'emploi temporaire"),
    (507, 2, "Chapitre III : De l'embauchage des salariés"),
    (512, 2, "Chapitre IV : De l'embauchage des salariés marocains à l'étranger"),
    (516, 2, "Chapitre V : De l'emploi des salariés étrangers"),
    (520, 2, 'Chapitre VI : Dispositions générales'),
    (522, 2, "Chapitre VII : Le Conseil supérieur de la promotion de l'emploi et les conseils régionaux et provinciaux de la promotion de l'emploi"),
    (526, 2, "Chapitre VIII : De l'âge de la retraite"),
    (530, 0, 'Livre V : Des organes de contrôle'),
    (530, 2, "Chapitre premier : Des agents chargés de l'inspection du travail"),
    (539, 2, 'Chapitre II : De la constatation des infractions'),
    (546, 2, 'Chapitre III : Dispositions pénales'),
    (548, 2, 'Chapitre IV : Dispositions pénales diverses'),
    (549, 0, 'Livre VI : du Règlement des conflits collectifs du travail'),
    (549, 2, 'Chapitre premier : Dispositions générales'),
    (551, 2, 'Chapitre II : De la conciliation'),
    (551, 3, "Section 1 : Tentative de conciliation au niveau de l'inspection du travail"),
    (557, 3, "Section II : La commission provinciale d'enquête et de conciliation"),
    (564, 3, "Section III : La commission nationale d'enquête et de conciliation"),
    (567, 2, "Chapitre III : De l'arbitrage"),
    (567, 3, "Section I : De la procédure d'arbitrage"),
    (575, 3, "Section II : Les recours formés contre les décisions d'arbitrage"),
    (581, 2, "Chapitre IV : De l'exécution des accords de conciliation et des décisions d'arbitrage"),
    (582, 2, 'Chapitre V : Dispositions diverses'),
    (586, 0, 'Livre VII : Dispositions finales'),
]


def place(numero):
    """Les intitulés qui contiennent l'article, du livre à la section : [« Livre II : … », « Titre III : … », …]."""
    n = int(numero)
    if not 1 <= n <= DERNIER_ARTICLE:
        return []
    courant = {}
    for premier, niveau, intitule in PLAN:
        if premier > n:
            break
        courant[niveau] = intitule
        for plus_bas in [k for k in courant if k > niveau]:
            del courant[plus_bas]
    return [courant[k] for k in sorted(courant)]


_NUMERO = r"(\d{1,3}|premier|1er)\b"
MOTIFS_ARTICLE = [
    re.compile(r"\bart(?:icle|\.)?\s*" + _NUMERO + r"[^?\n]{0,20}?\b(?:du\s+)?code\s+du\s+travail\b", re.I),
    re.compile(r"\bcode\s+du\s+travail,?\s*(?:l')?art(?:icle|\.)?\s*" + _NUMERO, re.I),
]
LONGUEUR_EXTRAIT = 600


def numero_dans(texte):
    """« que dit l'article 53 du Code du travail ? » → 53 ; « article premier du code du travail » → 1 ; sinon None."""
    for motif in MOTIFS_ARTICLE:
        m = motif.search(texte or "")
        if m:
            return 1 if m.group(1).lower() in ("premier", "1er") else int(m.group(1))
    return None


def passages_de_l_article(numero, memoire, utilisateur=None, n=2):
    """Les passages lus du Code du travail (texte déposé dans la bibliothèque) qui commencent l'article demandé."""
    if memoire is None:
        return []
    from .lecture import index
    entete = re.compile(r"\bArticle\s+" + ("premier" if numero == 1 else str(numero)) + r"\b(?!\s*bis)", re.I)
    try:
        resultats = index(memoire, utilisateur).chercher(f"article {numero} code du travail", n=30)
    except Exception:                                  # bibliothèque indisponible : la place dans le code suffit
        return []
    trouves = []
    for r in resultats:
        if not re.search(r"code du travail|65[.-]99", r["source"] + " " + r["texte"][:300], re.I):
            continue
        m = entete.search(r["texte"])
        if not m:
            continue
        extrait = " ".join(r["texte"][m.start():].split())
        if len(extrait) > LONGUEUR_EXTRAIT:
            fins = [f.end() for f in re.finditer(r"[.;:](?=\s)", extrait[:LONGUEUR_EXTRAIT]) if f.end() > 150]
            extrait = extrait[:fins[-1]] if fins else extrait[:LONGUEUR_EXTRAIT].rsplit(" ", 1)[0] + " …"
        if all(extrait != e for _, e in trouves):
            trouves.append((r["source"], extrait))
        if len(trouves) >= n:
            break
    return trouves


def reponse_article(texte, memoire=None, utilisateur=None):
    """Réponse exacte à « que dit l'article 53 du Code du travail ? » : place dans le code et lien du texte officiel,
    puis les passages lus. None si la question ne cite pas d'article du Code du travail."""
    numero = numero_dans(texte)
    if numero is None:
        return None
    chemin = place(numero)
    if not chemin:
        return (f"Le Code du travail (loi n° 65-99) compte {DERNIER_ARTICLE} articles : il n'a pas d'article {numero}. "
                f"Texte officiel : [Code du travail (ministère de la Justice, PDF)]({ADRESSE})."), [SOURCE]
    nom = "premier" if numero == 1 else str(numero)
    lignes = [f"**Article {nom} du Code du travail (loi n° 65-99)**, dans :", "\n".join(f"- {c}" for c in chemin),
              "_Les articles du Code du travail n'ont pas d'intitulé propre : voici leur place dans le code._"]
    lus = passages_de_l_article(numero, memoire, utilisateur)
    if lus:
        lignes.append("D'après le texte du Code du travail que j'ai lu :")
        lignes += [f"> {extrait}\n>\n> — _{source}_" for source, extrait in lus]
    else:
        lignes.append("_Je n'ai pas encore lu le texte de cet article : dépose le Code du travail dans ma bibliothèque "
                      "pour que je le cite mot pour mot._")
    lignes.append(f"Texte officiel : [Code du travail, version consolidée au 26/10/2011 (ministère de la Justice, "
                  f"PDF)]({ADRESSE}) — place vérifiée le {VERIFIE_LE}. Des lois plus récentes ont pu modifier le "
                  "contenu de l'article : vérifie la version à jour avant de t'en servir.")
    return "\n\n".join(lignes), [s for s, _ in lus] or [SOURCE]
