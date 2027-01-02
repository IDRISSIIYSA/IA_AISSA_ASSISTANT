"""
L'espace des simulations : la liste, classée par type, dans la barre latérale ; chaque simulation produit un rapport
justifié (méthode, lois et articles, année de référence et taux appliqués), traçable et téléchargeable en PDF.
"""

import datetime

import streamlit as st

from .chrono import aujourdhui_au_maroc
from . import baremes as B
from . import connaissances as K
from . import simulations as S
from .rapports import journaliser, markdown, pdf, rapport

CATEGORIES = {
    "🧭 Mes obligations (guide)": ["Mes impôts et déclarations (calendrier)", "Feuille de route du débutant",
                                   "Choisir son statut (comparaison)", "Documents et attestations de régularité",
                                   "Taux en vigueur et mises à jour"],
    "📚 Impôts décortiqués": ["IR décortiqué", "IS décortiqué", "TVA décortiquée", "État 9421 (traitements et salaires)",
                             "Déclaration du revenu global (personnes physiques)", "Revenus fonciers (loyers) décortiqués"],
    "🧾 Fiscalité": ["IR (impôt sur le revenu)", "IS (impôt sur les sociétés)", "TVA due ou crédit de TVA",
                    "Revenus fonciers (loyers)", "Plus-value immobilière (profit foncier)", "Retenue sur dividendes", "Pénalités de retard (IS, TVA, IR)",
                    "Auto-entrepreneur", "Douane à l'importation"],
    "👥 RH et paie": ["Bulletin de paie complet", "Paie (brut ↔ net)", "État 9421 (préparation)",
                     "Masse salariale et augmentation", "Heures supplémentaires", "Indemnité de licenciement",
                     "Congés payés", "Solde de tout compte", "Retraite CNSS (pension)"],
    "📊 Projets et business plans": ["Business plan sur 5 ans", "Étude de sensibilité du projet",
                                    "Plan de financement initial"],
    "📒 Comptabilité": ["Amortissement", "Seuil de rentabilité", "Prix de vente et marges", "Coût de revient complet",
                       "Ratios financiers (bilan)"],
    "🏦 Banque": ["Crédit (échéancier)", "TEG d'un crédit", "Remboursement anticipé d'un crédit", "Capacité d'emprunt",
                 "Leasing ou crédit",
                 "Épargne (intérêts composés)"],
    "💰 Finance": ["Investissement (VAN, TRI)", "Besoin en fonds de roulement (BFR)", "Trésorerie sur 12 mois",
                  "Valorisation d'entreprise (DCF)", "Effet de levier financier", "Risque de perte (Monte-Carlo)"],
    "🛠️ Technique": ["Consommation électrique", "Section de câble électrique", "Pompe (puissance et coût)",
                    "Stock optimal (Wilson)"],
    "🏗️ Bâtiment": ["Béton (ciment, sable, gravier)", "Ferraillage (poids d'acier)", "Maçonnerie (blocs et mortier)",
                   "Peinture", "Carrelage"],
    "🏠 Immobilier": ["Rentabilité locative", "Frais d'acquisition immobilière", "Acheter ou louer"],
    "☀️ Énergie": ["Énergie solaire (photovoltaïque)", "Chauffe-eau solaire", "Groupe électrogène"],
    "📈 Statistiques et prévision": ["Croissance et projection (TCAM)", "Tendance et prévision (régression)",
                                    "Taille d'échantillon (sondage)"],
}
CODE_TRAVAIL = "Loi n° 65-99 relative au Code du travail"
CNSS_AMO = ("CNSS : Dahir portant loi n° 1-72-184 du 27 juillet 1972 relatif au régime de sécurité sociale ; AMO : loi "
            "n° 65-00 portant code de la couverture médicale de base")


def dh(v, decimales=2):
    texte = f"{v:,.{decimales}f}".replace(",", " ").replace(".", ",")
    return texte.removesuffix(",00") + " DH"


def pc(v):
    return f"{v * 100:.2f}".rstrip("0").rstrip(",.").replace(".", ",") + " %"


def version():
    """Numéro des contrôles de navigation (liste, bouton Chat / Simulations, listes de la page). Il change à chaque
    changement de simulation ou de page : les contrôles sont alors recréés avec la bonne valeur de départ, au lieu
    d'être modifiés par le programme. Une ancienne valeur renvoyée en retard par le navigateur (serveur lent) vise
    un contrôle qui n'existe plus et ne peut plus défaire le choix."""
    return st.session_state.get("version_navigation", 0)


def naviguer(simulation=None, mode=None, valeurs=None):
    """Change la simulation (None pour aucune) et la page, puis recrée les contrôles. valeurs : {clé du champ:
    valeur} tirées de la question du chat, reprises comme valeurs de départ (voir prerempli)."""
    st.session_state["preremplir"] = dict(valeurs or {})
    if simulation:
        st.session_state["simulation"] = simulation
    else:
        st.session_state.pop("simulation", None)
    st.session_state["mode_visiteur"] = mode or (MODES[1] if simulation else MODES[0])
    st.session_state["version_navigation"] = version() + 1


def prerempli(cle, defaut):
    """Valeur de départ du champ `cle` : le chiffre tiré de la question du chat, une seule fois, à l'ouverture de la
    simulation (l'ancienne saisie de ce champ est oubliée pour ne pas le masquer) ; sinon la valeur par défaut."""
    valeurs = st.session_state.get("preremplir") or {}
    if cle not in valeurs:
        return defaut
    st.session_state.pop(cle, None)
    return type(defaut)(valeurs.pop(cle))


def barre_laterale():
    """Toutes les simulations, classées par type, dans une seule liste déroulante de la barre latérale (on peut y
    taper pour chercher). Renvoie la simulation choisie."""
    toutes = [(categorie, nom) for categorie, noms in CATEGORIES.items() for nom in noms]
    libelles = [f"{categorie.split()[0]} {nom}" for categorie, nom in toutes]     # l'icône dit le type : 👥 Paie…
    noms = [nom for _, nom in toutes]
    cle = f"sim_liste_{version()}"

    def choisir():
        choix = st.session_state.get(cle)
        if choix:
            naviguer(noms[libelles.index(choix)])

    actuelle = st.session_state.get("simulation")
    with st.sidebar:
        heure_du_maroc_laterale()
        st.markdown("## 🧮 Simulations")
        st.caption(f"{len(toutes)} simulations et guides, classés par type. Résultats justifiés (lois, articles, année, "
                   "taux) et rapport PDF traçable.")
        st.caption(" · ".join(categorie for categorie in CATEGORIES))
        st.selectbox("Choisir une simulation", libelles, index=noms.index(actuelle) if actuelle in noms else None,
                     key=cle, on_change=choisir, placeholder="🔎 Choisir ou taper (paie, crédit, TVA…)",
                     label_visibility="collapsed")
        if actuelle:
            st.button("✖ Fermer la simulation", width="stretch", on_click=naviguer)
    return actuelle


@st.fragment(run_every=60)
def heure_du_maroc_laterale():
    """L'heure du Maroc en petit, redessinée seule chaque minute (le reste de la page ne se relance pas)."""
    from .chrono import ligne_heure
    st.caption(ligne_heure() + " — dates limites comptées à l'heure du Maroc.")


MODES = ["💬 Chat avec IA AISSA", "🧮 Simulations et guides"]


def choix_principal():
    """Sur mobile, la barre latérale est cachée : le même choix, par type puis par simulation, dans la page."""
    actuelle = st.session_state.get("simulation") or next(iter(CATEGORIES.values()))[0]
    st.session_state["simulation"] = actuelle
    categorie = categorie_de(actuelle)
    types = list(CATEGORIES)
    cle_type, cle_sim = f"choix_type_{version()}", f"choix_sim_{version()}"

    def changer_type():
        naviguer(CATEGORIES[st.session_state[cle_type]][0])

    def changer_simulation():
        naviguer(st.session_state[cle_sim])

    c = st.columns(2)
    c[0].selectbox("Type", types, index=types.index(categorie), key=cle_type, on_change=changer_type)
    c[1].selectbox("Simulation ou guide", CATEGORIES[categorie], index=CATEGORIES[categorie].index(actuelle),
                   key=cle_sim, on_change=changer_simulation)
    return actuelle


def excel(r):
    """Le rapport en classeur Excel : une feuille de synthèse (données, résultats, méthode, références, traçabilité)
    et le tableau de calcul, pour le reprendre dans ses propres fichiers."""
    import io
    import pandas as pd
    lignes = ([("Rapport", r["titre"]), ("Numéro", r["numero"]), ("Date", r["date"]), ("Type", r["categorie"]),
               ("Année de référence", r.get("annee") or "")]
              + [("", "")] + [("Donnée : " + k, v) for k, v in r["entrees"].items()]
              + [("", "")] + [("Résultat : " + k, v) for k, v in r["resultats"].items()]
              + [("", "")] + [("Méthode", m) for m in r["methode"]] + [("Référence", x) for x in r["references"]]
              + [("Proposition", x) for x in r.get("conseils", [])] + [("À savoir", x) for x in r.get("remarques", [])]
              + [("", ""), ("Empreinte SHA-256", r["empreinte"]), ("Limites", r["limites"])])
    sortie = io.BytesIO()
    with pd.ExcelWriter(sortie, engine="openpyxl") as classeur:
        pd.DataFrame(lignes, columns=["Rubrique", "Valeur"]).to_excel(classeur, sheet_name="Synthèse", index=False)
        if r.get("tableau") is not None:
            r["tableau"].to_excel(classeur, sheet_name="Tableau", index=False)
        for titre, tableau in r.get("annexes", {}).items():          # tableaux complémentaires (CPC, par année…)
            tableau.to_excel(classeur, sheet_name=titre[:31], index=False)
        for feuille in classeur.book.worksheets:
            for colonne in feuille.columns:
                largeur = max(len(str(c.value or "")) for c in colonne)
                feuille.column_dimensions[colonne[0].column_letter].width = min(80, max(12, largeur + 2))
    return sortie.getvalue()


def categorie_de(nom):
    return next(c for c, noms in CATEGORIES.items() if nom in noms)


