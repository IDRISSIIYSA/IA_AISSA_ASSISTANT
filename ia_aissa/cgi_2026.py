"""
Code général des impôts, édition 2026 (DGI, à jour de la loi de finances n° 50-25 pour 2026) : structure et intitulé
des articles qu'IA AISSA cite, vérifiés dans le PDF officiel le 21/11/2026.

Source : https://www.finances.gov.ma/Publication/dgi/2025/CGI-2026-FR.pdf (765 pages ; copie identique sur tax.gov.ma
et tgr.gov.ma). Le code compte trois livres, mais la numérotation des articles est continue et inchangée : les
articles cités (19, 73, 99, 144, 247…) gardent leur numéro et leur objet. Deux articles cités autrefois sont abrogés :
l'article 98 (taux réduits de TVA, abrogé par la LF 2024 ; seul l'article 99 fixe désormais 20 % et 10 %) et
l'article 42 (l'auto-entrepreneur relève des articles 42 bis et 42 ter, pas de l'article 41, qui vise la CPU).

Un test vérifie que chaque article cité dans le code d'IA AISSA figure ici et n'est pas abrogé.
"""

import re

ADRESSE = "https://www.finances.gov.ma/Publication/dgi/2025/CGI-2026-FR.pdf"
SOURCE = "Code général des impôts, édition 2026 (DGI), finances.gov.ma/Publication/dgi/2025/CGI-2026-FR.pdf"
VERIFIE_LE = "21/11/2026"
LIVRES = [
    ("Livre premier", "Règles d'assiette et de recouvrement (IS, IR, TVA, droits d'enregistrement, timbre…)", 2, 209),
    ("Livre II", "Procédures fiscales (contrôle, contentieux, prescription, restitutions…)", 210, 248),
    ("Livre III", "Autres droits et taxes", 249, None),
]
ABROGES = {"42", "98"}
ARTICLES = {
    "2": "Personnes imposables (IS)", "10": "Charges déductibles", "13": "Produits des actions, parts sociales et "
    "revenus assimilés", "19": "Taux d'imposition (IS : 20 %, 35 %, 40 %…)", "20": "Déclaration du résultat fiscal "
    "et du chiffre d'affaires", "22": "Revenus et profits imposables (IR)", "23": "Territorialité",
    "28": "Déductions sur le revenu global imposable", "42 bis": "Auto-entrepreneur : détermination de la base "
    "imposable", "57": "Exonérations (revenus salariaux)", "59": "Déductions (frais professionnels, retraite…)",
    "61": "Définition des revenus et profits fonciers", "63": "Exonérations (profits fonciers)",
    "64": "Détermination du revenu foncier imposable", "65": "Détermination du profit foncier imposable",
    "73": "Taux de l'impôt (barème de l'IR, taux spécifiques, auto-entrepreneur)", "74": "Réduction pour charge de "
    "famille", "79": "Déclaration des traitements et salaires", "82": "Déclaration annuelle du revenu global",
    "82 bis": "Déclaration du chiffre d'affaires de l'auto-entrepreneur", "83": "Déclaration des profits fonciers",
    "86": "Dispense de la déclaration annuelle du revenu global", "87": "Définition (TVA)",
    "89": "Opérations obligatoirement imposables", "99": "Taux de la TVA (A : 20 % ; B : 10 %)",
    "101": "Droit à déduction : règle générale", "108": "Périodicité de la déclaration (TVA)",
    "110": "Déclaration mensuelle", "111": "Déclaration trimestrielle", "125": "Affectation du produit de la TVA "
    "et mesures transitoires", "133": "Droits proportionnels (enregistrement)", "144": "Cotisation minimale",
    "145": "Tenue de la comptabilité", "151": "Déclaration des rémunérations allouées à des tiers et des produits "
    "de location", "154 bis": "Déclaration des revenus fonciers versés à des personnes physiques (avant le 1er mars)", "155": "Télédéclaration", "157": "Retenue à la source sur les rémunérations allouées à des tiers et les produits de location", "156": "Retenue à la source sur les salaires et "
    "rentes viagères", "160": "Retenue à la source sur les produits bruts versés aux non-résidents",
    "160 bis": "Retenue à la source sur les revenus fonciers",
    "170": "Recouvrement par paiement spontané (IS)", "173": "Recouvrement par paiement spontané (IR)",
    "174": "Recouvrement par voie de retenue à la source", "184": "Sanctions pour défaut ou retard de déclaration",
    "208": "Sanctions pour paiement tardif", "211": "Conservation des documents comptables",
    "236": "Dégrèvements, remises et modérations", "241": "Restitution en matière de droits d'enregistrement",
    "241 bis": "Restitution en matière d'impôt sur le revenu", "247": "Dates d'effet et dispositions transitoires",
}
# Séance du 31/12/2026 : intitulés relus dans le même PDF officiel (CGI 2026, DGI), un par un, pour les articles les
# plus souvent demandés qui manquaient ; entre parenthèses, l'impôt quand l'intitulé seul est ambigu.
ARTICLES_VERIFIES_LE_31_12_2026 = {
    "3": "Personnes exclues du champ d'application (IS)", "5": "Territorialité (IS)", "6": "Exonérations (IS)",
    "15 bis": "Rémunérations allouées à des tiers (retenue à la source, IS)",
    "15 ter": "Produits de location (retenue à la source, IS)",
    "7": "Conditions d'exonération (IS)", "8": "Résultat fiscal (IS)", "9": "Produits imposables (IS)",
    "11": "Charges non déductibles (IS)", "12": "Déficit reportable (IS)", "24": "Exonérations (IR)",
    "26": "Détermination du revenu global imposable des personnes physiques membres de groupements",
    "30": "Définition des revenus professionnels",
    "31": "Exonérations, abattement et réduction d'impôt (revenus professionnels)",
    "32": "Régimes de détermination du revenu net professionnel", "38": "Détermination du résultat net simplifié",
    "40": "Contribution professionnelle unique : détermination de la base imposable",
    "41": "Contribution professionnelle unique : conditions d'application",
    "42 ter": "Auto-entrepreneur : conditions d'application", "56": "Définition des revenus salariaux et assimilés",
    "60": "Abattement forfaitaire (pensions et rentes viagères)",
    "66": "Définition des revenus et profits de capitaux mobiliers",
    "67": "Fait générateur de l'impôt (revenus et profits de capitaux mobiliers)",
    "68": "Exonérations (revenus et profits de capitaux mobiliers)", "90": "Opérations imposables par option (TVA)",
    "91": "Exonérations sans droit à déduction (TVA)", "92": "Exonérations avec droit à déduction (TVA)",
    "96": "Détermination de la base imposable (TVA)", "102": "Régime des biens amortissables (TVA)",
    "103": "Remboursement (TVA)", "104": "Montant de la taxe déductible ou remboursable (TVA)",
    "112": "Contenu de la déclaration et des pièces annexes (TVA)",
    "127": "Actes et conventions imposables (enregistrement)", "129": "Exonérations (enregistrement)",
    "130": "Conditions d'exonération (enregistrement)", "135": "Droit fixe (enregistrement)",
    "137": "Obligations des notaires, des adoul, des cadi chargés du taoutiq et des secrétaires greffiers",
    "146": "Pièces justificatives de dépenses", "212": "Vérification de comptabilité",
    "220": "Procédure normale de rectification des impositions",
    "228": "Taxation d'office pour défaut de déclaration ou de présentation d'actes et de conventions",
    "232": "Dispositions générales relatives aux délais de prescription",
}
ARTICLES.update(ARTICLES_VERIFIES_LE_31_12_2026)


