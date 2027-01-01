"""
Taux d'IS et de TVA exercice par exercice (2022 à 2026), recopiés des notes circulaires de la DGI (lues le 04/11/2026) :

- IS : note circulaire n° 733 relative à la loi de finances 2023, partie « Convergence progressive des taux d'IS
  vers les taux cibles » (article 247-XXXVII-A du CGI ; taux cibles : article 19-I). Depuis 2023, ce sont des taux
  proportionnels : le taux qui correspond au bénéfice net fiscal s'applique à TOUT le bénéfice (plus de barème
  progressif par tranches).
- TVA : note circulaire n° 735 relative à la loi de finances 2024, tableau « Produits ou opérations / taux avant et
  après la réforme » (articles 99 et 247-XXXXI-D du CGI) et exonérations généralisées (article 91).

Rien n'est inventé : un exercice ou un produit absent renvoie None. Les cas particuliers (sociétés conventionnées à
1,5 milliard de DH, sortie du taux de 35 % après trois exercices, période de consommation à cheval sur deux taux de
TVA…) sont signalés dans la réponse, pas calculés.
"""

SOURCE_IS = "DGI, note circulaire n° 733 (loi de finances 2023), art. 247-XXXVII-A et 19-I du CGI"
SOURCE_TVA = "DGI, note circulaire n° 735 (loi de finances 2024), art. 99, 91 et 247-XXXXI-D du CGI"

# ==========================================
# Cotisation minimale (CGI, art. 144-I-D), exercice par exercice — lu le 21/11/2026 dans :
# - la loi de finances n° 70-19 pour 2020, art. 6 (Bulletin officiel, finances.gov.ma/Publication/db/2019/lf2020.pdf) :
#   0,50 %, porté à 0,60 % si le résultat courant hors amortissement est négatif deux exercices de suite (après la
#   période d'exonération) ; 0,25 % (produits de base) ; 6 % (professions libérales à l'IR) ; applicable aux
#   déclarations souscrites à compter du 1er janvier 2020 (l'exercice 2019, déclaré en 2020, en relève : le 0,75 %
#   voté par la LF 2019 n'a pas été appliqué aux déclarations) ;
# - la note circulaire n° 732 (LF 2022) : 0,40 % quand ce résultat est positif, exercices ouverts dès le 01/01/2022 ;
# - la note circulaire n° 733 (LF 2023) : 0,25 % quel que soit ce résultat, 0,15 % (produits de base), 4 %
#   (professions libérales), exercices ouverts dès le 01/01/2023 ;
# - le CGI 2026 (art. 144-I-D et ses notes) : aucun changement par les lois de finances 2024, 2025 et 2026 ; minimums
#   de 3 000 DH (IS) et 1 500 DH (IR, résultat net réel ou simplifié) inchangés depuis la LF 2014.
# ==========================================
SOURCE_CM = ("CGI, art. 144-I-D ; loi de finances n° 70-19 (2020), notes circulaires DGI n° 732 (LF 2022) et n° 733 "
             "(LF 2023) ; CGI 2026 (lu le 21/11/2026)")
PRODUITS_DE_BASE = ("produits pétroliers, gaz, beurre, huile, sucre, farine, eau, électricité et médicaments "
                    "(ventes des entreprises commerciales)")
_CM_2020 = {"normal": .005, "rcha_positif": None, "rcha_negatif_2_exercices": .006, "produits de base": .0025,
            "professions libérales": .06}
_CM_2022 = dict(_CM_2020, rcha_positif=.004)
_CM_2023 = {"normal": .0025, "rcha_positif": None, "rcha_negatif_2_exercices": None, "produits de base": .0015,
            "professions libérales": .04}
CM_PAR_EXERCICE = {2020: _CM_2020, 2021: _CM_2020, 2022: _CM_2022, 2023: _CM_2023, 2024: _CM_2023, 2025: _CM_2023,
                   2026: _CM_2023}
CM_MINIMUM = {"IS": 3_000, "IR": 1_500}
CM_LOI = {2020: "LF 2020", 2021: "LF 2020", 2022: "LF 2022", 2023: "LF 2023", 2024: "LF 2023", 2025: "LF 2023",
          2026: "LF 2023"}


def taux_cm(exercice, cas="normal", rcha_positif=None, rcha_negatif_2_exercices=False):
    """Taux de la cotisation minimale de l'exercice. cas : « normal », « produits de base », « professions libérales ».
    Pour le cas normal en 2020-2022, le résultat courant hors amortissement (RCHA) compte : positif → 0,40 % en 2022 ;
    négatif deux exercices de suite → 0,60 %. None si l'exercice n'est pas couvert (rien n'est inventé)."""
    regime = CM_PAR_EXERCICE.get(exercice)
    if regime is None:
        return None
    if cas != "normal":
        return regime[cas]
    if rcha_negatif_2_exercices and regime["rcha_negatif_2_exercices"]:
        return regime["rcha_negatif_2_exercices"]
    if rcha_positif and regime["rcha_positif"]:
        return regime["rcha_positif"]
    return regime["normal"]