def afficher(nom, memoire):
    """La simulation choisie : saisie, rapport justifié, tableau, et téléchargement du PDF."""
    st.markdown(f"### {nom}")
    r = construire(nom, memoire)
    if r is None:
        return
    st.markdown(markdown(r), unsafe_allow_html=True)
    coche = r.get("cochable")
    if r.get("tableau") is not None and coche:          # une colonne à cocher (échéances payées…), gardée en mémoire
        colonne = coche["colonne"]
        edite = st.data_editor(r["tableau"], hide_index=True, width="stretch", height=260, key=coche["cle"],
                               disabled=[c for c in r["tableau"].columns if c != colonne],
                               column_config={colonne: st.column_config.CheckboxColumn(colonne, help=coche["aide"])})
        coche["sauver"](edite)
        r["tableau"] = edite.assign(**{colonne: edite[colonne].map(lambda v: "✅" if v else "")})   # PDF et Excel
    elif r.get("tableau") is not None:
        st.dataframe(r["tableau"], hide_index=True, width="stretch", height=260)
    c = st.columns(2)
    if c[0].download_button("📄 Rapport PDF", pdf(r), f"{r['numero']}.pdf", "application/pdf", key=f"pdf_{nom}",
                            width="stretch"):
        journaliser(memoire, r)
    if c[1].download_button("📊 Classeur Excel", excel(r), f"{r['numero']}.xlsx",
                            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key=f"xlsx_{nom}",
                            width="stretch"):
        journaliser(memoire, r)
    comparaison(nom, r, memoire)