def livre_de(numero):
    """Le livre du CGI 2026 où se trouve l'article (« 99 », « 42 bis »…)."""
    n = int(str(numero).split()[0])
    return next((nom for nom, _, debut, fin in LIVRES if n >= debut and (fin is None or n <= fin)), None)


def article(numero):
    """« Article 99 du CGI (édition 2026, livre premier) : Taux de la TVA (A : 20 % ; B : 10 %). » ou None."""
    numero = str(numero).strip()
    if numero in ABROGES:
        return f"L'article {numero} du CGI est abrogé dans l'édition 2026 (vérifié le {VERIFIE_LE})."
    titre = ARTICLES.get(numero)
    if titre is None:
        return None
    livre = livre_de(numero)
    livre = "l" + livre[1:] if livre.startswith("Livre I") and not livre.startswith("Livre premier") else livre.lower()
    return f"Article {numero} du CGI (édition 2026, {livre}) : {titre}."   # « livre II », « livre premier »


_NUMERO = r"(\d{1,3}(?:\s+(?:bis|ter))?)\b"
MOTIFS_ARTICLE = [
    re.compile(r"\bart(?:icle|\.)?\s*" + _NUMERO + r"(?:[-\s][IVXLC]+\b)?[^?\n]{0,20}?\b(?:du\s+|de\s+la\s+)?(?:CGI|code"
               r"\s+g[ée]n[ée]ral\s+des\s+imp[ôo]ts)\b", re.I),
    re.compile(r"\b(?:CGI|code\s+g[ée]n[ée]ral\s+des\s+imp[ôo]ts),?\s*(?:l')?art(?:icle|\.)?\s*" + _NUMERO, re.I),
]
LONGUEUR_EXTRAIT = 600
NOTE_COLLEE = re.compile(r"(?<=[^\W\d_]|%)\d{3,4}\b")   # appel de note du PDF collé au mot : « taxe634 », « 20 %636 »