def cas_rcha(exercice, rcha=None, rcha_precedent=None):
    """({rcha_positif, rcha_negatif_2_exercices}, explication) : le cas de cotisation minimale selon le résultat courant
    hors amortissement (RCHA) de l'exercice et de l'exercice précédent. Il ne compte qu'en 2020-2022 (0,40 % si positif
    en 2022 ; 0,60 % s'il est négatif deux exercices de suite) ; depuis 2023, le taux ne dépend plus de ce résultat."""
    regime = CM_PAR_EXERCICE.get(exercice)
    if regime is None or not (regime["rcha_positif"] or regime["rcha_negatif_2_exercices"]) or rcha is None:
        return {}, ""
    if rcha < 0 and rcha_precedent is not None and rcha_precedent < 0 and regime["rcha_negatif_2_exercices"]:
        return ({"rcha_negatif_2_exercices": True},
                f"résultat courant hors amortissement négatif deux exercices de suite → "
                f"{pct(regime['rcha_negatif_2_exercices'])}")
    if rcha > 0 and regime["rcha_positif"]:
        return {"rcha_positif": True}, f"résultat courant hors amortissement positif → {pct(regime['rcha_positif'])}"
    return {}, f"taux normal de l'exercice → {pct(regime['normal'])}"


def cotisation_minimale(base, exercice, impot="IS", **cas):
    """{taux, montant, minimum, regle} : le plus élevé du taux × base (produits HT) et du minimum légal."""
    taux = taux_cm(exercice, **cas)
    if taux is None:
        return None
    minimum = CM_MINIMUM[impot]
    calcul = round(max(base, 0) * taux, 2)
    return {"taux": taux, "montant": max(calcul, minimum), "minimum": minimum, "calcul": calcul,
            "regle": "minimum légal" if minimum > calcul else "taux × produits"}


def historique_cm():
    """Les lignes « 2020 : 0,5 % (0,6 % si…) ; … » pour la réponse et le rapport."""
    lignes = []
    for annee, r in CM_PAR_EXERCICE.items():
        normal = pct(r["normal"])
        if r["rcha_positif"]:
            normal += f" ({pct(r['rcha_positif'])} si le résultat courant hors amortissement est positif"
            normal += f", {pct(r['rcha_negatif_2_exercices'])} s'il est négatif deux exercices de suite)"
        elif r["rcha_negatif_2_exercices"]:
            normal += f" ({pct(r['rcha_negatif_2_exercices'])} si le résultat courant hors amortissement est négatif " \
                      "deux exercices de suite)"
        lignes.append(f"{annee} : {normal} ; produits de base {pct(r['produits de base'])} ; professions libérales "
                      f"{pct(r['professions libérales'])} ({CM_LOI[annee]})")
    return lignes
EXERCICES = (2022, 2023, 2024, 2025, 2026)
SEUIL_PETIT, SEUIL_MOYEN, SEUIL_GRAND = 300_000, 1_000_000, 100_000_000

# Taux d'IS par exercice (exercice ouvert à compter du 1er janvier de l'année), selon l'ancien taux de départ
_PETIT = {2022: .10, 2023: .125, 2024: .15, 2025: .175, 2026: .20}            # bénéfice ≤ 300 000 DH
_MOYEN = {a: .20 for a in EXERCICES}                                          # 300 001 à 1 000 000 DH
_31_BAS = {2022: .31, 2023: .2825, 2024: .255, 2025: .2275, 2026: .20}        # > 1 MDH et < 100 MDH
_31_HAUT = {2022: .31, 2023: .32, 2024: .33, 2025: .34, 2026: .35}            # ≥ 100 MDH
_INDUSTRIEL = {2022: .26, 2023: .245, 2024: .23, 2025: .215, 2026: .20}       # industriels, > 1 MDH et < 100 MDH
_ZAI_CFC = {2022: .15, 2023: .1625, 2024: .175, 2025: .1875, 2026: .20}        # zones d'accélération industrielle, CFC
_PLAFONNE_HAUT = {2022: .20, 2023: .2375, 2024: .275, 2025: .3125, 2026: .35}  # taux plafonné 20 %, ≥ 100 MDH
_CREDIT = {2022: .37, 2023: .3775, 2024: .385, 2025: .3925, 2026: .40}        # banques, BAM, CDG, assurances

