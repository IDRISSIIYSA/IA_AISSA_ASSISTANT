"""
Comparer deux scénarios d'une même simulation côte à côte (deux crédits, deux statuts, deux business plans…).

Le visiteur garde un résultat comme « scénario A », change ses chiffres : le résultat courant devient le « scénario B ».
Chaque entrée et chaque résultat sont mis face à face ; quand les deux valeurs sont des nombres de même unité
(« 1 500 000 DH », « 20 % »), l'écart B − A est calculé (en points pour les pourcentages). La comparaison est
elle-même un rapport (PDF, Excel) avec les deux numéros de rapport d'origine.
"""

import re


from .rapports import rapport
from .reseaux import Paresseux

pd = Paresseux("pandas")              # au premier tableau : pas au démarrage

_NOMBRE = re.compile(r"^\s*([−-]?\s*[\d\s  ]+(?:[,.]\d+)?)\s*(.*?)\s*$")


def valeur(texte):
    """« 1 500 000 DH » → (1500000.0, "DH") ; « 20,5 % » → (20.5, "%") ; sinon (None, texte)."""
    m = _NOMBRE.match(str(texte))
    if not m or not re.search(r"\d", m.group(1)):
        return None, str(texte)
    brut = re.sub(r"[\s  ]", "", m.group(1)).replace("−", "-").replace(",", ".")
    try:
        return float(brut), m.group(2)
    except ValueError:
        return None, str(texte)


def ecart(a, b):
    va, ua = valeur(a)
    vb, ub = valeur(b)
    if va is None or vb is None or ua != ub:
        return "" if str(a) == str(b) else "différent"
    d = vb - va
    if abs(d) < 1e-9:
        return "="
    texte = f"{d:+,.2f}".replace(",", " ").replace(".", ",").replace(",00", "")
    if ua == "%":
        return f"{texte} point(s)"
    return f"{texte} {ua}".strip()


# Le critère qui départage deux scénarios, par simulation : (résultat, "min" ou "max", ce qu'il mesure). Les
# simulations sans critère unique (choix à arbitrer, ou verdict déjà donné par la simulation) n'en ont pas.
CRITERES = {
    "Crédit (échéancier)": ("Total remboursé", "min", "le total remboursé"),
    "TEG d'un crédit": ("Coût total du crédit", "min", "le coût total du crédit"),
    "Remboursement anticipé d'un crédit": ("Gain net", "max", "le gain net du remboursement"),
    "Capacité d'emprunt": ("Capital empruntable", "max", "le capital que la banque peut prêter"),
    "Épargne (intérêts composés)": ("Capital final", "max", "le capital final"),
    "Investissement (VAN, TRI)": ("VAN", "max", "la valeur actuelle nette (VAN)"),
    "Valorisation d'entreprise (DCF)": ("Valeur des titres (fonds propres)", "max", "la valeur des titres"),
    "Effet de levier financier": ("Rentabilité financière (après IS)", "max", "la rentabilité financière"),
    "Risque de perte (Monte-Carlo)": ("Probabilité de perte", "min", "la probabilité de perte"),
    "IR (impôt sur le revenu)": ("IR annuel", "min", "l'IR annuel"),
    "IS (impôt sur les sociétés)": ("IS dû", "min", "l'IS dû"),
    "Auto-entrepreneur": ("Impôt", "min", "l'impôt"),
    "Revenus fonciers (loyers)": ("IR dû à cause des loyers", "min", "l'IR dû sur les loyers"),
    "Retenue sur dividendes": ("Dividende net perçu", "max", "le dividende net perçu"),
    "Plus-value immobilière (profit foncier)": ("Net pour le vendeur", "max", "ce qui reste au vendeur"),
    "Frais d'acquisition immobilière": ("Coût complet de l'achat", "min", "le coût complet de l'achat"),
    "Rentabilité locative": ("Rentabilité nette (avant impôt)", "max", "la rentabilité nette"),
    "Douane à l'importation": ("Coût dédouané", "min", "le coût dédouané"),
    "Paie (brut ↔ net)": ("Salaire net", "max", "le salaire net du salarié"),
    "Retraite CNSS (pension)": ("Pension mensuelle estimée", "max", "la pension mensuelle"),
    "Seuil de rentabilité": ("Seuil (unités)", "min", "le seuil de rentabilité (moins d'unités à vendre)"),
    "Coût de revient complet": ("Coût de revient unitaire", "min", "le coût de revient unitaire"),
    "Trésorerie sur 12 mois": ("Solde le plus bas", "max", "le solde le plus bas de l'année"),
    "Besoin en fonds de roulement (BFR)": ("BFR", "min", "le besoin en fonds de roulement"),
}