def comparaison(nom, r, memoire):
    """Garder ce résultat comme scénario A (puis B), avec un nom facultatif (« banque X ») : le résultat courant devient
    le scénario suivant, et les scénarios sont mis côte à côte (tableau, verdict, graphique, rapport). Les scénarios
    gardés le restent d'une visite à l'autre (en base, pour cette personne)."""
    from .scenarios import (a_garder, charger_scenarios, comparer, comparer_plusieurs, donnees_graphique, etiquettes,
                            rapport_comparaison, sauver_scenarios, verdict_plusieurs)
    cle_a, cle_b = f"scenario_A_{nom}", f"scenario_B_{nom}"
    utilisateur = st.session_state.get("utilisateur")
    if not st.session_state.get(f"scenarios_lus_{nom}"):          # une fois par session : ceux de la dernière visite
        st.session_state[f"scenarios_lus_{nom}"] = True
        try:
            for cle, s in zip((cle_a, cle_b), charger_scenarios(memoire, utilisateur, nom)):
                st.session_state.setdefault(cle, s)
        except Exception:                                           # base indisponible : la page s'affiche quand même
            pass
    a, b = st.session_state.get(cle_a), st.session_state.get(cle_b)

    def sauver():
        try:
            sauver_scenarios(memoire, utilisateur, nom, [s for s in (st.session_state.get(cle_a),
                                                                      st.session_state.get(cle_b)) if s])
        except Exception:
            pass
    libre = a is None or (b is None and r["entrees"] != a["entrees"])
    place = 0 if a is None else 1                                  # une case de nom par place : A, puis B
    nom_courant = st.text_input("Nom de ce scénario (facultatif)", key=f"nom_scenario_{nom}_{place}", max_chars=30,
                                placeholder="ex. banque X, offre 2, sans augmentation…") if libre else ""
    c = st.columns(2)
    if a is None:
        if c[0].button("📌 Garder comme scénario A", key=f"garder_A_{nom}", width="stretch",
                       help="Gardez ce résultat, changez vos chiffres : je mets les scénarios côte à côte (jusqu'à 3). "
                            "Ils restent gardés pour votre prochaine visite."):
            st.session_state[cle_a] = a = a_garder(r, nom_courant)
            sauver()
            st.toast(f"Scénario {etiquettes([a])[0]} gardé : changez vos chiffres pour obtenir le scénario suivant.")
        if a is None:
            return
    elif b is None and r["entrees"] != a["entrees"]:
        if c[0].button("📌 Garder aussi ce scénario", key=f"garder_B_{nom}", width="stretch",
                       help="Un troisième jeu de chiffres deviendra le scénario C."):
            st.session_state[cle_b] = b = a_garder(r, nom_courant)
            sauver()
            st.toast("Scénario gardé : changez encore vos chiffres pour obtenir le scénario C.")
    if c[1].button("🗑️ Oublier les scénarios", key=f"oublier_A_{nom}", width="stretch"):
        st.session_state.pop(cle_a, None)
        st.session_state.pop(cle_b, None)
        sauver()
        return
    gardes = [a] + ([b] if b is not None else [])
    titre = lambda n: (f"#### ⚖️ Scénario {n[0]} ou scénario {n[1]} ?" if len(n) == 2 else
                       f"#### ⚖️ Scénarios {n[0]}, {n[1]} ou {n[2]} ?")
    if any(g["numero"] == r["numero"] or g["entrees"] == r["entrees"] for g in gardes):
        suivant = "ABC"[len(gardes)]
        st.markdown(titre(etiquettes(gardes) + [suivant]))
        st.caption(f"Changez vos chiffres ci-dessus : le résultat courant deviendra le scénario {suivant}.")
        return
    courant = {**r, "nom_scenario": (nom_courant or "").strip()}
    noms = etiquettes(gardes + [courant])
    scenarios = list(zip(noms, gardes + [r]))
    st.markdown(titre(noms))
    phrase = verdict_plusieurs(nom, scenarios)
    if phrase:
        icone, texte = phrase.split(" ", 1)
        st.success(texte, icon=icone)
    t = comparer(a, r, noms) if len(scenarios) == 2 else comparer_plusieurs(scenarios)
    st.dataframe(t, hide_index=True, width="stretch")
    graphique = donnees_graphique(nom, scenarios)
    if graphique is not None:
        st.caption("Résultats clés en DH, scénario par scénario")
        st.bar_chart(graphique, stack=False, horizontal=True)
    rc = (rapport_comparaison(nom, a, b, r, noms=noms) if b is not None else
          rapport_comparaison(nom, a, r, noms=noms))
    c2 = st.columns(2)
    if c2[0].download_button("📄 Comparaison PDF", pdf(rc), f"{rc['numero']}.pdf", "application/pdf",
                             key=f"pdf_cmp_{nom}", width="stretch"):
        journaliser(memoire, rc)
    if c2[1].download_button("📊 Comparaison Excel", excel(rc), f"{rc['numero']}.xlsx",
                             "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             key=f"xlsx_cmp_{nom}", width="stretch"):
        journaliser(memoire, rc)


def construire(nom, memoire):
    c = st.columns(3)
    if nom == "IR (impôt sur le revenu)":
        annees = B.annees_couvertes("ir", memoire)
        annee = c[0].selectbox("Année de référence", annees[::-1], key="ir_annee")
        revenu = c[1].number_input("Revenu net imposable annuel (DH)", 0.0, value=120_000.0, step=5_000.0, key="ir_rev")
        try:
            x = B.ir_annee(revenu, annee, memoire)
        except ValueError as e:
            st.warning(str(e))
            return None
        p = x["periode"]
        tranches = " ; ".join(("au-delà" if t[0] == float("inf") else f"jusqu'à {dh(t[0], 0)}") + f" : {pc(t[1])}"
                              + (f" (− {dh(t[2], 0)})" if t[2] else "") for t in p["bareme"])
        conseils = [f"Chaque dirham de plus est imposé à {pc(x['taux_marginal'])} (taux marginal) : c'est ce taux qui compte "
                    "pour juger d'une prime ou d'une dépense déductible."]
        if x["taux_marginal"] >= 0.30:
            conseils.append("Leviers légaux à étudier : cotisations de retraite complémentaire déductibles (CGI, art. 28), "
                            "intérêts d'un prêt pour l'habitation principale (art. 28), dons aux organismes reconnus "
                            "d'utilité publique (art. 28) ; faites chiffrer chaque levier par votre expert-comptable.")
        if x["taux_marginal"] == 0:
            conseils.append("Revenu sous le seuil d'exonération : aucune optimisation d'IR à rechercher.")
        return rapport(nom, categorie_de(nom), {"Année de référence": annee, "Revenu net imposable annuel": dh(revenu)},
                       {"Taux marginal": pc(x["taux_marginal"]), "Somme à déduire": dh(x["somme_a_deduire"]),
                        "IR annuel": dh(x["ir_annuel"]), "IR mensuel": dh(x["ir_mensuel"]),
                        "Taux moyen": pc(x["taux_moyen"])},
                       [f"Barème {annee} (période {p['de']}–{p['a']}) : {tranches}.",
                        f"IR = revenu × taux marginal − somme à déduire = {dh(revenu)} × {pc(x['taux_marginal'])} − "
                        f"{dh(x['somme_a_deduire'])} = {dh(x['ir_annuel'])}.",
                        "La somme à déduire évite de taxer tout le revenu au taux le plus haut : chaque tranche n'est "
                        "imposée qu'à son propre taux."],
                       [p["loi"], *(f"Source consultée : {s}" for s in p["sources"]), f"Vérifié le {B.VERIFIE_LE}."],
                       annee, remarques=["Barèmes antérieurs à 2010 non encodés faute de source vérifiée : "
                                         "l'administrateur peut les ajouter à partir du Bulletin officiel."], conseils=conseils)
    if nom == "IS (impôt sur les sociétés)":
        p = B.periode("is", 2026)
        benefice = c[0].number_input("Résultat fiscal (DH)", value=500_000.0, step=10_000.0, key="is_ben")
        produits = c[1].number_input("Produits / chiffre d'affaires HT (DH)", 0.0, value=3_000_000.0, step=100_000.0,
                                     key="is_prod")
        from . import taux_exercice as TE
        categorie = c[2].selectbox("Catégorie de société", list(TE.CATEGORIES_IS), key="is_sect",
                                   format_func=lambda k: TE.CATEGORIES_IS[k].split(" (")[0],
                                   help="Taux plafonné : exportatrices, hôtelières, minières, artisanales, enseignement "
                                        "privé, sportives, exploitations agricoles… (note circulaire DGI n° 733).")
        c2 = st.columns(3)
        exercice = c2[0].selectbox("Exercice (ouvert à compter du 1er janvier)",
                                   [2026, 2025, 2024, 2023, 2022, 2021, 2020], key="is_ex",
                                   help="2020 et 2021 : barème progressif, chaque tranche à son taux (CGI 2021, art. 19).")
        debut = c2[1].date_input("Début d'activité de la société", value=datetime.date(2015, 1, 1), key="is_debut")
        base_cm = c2[2].checkbox("Vente de produits de base", key="is_base",
                                 help=f"Taux réduit de cotisation minimale pour : {TE.PRODUITS_DE_BASE} (CGI, art. 144-I-D).")
        secteur = TE.CATEGORIES_IS[categorie].split(" (")[0]
        mois_activite = (exercice - debut.year) * 12 + (12 - debut.month + 1)
        cas_rcha, pourquoi_cm = {}, ""
        if not base_cm and TE.cas_rcha(exercice, 0.0)[1]:   # 2020-2022 : le taux dépend du résultat courant
            c3 = st.columns(2)
            rcha = c3[0].number_input("Résultat courant hors amortissement de l'exercice (DH)", value=benefice,
                                      step=10_000.0, key="is_rcha",
                                      help="Résultat courant (avant éléments non courants), dotations aux amortissements "
                                           "réintégrées. Positif : 0,40 % en 2022 (CGI, art. 144-I-D).")
            rcha_prec = c3[1].number_input("Même résultat pour l'exercice précédent (DH)", value=benefice,
                                           step=10_000.0, key="is_rcha_prec",
                                           help="Négatif deux exercices de suite : 0,60 %.")
            cas_rcha, pourquoi_cm = TE.cas_rcha(exercice, rcha, rcha_prec)
        cca, benefice_saisi = None, benefice
        with st.expander("Comptes courants d'associés : intérêts versés (CGI, art. 10-II-A-2°)"):
            connu = TE.taux_comptes_courants(exercice)
            if connu is None:
                st.caption(f"Taux maximum de {exercice} pas encore lu au Bulletin officiel : calcul indisponible pour cet "
                           f"exercice (taux vérifiés : {', '.join(map(str, sorted(TE.TAUX_COMPTES_COURANTS)))}).")
            else:
                c4 = st.columns(4)
                avances = c4[0].number_input("Sommes avancées (moyenne, DH)", 0.0, value=0.0, step=50_000.0,
                                             key="is_cca_avances")
                taux_cca = c4[1].number_input("Taux servi (%)", 0.0, 20.0, value=4.0, step=0.25, key="is_cca_taux")
                capital = c4[2].number_input("Capital social (DH)", 0.0, value=100_000.0, step=10_000.0,
                                             key="is_cca_capital")
                libere = c4[3].checkbox("Capital entièrement libéré", value=True, key="is_cca_libere")
                st.caption(f"Taux maximum {exercice} : {TE.pct(connu[0])} — {connu[1]}. Le résultat fiscal saisi est "
                           "supposé contenir les intérêts en charge : l'excédent non déductible lui est ajouté.")
                if avances:
                    cca = TE.interets_comptes_courants(avances, taux_cca / 100, exercice, capital, libere)
                    benefice += cca["reintegres"]
        x = K.calculer_is_du(benefice, produits)
        cm = TE.cotisation_minimale(produits, exercice, "IS", cas="produits de base" if base_cm else "normal",
                                    **cas_rcha)
        x["cotisation_minimale"] = cm["montant"]                      # taux de l'exercice (CGI, art. 144-I-D)
        progressif = TE.is_par_tranches(benefice, exercice, categorie)  # 2020-2021 : tranche par tranche
        transitoire = progressif or TE.taux_is(benefice, exercice, categorie)   # 2022-2026 : taux de l'exercice
        x["taux"] = transitoire["taux"]
        x["is"] = progressif["is"] if progressif else round(max(benefice, 0) * x["taux"], 2)
        x["is_du"] = max(x["is"], x["cotisation_minimale"])
        x["retenu"] = "cotisation minimale" if x["cotisation_minimale"] > x["is"] else "IS proportionnel"
        nouvelle = mois_activite <= 36                     # CGI art. 144 : exonération de cotisation minimale 36 mois
        if nouvelle:
            x["cotisation_minimale"] = 0.0
            x["is_du"] = x["is"]
            x["retenu"] = "IS proportionnel (cotisation minimale exonérée : société de moins de 36 mois)"
        conseils = []
        if x["retenu"] == "cotisation minimale":
            conseils.append("La cotisation minimale dépasse l'IS : la marge est faible ou négative. Priorité : rétablir la "
                            "rentabilité (prix, coûts) plutôt que chercher à réduire l'IS.")
        if benefice > 0 and x["taux"] >= 0.20:
            conseils.append("Vérifiez que toutes les charges déductibles sont comptabilisées (amortissements, provisions "
                            "justifiées, dotations) : chaque 100 000 DH de charge déductible réduit l'IS de "
                            f"{dh(100_000 * (progressif['tranches'][-1][2] if progressif else x['taux']))}"
                            + (" (taux de la dernière tranche)." if progressif else "."))
        if 90_000_000 <= benefice < 100_000_000 and categorie in ("droit commun", "industriel", "plafonné") \
                and not progressif:
            conseils.append("Bénéfice proche du seuil de 100 millions DH : au-delà, tout le bénéfice passe à 35 %. "
                            "Anticipez avec votre conseil (calendrier des produits et charges, investissements).")
        return rapport(nom, categorie_de(nom), {"Exercice": exercice, "Catégorie": secteur,
                                                "Début d'activité": debut.strftime("%d/%m/%Y"),
                                                "Résultat fiscal": dh(benefice_saisi), "Produits": dh(produits)},
                       {**({"Intérêts de comptes courants réintégrés": dh(cca["reintegres"])} if cca else {}),
                        ("Taux moyen d'IS" if progressif else "Taux d'IS"): TE.pct(x["taux"]),
                        ("IS (barème progressif)" if progressif else "IS proportionnel"): dh(x["is"]),
                        "Cotisation minimale": dh(x["cotisation_minimale"]), "IS dû": dh(x["is_du"]),
                        "Retenu": x["retenu"]},
                       [*([f"Comptes courants d'associés : {dh(cca['verses'])} d'intérêts versés, {dh(cca['deductibles'])} "
                           f"déductibles ({cca['pourquoi']}), {dh(cca['reintegres'])} réintégrés : résultat fiscal "
                           f"porté à {dh(benefice)}."] if cca else []),
                        *([f"Exercice {exercice} : {progressif['regle']} — chaque tranche est imposée à son propre "
                           "taux (barème progressif, avant les taux proportionnels de la LF 2022)."] +
                          [f"Tranche {lib} : {dh(base)} × {TE.pct(t)} = {dh(m)}." for lib, base, t, m in
                           progressif["tranches"]] +
                          [f"IS = {' + '.join(dh(m) for *_, m in progressif['tranches'])} = {dh(x['is'])} (taux moyen "
                           f"{TE.pct(x['taux'])})."] if progressif else
                          [f"Taux de l'exercice {exercice} ({transitoire['regle']}) : {TE.pct(x['taux'])}, appliqué à "
                           "tout le bénéfice (taux proportionnel depuis la LF 2022, transitoire 2023-2026 : 20 %, 35 % "
                           "ou 40 % en 2026).",
                           f"IS proportionnel = {dh(max(benefice, 0))} × {TE.pct(x['taux'])} = {dh(x['is'])}."]),
                        f"Cotisation minimale {exercice} = max(3 000 DH ; {TE.pct(cm['taux'])} × {dh(produits)}) = "
                        f"{dh(cm['montant'])}" + (" (taux réduit des produits de base)." if base_cm else
                                                  f" ({pourquoi_cm})." if pourquoi_cm else "."),
                        f"IS dû = le plus élevé des deux = {dh(x['is_du'])}."],
                       [p["loi"], (TE.SOURCE_IS_PROGRESSIF + f" — {TE.ADRESSE_CGI_2021}, lu le 01/01/2027" if progressif
                                   else TE.SOURCE_IS + " (taux de chaque exercice, lus le 04/11/2026)"),
                        TE.SOURCE_CM + " (cotisation minimale de chaque exercice)",
                        *([f"{TE.SOURCE_COMPTES_COURANTS} ; {cca['source']}"] if cca else []),
                        *(f"Source consultée : {s}" for s in p["sources"]), f"Vérifié le {B.VERIFIE_LE}."],
                       exercice, remarques=[
                           "Cotisation minimale de l'exercice choisi (0,25 % de 2023 à 2026, 0,15 % pour les produits de "
                           "base ; en 2022 : 0,50 %, 0,40 % si le résultat courant hors amortissement est positif, "
                           "0,60 % s'il est négatif deux exercices de suite ; historique depuis 2020 : demandez "
                           "« cotisation minimale 2021 » dans le chat).",
                           "Non appliqués : sociétés conventionnées à 1,5 milliard de DH (20 % permanent), maintien à "
                           "35 % pendant trois exercices après un bénéfice ≥ 100 MDH, réductions d'impôt spécifiques. "
                           "Appliqué : exonération de cotisation minimale pendant les 36 premiers mois d'activité "
                           "(CGI, art. 144).",
                           *(["2020-2021 : contribution sociale de solidarité sur les bénéfices (loi de finances 2021, "
                              "édition 2021 du CGI : 1,5 %, 2,5 % ou 3,5 % selon le bénéfice net, dès 1 MDH, calculée "
                              "sur le dernier exercice clos) non comprise dans ce calcul."] if progressif else [])], conseils=conseils)
    if nom == "TVA due ou crédit de TVA":
        annee = c[0].selectbox("Année de référence", B.annees_couvertes("tva")[::-1], key="tva_annee")
        coll = c[1].number_input("TVA collectée sur les ventes", 0.0, value=prerempli("tva_coll", 50_000.0), key="tva_coll")
        ded = c[2].number_input("TVA déductible sur les achats", 0.0, value=prerempli("tva_ded", 30_000.0), key="tva_ded")
        p = B.periode("tva", annee)
        x = K.calculer_tva_due(coll, ded)
        conseils = []
        if x["credit_de_tva"] > 0:
            conseils.append("Crédit de TVA : il s'impute sur les déclarations suivantes. S'il devient structurel (taux de "
                            "vente inférieur au taux d'achat, export, investissements), étudiez les cas de remboursement "
                            "prévus par le CGI (art. 103) avec votre expert-comptable.")
        else:
            conseils.append("Contrôlez que toute la TVA déductible est récupérée : factures conformes (identifiant fiscal, "
                            "montants HT/TVA), paiement effectif, délai d'un an pour la déduction.")
        return rapport(nom, categorie_de(nom), {"Année de référence": annee, "TVA collectée": dh(coll),
                                                "TVA déductible": dh(ded)},
                       {"TVA due": dh(x["tva_due"]), "Crédit de TVA": dh(x["credit_de_tva"])},
                       [f"Taux en vigueur en {annee} : normal {pc(p['taux']['normal'])} ; réduits : "
                        + ", ".join(pc(t) if isinstance(t, float) else t for t in p["taux"]["réduits"]) + ".",
                        f"TVA due = collectée − déductible = {dh(coll)} − {dh(ded)} = {dh(coll - ded)}.",
                        "Si le résultat est négatif, c'est un crédit de TVA reportable sur les déclarations suivantes."],
                       [p["loi"], "CGI, art. 101 (droit à déduction)", *(f"Source consultée : {s}" for s in p["sources"]),
                        f"Vérifié le {B.VERIFIE_LE}."], annee, remarques=[p["remarque"]], conseils=conseils)
    if nom == "Auto-entrepreneur":
        ca = c[0].number_input("Chiffre d'affaires annuel (DH)", 0.0, value=150_000.0, step=10_000.0, key="ae_ca")
        act = c[1].radio("Activité", ["services", "commerce"], key="ae_act")
        x = S.auto_entrepreneur(ca, act)
        conseils = []
        if x["depasse_le_plafond"]:
            conseils.append("Plafond dépassé : passez au régime du résultat net simplifié ou créez une SARL (associé "
                            "unique possible) ; comparez la charge fiscale et sociale avant le changement.")
        elif ca > 0.8 * x["plafond"]:
            conseils.append(f"Vous êtes à {ca / x['plafond']:.0%} du plafond : préparez dès maintenant le passage à une "
                            "forme sociale adaptée pour ne pas être bloqué en cours d'année.")
        else:
            conseils.append("Régime très avantageux à ce niveau : gardez des justificatifs du chiffre d'affaires et "
                            "déclarez-le chaque trimestre.")
        return rapport(nom, categorie_de(nom), {"Activité": x["activite"], "Chiffre d'affaires": dh(ca)},
                       {"Impôt": dh(x["impot"]), "Taux": pc(x["taux"]), "Plafond": dh(x["plafond"], 0),
                        "Plafond dépassé": "oui" if x["depasse_le_plafond"] else "non"},
                       [f"Impôt = chiffre d'affaires × {pc(x['taux'])} = {dh(x['impot'])}.",
                        "Taux : 0,5 % (commerce, industrie, artisanat), 1 % (services)."],
                       ["Loi n° 114-13 relative au statut de l'auto-entrepreneur", "CGI, art. 73 (taux de l'IR)",
                        f"Taux et plafonds de la base de connaissances (mise à jour {K.MISE_A_JOUR})."], 2026, conseils=conseils)
    if nom == "Douane à l'importation":
        caf = c[0].number_input("Valeur CAF (DH)", 0.0, value=100_000.0, step=5_000.0, key="dou_caf")
        di = c[1].number_input("Droit d'importation (%)", 0.0, 200.0, 17.5, key="dou_di") / 100
        x = K.calculer_droits_import(caf, di)
        conseils = ["Vérifiez l'origine de la marchandise : avec un certificat d'origine (EUR.1 pour l'Union européenne, "
                    "accords de libre-échange), le droit d'importation peut être réduit ou nul.",
                    "La TVA à l'import est déductible si la marchandise sert à une activité taxable : intégrez-la dans "
                    "votre trésorerie, pas dans votre coût de revient."]
        return rapport(nom, categorie_de(nom), {"Valeur CAF": dh(caf), "Droit d'importation": pc(di)},
                       {"Droit d'importation": dh(x["droit_importation"]), "TVA à l'import": dh(x["tva_import"]),
                        "Total droits et taxes": dh(x["total_droits_et_taxes"]),
                        "Coût dédouané": dh(x["cout_total_dedouane"])},
                       [f"Droit = valeur CAF × taux = {dh(caf)} × {pc(di)} = {dh(x['droit_importation'])}.",
                        f"TVA à l'import = (valeur CAF + droit) × 20 % = {dh(x['tva_import'])}."],
                       ["Code des douanes et impôts indirects (dahir n° 1-77-339) et tarif douanier de l'ADII",
                        "CGI : TVA à l'importation", x["remarque"]], 2026, conseils=conseils)
    if nom == "Paie (brut ↔ net)":
        sens = c[0].radio("Je connais", ["le brut", "le net"], key="paie_sens2")
        montant = c[1].number_input("Montant mensuel (DH)", 0.0, value=8000.0, step=500.0, key="paie_mont2")
        brut = K.brut_pour_net(montant) if sens == "le net" else montant
        x = K.calculer_paie(brut)
        base = min(brut, K.PLAFOND_CNSS_MENSUEL)
        conseils = ["Pour le bulletin complet (prime d'ancienneté, charges de famille, allocations familiales, formation "
                    "professionnelle, contrôle du SMIG), ouvrez « Bulletin de paie complet »."]
        if x["ir"] > 0:
            conseils.append("Indemnités exonérées dans les limites légales (transport, panier…) : même net pour un coût "
                            "employeur plus faible, mais des droits CNSS calculés sur un brut plus bas.")
        return rapport(nom, categorie_de(nom), {"Année de référence": 2026, "Saisie": f"{dh(montant)} ({sens})"},
                       {"Salaire brut": dh(brut), "CNSS salarié": dh(x["cnss_salarie"]), "AMO salarié": dh(x["amo_salarie"]),
                        "Frais professionnels": dh(x["frais_professionnels"]), "Net imposable": dh(x["net_imposable"]),
                        "IR": dh(x["ir"]), "Salaire net": dh(x["salaire_net"]),
                        "Charges patronales": dh(x["charges_patronales"]),
                        "Coût employeur": dh(brut + x["charges_patronales"])},
                       [f"CNSS = {pc(K.CNSS_SALARIE)} × min(brut ; 6 000 DH) = {pc(K.CNSS_SALARIE)} × {dh(base)} = "
                        f"{dh(x['cnss_salarie'])}.",
                        f"AMO = {pc(K.AMO_SALARIE)} × brut = {dh(x['amo_salarie'])}.",
                        "Frais professionnels : 35 % du brut si le brut annuel ≤ 78 000 DH, sinon 25 %, plafonnés à "
                        f"35 000 DH par an → {dh(x['frais_professionnels'])} par mois.",
                        f"Net imposable = brut − CNSS − AMO − frais professionnels = {dh(x['net_imposable'])} ; IR mensuel "
                        f"selon le barème 2026 ÷ 12 = {dh(x['ir'])}.",
                        f"Net = brut − CNSS − AMO − IR = {dh(x['salaire_net'])}."]
                       + (["Brut retrouvé à partir du net par dichotomie (essais successifs jusqu'au centime)."]
                          if sens == "le net" else []),
                       [CNSS_AMO, "CGI, art. 59 (frais professionnels) et art. 73 (barème de l'IR, LF n° 60-24)",
                        f"Taux de la base de connaissances, vérifiés le {K.MISE_A_JOUR}."], 2026,
                       remarques=[x["remarque"]], conseils=conseils)
    if nom == "Crédit (échéancier)":
        capital = c[0].number_input("Capital (DH)", 0.0, value=200_000.0, step=10_000.0, key="cr_cap")
        taux = c[1].number_input("Taux annuel (%)", 0.0, 30.0, 5.0, 0.1, key="cr_taux") / 100
        ans = c[2].number_input("Durée (ans)", 1, 30, 10, key="cr_ans")
        c2 = st.columns(4)
        deblocage = c2[0].date_input("Date de déblocage", value=aujourdhui_au_maroc(), key="cr_date", format="DD/MM/YYYY")
        differe = c2[1].number_input("Différé (mois, intérêts seuls)", 0, 36, 0, key="cr_diff")
        assurance = c2[2].number_input("Assurance (DH/mois)", 0.0, value=0.0, step=10.0, key="cr_ass")
        frais = c2[3].number_input("Frais de dossier (DH)", 0.0, value=0.0, step=100.0, key="cr_frais")
        x = S.echeancier_credit(capital, taux, ans * 12, deblocage, differe, assurance)
        teg = S.taux_effectif_global(capital, taux, ans * 12, frais, assurance) if not differe else None
        plus_court = S.echeancier_credit(capital, taux, max(12, (ans - 2) * 12))
        conseils = [f"Sur {ans - 2} ans au lieu de {ans} : mensualité {dh(plus_court['mensualite'])} (+"
                    f"{dh(plus_court['mensualite'] - x['mensualite'])}) mais {dh(x['cout_total'] - plus_court['cout_total'])} "
                    "d'intérêts en moins." if ans > 3 else "Durée déjà courte : le coût des intérêts est contenu.",
                    "Négociez le taux et comparez le TEG (assurance et frais compris) de plusieurs banques : 0,5 point de "
                    f"moins économise environ {dh(x['cout_total'] - S.echeancier_credit(capital, max(0, taux - 0.005), ans * 12)['cout_total'])}.",
                    "Vérifiez les indemnités de remboursement anticipé prévues au contrat avant de signer."]
        r = rapport(nom, categorie_de(nom), {"Capital": dh(capital), "Taux nominal annuel": pc(taux),
                                                "Durée": f"{ans} ans ({ans * 12} mois)",
                                                "Date de déblocage": deblocage.strftime("%d/%m/%Y"),
                                                "Différé": f"{differe} mois", "Assurance": dh(assurance) + "/mois",
                                                "Frais de dossier": dh(frais)},
                       {"Mensualité (hors assurance)": dh(x["mensualite"]),
                        "Première échéance": x["premiere_echeance"], "Dernière échéance": x["derniere_echeance"],
                        "Coût des intérêts": dh(x["cout_total"]), "Total remboursé": dh(x["total_rembourse"]),
                        "Coût de l'assurance": dh(assurance * ans * 12),
                        "TEG (frais et assurance compris)": pc(teg["teg"]) if teg else "non calculé avec un différé"},
                       ["Mensualité constante M = C × t / (1 − (1 + t)^−n), avec t = taux annuel ÷ 12 et n = nombre de mois.",
                        f"M = {dh(capital)} × {taux / 12:.6f} / (1 − (1 + {taux / 12:.6f})^−{ans * 12}) = {dh(x['mensualite'])}.",
                        "Chaque mois : intérêts = capital restant × t ; capital remboursé = M − intérêts.",
                        "Échéances datées un mois après le déblocage, puis de mois en mois (fin de mois si le jour "
                        "n'existe pas) ; pendant le différé, seuls les intérêts sont payés et M est calculée sur les "
                        "mois restants.",
                        "TEG : taux annuel qui égalise le capital reçu (moins les frais) et toutes les sommes payées "
                        "(mensualités et assurance), comme l'exige l'information du consommateur."],
                       ["Formule de l'annuité constante (mathématiques financières)",
                        "Loi n° 31-08 édictant des mesures de protection du consommateur (information sur le crédit, TEG)"],
                       remarques=["Hors assurance, frais de dossier et garanties : le taux effectif global (TEG) de la "
                                  "banque est plus élevé que le taux nominal.",
                                  "Récapitulatif par année civile : " + " ; ".join(
                                      f"{int(l['Année'])} : intérêts {dh(l['Intérêts'])}, capital {dh(l['Capital remboursé'])}"
                                      for l in x["par_annee"].to_dict("records"))],
                       tableau=x["tableau"], conseils=conseils + ([
                           f"Le différé de {differe} mois coûte {dh(x['cout_total'] - S.echeancier_credit(capital, taux, ans * 12)['cout_total'])} "
                           "d'intérêts en plus : ne le prenez que si le projet ne produit pas encore de revenus."] if differe else []))
        r["annexes"] = {"Par année": x["par_annee"]}
        return r
    if nom == "Épargne (intérêts composés)":
        versement = c[0].number_input("Versement mensuel (DH)", 0.0, value=500.0, step=100.0, key="ep_ver")
        taux = c[1].number_input("Rendement annuel (%)", 0.0, 20.0, 4.0, 0.1, key="ep_taux") / 100
        ans = c[2].number_input("Durée (ans)", 1, 50, 10, key="ep_ans")
        debut_ep = st.number_input("Année du premier versement", 2000, 2100, aujourdhui_au_maroc().year, key="ep_deb")
        x = S.epargne(versement, taux, ans, annee_debut=debut_ep)
        conseils = [f"Commencer tôt compte plus que le montant : sur {ans} ans, les intérêts représentent "
                    f"{x['interets'] / max(x['capital_final'], 1):.0%} du capital final.",
                    "Comparez les produits d'épargne (rendement, fiscalité des produits de placement, disponibilité)."]
        return rapport(nom, categorie_de(nom), {"Versement mensuel": dh(versement), "Rendement annuel": pc(taux),
                                                "Durée": f"{ans} ans"},
                       {"Capital final": dh(x["capital_final"]), "Total versé": dh(x["total_verse"]),
                        "Intérêts gagnés": dh(x["interets"])},
                       ["Chaque mois : capital = capital × (1 + rendement ÷ 12) + versement.",
                        "Les intérêts produisent à leur tour des intérêts (capitalisation mensuelle)."],
                       ["Formule des intérêts composés (mathématiques financières)"],
                       remarques=["Rendement supposé constant, avant impôt sur les produits de placement."],
                       tableau=x["tableau"], conseils=conseils)
    if nom == "Investissement (VAN, TRI)":
        investissement = c[0].number_input("Investissement (DH)", 0.0, value=100_000.0, step=10_000.0, key="inv_i")
        taux = c[1].number_input("Taux d'actualisation (%)", 0.0, 50.0, 8.0, 0.5, key="inv_t") / 100
        flux = c[2].text_input("Flux annuels (DH, séparés par ;)", "30000; 40000; 50000; 20000", key="inv_f")
        try:
            liste = [float(v.replace(" ", "").replace(",", ".")) for v in flux.split(";") if v.strip()]
        except ValueError:
            st.error("Écris les flux comme ceci : 30000; 40000; 50000")
            return None
        x = S.rentabilite_investissement(investissement, liste, taux)
        conseils = [("Projet créateur de valeur : la VAN est positive au taux exigé." if x["van"] > 0 else
                     "VAN négative : revoyez le prix, les coûts ou phasez l'investissement."),
                    "Testez la sensibilité : refaites la simulation avec des flux 20 % plus faibles (scénario prudent)."]
        return rapport(nom, categorie_de(nom), {"Investissement": dh(investissement), "Taux d'actualisation": pc(taux),
                                                "Flux": " ; ".join(dh(f) for f in liste)},
                       {"VAN": dh(x["van"]), "TRI": pc(x["tri"]) if x["tri"] is not None else "non calculable",
                        "Délai de récupération": f"{x['delai_recuperation_ans']} an(s)", "Décision": x["decision"]},
                       ["VAN = −I + Σ Fₜ / (1 + a)ᵗ : la valeur d'aujourd'hui des flux futurs, moins l'investissement.",
                        "TRI = le taux qui annule la VAN (trouvé par dichotomie) ; projet intéressant si TRI > taux exigé.",
                        "Délai de récupération = temps pour que les flux cumulés remboursent l'investissement."],
                       ["Méthodes d'évaluation des investissements (finance d'entreprise)"], conseils=conseils)
    if nom == "Seuil de rentabilité":
        prix = c[0].number_input("Prix de vente unitaire", 0.0, value=prerempli("sr_p", 100.0), key="sr_p")
        cv = c[1].number_input("Coût variable unitaire", 0.0, value=prerempli("sr_cv", 60.0), key="sr_cv")
        cf = c[2].number_input("Charges fixes annuelles", 0.0, value=prerempli("sr_cf", 200_000.0), step=10_000.0,
                             key="sr_cf")
        x = K.seuil_rentabilite(prix, cv, cf)
        if x.get("seuil_en_quantite") is None:
            st.error(x["remarque"])
            return None
        conseils = ["Pour baisser le seuil : augmenter la marge unitaire (prix, achats) a souvent plus d'effet que "
                    "réduire les charges fixes.", "Calculez la marge de sécurité : (CA prévu − CA du seuil) ÷ CA prévu."]
        return rapport(nom, categorie_de(nom), {"Prix unitaire": dh(prix), "Coût variable unitaire": dh(cv),
                                                "Charges fixes": dh(cf)},
                       {"Marge sur coût variable unitaire": dh(x["marge_sur_cout_variable_unitaire"]),
                        "Seuil (unités)": f"{x['seuil_en_quantite']:,.0f}".replace(",", " "),
                        "Seuil (chiffre d'affaires)": dh(x["seuil_en_chiffre_affaires"])},
                       ["Marge unitaire = prix − coût variable.", "Seuil (quantité) = charges fixes ÷ marge unitaire.",
                        "Seuil (CA) = quantité × prix : en dessous, l'entreprise perd de l'argent."],
                       ["Méthode du coût variable (comptabilité analytique)"], conseils=conseils)
    if nom == "Prix de vente et marges":
        cout = c[0].number_input("Coût de revient (DH)", 0.0, value=80.0, key="pv_c")
        base = c[1].radio("Je fixe", ["un taux de marge (sur coût)", "un taux de marque (sur prix)"], key="pv_b")
        taux = c[2].number_input("Taux (%)", 0.0, 99.0, 25.0, key="pv_t") / 100
        x = S.prix_de_vente(cout, taux_de_marque=taux) if "marque" in base else S.prix_de_vente(cout, taux_marge_sur_cout=taux)
        conseils = ["Comparez votre prix aux concurrents et à la valeur perçue : le taux de marque est l'indicateur "
                    "lisible pour piloter vos ventes."]
        return rapport(nom, categorie_de(nom), {"Coût de revient": dh(cout), "Base": f"{base} : {pc(taux)}"},
                       {"Prix HT": dh(x["prix_ht"]), "Prix TTC (TVA 20 %)": dh(x["prix_ttc"]), "Marge": dh(x["marge"]),
                        "Taux de marge": pc(x["taux_de_marge"]), "Taux de marque": pc(x["taux_de_marque"])},
                       ["Taux de marge = marge ÷ coût de revient ; taux de marque = marge ÷ prix de vente HT.",
                        "Prix HT = coût × (1 + taux de marge) ou coût ÷ (1 − taux de marque)."],
                       ["Définitions du Code général de normalisation comptable (CGNC) et de la gestion commerciale",
                        "CGI, art. 99-A (TVA au taux normal de 20 %)"], 2026, conseils=conseils)
    if nom == "Trésorerie sur 12 mois":
        solde = c[0].number_input("Solde de départ (DH)", value=50_000.0, step=5_000.0, key="tr_s")
        enc = c[1].text_input("Encaissements (;)", "80000; 60000; 90000; 70000; 85000; 60000; 95000; 70000; 80000; "
                                                   "90000; 75000; 100000", key="tr_e")
        dec = c[2].text_input("Décaissements (;)", "90000; 85000; 80000; 75000; 80000; 85000; 80000; 90000; 75000; "
                                                   "80000; 85000; 80000", key="tr_d")
        try:
            lire = lambda t: [float(v.replace(" ", "").replace(",", ".")) for v in t.split(";") if v.strip()]
            depart = st.date_input("Premier mois du plan", value=aujourdhui_au_maroc().replace(day=1), key="tr_m",
                                   format="DD/MM/YYYY")
            x = S.tresorerie(solde, lire(enc), lire(dec), depart)
        except ValueError:
            st.error("Écris les montants comme ceci : 80000; 60000; 90000")
            return None
        conseils = ([f"Découvert prévu en {x['periode_decouvert']} (besoin maximal {dh(x['besoin_maximal'])}) : négociez dès maintenant une facilité de "
                     "caisse, décalez un investissement ou accélérez l'encaissement des créances."]
                    if x["premier_mois_a_decouvert"] else ["Trésorerie toujours positive : placez l'excédent à court terme."])
        return rapport(nom, categorie_de(nom), {"Solde de départ": dh(solde), "Encaissements": enc, "Décaissements": dec},
                       {"Solde final": dh(x["solde_final"]), "Solde le plus bas": dh(x["solde_minimum"]),
                        "Premier mois à découvert": x["periode_decouvert"] or "aucun",
                        "Besoin de financement maximal": dh(x["besoin_maximal"])},
                       ["Solde de fin de mois = solde précédent + encaissements − décaissements.",
                        "Un solde négatif signale un besoin de financement (découvert, facilité de caisse)."],
                       ["Plan de trésorerie (gestion financière à court terme)"], tableau=x["tableau"], conseils=conseils)
    if nom == "Amortissement":
        valeur = c[0].number_input("Valeur d'acquisition HT (DH)", 0.0, value=prerempli("am_v", 100_000.0), step=5_000.0, key="am_v")
        ans = c[1].number_input("Durée (ans)", 1, 40, prerempli("am_n", 5), key="am_n")
        methode = c[2].radio("Méthode", ["lineaire", "degressif"], format_func=str.capitalize, key="am_m")
        c2 = st.columns(3)
        nature = c2[0].selectbox("Nature du bien", ["Matériel, outillage, mobilier, informatique",
                                                    "Véhicule de transport de personnes", "Construction"], key="am_nat")
        service = c2[1].date_input("Date d'acquisition ou de mise en service", value=datetime.date(2026, 1, 1),
                                   key="am_date", format="DD/MM/YYYY")
        valeur_ttc = valeur
        remarques_am = ["Exercices supposés calés sur l'année civile (1er janvier – 31 décembre)."]
        if nature != "Matériel, outillage, mobilier, informatique" and methode == "degressif":
            methode = "lineaire"
            st.info("Dégressif exclu pour les constructions et les véhicules de transport de personnes (CGI, art. 10) : "
                    "linéaire appliqué.")
            remarques_am.append("Dégressif exclu pour ce bien : plan linéaire.")
        if methode == "degressif" and ans < 3:
            methode = "lineaire"
            remarques_am.append("Durée inférieure à 3 ans : plan linéaire.")
        if nature == "Véhicule de transport de personnes":
            valeur_ttc = c2[2].number_input("Valeur TTC du véhicule (DH)", 0.0, value=valeur * 1.2, step=5_000.0,
                                            key="am_ttc")
            if ans < 5:
                ans = 5
                remarques_am.append("Véhicule de tourisme : taux d'amortissement de 20 % par an (5 ans).")
        base_deductible = min(valeur_ttc, 300_000) if nature == "Véhicule de transport de personnes" else valeur
        x = S.amortissement(base_deductible, ans, methode, service.month, service.year)
        if nature == "Véhicule de transport de personnes" and valeur_ttc > 300_000:
            remarques_am.append(f"Base déductible plafonnée à 300 000 DH TTC : la part au-delà ({dh(valeur_ttc - 300_000)}) "
                                "n'est pas déductible (CGI, art. 10-I-F-1-b) — à réintégrer au résultat fiscal.")
        etapes = (["Dotation annuelle = valeur ÷ durée."] if methode == "lineaire" else
                  [f"Taux dégressif = (1 ÷ durée) × coefficient = (1 ÷ {ans}) × {x['coefficient']} = {pc(x['taux'])}.",
                   "Coefficients : 1,5 (3 ou 4 ans), 2 (5 ou 6 ans), 3 (plus de 6 ans).",
                   "Dotation = valeur nette comptable × taux ; passage au linéaire dès qu'il donne davantage."])
        etapes.append(f"Point de départ : 1er jour du mois de mise en service ({service.strftime('%m/%Y')}) ; première "
                      f"annuité au prorata ({13 - service.month}/12), plan sur {x['exercices']} exercices.")
        lin = S.amortissement(base_deductible, ans, "lineaire", service.month)["tableau"]["Dotation"].iloc[0]
        deg = (S.amortissement(base_deductible, ans, "degressif", service.month)["tableau"]["Dotation"].iloc[0]
               if ans >= 3 and nature.startswith("Matériel") else lin)
        conseils = [f"Le dégressif déduit {dh(deg - lin)} de plus la première année : environ {dh((deg - lin) * 0.20)} "
                    "d'IS reporté (au taux de 20 %), utile pour la trésorerie d'une entreprise bénéficiaire."
                    if deg > lin else "Durée trop courte pour le dégressif : le linéaire s'applique.",
                    "L'option pour le dégressif se fait bien par bien et dans les règles du CGI : documentez-la."]
        return rapport(nom, categorie_de(nom), {"Valeur": dh(valeur), "Nature": nature, "Durée": f"{ans} ans",
                                                "Méthode": methode, "Mise en service": service.strftime("%d/%m/%Y")},
                       {"Base amortissable": dh(base_deductible),
                        f"Dotation {service.year}": dh(x["tableau"]["Dotation"].iloc[0]),
                        "Dernier exercice": int(x["tableau"]["Exercice"].iloc[-1]),
                        "Total amorti": dh(x["tableau"]["Dotation"].sum())},
                       etapes, ["CGI, art. 10-I-F-1-b (amortissements : point de départ, dégressif, véhicules)",
                                "Loi n° 9-88 et Code général de normalisation comptable (CGNC)"], service.year,
                       tableau=x["tableau"], remarques=remarques_am, conseils=conseils)
    if nom == "Stock optimal (Wilson)":
        d = c[0].number_input("Demande annuelle (unités)", 0.0, value=12_000.0, key="st_d")
        cp = c[1].number_input("Coût d'une commande (DH)", 0.0, value=500.0, key="st_cp")
        cs = c[2].number_input("Coût de stockage / unité / an", 0.01, value=2.0, key="st_cs")
        x = K.quantite_wilson(d, cp, cs)
        conseils = ["Ajoutez un stock de sécurité (demande pendant le délai de livraison × incertitude) au point de "
                    "commande."]
        return rapport(nom, categorie_de(nom), {"Demande annuelle": d, "Coût d'une commande": dh(cp),
                                                "Coût de stockage unitaire": dh(cs)},
                       {k.replace("_", " ").capitalize(): v for k, v in x.items()},
                       ["Quantité économique Q* = √(2 × demande × coût de commande ÷ coût de stockage unitaire).",
                        "À Q*, le coût total de passation des commandes égale le coût de possession du stock."],
                       ["Modèle de Wilson (gestion des stocks)"], conseils=conseils)
    if nom == "Risque de perte (Monte-Carlo)":
        ca = st.slider("Chiffre d'affaires possible (DH)", 0, 5_000_000, (800_000, 1_200_000), 50_000, key="mc_ca")
        tcv = st.slider("Coûts variables (% du chiffre d'affaires)", 0, 100, (55, 70), key="mc_tcv")
        cf = st.number_input("Charges fixes (DH)", 0.0, value=350_000.0, step=10_000.0, key="mc_cf")
        x = S.risque_monte_carlo(ca[0], ca[1], tcv[0] / 100, tcv[1] / 100, cf)
        conseils = ([f"Risque de perte élevé ({pc(x['probabilite_de_perte'])}) : réduisez les charges fixes ou "
                     "sécurisez une partie du chiffre d'affaires (contrats, acomptes)."]
                    if x["probabilite_de_perte"] > 0.2 else ["Risque contenu : gardez une réserve équivalente au scénario bas."])
        return rapport(nom, categorie_de(nom), {"Chiffre d'affaires": f"{dh(ca[0], 0)} à {dh(ca[1], 0)}",
                                                "Coûts variables": f"{tcv[0]} % à {tcv[1]} %", "Charges fixes": dh(cf)},
                       {"Probabilité de perte": pc(x["probabilite_de_perte"]), "Résultat moyen": dh(x["resultat_moyen"]),
                        "Fourchette à 90 %": f"{dh(x['p5'], 0)} à {dh(x['p95'], 0)}"},
                       [f"{x['simulations']:,} scénarios tirés au hasard (lois uniformes) dans les fourchettes saisies."
                        .replace(",", " "),
                        "Résultat de chaque scénario = CA × (1 − taux de coûts variables) − charges fixes.",
                        "Probabilité de perte = part des scénarios où le résultat est négatif."],
                       ["Méthode de Monte-Carlo (statistiques, gestion des risques)"], conseils=conseils)
    if nom == "Heures supplémentaires":
        taux = c[0].number_input("Salaire horaire (DH)", 0.0, value=20.0, key="hs_t")
        hj = c[1].number_input("Heures 6 h – 21 h (jours ouvrables)", 0.0, value=10.0, key="hs_j")
        hn = c[2].number_input("Heures 21 h – 6 h (jours ouvrables)", 0.0, value=0.0, key="hs_n")
        c2 = st.columns(3)
        rj = c2[0].number_input("Heures 6 h – 21 h (repos hebdo.)", 0.0, value=0.0, key="hs_rj")
        rn = c2[1].number_input("Heures 21 h – 6 h (repos hebdo.)", 0.0, value=0.0, key="hs_rn")
        x = S.heures_supplementaires(taux, hj, hn, rj, rn)
        conseils = ["Au-delà d'un volume régulier, comparez avec une embauche à temps partiel : la majoration (25 % à "
                    "100 %) et la fatigue coûtent souvent plus cher qu'un renfort.",
                    "Les heures supplémentaires exigent une autorisation et restent plafonnées : tenez un registre."]
        return rapport(nom, categorie_de(nom), {"Salaire horaire": dh(taux), "Heures": f"{hj + hn + rj + rn:g}"},
                       {"Montant des heures supplémentaires": dh(x["total"])},
                       ["Montant = heures × salaire horaire × (1 + majoration).",
                        "Majorations : 25 % de 6 h à 21 h et 50 % de 21 h à 6 h les jours ouvrables ; 50 % et 100 % le "
                        "jour du repos hebdomadaire."],
                       [f"{CODE_TRAVAIL}, art. 196 à 204 (heures supplémentaires), notamment art. 201 (majorations)"],
                       tableau=x["tableau"], conseils=conseils)
    if nom == "Indemnité de licenciement":
        sh = c[0].number_input("Salaire horaire moyen (DH)", 0.0, value=50.0, key="il_s",
                               help="Moyenne des 52 dernières semaines (salaire mensuel ÷ 191 heures environ).")
        ans = c[1].number_input("Ancienneté (années)", 0.0, 60.0, prerempli("il_a", 12.0), 0.5, key="il_a")
        x = S.indemnite_licenciement(sh, ans)
        conseils = ["Respectez la procédure (art. 62 et suivants : convocation, audition, notification) : un vice de "
                    "procédure ouvre droit à des dommages-intérêts en plus de l'indemnité.",
                    "Une rupture négociée (transaction signée devant l'inspection du travail) sécurise les deux parties."]
        return rapport(nom, categorie_de(nom), {"Salaire horaire moyen": dh(sh), "Ancienneté": f"{ans:g} ans"},
                       {"Heures dues": f"{x['heures']:g} h", "Indemnité de licenciement": dh(x["indemnite"])},
                       ["96 heures de salaire par année pour les 5 premières années, 144 h de la 6e à la 10e, 192 h de "
                        "la 11e à la 15e, 240 h au-delà.", "Indemnité = heures dues × salaire horaire moyen."],
                       [f"{CODE_TRAVAIL}, art. 52 et 53 (indemnité de licenciement)"],
                       remarques=["Non due en cas de faute grave ; des dommages-intérêts pour licenciement abusif "
                                  "(art. 41) peuvent s'ajouter.", "Exonération d'IR dans les limites de l'art. 57 du CGI."],
                       tableau=x["tableau"], conseils=conseils)
    if nom == "Congés payés":
        mois = c[0].number_input("Mois de service dans l'année", 0, 12, 12, key="cp_m")
        anc = c[1].number_input("Ancienneté (années)", 0, 60, 10, key="cp_a")
        x = S.conges_payes(mois, anc)
        conseils = ["Planifiez les congés à l'avance et gardez un registre : le congé non pris dans les délais légaux "
                    "peut donner lieu à une indemnité compensatrice."]
        return rapport(nom, categorie_de(nom), {"Mois de service": mois, "Ancienneté": f"{anc} ans"},
                       {"Jours ouvrables de congé": f"{x['jours']:g}"},
                       [f"Base : 1,5 jour par mois de service = {x['base']:g} jours.",
                        f"Ancienneté : 1,5 jour par période de 5 ans = {x['anciennete']:g} jours.",
                        "Total plafonné à 30 jours ouvrables."],
                       [f"{CODE_TRAVAIL}, art. 231 (durée du congé) et art. 241 (majoration pour ancienneté)"],
                       remarques=["Salariés de moins de 18 ans : 2 jours par mois (art. 231)."], conseils=conseils)
    if nom == "Capacité d'emprunt":
        revenu = c[0].number_input("Revenu net mensuel (DH)", 0.0, value=prerempli("ce_r", 15_000.0), step=500.0, key="ce_r")
        charges = c[1].number_input("Crédits en cours (mensualités, DH)", 0.0, value=0.0, key="ce_c")
        taux = c[2].number_input("Taux annuel (%)", 0.0, 20.0, 5.0, 0.1, key="ce_t") / 100
        c2 = st.columns(3)
        ans = c2[0].number_input("Durée (ans)", 1, 30, prerempli("ce_a", 20), key="ce_a")
        endettement = c2[1].number_input("Taux d'endettement retenu (%)", 10, 60, 40, key="ce_e") / 100
        x = S.capacite_emprunt(revenu, charges, taux, ans * 12, endettement)
        conseils = ["Un apport personnel réduit le capital à emprunter et améliore le taux proposé.",
                    "Allonger la durée augmente le capital empruntable mais aussi le coût total : comparez 15, 20 et 25 ans."]
        return rapport(nom, categorie_de(nom), {"Revenu net mensuel": dh(revenu), "Crédits en cours": dh(charges),
                                                "Taux": pc(taux), "Durée": f"{ans} ans",
                                                "Taux d'endettement": pc(endettement)},
                       {"Mensualité maximale": dh(x["mensualite_max"]), "Capital empruntable": dh(x["capital_max"])},
                       ["Mensualité maximale = revenu × taux d'endettement − mensualités en cours.",
                        "Capital = M × (1 − (1 + t)^−n) / t (annuité constante inversée)."],
                       ["Usage bancaire : un taux d'endettement d'environ 40 % du revenu est couramment retenu "
                        "(chaque banque fixe sa propre limite)", "Loi n° 31-08 (protection du consommateur, crédit)"], conseils=conseils)
    if nom == "Besoin en fonds de roulement (BFR)":
        stocks = c[0].number_input("Stocks (DH)", 0.0, value=100_000.0, step=10_000.0, key="bfr_s")
        clients = c[1].number_input("Créances clients (DH)", 0.0, value=200_000.0, step=10_000.0, key="bfr_c")
        fourn = c[2].number_input("Dettes fournisseurs (DH)", 0.0, value=120_000.0, step=10_000.0, key="bfr_f")
        ca = st.number_input("Chiffre d'affaires annuel HT (DH)", 0.0, value=1_800_000.0, step=100_000.0, key="bfr_ca")
        x = S.besoin_fonds_roulement(stocks, clients, fourn, ca)
        conseils = [f"Chaque jour de délai client gagné libère environ {dh(ca / 360)} de trésorerie.",
                    "Leviers : relances et escompte pour paiement rapide, stocks au plus juste, délais fournisseurs "
                    "négociés dans la limite de la loi n° 69-21 (60 jours, 120 jours au plus par accord)."]
        return rapport(nom, categorie_de(nom), {"Stocks": dh(stocks), "Créances clients": dh(clients),
                                                "Dettes fournisseurs": dh(fourn), "Chiffre d'affaires": dh(ca)},
                       {"BFR": dh(x["bfr"]), "BFR en jours de CA": f"{x['jours_de_ca']} jours"},
                       ["BFR = stocks + créances clients − dettes fournisseurs.", "En jours de CA = BFR ÷ CA × 360."],
                       ["Analyse fonctionnelle du bilan (CGNC)", "Loi n° 69-21 sur les délais de paiement (60 jours en "
                        "principe, 120 jours au plus par accord) : elle influe sur les créances et les dettes"], conseils=conseils)
    if nom == "Consommation électrique":
        p = c[0].number_input("Puissance de l'appareil (W)", 0.0, value=2000.0, step=100.0, key="el_p")
        h = c[1].number_input("Heures par jour", 0.0, 24.0, 3.0, key="el_h")
        j = c[2].number_input("Jours", 1, 366, 30, key="el_j")
        prix = st.number_input("Prix du kWh (DH, voir votre facture)", 0.0, value=1.2, step=0.05, key="el_px")
        x = S.consommation_electrique(p, h, j, prix)
        conseils = ["Un appareil plus efficace ou un usage en heures creuses réduit la facture ; comparez avec une "
                    "installation solaire dans « Énergie solaire »."]
        return rapport(nom, categorie_de(nom), {"Puissance": f"{p:g} W", "Utilisation": f"{h:g} h/jour pendant {j} jours",
                                                "Prix du kWh": dh(prix)},
                       {"Énergie": f"{x['kwh']:g} kWh", "Coût": dh(x["cout"])},
                       ["Énergie (kWh) = puissance (kW) × heures d'utilisation.", "Coût = kWh × prix du kWh."],
                       ["Physique : énergie = puissance × temps"],
                       remarques=["Le prix du kWh dépend des tranches de consommation de votre distributeur : prenez "
                                  "celui de votre facture."], conseils=conseils)
    if nom == "Béton (ciment, sable, gravier)":
        lo = c[0].number_input("Longueur (m)", 0.0, value=5.0, key="be_l")
        la = c[1].number_input("Largeur (m)", 0.0, value=4.0, key="be_w")
        ep = c[2].number_input("Épaisseur (m)", 0.0, value=0.15, step=0.01, key="be_e")
        dosage = st.number_input("Dosage en ciment (kg/m³)", 150, 500, 350, 25, key="be_d")
        x = S.beton(lo, la, ep, dosage)
        conseils = ["Prévoyez 5 à 10 % de matériaux en plus pour les pertes ; respectez le temps de cure (arrosage) "
                    "pour atteindre la résistance."]
        return rapport(nom, categorie_de(nom), {"Dimensions": f"{lo:g} × {la:g} × {ep:g} m", "Dosage": f"{dosage} kg/m³"},
                       {"Volume": f"{x['volume_m3']:g} m³", "Ciment": f"{x['ciment_kg']:g} kg ({x['sacs_ciment_50kg']} sacs de 50 kg)",
                        "Sable": f"{x['sable_m3']:g} m³", "Gravier": f"{x['gravier_m3']:g} m³", "Eau": f"{x['eau_litres']:g} L"},
                       ["Volume = longueur × largeur × épaisseur.",
                        "Pour 1 m³ de béton courant : environ 400 L de sable, 800 L de gravier et 175 L d'eau."],
                       ["Dosages usuels de chantier pour un béton courant (à adapter à l'étude de structure)"],
                       remarques=["Pour un ouvrage porteur, suivez les prescriptions de l'ingénieur ou du bureau d'études."], conseils=conseils)
    if nom == "Peinture":
        surface = c[0].number_input("Surface à peindre (m²)", 0.0, value=60.0, key="pe_s")
        couches = c[1].number_input("Couches", 1, 5, 2, key="pe_c")
        rendement = c[2].number_input("Rendement (m²/L, voir le pot)", 1.0, value=10.0, key="pe_r")
        x = S.peinture(surface, couches, rendement)
        conseils = ["Une sous-couche sur un support neuf ou poreux réduit la consommation de peinture de finition."]
        return rapport(nom, categorie_de(nom), {"Surface": f"{surface:g} m²", "Couches": couches,
                                                "Rendement": f"{rendement:g} m²/L"},
                       {"Peinture nécessaire": f"{x['litres']:g} L"},
                       ["Litres = surface × couches ÷ rendement."], ["Rendement indiqué par le fabricant sur le pot"], conseils=conseils)
    if nom == "Carrelage":
        surface = c[0].number_input("Surface (m²)", 0.0, value=20.0, key="ca_s")
        lo = c[1].number_input("Longueur du carreau (cm)", 1.0, value=60.0, key="ca_l")
        la = c[2].number_input("Largeur du carreau (cm)", 1.0, value=60.0, key="ca_w")
        x = S.carrelage(surface, lo, la)
        conseils = ["Commandez tout dans le même lot de fabrication (teinte identique) et gardez quelques carreaux "
                    "pour les réparations."]
        return rapport(nom, categorie_de(nom), {"Surface": f"{surface:g} m²", "Carreau": f"{lo:g} × {la:g} cm"},
                       {"Surface à commander (+10 % de chutes)": f"{x['surface_a_commander_m2']:g} m²",
                        "Nombre de carreaux": x["carreaux"]},
                       ["Surface à commander = surface × 1,10 (chutes et casse).",
                        "Carreaux = surface à commander ÷ surface d'un carreau, arrondi au-dessus."],
                       ["Pratique de chantier : 10 % de marge pour la pose droite (15 % en diagonale)"], conseils=conseils)
    if nom == "Bulletin de paie complet":
        sens = st.radio("Je connais", ["le salaire de base (calcul à l'endroit)", "le salaire net (calcul à l'envers)"],
                        horizontal=True, key="bp_sens")
        a_l_envers = sens.startswith("le salaire net")
        if a_l_envers:
            net_vise = c[0].number_input("Salaire net à payer voulu (DH)", 0.0, value=7000.0, step=250.0, key="bp_net")
        else:
            base = c[0].number_input("Salaire de base mensuel (DH)", 0.0, value=8000.0, step=250.0, key="bp_base")
        anc = c[1].number_input("Ancienneté (années)", 0, 50, 6, key="bp_anc")
        pac = c[2].number_input("Personnes à charge", 0, 10, 2, key="bp_pac")
        c2 = st.columns(3)
        ded = c2[0].number_input("Déduction par personne à charge (DH/an)", 0.0, value=500.0, step=50.0, key="bp_ded",
                                 help="500 DH selon la LF 2025 ; certaines sources annoncent 600 DH pour 2026 : "
                                      "saisissez le montant de la loi de finances de l'année.")
        indem = c2[1].number_input("Indemnités exonérées (DH/mois)", 0.0, value=0.0, step=50.0, key="bp_ind")
        if a_l_envers:
            base = S.base_pour_net(net_vise, anc, pac, ded, indem)
            st.success(f"Pour un net de {dh(net_vise)}, le salaire de base à inscrire au contrat est de **{dh(base)}** "
                       "(bulletin détaillé ci-dessous).")
        x = S.paie_complete(base, anc, pac, ded, indem)
        patronal = " ; ".join(f"{k} {dh(v)}" for k, v in x["patronal"].items())
        conseils = []
        if x["sous_smig"]:
            conseils.append(f"⚠️ Salaire de base sous le SMIG ({dh(K.SMIG_HORAIRE_2026)}/h × {K.HEURES_LEGALES_MOIS} h = "
                            f"{dh(K.SMIG_HORAIRE_2026 * K.HEURES_LEGALES_MOIS)}) : à régulariser (Code du travail, art. 356).")
        if pac > 6:
            conseils.append("La déduction pour charges de famille est limitée à 6 personnes.")
        conseils.append(f"Coût employeur {dh(x['cout_employeur'])} pour un net de {dh(x['net'])} : le salarié perçoit "
                        f"{x['net'] / x['cout_employeur']:.0%} de ce que l'entreprise dépense.")
        if not indem:
            conseils.append("Indemnités exonérées (transport, panier…) justifiées : même net à coût moindre, mais droits "
                            "CNSS calculés sur un brut plus bas — à décider en connaissance de cause.")
        return rapport(nom, categorie_de(nom), {"Année de référence": 2026, "Calcul": sens,
                                                **({"Net voulu": dh(net_vise)} if a_l_envers else {}),
                                                "Salaire de base": dh(base),
                                                "Ancienneté": f"{anc} ans", "Personnes à charge": pac,
                                                "Déduction par personne": dh(ded), "Indemnités exonérées": dh(indem)},
                       {"Prime d'ancienneté": f"{dh(x['prime_anciennete'])} ({pc(x['taux_prime'])})",
                        "Salaire brut": dh(x["brut"]), "CNSS salarié": dh(x["cnss"]), "AMO salarié": dh(x["amo"]),
                        "Frais professionnels": f"{dh(x['frais_pro'])} ({pc(x['taux_frais_pro'])})",
                        "Net imposable": dh(x["net_imposable"]), "IR avant charges de famille": dh(x["ir_avant_famille"]),
                        "Déduction charges de famille": dh(x["deduction_famille"]), "IR": dh(x["ir"]),
                        "Salaire net à payer": dh(x["net"]), "Charges patronales": dh(x["total_patronal"]),
                        "Coût employeur": dh(x["cout_employeur"])},
                       [f"Prime d'ancienneté = salaire de base × {pc(x['taux_prime'])} (5 % après 2 ans, 10 % après 5, "
                        "15 % après 12, 20 % après 20, 25 % après 25).",
                        f"CNSS salarié = 4,48 % × min(brut ; 6 000 DH) ; AMO = 2,26 % × brut.",
                        "Frais professionnels : 35 % si brut annuel ≤ 78 000 DH, sinon 25 %, plafond 35 000 DH par an.",
                        "IR mensuel = barème annuel 2026 appliqué au net imposable × 12, ÷ 12, moins la déduction pour "
                        "charges de famille (au plus 6 personnes).",
                        f"Charges patronales : {patronal}."],
                       [f"{CODE_TRAVAIL}, art. 350 (prime d'ancienneté), art. 356 (SMIG)", CNSS_AMO,
                        "Taxe de formation professionnelle : 1,60 % ; allocations familiales : 6,40 %",
                        "CGI, art. 59 (frais professionnels), art. 73-I (barème), art. 74 (charges de famille)",
                        f"Taux vérifiés le {B.VERIFIE_LE} auprès de cabinets de paie (Humantal, Nexora, Jobsquare)"],
                       2026, remarques=["Non appliqués : avantages en nature, heures supplémentaires, primes "
                                        "exceptionnelles, retraite complémentaire (CIMR), mutuelle, exonérations "
                                        "spécifiques (stagiaires, premier emploi)."], conseils=conseils)
    if nom == "Rentabilité locative":
        prix = c[0].number_input("Prix d'achat (DH)", 0.0, value=1_000_000.0, step=50_000.0, key="rl_p")
        frais = c[1].number_input("Frais d'acquisition (DH)", 0.0, value=60_000.0, step=5_000.0, key="rl_f",
                                  help="Droits d'enregistrement, conservation foncière, notaire : demandez le montant exact au notaire.")
        loyer = c[2].number_input("Loyer mensuel (DH)", 0.0, value=5_000.0, step=250.0, key="rl_l")
        c2 = st.columns(3)
        charges = c2[0].number_input("Charges annuelles (DH)", 0.0, value=8_000.0, step=500.0, key="rl_c",
                                     help="Syndic, entretien, taxe de services communaux, assurance.")
        vacance = c2[1].number_input("Mois sans locataire par an", 0.0, 12.0, 1.0, 0.5, key="rl_v")
        x = S.rentabilite_locative(prix, frais, loyer, charges, vacance)
        conseils = [("Rentabilité nette correcte pour de l'immobilier résidentiel." if x["rentabilite_nette"] >= 0.05
                     else "Rentabilité nette faible : négociez le prix, ou comparez avec un placement sans gestion."),
                    "Les loyers sont soumis à l'IR (revenus fonciers) : faites calculer l'impôt réel avant de décider."]
        return rapport(nom, categorie_de(nom), {"Prix d'achat": dh(prix), "Frais d'acquisition": dh(frais),
                                                "Loyer mensuel": dh(loyer), "Charges annuelles": dh(charges),
                                                "Vacance locative": f"{vacance:g} mois/an"},
                       {"Loyers encaissés par an": dh(x["loyers_annuels"]), "Rentabilité brute": pc(x["rentabilite_brute"]),
                        "Rentabilité nette (avant impôt)": pc(x["rentabilite_nette"]),
                        "Années pour amortir l'achat": f"{x['annees_pour_rembourser']} ans" if x["annees_pour_rembourser"] else "jamais"},
                       ["Rentabilité brute = loyer × 12 ÷ (prix + frais).",
                        "Rentabilité nette = (loyers encaissés − charges) ÷ (prix + frais)."],
                       ["Mathématiques financières de l'investissement locatif",
                        "Loi n° 67-12 régissant les rapports contractuels entre bailleurs et locataires (habitation)"],
                       conseils=conseils)
    if nom == "Énergie solaire (photovoltaïque)":
        kwc = c[0].number_input("Puissance installée (kWc)", 0.0, value=5.0, step=0.5, key="pvs_k")
        prod = c[1].number_input("Productible (kWh/kWc/an)", 500.0, 2500.0, 1800.0, 50.0, key="pvs_p",
                                 help="Selon la région et l'orientation : demandez l'étude de l'installateur.")
        prix = c[2].number_input("Prix du kWh évité (DH)", 0.0, value=1.2, step=0.05, key="pvs_px")
        cout = st.number_input("Coût de l'installation (DH)", 0.0, value=60_000.0, step=5_000.0, key="pvs_c")
        x = S.photovoltaique(kwc, prod, prix, cout)
        conseils = [f"Retour sur investissement en {x['retour_sur_investissement_ans']} ans" if x["retour_sur_investissement_ans"]
                    else "Pas de retour sur 25 ans : revoyez le dimensionnement ou le prix.",
                    "Dimensionnez sur votre consommation de jour : l'énergie autoconsommée vaut plus que l'énergie injectée.",
                    "Cadre légal de l'autoproduction : loi n° 82-21 relative à l'autoproduction d'énergie électrique."]
        return rapport(nom, categorie_de(nom), {"Puissance": f"{kwc:g} kWc", "Productible": f"{prod:g} kWh/kWc/an",
                                                "Prix du kWh évité": dh(prix), "Coût": dh(cout)},
                       {"Production la 1re année": f"{x['production_an1']:,.0f} kWh".replace(",", " "),
                        "Économie la 1re année": dh(x["economie_an1"]),
                        "Retour sur investissement": f"{x['retour_sur_investissement_ans']} ans" if x["retour_sur_investissement_ans"] else "au-delà de 25 ans",
                        "Gain net sur 25 ans": dh(x["gain_total"])},
                       ["Production = puissance × productible, diminuée de 0,5 % par an (vieillissement des panneaux).",
                        "Économie = production × prix du kWh évité ; gain cumulé = économies − coût d'installation."],
                       ["Loi n° 82-21 relative à l'autoproduction d'énergie électrique", "Physique : énergie = puissance × temps"],
                       tableau=x["tableau"], conseils=conseils)
    if nom == "Croissance et projection (TCAM)":
        v0 = c[0].number_input("Valeur de départ", 0.0, value=1_000_000.0, step=50_000.0, key="cr_v0")
        v1 = c[1].number_input("Valeur d'arrivée", 0.0, value=1_500_000.0, step=50_000.0, key="cr_v1")
        n = c[2].number_input("Nombre d'années", 1, 50, 4, key="cr_n")
        x = S.croissance(v0, v1, n)
        conseils = ["Une projection prolonge le passé : confrontez-la au marché, aux capacités de production et au "
                    "financement avant d'en faire un budget."]
        return rapport(nom, categorie_de(nom), {"Valeur de départ": f"{v0:,.0f}".replace(",", " "),
                                                "Valeur d'arrivée": f"{v1:,.0f}".replace(",", " "), "Années": n},
                       {"Taux de croissance annuel moyen": pc(x["tcam"])},
                       ["TCAM = (valeur d'arrivée ÷ valeur de départ)^(1 ÷ années) − 1.",
                        "Projection : valeur × (1 + TCAM) chaque année."],
                       ["Statistiques descriptives (taux de croissance composé)"], tableau=x["tableau"], conseils=conseils)
    from .espace_simulations_plus import construire_plus
    return construire_plus(nom, memoire, c)