CATEGORIES_IS = {
    "droit commun": "Sociétés de droit commun",
    "industriel": "Sociétés industrielles",
    "plafonné": "Taux plafonné de 20 % (exportatrices, hôtelières, minières, artisanales, enseignement privé, "
                "sportives, promoteurs immobiliers conventionnés, exploitations agricoles, externalisation de services)",
    "zai/cfc": "Zones d'accélération industrielle et statut Casablanca Finance City",
    "crédit/assurance": "Établissements de crédit, Bank Al-Maghrib, CDG, entreprises d'assurances et de réassurance",
}


def taux_is(benefice, exercice, categorie="droit commun"):
    """Taux d'IS (proportionnel) d'un exercice ouvert en `exercice`, pour un bénéfice net fiscal et une catégorie.
    Renvoie {"taux", "is", "regle", "source"} ou None si l'exercice n'est pas couvert (avant 2022, après 2026 :
    voir le CGI de l'année)."""
    if exercice not in EXERCICES or categorie not in CATEGORIES_IS:
        return None
    b = max(0.0, float(benefice))
    if categorie == "crédit/assurance":
        taux, regle = _CREDIT[exercice], "taux des établissements de crédit et des assurances"
    elif categorie == "zai/cfc":
        taux, regle = _ZAI_CFC[exercice], "taux spécifique ZAI / CFC (le taux de 35 % ne s'applique pas)"
    elif b >= SEUIL_GRAND:
        taux = (_PLAFONNE_HAUT if categorie == "plafonné" else _31_HAUT)[exercice]
        regle = "bénéfice ≥ 100 MDH"
    elif b > SEUIL_MOYEN:
        if categorie == "plafonné":
            taux, regle = .20, "taux plafonné de 20 % maintenu (bénéfice > 1 MDH et < 100 MDH)"
        elif categorie == "industriel":
            taux, regle = _INDUSTRIEL[exercice], "activité industrielle, bénéfice > 1 MDH et < 100 MDH"
        else:
            taux, regle = _31_BAS[exercice], "bénéfice > 1 MDH et < 100 MDH"
    elif b > SEUIL_PETIT:
        taux, regle = _MOYEN[exercice], "bénéfice de 300 001 à 1 000 000 DH"
    else:
        taux, regle = _PETIT[exercice], "bénéfice ≤ 300 000 DH"
    if exercice == 2022:
        regle += " (2022 : taux proportionnels de la LF 2022, note circulaire n° 732 — fin du barème progressif)"
    return {"taux": taux, "is": round(b * taux, 2), "regle": regle, "source": SOURCE_IS}


# ==========================================
# 2020 et 2021 : barème PROGRESSIF (chaque tranche à son taux), séance du 01/01/2027
# CGI, édition 2021 (DGI, finances.gov.ma/Publication/dgi/2021/cgi2021-fr.pdf), art. 19-I-A et B, lu le 01/01/2027 ;
# LF n° 70-19 (2020), art. 6-IV-6° et 7° : « applicables au titre des exercices ouverts à compter du 1er janvier
# 2020 » ; la LF 2021 ne modifie pas l'article 19-I.
# ==========================================
EXERCICES_PROGRESSIFS = (2020, 2021)
SOURCE_IS_PROGRESSIF = ("CGI, édition 2021 (DGI), art. 19-I-A et B (barème progressif) et 19-II ; loi de finances "
                        "n° 70-19 pour 2020, art. 6-IV (exercices ouverts à compter du 1er janvier 2020)")
ADRESSE_CGI_2021 = "https://www.finances.gov.ma/Publication/dgi/2021/cgi2021-fr.pdf"
_TRANCHES_2020 = [(300_000, .10), (1_000_000, .20), (None, .31)]