# Les simulations à arbitrage : deux critères qui s'opposent (le scénario le moins cher n'est pas celui qui rapporte le
# plus). Pas de verdict unique : on montre qui gagne sur chacun, et la personne pèse. Une rubrique peut être un début de
# libellé (« Patrimoine du propriétaire après » : la durée fait partie du libellé).
ARBITRAGES = {
    "Masse salariale et augmentation": [("Surcoût pour l'entreprise", "min", "le surcoût pour l'entreprise"),
                                        ("Gain net annuel par salarié", "max", "le gain net de chaque salarié")],
    "Acheter ou louer": [("Mensualité", "min", "l'effort mensuel (mensualité du crédit)"),
                         ("Patrimoine du propriétaire après", "max", "le patrimoine du propriétaire à la fin")],
}


def _lire(resultats, rubrique):
    """La valeur d'une rubrique (ou de la première dont le libellé commence par elle), ou None."""
    if rubrique in resultats:
        return resultats[rubrique]
    return next((v for k, v in resultats.items() if k.startswith(rubrique)), None)


def arbitrage(nom, scenarios):
    """Pour une simulation à arbitrage : le gagnant de chacun des deux critères. Si le même scénario gagne les deux, il
    l'emporte nettement ; sinon les deux critères s'opposent et la phrase le dit. None si un critère n'est pas
    comparable."""
    gagnants = []
    for rubrique, sens, quoi in ARBITRAGES[nom]:
        lus = [(lettre, _lire(r["resultats"], rubrique)) for lettre, r in scenarios]
        lus = [(lettre, texte, *valeur(texte)) for lettre, texte in lus]
        if any(v is None for _, _, v, _ in lus) or len({u for *_, u in lus}) != 1:
            return None
        meilleur = (min if sens == "min" else max)(lus, key=lambda x: x[2])
        egalite = sum(1 for x in lus if abs(x[2] - meilleur[2]) < 1e-9) > 1
        gagnants.append((None if egalite else meilleur[0], quoi, " ; ".join(f"{l} : {t}" for l, t, _, _ in lus)))
    (g1, q1, v1), (g2, q2, v2) = gagnants
    if g1 and g1 == g2:
        return (f"🏆 Le scénario {g1} l'emporte sur les deux critères : {q1} ({v1}) et {q2} ({v2}).")
    parts = [f"selon {q}, {'égalité' if g is None else f'le scénario {g}'} ({v})" for g, q, v in gagnants]
    return (f"⚖️ Deux critères s'opposent — {parts[0]} ; {parts[1]}. Aucun scénario n'est meilleur sur les deux : "
            "pesez ce qui compte le plus pour vous (trésorerie d'aujourd'hui ou gain à terme).")


def verdict(nom, a, b):
    """Une phrase : le scénario le plus avantageux selon le critère de la simulation, et pourquoi ; None si la
    simulation n'a pas de critère unique ou si le critère n'est pas comparable (valeur absente, unités différentes)."""
    if nom in ARBITRAGES:
        return arbitrage(nom, [("A", a), ("B", b)])
    if nom not in CRITERES:
        return None
    rubrique, sens, quoi = CRITERES[nom]
    texte_a, texte_b = a["resultats"].get(rubrique), b["resultats"].get(rubrique)
    (va, ua), (vb, ub) = valeur(texte_a), valeur(texte_b)
    if va is None or vb is None or ua != ub:
        return None
    if abs(va - vb) < 1e-9:
        return f"⚖️ Égalité sur {quoi} ({texte_a}) : choisissez selon les autres résultats du tableau."
    meilleur = "B" if (vb < va) == (sens == "min") else "A"
    gagnant, perdant = (texte_b, texte_a) if meilleur == "B" else (texte_a, texte_b)
    sens_mot = "plus bas" if sens == "min" else "plus élevé"
    return (f"🏆 Le scénario {meilleur} est le plus avantageux selon {quoi} : {gagnant} contre {perdant} "
            f"(écart B − A : {ecart(texte_a, texte_b)}), car ce critère doit être le {sens_mot} possible.")


def verdict_plusieurs(nom, scenarios):
    """Comme verdict(), pour deux scénarios ou plus : [(étiquette, rapport)] → la phrase, ou None."""
    if nom in ARBITRAGES:
        return arbitrage(nom, scenarios)
    if len(scenarios) == 2:
        return verdict(nom, scenarios[0][1], scenarios[1][1])
    if nom not in CRITERES:
        return None
    rubrique, sens, quoi = CRITERES[nom]
    lus = [(lettre, r["resultats"].get(rubrique), *valeur(r["resultats"].get(rubrique))) for lettre, r in scenarios]
    if any(v is None for _, _, v, _ in lus) or len({u for *_, u in lus}) != 1:
        return None
    choisir = min if sens == "min" else max
    meilleur = choisir(lus, key=lambda x: x[2])
    if sum(1 for x in lus if abs(x[2] - meilleur[2]) < 1e-9) > 1:
        return f"⚖️ Égalité en tête sur {quoi} ({meilleur[1]}) : choisissez selon les autres résultats du tableau."
    autres = " ; ".join(f"{lettre} : {texte}" for lettre, texte, _, _ in lus if lettre != meilleur[0])
    sens_mot = "plus bas" if sens == "min" else "plus élevé"
    return (f"🏆 Le scénario {meilleur[0]} est le plus avantageux selon {quoi} : {meilleur[1]} ({autres}), car ce "
            f"critère doit être le {sens_mot} possible.")