def numero_dans(texte):
    """« que dit l'article 99 du CGI ? » → « 99 » ; « CGI, art. 42 bis » → « 42 bis » ; sinon None."""
    for motif in MOTIFS_ARTICLE:
        m = motif.search(texte or "")
        if m:
            return " ".join(m.group(1).lower().split())
    return None


def passages_de_l_article(numero, memoire, utilisateur=None, n=2):
    """Les passages lus du CGI (PDF déposé dans la bibliothèque) qui commencent l'article demandé : [(source, extrait)].
    L'extrait part de « Article 99 » et s'arrête à une fin de phrase, vers 600 caractères."""
    if memoire is None:
        return []
    from .lecture import index
    suivant = "" if " " in numero else r"(?!\s*(?:bis|ter)\b)"
    entete = re.compile(r"\bArt(?:icle|\.)\s*" + r"\s+".join(numero.split()) + r"\b" + suivant, re.I)
    try:
        resultats = index(memoire, utilisateur).chercher(f"article {numero} {ARTICLES.get(numero, '')}", n=30)
    except Exception:                                  # bibliothèque indisponible : l'intitulé suffit
        return []
    trouves = []
    for r in resultats:
        if not re.search(r"\bCGI\b|code g[ée]n[ée]ral des imp[ôo]ts", r["source"] + " " + r["texte"][:300], re.I):
            continue
        m = entete.search(r["texte"])
        if not m:
            continue
        extrait = NOTE_COLLEE.sub("", " ".join(r["texte"][m.start():].split()))
        if len(extrait) > LONGUEUR_EXTRAIT:
            fins = [f.end() for f in re.finditer(r"[.;:](?=\s)", extrait[:LONGUEUR_EXTRAIT]) if f.end() > 150]
            extrait = extrait[:fins[-1]] if fins else extrait[:LONGUEUR_EXTRAIT].rsplit(" ", 1)[0] + " …"
        if all(extrait != e for _, e in trouves):
            trouves.append((r["source"], extrait))
        if len(trouves) >= n:
            break
    return trouves


def reponse_article(texte, memoire=None, utilisateur=None):
    """Réponse exacte à « que dit l'article 99 du CGI ? » : intitulé, livre et lien du PDF officiel (vérifiés), puis
    les passages lus du CGI 2026 si le PDF est dans la bibliothèque. None si la question ne cite pas d'article."""
    numero = numero_dans(texte)
    if numero is None:
        return None
    if numero in ABROGES:
        lignes = [article(numero)]
    elif numero in ARTICLES:
        lignes = [f"**{article(numero)}**"]
    else:                                              # rien d'inventé : ni intitulé, ni livre, ni existence
        lignes = [f"Je n'ai pas encore vérifié l'intitulé de l'article {numero} du CGI (ni sa place dans l'édition "
                  "2026) : ouvre le PDF officiel ci-dessous."]
    lus = passages_de_l_article(numero, memoire, utilisateur)
    if lus:
        lignes.append("D'après le texte du CGI que j'ai lu (édition indiquée par la source) :")
        lignes += [f"> {extrait}\n>\n> — _{source}_" for source, extrait in lus]
    else:
        lignes.append("_Je n'ai pas encore lu le texte de cet article : dépose le PDF du CGI 2026 dans ma bibliothèque "
                      "pour que je le cite mot pour mot._")
    verifie = "31/12/2026" if numero in ARTICLES_VERIFIES_LE_31_12_2026 else VERIFIE_LE
    lignes.append(f"Texte officiel : [CGI 2026 (DGI, PDF)]({ADRESSE}) — intitulé vérifié le {verifie}.")
    return "\n\n".join(lignes), [s for s, _ in lus] or [SOURCE]