def is_par_tranches(benefice, exercice, categorie="droit commun"):
    """IS d'un exercice ouvert en 2020 ou 2021 : barème progressif, calculé tranche par tranche (10 % jusqu'à
    300 000 DH, 20 % de 300 001 à 1 000 000 DH, 31 % au-delà ; 28 % au-delà pour l'industrie sous 100 MDH ; 20 % au-delà
    pour les activités plafonnées) ; taux uniques de 37 % (crédit, assurances) et 15 % (CFC, ZAI).
    {"is", "taux" (taux moyen), "tranches": [(libellé, base, taux, impôt)], "regle", "source"} ou None."""
    if exercice not in EXERCICES_PROGRESSIFS or categorie not in CATEGORIES_IS:
        return None
    b = max(0.0, float(benefice))
    if categorie in ("crédit/assurance", "zai/cfc"):
        taux = .37 if categorie == "crédit/assurance" else .15
        regle = ("taux de 37 % des établissements de crédit et des assurances (art. 19-I-B)" if taux == .37 else
                 "taux spécifique de 15 % après les 5 exercices d'exonération (art. 19-II) : statut CFC dès 2020, zones "
                 "d'accélération industrielle à compter du 1er janvier 2021")
        return {"is": round(b * taux, 2), "taux": taux, "tranches": [("Tout le bénéfice", b, taux, round(b * taux, 2))],
                "regle": regle, "source": SOURCE_IS_PROGRESSIF}
    haut = {"industriel": .28 if b < SEUIL_GRAND else .31, "plafonné": .20}.get(categorie, .31)
    tranches, bas, total = [], 0.0, 0.0
    for plafond, taux in [(300_000, .10), (1_000_000, .20), (None, haut)]:
        base = max(0.0, (b if plafond is None else min(b, plafond)) - bas)
        libelle = (f"{dh(bas + 1)} à {dh(plafond)}" if plafond and bas else f"jusqu'à {dh(plafond)}" if plafond
                   else f"au-delà de {dh(bas)}")
        if base > 0:
            tranches.append((libelle, base, taux, round(base * taux, 2)))
            total += base * taux
        if plafond is None or b <= plafond:
            break
        bas = plafond
    regle = {"industriel": ("activité industrielle : 28 % au lieu de 31 % au-delà de 1 MDH (bénéfice < 100 MDH)"
                            if haut == .28 else "activité industrielle, bénéfice ≥ 100 MDH : 31 % au-delà de 1 MDH"),
             "plafonné": "activité plafonnée : 20 % au-delà de 1 MDH (art. 19-I-A, 1° à 9°)"}.get(
        categorie, "barème progressif de droit commun : 10 %, 20 %, 31 %")
    return {"is": round(total, 2), "taux": total / b if b else 0.0, "tranches": tranches, "regle": regle,
            "source": SOURCE_IS_PROGRESSIF}


# TVA : produits dont le taux a changé avec la loi de finances 2024 (taux en vigueur au 1er janvier de l'année)
TVA_PAR_EXERCICE = {
    "énergie électrique": {2023: .14, 2024: .16, 2025: .18, 2026: .20},
    "électricité d'origine renouvelable (vente par les producteurs)": {2023: .14, 2024: .12, 2025: .10, 2026: .10},
    "location du compteur d'électricité": {2023: .07, 2024: .11, 2025: .15, 2026: .20},
    "transport urbain et transport routier de voyageurs et de marchandises": {2023: .14, 2024: .13, 2025: .12,
                                                                               2026: .10},
    "autres transports de voyageurs et de marchandises (hors ferroviaire)": {2023: .14, 2024: .16, 2025: .18,
                                                                             2026: .20},
    "eau des réseaux de distribution publique (usage autre que domestique), assainissement, location du compteur":
        {2023: .07, 2024: .10, 2025: .10, 2026: .10},
    "eau à usage domestique, assainissement et compteur d'eau du même usage": {2023: .07, 2024: 0.0, 2025: 0.0,
                                                                               2026: 0.0},
    "sucre raffiné ou aggloméré": {2023: .07, 2024: .08, 2025: .09, 2026: .10},
    "voiture économique (et ses intrants, montage)": {2023: .07, 2024: .10, 2025: .10, 2026: .10},
    "services des agents et courtiers d'assurances": {2023: .14, 2024: .12, 2025: .10, 2026: .10},
}
EXONERES_DEPUIS_2024 = ["produits pharmaceutiques", "fournitures scolaires (et leurs intrants)",
                        "eau à usage domestique (taux 0 % avec droit à déduction)",
                        "beurre dérivé du lait d'origine animale", "conserves de sardines", "lait en poudre",
                        "savon de ménage"]
MOTS_PRODUITS = {                       # mots d'une question → produit du tableau
    "renouvelable": "électricité d'origine renouvelable (vente par les producteurs)",
    "solaire": "électricité d'origine renouvelable (vente par les producteurs)",
    "compteur d'électricité": "location du compteur d'électricité",
    "compteur électrique": "location du compteur d'électricité",
    "électricité": "énergie électrique", "electricite": "énergie électrique", "kahraba": "énergie électrique",
    "transport urbain": "transport urbain et transport routier de voyageurs et de marchandises",
    "transport routier": "transport urbain et transport routier de voyageurs et de marchandises",
    "taxi": "transport urbain et transport routier de voyageurs et de marchandises",
    "autocar": "transport urbain et transport routier de voyageurs et de marchandises",
    "transport aérien": "autres transports de voyageurs et de marchandises (hors ferroviaire)",
    "transport maritime": "autres transports de voyageurs et de marchandises (hors ferroviaire)",
    "eau domestique": "eau à usage domestique, assainissement et compteur d'eau du même usage",
    "eau potable": "eau à usage domestique, assainissement et compteur d'eau du même usage",
    "sucre": "sucre raffiné ou aggloméré", "voiture économique": "voiture économique (et ses intrants, montage)",
    "courtier": "services des agents et courtiers d'assurances",
    "courtage": "services des agents et courtiers d'assurances",
}