def comparer_plusieurs(scenarios):
    """Tableau à n scénarios : Rubrique, Nature, une colonne par scénario, Écart (dernier − premier)."""
    premier, dernier = scenarios[0][0], scenarios[-1][0]
    lignes = []
    for nature, cle in (("Entrée", "entrees"), ("Résultat", "resultats")):
        rubriques = list(dict.fromkeys(r for _, s in scenarios for r in s[cle]))
        for r in rubriques:
            ligne = {"Rubrique": r, "Nature": nature}
            ligne.update({f"Scénario {lettre}": s[cle].get(r, "—") for lettre, s in scenarios})
            ligne[f"Écart ({dernier} − {premier})"] = ecart(ligne[f"Scénario {premier}"], ligne[f"Scénario {dernier}"])
            lignes.append(ligne)
    return pd.DataFrame(lignes)


def donnees_graphique(nom, scenarios, maximum=5):
    """Les résultats clés en DH, comparables dans tous les scénarios (le critère d'abord) : DataFrame rubrique ×
    scénario pour un graphique en barres ; None s'il n'y en a pas."""
    critere = CRITERES.get(nom, (None,))[0]
    rubriques = list(dict.fromkeys(r for _, s in scenarios for r in s["resultats"]))
    if critere in rubriques:
        rubriques.remove(critere)
        rubriques.insert(0, critere)
    lignes = {}
    for r in rubriques:
        lus = [valeur(s["resultats"].get(r, "")) for _, s in scenarios]
        if all(v is not None and u == "DH" for v, u in lus) and len({v for v, _ in lus}) > 1:
            lignes[r] = {f"Scénario {lettre}": v for (lettre, _), (v, _) in zip(scenarios, lus)}
        if len(lignes) >= maximum:
            break
    return pd.DataFrame(lignes).T if lignes else None


def comparer(a, b):
    """Tableau : Rubrique, Nature, Scénario A, Scénario B, Écart (B − A)."""
    lignes = []
    for nature, cle in (("Entrée", "entrees"), ("Résultat", "resultats")):
        rubriques = list(dict.fromkeys([*a[cle], *b[cle]]))
        for r in rubriques:
            va, vb = a[cle].get(r, "—"), b[cle].get(r, "—")
            lignes.append({"Rubrique": r, "Nature": nature, "Scénario A": va, "Scénario B": vb,
                           "Écart (B − A)": ecart(va, vb)})
    return pd.DataFrame(lignes)


def rapport_comparaison(nom, a, b, c=None):
    scenarios = [("A", a), ("B", b)] + ([("C", c)] if c is not None else [])
    t = comparer(a, b) if c is None else comparer_plusieurs(scenarios)
    col = t.columns[-1]
    differents = t[(t["Nature"] == "Résultat") & ~t[col].isin(["", "="])]
    phrase = verdict_plusieurs(nom, scenarios)
    return rapport(f"Comparaison de {'deux' if c is None else 'trois'} scénarios — {nom}", a["categorie"],
                   {f"Scénario {lettre} (rapport)": s["numero"] for lettre, s in scenarios},
                   {**({("Arbitrage" if nom in ARBITRAGES else "Le plus avantageux"): phrase.lstrip("🏆⚖️ ")}
                       if phrase else {}),
                    "Résultats qui changent": f"{len(differents)} sur {int((t['Nature'] == 'Résultat').sum())}",
                    **{f"Écart — {l['Rubrique']}": l[col] for _, l in differents.head(6).iterrows()}},
                   ["Les deux scénarios sont calculés par la même simulation, avec les mêmes textes et taux.",
                    f"{col.split(' (')[0]} = scénario {col[-6]} − scénario A, quand les deux valeurs sont des "
                    "nombres de même unité (les pourcentages en points)."],
                   [*dict.fromkeys(a["references"] + b["references"])], a.get("annee"), tableau=t,
                   remarques=["Comparez des scénarios réalistes : un écart favorable sur le papier doit être confirmé "
                              "par vos justificatifs et, si besoin, par votre expert-comptable."])