def taux_tva(produit, exercice):
    """Taux de TVA d'un produit du tableau de la réforme pour une année, ou None (produit hors réforme : voir les
    taux de droit commun, 20 % ou 10 %, et les exonérations)."""
    taux = TVA_PAR_EXERCICE.get(produit, {})
    if exercice in taux:
        return taux[exercice]
    if taux and exercice > max(taux):
        return taux[max(taux)]                      # réforme achevée en 2026 : le dernier taux reste en vigueur
    return None


def produit_dans(texte):
    t = texte.lower()
    return next((p for mot, p in sorted(MOTS_PRODUITS.items(), key=lambda e: -len(e[0])) if mot in t), None)


def pct(t):
    """0.2825 → « 28,25 % » ; 0.2 → « 20 % »."""
    return f"{t * 100:.2f}".rstrip("0").rstrip(".").replace(".", ",") + " %"


def fiche_is_par_exercice():
    """Tableau Markdown des taux transitoires d'IS (lignes : situation ; colonnes : exercices)."""
    lignes = [("Bénéfice ≤ 300 000 DH", _PETIT), ("300 001 à 1 000 000 DH", _MOYEN),
              ("> 1 MDH et < 100 MDH (droit commun)", _31_BAS), ("> 1 MDH et < 100 MDH (industriel)", _INDUSTRIEL),
              ("≥ 100 MDH (droit commun et industriel)", _31_HAUT), ("≥ 100 MDH (anciennement plafonné à 20 %)",
                                                                      _PLAFONNE_HAUT),
              ("ZAI et Casablanca Finance City", _ZAI_CFC), ("Banques, BAM, CDG, assurances", _CREDIT)]
    entete = "| Situation | " + " | ".join(str(a) for a in EXERCICES) + " |\n|---|" + "---|" * len(EXERCICES) + "\n"
    corps = "\n".join(f"| {nom} | " + " | ".join(pct(t[a]) for a in EXERCICES) + " |" for nom, t in lignes)
    return entete + corps


def fiche_tva_par_exercice():
    annees = (2023, 2024, 2025, 2026)
    entete = "| Produit ou opération | " + " | ".join(str(a) for a in annees) + " |\n|---|" + "---|" * len(annees) + "\n"
    corps = "\n".join(f"| {p} | " + " | ".join(pct(t[a]) for a in annees) + " |"
                      for p, t in TVA_PAR_EXERCICE.items())
    return entete + corps + "\n\nExonérés depuis le 1er janvier 2024 : " + ", ".join(EXONERES_DEPUIS_2024) + "."


# ==========================================
# Réponse de la pensée propre quand une question nomme un exercice (« taux IS 2024 », « TVA électricité 2025 »)
# ==========================================
import re as _re

ANNEE = _re.compile(r"(?<![\d.,])(202[2-6])(?![\d.,])(?!\s*(dh|dhs|dirhams?|mad)\b)")   # « 2026 dh » : un montant
ANNEE_CM = _re.compile(r"(?<![\d.,])(20(?:19|2[0-6]))(?![\d.,])(?!\s*(dh|dhs|dirhams?|mad)\b)")
CONTEXTE_IS = _re.compile(r"(impôt sur les sociétés|impot sur les societes|\bis\b|dariba\b.*\b(charika|chrika|rb7)|"
                          r"\b(rb7|arba7)\b.*\bcharika\b)")
CONTEXTE_FISCAL = _re.compile(r"(taux|bénéfice|benefice|société|societe|dh\b|dirhams?|exercice|impôt|impot|combien|"
                              r"calcul|chhal|ch7al|dariba|banque|assurance|industri|export|hôtel|hotel|\bcfc\b|"
                              r"\bzai\b|électricité|electricite|transport|eau|sucre)")


def exercice_dans(texte):
    from .langues import detecter_langue
    t = texte.lower()
    francais = _re.search(r"(impôt|impot|taux|bénéfice|benefice|banque|assurance|société|societe|\bdh\b|dirham|"
                          r"industri|\btva\b|exercice|dariba|charika|\bcfc\b|\bzai\b|export|hôtel|hotel)", t)
    if detecter_langue(texte) == "English" and not francais:   # « what is … in 2024 » : « is » anglais, pas l'impôt
        return None
    if _re.search(r"cotisation minimale|\bcm\b", t):
        m = ANNEE_CM.search(t)
        return int(m.group(1)) if m else None
    m = ANNEE.search(t)
    if not m or not ((_re.search(r"\btva\b", t) or CONTEXTE_IS.search(t)) and CONTEXTE_FISCAL.search(t)):
        return None
    return int(m.group(1))


def categorie_dans(texte):
    t = texte.lower()
    if _re.search(r"(banque|bancaire|établissement de crédit|assurance|bank al-maghrib|\bcdg\b)", t):
        return "crédit/assurance"
    if _re.search(r"(\bcfc\b|casablanca finance city|\bzai\b|zone d'accélération|zone franche)", t):
        return "zai/cfc"
    if _re.search(r"(export|hôtel|hotel|minière|miniere|artisan|enseignement privé|sportive|agricole|externalisation)",
                  t):
        return "plafonné"
    if _re.search(r"(industri|usine)", t):
        return "industriel"
    return "droit commun"


def repondre_par_exercice(texte, valeurs, exercice):
    """(réponse, étapes) pour une question d'IS ou de TVA qui nomme un exercice ; None si elle n'en relève pas.
    `valeurs` : les montants de la question, année retirée."""
    from .connaissances import calculer_tva
    t = texte.lower()
    dh = lambda v: f"{v:,.0f}".replace(",", " ") + " DH"
    if _re.search(r"\btva\b", t):
        produit = produit_dans(t)
        if produit is None:
            return None                       # produit hors réforme : taux de droit commun, géré ailleurs
        taux = taux_tva(produit, exercice)
        if taux is None:
            return None
        evolution = " → ".join(f"{a} : {pct(v)}" for a, v in TVA_PAR_EXERCICE[produit].items())
        if valeurs:
            v = max(valeurs)
            r = calculer_tva(v, taux, "ttc" in t)
            debut = (f"TVA **{pct(taux)}** en {exercice} sur « {produit} » : montant **{dh(v)}** "
                     f"{'TTC' if 'ttc' in t else 'HT'} → HT {dh(r['ht'])}, TVA {dh(r['tva'])}, **TTC {dh(r['ttc'])}**.")
        else:
            debut = f"Taux de TVA en {exercice} sur « {produit} » : **{pct(taux)}**."
        return (debut + f"\n\nÉvolution prévue par la loi de finances 2024 : {evolution}. "
                f"Pour une consommation à cheval sur deux années, chaque partie prend le taux de sa période. "
                f"_Source : {SOURCE_TVA}._",
                [f"Exercice trouvé : {exercice} ; produit reconnu : {produit}.",
                 "Taux lu dans le tableau de la réforme de la TVA (taux en vigueur au 1er janvier)."])
    if _re.search(r"cotisation minimale|\bcm\b", t):
        return repondre_cm(t, valeurs, exercice)
    if CONTEXTE_IS.search(t):
        categorie = categorie_dans(t)
        if _re.search(r"(chiffre d['’ ]?\s*affaires|\bca\b|produits|ventes|recettes|cotisation minimale)", t):
            return None                       # IS dû avec cotisation minimale : calcul détaillé ailleurs
        if valeurs:
            b = max(valeurs)
            r = taux_is(b, exercice, categorie)
            if r is None:
                return None
            return (f"Exercice {exercice}, {CATEGORIES_IS[categorie].split(' (')[0].lower()} : bénéfice net fiscal "
                    f"**{dh(b)}** ({r['regle']}) → taux **{pct(r['taux'])}** sur tout le bénéfice → **IS {dh(r['is'])}**."
                    f"\n\nÀ comparer à la cotisation minimale ({pct(taux_cm(exercice))} des produits en {exercice}, "
                    f"au moins 3 000 DH) : le plus élevé est dû. _Source : {r['source']}._",
                    [f"Exercice trouvé : {exercice} ; catégorie : {categorie}.",
                     "Taux transitoire de l'exercice (taux proportionnel, appliqué à tout le bénéfice)."])
        lignes = [("bénéfice ≤ 300 000 DH", taux_is(1, exercice, categorie)),
                  ("300 001 à 1 000 000 DH", taux_is(500_000, exercice, categorie)),
                  ("> 1 MDH et < 100 MDH", taux_is(10_000_000, exercice, categorie)),
                  ("≥ 100 MDH", taux_is(200_000_000, exercice, categorie))]
        if categorie in ("zai/cfc", "crédit/assurance"):
            lignes = [("taux unique", lignes[0][1])]
        return (tableau_is(exercice, categorie),
                [f"Exercice trouvé : {exercice} ; catégorie : {categorie}.", "Taux transitoires 2023-2026 de l'IS."])
    return None


def tableau_is(exercice, categorie="droit commun"):
    """Séance du 01/01/2027 : « taux de l'IS en 2024 » → tableau des taux par tranche de bénéfice pour l'exercice
    demandé, entre l'exercice précédent et le suivant (période transitoire de la LF 2023, jusqu'en 2026)."""
    tranches = [("≤ 300 000 DH", 1), ("300 001 à 1 000 000 DH", 500_000), ("> 1 MDH et < 100 MDH", 10_000_000),
                ("≥ 100 MDH", 200_000_000)]
    if categorie in ("zai/cfc", "crédit/assurance"):
        tranches = [("Taux unique (quel que soit le bénéfice)", 1)]
    annees = [a for a in (exercice - 1, exercice, exercice + 1) if a in EXERCICES]
    entete = ("| Bénéfice net fiscal | " + " | ".join(f"**{a}**" if a == exercice else str(a) for a in annees)
              + " |\n|---|" + "---|" * len(annees))
    lignes = [f"| {nom} | " + " | ".join((f"**{pct(taux_is(b, a, categorie)['taux'])}**" if a == exercice
                                         else pct(taux_is(b, a, categorie)["taux"])) for a in annees) + " |"
              for nom, b in tranches]
    transition = ("exercice de la période transitoire 2023-2026 (loi de finances 2023) : les taux convergent vers "
                  "20 % et 35 % (40 % pour les banques et assurances) en 2026" if 2023 <= exercice <= 2025 else
                  "fin de la période transitoire : taux cibles de la loi de finances 2023" if exercice == 2026 else
                  "première année des taux proportionnels (loi de finances 2022)")
    nom = CATEGORIES_IS[categorie].split(" (")[0]
    return (f"**Taux de l'IS pour l'exercice {exercice}** — {nom[0].lower() + nom[1:]} "
            f"(exercice ouvert à compter du 1er janvier {exercice}) :\n\n" + entete + "\n" + "\n".join(lignes) +
            f"\n\nLe taux de la tranche s'applique à **tout** le bénéfice (taux proportionnel, pas un barème par "
            f"tranches) ; {transition}. À comparer à la cotisation minimale ({pct(taux_cm(exercice))} des produits, "
            f"au moins 3 000 DH) : le plus élevé est dû. _Source : {SOURCE_IS}._")


def repondre_cm(texte, valeurs, exercice):
    """« cotisation minimale 2022 », « CM 2021 sur 2 000 000 DH de chiffre d'affaires » : taux et montant de l'exercice."""
    if exercice not in CM_PAR_EXERCICE:
        if exercice == 2019:
            return ("Pour 2019, la loi de finances avait voté 0,75 %, mais la loi de finances 2020 a ramené la cotisation "
                    "minimale à 0,50 % pour toutes les déclarations déposées à partir du 1er janvier 2020 : l'exercice "
                    "2019, déclaré en 2020, relève donc de 0,50 % (0,60 % si le résultat courant hors amortissement "
                    f"était négatif deux exercices de suite). _Source : {SOURCE_CM}._", ["Exercice trouvé : 2019."])
        return None
    t = texte.lower()
    cas = ("professions libérales" if _re.search(r"(profession libérale|professions libérales|médecin|avocat|"
                                                  r"architecte|notaire|expert[- ]comptable)", t)
           else "produits de base" if _re.search(r"(pétrol|petrol|carburant|\bgaz\b|beurre|huile|sucre|farine|"
                                                  r"médicament|medicament|pharmacie)", t) else "normal")
    impot = "IR" if cas == "professions libérales" or _re.search(r"(\bir\b|personne physique|impôt sur le revenu)",
                                                                  t) else "IS"
    regime = CM_PAR_EXERCICE[exercice]
    etapes = [f"Exercice trouvé : {exercice} ; cas : {cas} ; impôt : {impot}."]
    if valeurs:
        base = max(valeurs)
        r = cotisation_minimale(base, exercice, impot, cas=cas)
        debut = (f"Cotisation minimale {exercice} ({cas}) : {dh(base)} × **{pct(r['taux'])}** = {dh(r['calcul'])} ; "
                 f"minimum légal {dh(r['minimum'])} → **{dh(r['montant'])}** à payer si l'impôt calculé sur le "
                 "bénéfice est plus faible.")
        etapes.append("Base : produits hors TVA (chiffre d'affaires, produits financiers, subventions).")
    else:
        debut = f"Taux de la cotisation minimale en {exercice} : **{pct(taux_cm(exercice, cas))}** ({cas})."
    if cas == "normal" and regime["rcha_negatif_2_exercices"]:
        debut += (f" Attention : en {exercice}, ce taux dépendait du résultat courant hors amortissement — "
                  + (f"{pct(regime['rcha_positif'])} s'il était positif, " if regime["rcha_positif"] else "")
                  + f"{pct(regime['rcha_negatif_2_exercices'])} s'il était négatif deux exercices de suite.")
    return (debut + f" Minimums : {dh(CM_MINIMUM['IS'])} (IS), {dh(CM_MINIMUM['IR'])} (IR) ; exonération pendant "
            "les 36 premiers mois d'exploitation (sociétés) ou les 3 premiers exercices (IR).\n\nHistorique :\n"
            + "\n".join(f"- {l}" for l in historique_cm()) + f"\n\n_Source : {SOURCE_CM}._", etapes)


def dh(v):
    return f"{v:,.0f}".replace(",", " ") + " DH"


# ==========================================
# Intérêts des comptes courants créditeurs d'associés (CGI, art. 10-II-A-2°) : déductibles seulement si le capital
# social est entièrement libéré, pour les sommes avancées dans la limite du capital, au taux maximum fixé chaque année
# par arrêté (d'après le taux des bons du Trésor à six mois de l'année précédente). Seuls les taux lus dans le
# Bulletin officiel sont encodés ; une année absente renvoie None (rien n'est inventé).
# ==========================================
TAUX_COMPTES_COURANTS = {
    2026: (0.0215, "Arrêté n° 231-26 du 6 février 2026, Bulletin officiel n° 7488 du 5 mars 2026, p. 259 "
                   "(sgg.gov.ma, lu le 13/12/2026)"),
}
SOURCE_COMPTES_COURANTS = "CGI, art. 10-II-A-2° (et art. 35 pour l'IR)"


def taux_comptes_courants(exercice):
    """(taux, source) de l'année, ou None si l'arrêté de l'année n'a pas encore été lu."""
    return TAUX_COMPTES_COURANTS.get(int(exercice))


def interets_comptes_courants(avances, taux_pratique, exercice, capital, capital_libere=True):
    """Part déductible et part à réintégrer des intérêts versés aux associés sur leurs comptes courants.
    avances : sommes avancées (moyenne de l'exercice) ; taux_pratique : taux servi (0,04 pour 4 %). None si le taux
    maximum de l'exercice n'est pas connu."""
    connu = taux_comptes_courants(exercice)
    if connu is None:
        return None
    taux_max, source = connu
    verses = round(max(avances, 0) * max(taux_pratique, 0), 2)
    if not capital_libere:
        deductibles, pourquoi = 0.0, "capital social non entièrement libéré : aucun intérêt déductible"
    else:
        base = min(max(avances, 0), max(capital, 0))
        deductibles = round(base * min(max(taux_pratique, 0), taux_max), 2)
        limites = [m for m, ok in (("sommes plafonnées au capital social", avances > capital),
                                   (f"taux ramené à {pct(taux_max)}", taux_pratique > taux_max)) if ok]
        pourquoi = " ; ".join(limites) or "dans les limites (capital et taux)"
    return {"taux_max": taux_max, "source": source, "verses": verses, "deductibles": deductibles,
            "reintegres": round(verses - deductibles, 2), "pourquoi": pourquoi}


QUESTION_COMPTES_COURANTS = _re.compile(r"comptes?\s+courants?\s+(d['’\s]\s*|des\s+)?associ", _re.I)


def reponse_comptes_courants(texte, annee=None):
    """« Taux des intérêts des comptes courants d'associés en 2026 ? » → taux maximum de l'année et conditions."""
    if not QUESTION_COMPTES_COURANTS.search(texte or ""):
        return None
    trouvee = _re.search(r"(?<![\d.,])(20\d\d)(?![\d.,])", texte)
    annee = int(trouvee.group(1)) if trouvee else (annee or max(TAUX_COMPTES_COURANTS))
    conditions = ("Conditions (CGI, art. 10-II-A-2°) : capital social **entièrement libéré**, sommes portant intérêts "
                  "déductibles **plafonnées au montant du capital social**, avances faites pour les besoins de "
                  "l'exploitation. Au-delà du taux ou du plafond, l'excédent d'intérêts est réintégré au résultat "
                  "fiscal. Pour un calcul chiffré : Simulations → IS, rubrique « Comptes courants d'associés ».")
    connu = taux_comptes_courants(annee)
    if connu is None:
        dernier = max(TAUX_COMPTES_COURANTS)
        return (f"Je n'ai pas encore lu l'arrêté qui fixe le taux de {annee} : je préfère ne pas l'inventer. "
                f"Le dernier taux que j'ai vérifié est **{pct(TAUX_COMPTES_COURANTS[dernier][0])} pour {dernier}** "
                f"({TAUX_COMPTES_COURANTS[dernier][1]}).\n\n{conditions}", [TAUX_COMPTES_COURANTS[dernier][1]])
    taux, source = connu
    return (f"Taux maximum des intérêts déductibles des comptes courants d'associés pour **{annee} : {pct(taux)}** "
            f"({source}).\n\n{conditions}", [source, SOURCE_COMPTES_COURANTS])
