"""
L'espace administrateur d'IA AISSA (page /admin), réservé à son propriétaire.

- 📊 Tableau de bord : savoir, travailleur autonome, mémoire vive, fréquentation de l'espace visiteurs.
- 📈 Apprentissage : courbes de croissance, bulletin, vitesse par matière, révisions, lacunes, et les corrections
  proposées par les visiteurs, à valider avant qu'elle les apprenne.
- 📚 Livres : déposer des livres (PDF, EPUB), lui faire lire un lien libre, livres lus, quarantaine, bibliothèque.
- 🕹️ Commandes : lancer maintenant un repas, un livre, des crises, une pratique, un élagage ; régler le broutage.
- 👥 Visiteurs et accès : espace ouvert ou réservé, grand moteur et quota des visiteurs, comptes.
- 🔑 Clés et sécurité : clés API de l'application, déconnexion.
Le contenu des conversations des visiteurs n'est jamais affiché ici : seulement des comptes.
"""

import json
from datetime import datetime, timedelta, timezone

import streamlit as st

from . import admin
from .ecole import MATIERES, charger
from .partage import broutage_autonome, memoire
from .reseaux import Paresseux

pd = Paresseux("pandas")              # au premier tableau : pas au démarrage


def espace_admin():
    from .interface import (admin_broutage, admin_cles, admin_connexion, admin_deconnexion, admin_utilisateurs,
                            afficher_element, ingestion_de_livres, pouls_d_ia_aissa)
    st.title("🛡️ Administration d'IA AISSA")
    if not admin_connexion():
        st.caption("Espace réservé à l'administrateur. Les visiteurs parlent avec IA AISSA sur la page d'accueil.")
        return
    mem = memoire()
    c1, c2 = st.columns([4, 1])
    c1.caption(f"Connecté : {admin.proprietaire(mem) or st.session_state.get('utilisateur')}")
    if c2.button("Se déconnecter"):
        admin_deconnexion()
    onglets = st.tabs(["📊 Tableau de bord", "📈 Apprentissage", "📚 Livres", "🕹️ Commandes", "👥 Visiteurs et accès",
                       "🔑 Clés et sécurité"])

    with onglets[0]:
        tableau_de_bord(mem)
        pouls_d_ia_aissa()
    with onglets[1]:
        apprentissage(mem, afficher_element)
    with onglets[2]:
        livres(mem, ingestion_de_livres)
    with onglets[3]:
        commandes(mem)
        st.divider()
        admin_broutage()
    with onglets[4]:
        visiteurs(mem)
        st.divider()
        admin_utilisateurs()
    with onglets[5]:
        admin_cles()
        st.divider()
        tracabilite(mem)


# ==========================================
# 📊 Tableau de bord
# ==========================================
def tableau_de_bord(mem):
    from .croissance import serie
    from .pensee import memoire_vive_mo, propositions
    etat = broutage_autonome()
    lacunes, resolues = mem.compter_lacunes()
    freq = pd.DataFrame(mem.frequentation())
    aujourdhui = datetime.now(timezone.utc).date()
    if not freq.empty:
        freq["jour"] = pd.to_datetime(freq["cree_le"], utc=True).dt.date
    du_jour = freq[freq["jour"] == aujourdhui] if not freq.empty else freq
    ligne1 = st.columns(4)
    ligne1[0].metric("Concepts maîtrisés", int(serie(mem).iloc[-1].sum()))
    ligne1[1].metric("Mémoire vive", f"{memoire_vive_mo() or 0:.0f} Mo")
    ligne1[2].metric("Lacunes ouvertes", lacunes - resolues)
    ligne1[3].metric("Corrections à valider", len(propositions(mem)))
    ligne2 = st.columns(4)
    ligne2[0].metric("Conversations aujourd'hui", len(du_jour))
    ligne2[1].metric("Personnes aujourd'hui", du_jour["utilisateur"].nunique() if not du_jour.empty else 0)
    crises = etat.get("crises") or {}
    ligne2[2].metric("Crises bien pilotées", f"{crises.get('justes', 0)}/{crises.get('resolues', 0)}")
    ligne2[3].metric("Repas aujourd'hui", etat.get("repas_du_jour", 0))
    if not freq.empty:
        par_jour = freq[freq["jour"] >= aujourdhui - timedelta(days=30)].groupby("jour").agg(
            Conversations=("utilisateur", "size"), Personnes=("utilisateur", "nunique"))
        st.bar_chart(par_jour, y_label="Fréquentation (30 jours)")
    from .parametres import alertes
    for alerte in alertes(mem):                         # loi de finances de l'année à intégrer, taux à revérifier
        st.warning(alerte)
    from . import chrono
    for alerte in chrono.alertes():                     # 95e centile d'une page > 3 s sur 24 heures
        st.error(alerte)
    from .sauvegarde import (SEUIL_PASSAGES, alerte_memoire, alerte_passages, alerte_sauvegarde,
                             courbe_bibliotheque, courbe_memoire, etat_bibliotheque, lignes_sante, prevision_seuil,
                             sante)
    rappel = alerte_sauvegarde(mem)
    if rappel:
        st.warning(rappel)
    biblio = etat_bibliotheque(mem)
    trop = alerte_passages(biblio)
    if trop:
        st.warning(trop)
    requetes = (f"Requêtes à la base : {mem.requetes(3600)} dans la dernière heure, {mem.requetes(86_400)} en 24 h "
                "(depuis le démarrage du serveur) — chacune réveille la base Neon, facturée au temps éveillé."
                if hasattr(mem, "requetes") else None)
    etat_serveur = lignes_sante(sante()) + ([requetes] if requetes else []) + [
        f"Passages en mémoire : {biblio['total']} ({biblio['web']} lus seule sur le web, {biblio['autres']} donnés), "
        f"seuil d'alerte {SEUIL_PASSAGES}."]
    points = courbe_memoire(mem)
    tendance_memoire = alerte_memoire(points)
    if tendance_memoire:
        st.warning(tendance_memoire)
    from .sauvegarde import derniere_liberation, phrase_liberation
    liberation = phrase_liberation(derniere_liberation(mem))
    if liberation:
        st.caption(liberation)
    from .partage import historique_pannes, resume_pannes
    pannes = historique_pannes(mem)
    with st.expander(f"🔌 Pannes de la base — {resume_pannes(pannes)}"):
        st.caption("Chaque panne (base injoignable : quota Neon dépassé, coupure) est notée dans la base à son retour : "
                   "début, fin, cause et conversations recopiées. Une panne en cours n'apparaît qu'à son retour.")
        if pannes:
            st.dataframe([{"Début (UTC)": p["debut"].strftime("%d/%m/%Y %H:%M"),
                           "Fin (UTC)": p["fin"].strftime("%d/%m/%Y %H:%M"), "Durée (min)": p["duree_min"],
                           "Cause": p.get("cause") or "", "Recopié (conversations, messages)":
                           ", ".join(map(str, p["recopie"])) if isinstance(p.get("recopie"), list)
                           else str(p.get("recopie") or "")} for p in pannes], hide_index=True, width="stretch")
    from .sauvegarde import avertissement_seuil
    jours_biblio = courbe_bibliotheque(mem)          # lue une fois : avertissement et courbe
    alerte_seuil = avertissement_seuil(jours_biblio)
    if alerte_seuil:                                  # seuil prévu à moins de 30 jours : visible sans ouvrir la Santé
        st.warning(alerte_seuil)
    with st.expander("🩺 Santé du serveur", expanded=etat_serveur[0].startswith("⚠️") or bool(tendance_memoire)
                     or bool(alerte_seuil)):
        from .lecture import ligne_index_au_demarrage
        index_demarrage = ligne_index_au_demarrage()
        st.markdown("\n".join(f"- {l}" for l in etat_serveur + ([index_demarrage] if index_demarrage else [])))
        if len(points) > 1:
            courbe = pd.DataFrame(points)
            courbe["heure"] = pd.to_datetime(courbe["t"], unit="s")
            st.caption("Mémoire (Mo), un point par heure sur 14 jours : processus d'IA AISSA et mémoire libre du serveur "
                       "(une chute du processus = un redémarrage).")
            st.line_chart(courbe.set_index("heure")[["processus_mo", "libre_mo"]].rename(
                columns={"processus_mo": "Processus", "libre_mo": "Libre sur le serveur"}))
        jours = jours_biblio
        if jours:
            prevision = prevision_seuil(jours)
            st.caption("Bibliothèque, un point par jour : passages en mémoire (dont lus seule sur le web) et mémoire de "
                       "l'index de lecture (Mo, quand il est bâti)." + (f" {prevision}" if prevision else ""))
            if len(jours) > 1:
                biblio_jours = pd.DataFrame(jours).set_index("jour")
                st.line_chart(biblio_jours[["passages", "web"]].rename(
                    columns={"passages": "Passages", "web": "Lus seule sur le web"}))
                if biblio_jours["index_mo"].notna().any():
                    st.line_chart(biblio_jours[["index_mo"]].rename(columns={"index_mo": "Index de lecture (Mo)"}))
    dernier = mem.reglage("moteur:dernier_appel")
    if dernier:
        d = json.loads(dernier)
        (st.caption if d["statut"] == "réponse reçue" else st.warning)(
            f"🧠 Dernier appel au grand moteur ({d['moteur']}) le {d['date']} : {d['statut']} en {d['duree_s']} s.")
    temps_d_ouverture()
    if etat.get("erreurs"):
        with st.expander(f"⚠️ {len(etat['erreurs'])} souci(s) récent(s) du travailleur autonome"):
            st.write("\n".join(f"- {e}" for e in etat["erreurs"]))


def temps_d_ouverture():
    """Temps d'ouverture mesuré de chaque page depuis le démarrage du serveur (objectif < 3 s)."""
    from . import chrono
    t = chrono.tableau()
    froid = chrono.demarrage_a_froid()
    with st.expander("⏱️ Temps d'ouverture des pages (< 3 s) et des réponses (< 15 s)", expanded=bool(len(t)) and any(
            o.startswith("⚠️") for o in t["Objectif"])):
        if froid is not None:
            st.caption(f"Démarrage à froid du serveur (imports et premier affichage) : {froid:.1f} s — payé une seule "
                       "fois, quand Streamlit Cloud réveille l'application. Les cerveaux sont chargés à la demande, "
                       "au premier usage de chaque matière.")
        from .assistant import PRECHAUFFAGE
        if PRECHAUFFAGE:
            st.caption("Pré-chauffage en arrière-plan au démarrage (le visiteur ne l'attend pas) : " + " · ".join(
                f"{m.replace('edge_tts', 'voix edge-tts')} {'échec' if s is None else f'{s:.1f} s'}"
                for m, s in PRECHAUFFAGE.items()) + ".")
        from . import temps_voix as V
        st.caption("🔊 Voix neuronale (du lancement au premier son) — " + V.phrase(
            V.resume_du_jour(attente_max=V.ATTENTE_MAX_VOIX_S), V.ATTENTE_MAX_VOIX_S))
        if len(t):
            st.dataframe(t, hide_index=True, width="stretch")
            if "Part du grand moteur" in t:
                st.caption("Réponses : « Grand moteur » = attente des appels réseau (Claude, autre moteur, modèle "
                           "local) ; « Pensée propre » = le reste (cerveaux, lecture, calculs, affichage). Au-delà de "
                           "50 % pour le moteur, c'est lui qui ralentit.")
        else:
            st.caption("Pas encore de mesure depuis le démarrage du serveur.")
        tendance = chrono.tendance(memoire())
        st.markdown("**Tendance d'un jour à l'autre** (résumé gardé en base chaque soir après 20 h, heure du Maroc)")
        if tendance:
            t_j = pd.DataFrame(tendance)
            st.dataframe(t_j, hide_index=True, width="stretch")
            courbe = t_j[~t_j["Page"].str.endswith(chrono.SUFFIXE_REPONSE)].pivot_table(
                index="Jour", columns="Page", values="95e centile (s)")
            if len(courbe) > 1:
                st.line_chart(courbe)
            parts = t_j[t_j["Part du grand moteur (%)"].notna()].pivot_table(   # séance du 02/01/2027
                index="Jour", columns="Page", values="Part du grand moteur (%)")
            if len(parts) > 1:
                st.caption("Part du grand moteur dans le temps des réponses, jour après jour (au-delà de 50 %, c'est "
                           "lui qui ralentit ; en dessous, la pensée propre).")
                st.line_chart(parts)
        else:
            st.caption("Pas encore de résumé gardé : le premier sera pris ce soir, après 20 h.")
        demarrages = chrono.tableau_demarrages(memoire())       # séance du 02/01/2027 : chaque réveil gardé
        st.markdown(f"**Démarrages à froid gardés** ({len(demarrages)} sur les {chrono.GARDER_DEMARRAGES} derniers, "
                    "heure du Maroc)")
        if demarrages:
            t_d = pd.DataFrame(demarrages)
            if len(t_d) > 1:
                st.line_chart(t_d.iloc[::-1].set_index("Quand (heure du Maroc)")[["Démarrage à froid (s)",
                                                                                  "Pré-chauffage (s)"]])
            st.dataframe(t_d, hide_index=True, width="stretch")
        else:
            st.caption("Pas encore de démarrage gardé : le prochain réveil du serveur sera noté ici, après son "
                       "pré-chauffage.")
        st.markdown("**Temps d'import des gros modules** (mesuré au premier import dans ce serveur, sous-modules compris)")
        st.dataframe(chrono.temps_imports(), hide_index=True, width="stretch")
        st.caption("💤 = pas encore chargé : importé seulement à son premier usage (pandas au premier tableau, PyTorch au "
                   "premier cerveau, faster-whisper à la première voix…). ⚠️ = plus de 0,3 s : à garder hors du "
                   "chemin d'ouverture de la page.")


# ==========================================
# 📈 Apprentissage
# ==========================================
def apprentissage(mem, afficher_element):
    from .corrections import corriger, reviser
    from .croissance import afficher, vitesse_apprentissage
    from .pensee import propositions
    st.subheader("✅ Corrections proposées par les visiteurs")
    attente = propositions(mem)
    if not attente:
        st.caption("Aucune correction en attente.")
    for cle, p in attente:
        c1, c2, c3 = st.columns([6, 1, 1])
        c1.markdown(f"« {p['question']} » → **{p['reponse']}** ({p['matiere']}) — _proposé par {p['auteur']}_")
        if c2.button("Valider", key=f"ok_{cle}"):
            corriger(mem, "Aissa", p["matiere"], p["question"], p["reponse"], source="utilisateur")
            reviser(mem, p["matiere"])
            mem.supprimer_reglage(cle)
            st.rerun()
        if c3.button("Rejeter", key=f"non_{cle}"):
            mem.supprimer_reglage(cle)
            st.rerun()
    tester_ses_apprentissages(mem)
    affinage_du_modele_local(mem)
    coefficients_du_profit_foncier(mem)
    mots_darija(mem)
    banc_d_essai(mem)
    baremes_historiques(mem)
    mises_a_jour_des_taux(mem)
    st.subheader("📈 Croissance")
    afficher(st, mem)
    afficher_element({"type": "bulletin", "titre": "📒 Bulletin de notes"}, "adm_bulletin")
    st.subheader("🧭 Vitesse d'apprentissage par matière")
    st.dataframe(vitesse_apprentissage(mem), hide_index=True, width="stretch")
    st.subheader("🔁 Révisions et pratiques récentes")
    revisions = pd.DataFrame(mem.revisions(50))
    if not revisions.empty:
        st.dataframe(revisions[["cree_le", "matiere", "examen_avant", "examen_apres", "adoptee"]], hide_index=True,
                     width="stretch")
    st.subheader("❓ Lacunes ouvertes (ce qu'elle ne sait pas encore)")
    st.dataframe(pd.DataFrame(mem.lacunes_ouvertes(50)), hide_index=True, width="stretch")
    oublier_des_lacunes(mem)
    lacunes_non_relues(mem)
    st.subheader("✍️ Corrections apprises")
    corrections = pd.DataFrame(mem.corrections_de())
    if not corrections.empty:
        st.dataframe(corrections.sort_values("id", ascending=False)[["cree_le", "matiere", "question", "bonne_reponse",
                                                                     "source", "apprise"]].head(100),
                     hide_index=True, width="stretch")


def oublier_des_lacunes(mem):
    """« Oublier cette lacune » : pour les questions qu'aucune source ouverte ne pourra résoudre (questions
    personnelles, salutations). La lacune est fermée, pas effacée, et l'oubli est noté."""
    from .autonomie import lacunes_oubliees, oublier_lacune
    ouvertes = mem.lacunes_ouvertes(50)
    if ouvertes:
        c1, c2 = st.columns([4, 1])
        choix = c1.selectbox("Lacune à oublier", ouvertes, format_func=lambda l: f"{l['id']} · {l['question'][:90]}",
                             key="lacune_a_oublier", help="Une question personnelle ou une salutation, qu'aucune "
                             "lecture ne pourra résoudre : elle n'est plus étudiée ni nourrie (rien n'est effacé).")
        if c2.button("Oublier cette lacune", key="oublier_lacune") and choix:
            if oublier_lacune(mem, choix["id"], st.session_state.get("utilisateur", "Aissa")):
                st.rerun()                             # le tableau et la liste se redessinent sans elle
    oubliees = lacunes_oubliees(mem)
    if oubliees:
        st.caption(f"{len(oubliees)} lacune(s) oubliée(s) depuis l'administration (fermées, pas effacées).")


def jeux_sans_xlsx(bilan):
    """Les jeux du catalogue data.gov.ma qu'il ne peut pas lire (pas de fichier XLSX : ancien XLS, PDF…)."""
    with st.expander(f"📄 Jeux du catalogue sans fichier XLSX, donc non lus ({bilan['nb_sans_xlsx']})"):
        st.dataframe(pd.DataFrame([{"Institution": j["institution"], "Jeu": j["titre"], "Formats proposés": j["formats"]}
                                   for j in bilan["sans_xlsx"]]), hide_index=True, width="stretch")
        if bilan["nb_sans_xlsx"] > len(bilan["sans_xlsx"]):
            st.caption(f"Les {len(bilan['sans_xlsx'])} premiers sur {bilan['nb_sans_xlsx']}.")


def lacunes_non_relues(mem):
    """Les lacunes « proches mais non relues » de la dernière lecture : un concept lu leur ressemblait par les mots,
    mais la relecture du texte n'y a pas trouvé la réponse ; elles attendent encore un vrai texte."""
    from .bibliotheque import dernieres_non_relues
    from .chrono import heure_du_maroc
    from datetime import datetime
    d = dernieres_non_relues(mem)
    if not d:
        return
    quand = heure_du_maroc(datetime.fromisoformat(d["quand"]).timestamp()).strftime("%d/%m/%Y %H:%M")
    with st.expander(f"🔎 Proches mais non relues — dernière lecture ({len(d['lacunes'])})"):
        st.caption(f"Lecture « {d['source']} » du {quand} (heure du Maroc) : ces questions ressemblaient par les mots à "
                   "un concept lu, mais la relecture du texte n'y a pas trouvé la réponse. Elles restent ouvertes.")
        if d["lacunes"]:
            st.dataframe(pd.DataFrame(d["lacunes"]).rename(columns={"question": "Question", "concept": "Concept proche",
                                                                    "proximite": "Proximité"}),
                         hide_index=True, width="stretch")
        else:
            st.write("Aucune : toutes les lacunes proches de cette lecture ont trouvé leur réponse, ou aucune n'était "
                     "proche.")


def mots_darija(mem):
    """Ajouter des mots darija en écriture arabe : la voix marocaine les reconnaîtra (sans toucher au code)."""
    from . import langues as L
    L.charger_mots_darija(mem)
    with st.expander(f"🗣️ Mots darija pour la voix marocaine — {len(L.DARIJA_ARABE)} intégrés"
                     + (f" ({len(L.MOTS_ECARTES)} écarté(s))" if L.MOTS_ECARTES else "")
                     + f", {len(L.MOTS_AJOUTES)} ajoutés"):
        st.caption("Un texte en écriture arabe qui contient un de ces mots est lu par la voix marocaine ; sinon, par "
                   "la voix de l'arabe standard. N'ajoutez que des mots propres au darija (pas ceux de l'arabe "
                   "standard, comme عندك ou خدمة, sinon l'arabe standard serait lu avec la voix marocaine).")
        texte = st.text_area("Mots à ajouter (séparés par des espaces ou des virgules)", key="darija_mots",
                             placeholder="بزاف، زعما، دابا…")
        if st.button("Ajouter ces mots", key="darija_ajouter"):
            ajoutes, refuses, connus, standard = L.ajouter_mots_darija(mem, texte)
            st.session_state["darija_standard"] = standard
            if ajoutes:
                st.success(f"Ajouté(s) : {' '.join(ajoutes)}")
            if connus:
                st.caption(f"Déjà connu(s) : {' '.join(connus)}")
            if refuses:
                st.warning(f"Refusé(s) (écriture arabe uniquement, 2 à 20 lettres) : {' '.join(refuses)}")
        standard = st.session_state.get("darija_standard") or {}
        if standard:
            st.warning("Mis de côté, car aussi employé en arabe standard dans les textes de référence (CGI 2026 en "
                       "arabe, phrases courantes de Tatoeba) : "
                       + " ; ".join(f"{m} ({n} fois)" for m, n in standard.items())
                       + ". Ajoutés, ils feraient lire ce texte standard avec la voix marocaine.")
            if st.button("Ajouter quand même", key="darija_forcer"):
                ajoutes, *_ = L.ajouter_mots_darija(mem, " ".join(standard), forcer=set(standard))
                st.session_state.pop("darija_standard", None)
                st.success(f"Ajouté(s) malgré tout : {' '.join(ajoutes)}")
        communs = L.integres_aussi_standard()
        if communs:
            st.markdown("**Mots intégrés aussi employés en arabe standard** (textes de référence) : à garder s'ils "
                        "sont surtout du darija, à écarter sinon (un texte standard qui les contient serait lu avec "
                        "la voix marocaine).")
            st.dataframe([{"Mot": m, "Fois en arabe standard": n, "État": "écarté" if e else "gardé"}
                          for m, n, e in communs], hide_index=True, width="stretch")
            c = st.columns([4, 1])
            choisi = c[0].selectbox("Mot intégré", [m for m, *_ in communs], key="darija_integre",
                                    format_func=lambda m: m + (" (écarté)" if m in L.MOTS_ECARTES else ""))
            ecarte = choisi in L.MOTS_ECARTES
            if c[1].button("Remettre" if ecarte else "Écarter", key="darija_integre_btn"):
                L.ecarter_mot_integre(mem, choisi, ecarter=not ecarte)
                st.rerun()
        if L.MOTS_AJOUTES:
            c = st.columns([4, 1])
            retirer = c[0].selectbox("Retirer un mot ajouté", sorted(L.MOTS_AJOUTES), key="darija_retirer")
            if c[1].button("Retirer", key="darija_retirer_btn"):
                L.retirer_mot_darija(mem, retirer)
                st.rerun()


def coefficients_du_profit_foncier(mem):
    """Ajouter chaque année le tableau des coefficients de réévaluation (arrêté de février), avec sa source."""
    from . import coefficients_fonciers as CF
    annees = CF.charger(mem)
    with st.expander(f"🏠 Coefficients du profit foncier — tableaux des ventes de {', '.join(map(str, annees))}",
                     expanded=CF.alerte() is not None):
        st.caption("Chaque année, un arrêté de février fixe le tableau des coefficients de réévaluation (CGI, art. 65-II) "
                   "pour les ventes de l'année. Collez-le tel quel (année puis coefficient), avec sa source : il est "
                   "vérifié puis gardé ; les tableaux des années passées restent pour les ventes antérieures.")
        c = st.columns([1, 3])
        annee = c[0].number_input("Ventes de l'année", 2027, 2050, max(CF.derniere_annee() + 1, 2027),
                                  key="cf_annee")
        source = c[1].text_input("Source (arrêté, Bulletin officiel, date)", key="cf_source",
                                 placeholder="Arrêté du … février …, Bulletin officiel n° … du …")
        texte = st.text_area("Tableau (1946 … jusqu'à l'année précédente)", key="cf_texte", height=140,
                             placeholder="1946 57,773\n1947 44,991\n…")
        if st.button("Vérifier et enregistrer le tableau", key="cf_enregistrer"):
            try:
                n = CF.enregistrer_tableau(mem, annee, texte, source)
                st.success(f"Tableau des ventes de {annee} enregistré ({n} années). Simulation et chat l'utilisent.")
            except ValueError as e:
                st.error(f"Tableau refusé : {e}")


def affinage_du_modele_local(mem):
    """Corrections prêtes pour l'affinage LoRA, jeu JSONL à télécharger, mesures AVANT / APRÈS."""
    from . import affinage as A
    e = A.etat_affinage(mem)
    with st.expander(f"🎯 Affinage LoRA du modèle local — {e['corrections']}/{e['seuil']} corrections",
                     expanded=e["pret"]):
        st.progress(min(1.0, e["corrections"] / e["seuil"]),
                    text=("✅ Assez de corrections validées : l'affinage peut être lancé sur un serveur avec carte "
                          "graphique." if e["pret"] else f"Encore {e['seuil'] - e['corrections']} correction(s) "
                          "validée(s) avant l'affinage."))
        if e["ecartes"]:
            st.caption(f"{e['ecartes']} correction(s) écartée(s) : leur réponse contient un chiffre absent des sources.")
        st.download_button("⬇️ Télécharger le jeu d'affinage (JSONL)", A.jsonl(mem), file_name="affinage.jsonl",
                           mime="application/jsonl", key="affinage_jsonl",
                           help="Corrections validées + exemples de refus, au format du modèle local.")
        avant, apres, ecart = A.comparaison(e["mesures"])
        ref = A.reference(e["mesures"])
        if avant or apres or ref:
            c = st.columns(3)
            c[0].metric("Chiffres non sourcés — avant", f"{avant['taux']:.0%}" if avant else "—",
                        help=avant and f"{avant['modele']}, le {avant['date']}")
            c[1].metric("Après l'affinage", f"{apres['taux']:.0%}" if apres else "—",
                        delta=f"{ecart:+.1f} points" if ecart is not None else None, delta_color="inverse",
                        help=apres and f"{apres['modele']}, le {apres['date']}")
            c[2].metric("Grand moteur (référence)", f"{ref['taux']:.0%}" if ref else "—",
                        help=ref and f"{ref['modele']}, le {ref['date']} — mêmes questions, sources et consigne")
            ecart_ref, phrase = A.situer(apres or avant, ref)
            if phrase:
                st.caption(f"Le modèle local ({(apres or avant)['modele']}) est {phrase}.")
            st.dataframe(e["mesures"][::-1], hide_index=True, width="stretch")
        from .assistant import MOTEURS
        from .partage import secret
        grand = next((m for m, cfg in MOTEURS.items() if not cfg.get("local") and secret(cfg["secret"])), None)
        if grand and st.button(f"📏 Mesurer le grand moteur sur le même jeu ({len(A.QUESTIONS_MESURE)} questions, "
                               "400 jetons au plus chacune)", key="affinage_reference"):
            with st.spinner(f"{grand} répond aux {len(A.QUESTIONS_MESURE)} questions de mesure…"):
                try:
                    bilan = A.mesurer(A.repondre_avec_grand_moteur(grand, secret(MOTEURS[grand]["secret"]), mem))
                except Exception as erreur:            # clé refusée, réseau : on le dit, rien n'est gardé
                    st.error(f"Mesure impossible : {type(erreur).__name__}")
                else:
                    A.garder_mesure(mem, grand, bilan, "référence")
                    st.success(f"{grand} : {bilan['avec_chiffre_non_source']}/{bilan['questions']} réponses avec un "
                               f"chiffre non sourcé ({bilan['taux']:.0%}). Mesure gardée comme référence.")
        st.caption("Sur le serveur avec carte graphique (deploy/README.md) : python -m ia_aissa.affinage mesurer "
                   "--modele qwen2.5:3b --garder avant ; python deploy/affiner_lora.py affinage.jsonl ; puis "
                   "--modele ia-aissa-local --garder apres. Les mesures apparaissent ici.")


def tester_ses_apprentissages(mem):
    """L'examen de lecture (automatique) et les questions de test de l'administrateur, suivis dans le temps."""
    from .lecture import examen_lecture, historique_examens
    from .pensee import penser
    st.subheader("🧪 Tester ses apprentissages")
    comptes = pd.DataFrame(mem.compter_passages())
    if comptes.empty:
        st.warning("Sa mémoire de lecture est vide : déposez des livres dans l'onglet 📚 Livres. (Sans MEMOIRE_URL, elle "
                   "est effacée à chaque redémarrage du serveur.)")
    else:
        st.caption(f"Mémoire de lecture : {int(comptes['passages'].sum())} passages, {len(comptes)} document(s).")
        st.dataframe(comptes, hide_index=True, width="stretch")
    c1, c2 = st.columns(2)
    if c1.button("📝 Examen de lecture (20 phrases à trous)", width="stretch"):
        b = examen_lecture(mem)
        st.session_state["dernier_examen"] = b
    b = st.session_state.get("dernier_examen")
    if b:
        c2.metric("Mots cachés retrouvés", f"{b['mot_retrouve']}/{b['questions']}",
                  help=f"Passage d'origine retrouvé : {b['passage_retrouve']}/{b['questions']}")
        st.dataframe(pd.DataFrame(b["exemples"]), hide_index=True, width="stretch")
    historique = pd.DataFrame(historique_examens(mem))
    if len(historique) > 1:
        historique["quand"] = pd.to_datetime(historique["quand"], unit="s")
        st.line_chart(historique.set_index("quand")["score"], y_label="Score de l'examen de lecture")
    st.markdown("**Votre question de test** (elle répond comme à un visiteur, sans grand moteur)")
    c1, c2 = st.columns([3, 2])
    question = c1.text_input("Question", key="test_q", placeholder="Quels sont les taux de TVA en 2026 ?")
    attendu = c2.text_input("Mot ou chiffre attendu dans la réponse", key="test_a", placeholder="20 %")
    if st.button("▶️ Lui poser la question") and question:
        reponse, etapes, confiance = penser(question, mem, utilisateur="Bibliothèque")
        reussi = bool(attendu) and attendu.lower() in reponse.lower()
        mem.definir_reglage(f"test_question:{int(datetime.now().timestamp() * 1000)}", json.dumps(
            {"question": question, "attendu": attendu, "reussi": reussi, "confiance": confiance}, ensure_ascii=False))
        (st.success if reussi else st.error)(("✅ Réussi" if reussi else "❌ Pas trouvé") + f" — confiance {confiance:.0%}")
        st.markdown(reponse)
        st.caption(" → ".join(etapes))
    tests = [json.loads(v) for _, v in sorted(mem.reglages("test_question:").items())]
    if tests:
        st.caption(f"Vos questions de test : {sum(t['reussi'] for t in tests)}/{len(tests)} réussies")
        st.dataframe(pd.DataFrame(tests[::-1]), hide_index=True, width="stretch")


# ==========================================
# 📚 Livres
# ==========================================
def livres(mem, ingestion_de_livres):
    from .autodidacte import quarantaine
    from .broutage import Brouteur
    from .livres_libres import manger_livre, recommander
    from .pensee import confirmation_ingestion
    ingestion_de_livres("Bibliothèque")             # les livres de l'administrateur servent à tous les visiteurs
    st.subheader("🔗 Lui faire lire un livre libre en ligne")
    lien = st.text_input("Lien direct vers un PDF ou un EPUB libre (OpenStax, Wikilivres…)", key="adm_lien_livre")
    if st.button("📖 Lire ce livre maintenant") and lien:
        with st.spinner("Je vérifie que le site m'autorise, puis je lis…"):
            try:
                st.success(confirmation_ingestion(manger_livre(mem, Brouteur(), lien.strip(), utilisateur="IA AISSA")))
            except Exception as e:
                st.error(f"Refusé ou impossible : {e}")
    st.subheader("📗 Livres lus seule (ou refusés)")
    lus = [{"lien": k.split(":", 1)[1], **json.loads(v)} for k, v in mem.reglages("livre_lu:").items()]
    st.dataframe(pd.DataFrame(lus), hide_index=True, width="stretch") if lus else st.caption("Aucun pour l'instant.")
    st.subheader("🧪 Quarantaine (hors de son programme)")
    q = quarantaine(mem)
    st.dataframe(pd.DataFrame(q), hide_index=True, width="stretch") if q else st.caption("Rien en quarantaine.")
    st.subheader("🏛️ Bibliothèque")
    lignes = [{"date": d["cree_le"], "source": d["source"], "lecteur": d["utilisateur"], "famille": d["famille"],
               "concepts": len(json.loads(d["concepts"])), "confiance": d["confiance"]} for d in mem.digestions(300)]
    if lignes:
        st.dataframe(pd.DataFrame(lignes), hide_index=True, width="stretch")
    with st.expander("📌 Bibliothèques libres recommandées"):
        st.markdown(recommander())


# ==========================================
# 🕹️ Commandes
# ==========================================
def sauvegarde_de_la_memoire(mem):
    """Télécharger toute la mémoire (stockage à part : l'ordinateur de l'administrateur)."""
    from .sauvegarde import derniere_sauvegarde, exporter
    st.markdown("#### 💾 Sauvegarde de la mémoire")
    d = derniere_sauvegarde(mem)
    st.caption((f"Dernière sauvegarde préparée le {d['date']} ({d['lignes']} lignes, {d['octets'] / 1e6:.1f} Mo). "
                if d else "Aucune sauvegarde préparée pour l'instant. ")
               + "Elle contient conversations et réglages : gardez-la en lieu sûr. Restauration dans une base vide : "
                 "python -m ia_aissa.sauvegarde restaurer fichier.json.gz")
    if st.button("Préparer une sauvegarde complète", key="sauvegarde_preparer"):
        with st.spinner("J'exporte toutes les tables…"):
            octets, bilan = exporter(mem)
        st.session_state["sauvegarde_octets"] = octets
        st.success(f"{sum(bilan.values())} lignes dans {len(bilan)} tables ({len(octets) / 1e6:.1f} Mo).")
    from .partage import secret
    from .sauvegarde import SECRETS_S3, config_s3, derniere_auto
    auto = derniere_auto(mem)
    if config_s3(secret) is None:
        st.caption("☁️ Sauvegarde automatique hebdomadaire vers un stockage objet (S3, Neon Object Storage…) : désactivée. "
                   "Pour l'activer, ajoutez dans les Secrets de Streamlit Cloud " + ", ".join(SECRETS_S3)
                   + " (et SAUVEGARDE_S3_REGION si besoin) — jamais dans le dépôt.")
    elif auto:
        (st.success if auto["statut"] == "envoyée" else st.warning)(
            f"☁️ Dernière sauvegarde automatique : {auto['date'][:16].replace('T', ' ')} UTC — {auto['statut']} "
            f"({auto['lignes']} lignes, {auto['octets'] / 1e6:.1f} Mo, restauration de test "
            f"{'réussie' if auto['restauration_verifiee'] else 'en échec'}) → {auto['fichier']}")
    else:
        st.caption("☁️ Sauvegarde automatique configurée : la première sera faite à la prochaine visite (en arrière-plan).")
    if config_s3(secret) is not None:
        from .sauvegarde import GARDER_S3, PERIODE_TEST_JOURS, dernier_test_stockage, fichiers_envoyes
        test = dernier_test_stockage(mem)
        st.caption(f"☁️ {len(fichiers_envoyes(mem))} sauvegarde(s) dans le stockage ({GARDER_S3} gardées, les plus "
                   f"anciennes supprimées). Relecture depuis le stockage tous les {PERIODE_TEST_JOURS} jours : "
                   + (f"{test['date'][:10]} — {'✅' if test['reussi'] else '⚠️'} {test['statut']}." if test
                      else "pas encore faite."))
    if st.session_state.get("sauvegarde_octets"):
        st.download_button("⬇️ Télécharger la sauvegarde", st.session_state["sauvegarde_octets"],
                           file_name=f"ia_aissa_{datetime.now(timezone.utc):%Y-%m-%d}.json.gz",
                           mime="application/gzip", key="sauvegarde_telecharger")
    st.divider()


def commandes(mem):
    sauvegarde_de_la_memoire(mem)
    from .autodidacte import pratiquer, resoudre_crises
    from .broutage import Brouteur, cycle
    from .livres_libres import repas_de_livre
    from .pensee import alleger, elaguer
    st.caption("Lancer tout de suite ce que le travailleur autonome fait d'habitude tout seul.")
    c = st.columns(3)
    if c[0].button("🌿 Un repas sur le web", width="stretch"):
        with st.spinner("Je broute…"):
            try:
                b = cycle(mem, None, None, Brouteur())
                st.success(f"« {b['sujet']} » : {b['concepts']} concept(s)" + (" (quarantaine)" if b.get("quarantaine")
                                                                                   is not None else ""))
            except Exception as e:
                st.error(str(e))
    if c[1].button("📖 Un manuel libre", width="stretch"):
        with st.spinner("Je cherche un manuel libre autorisé…"):
            try:
                b = repas_de_livre(mem, Brouteur())
                st.success(f"{b['source']} : {b['concepts']} concepts" if b["source"] else
                           "Rien de nouveau à lire. " + " ; ".join(b["refus"]))
            except Exception as e:
                st.error(str(e))
    if c[2].button("🚨 5 crises budgétaires", width="stretch"):
        b = resoudre_crises(mem)
        st.success(f"{b['justes']}/{b['crises']} bien pilotées" + (" — pratique lancée" if b["pratique"] else ""))
    c = st.columns(3)
    matieres = ["(celle où elle progresse le plus)"] + [m.cle for m in MATIERES if m.cle != "orientation"]
    choix = c[0].selectbox("Matière", matieres, label_visibility="collapsed")
    if c[0].button("🏋️ Séance de pratique", width="stretch"):
        with st.spinner("Je m'exerce…"):
            b = pratiquer(mem, None if choix.startswith("(") else choix)
            st.success(f"{b['nom']} : {b['avant']:.0%} → {b['apres']:.0%} "
                       + (f"(meilleur de {b['graines']} essais) " if b.get("graines", 1) > 1 else "")
                       + ("✅ adoptée" if b["adoptee"] else "(non adoptée : pas de progrès)")
                       if b else "Rien à pratiquer.")
    if c[1].button("🧹 Élaguer la mémoire", width="stretch"):
        b = elaguer(mem, forcer=True)
        st.success(f"{b['fusionnes']} doublon(s) fusionné(s), {b['oublies']} fait(s) oublié(s)")
    if c[2].button("🪶 Alléger la mémoire vive", width="stretch"):
        b = alleger(plafond=0)
        st.success(f"{b['avant']} Mo → {b['apres']} Mo")
    repas_du_jour_admin(mem)


def repas_du_jour_admin(mem):
    """Le repas du jour : une lacune, l'article de Wikipédia qui y répond, lu et vérifié."""
    from .nourrir import historique, nourrir_du_jour
    st.subheader("🍽️ Nourrir IA AISSA chaque jour")
    st.caption("À la première visite de la journée, elle choisit une de ses lacunes, lit l'article de Wikipédia qui y "
               "répond et vérifie qu'elle sait désormais y répondre (au plus un appel au grand moteur par jour).")
    if st.button("🍽️ Nourrir IA AISSA maintenant (une lacune)"):
        with st.spinner("Je choisis une lacune et je lis l'article qui y répond…"):
            from .assistant import MOTEURS, client_moteur
            from .partage import secret
            moteur = next((m for m, c in MOTEURS.items() if secret(c["secret"]) and not c.get("local")), None)
            b = nourrir_du_jour(mem, MOTEURS[moteur] if moteur else None,
                                client_moteur(moteur, secret(MOTEURS[moteur]["secret"])) if moteur else None, forcer=True)
        if b["source"]:
            st.success(f"« {b['lacune']} » → {b['source']} : {b['concepts']} concept(s), "
                       + ("lacune résolue ✅" if b["resolue"] else "pas encore assez pour y répondre"))
        else:
            st.info("Aucune lacune à nourrir aujourd'hui." if not b["essais"] else
                    "Aucun article trouvé : " + " ; ".join(b["essais"]))
        chemin_du_repas(b)
    if st.button("📊 Mettre à jour les données ouvertes (Banque mondiale)"):
        from .donnees_ouvertes import repas_donnees_ouvertes
        with st.spinner("Je lis les derniers indicateurs du Maroc…"):
            try:
                b = repas_donnees_ouvertes(mem, forcer=True)
                st.success(f"{b['indicateurs']} indicateurs lus (jusqu'à {b['annee_la_plus_recente']}) et rangés dans ma "
                           "mémoire de lecture.")
            except Exception as e:
                st.error(f"Impossible pour l'instant : {e}")
    if st.button("🇲🇦 Mettre à jour les données officielles marocaines (HCP, Bank Al-Maghrib, CNSS)"):
        from .donnees_maroc import repas_donnees_maroc
        with st.spinner("Je lis les catalogues et les tableaux de data.gov.ma…"):
            try:
                b = repas_donnees_maroc(mem, forcer=True)
                st.success(f"Catalogues : {b['catalogues']} ; {len(b['tableaux'])} tableau(x) lu(s)."
                           + (f" Refus : {' ; '.join(b['refus'])}" if b["refus"] else ""))
            except Exception as e:
                st.error(f"Impossible pour l'instant : {e}")
    from .donnees_maroc import SOURCES_NON_LUES
    st.caption("Non lues, faute d'autorisation de réutilisation : "
               + " ; ".join(f"{nom} ({raison})" for nom, (_, raison) in SOURCES_NON_LUES.items())
               + ". Courriels de demande d'autorisation prêts à envoyer : docs/demande_autorisation_donnees.md.")
    maroc = mem.reglage("donnees_maroc:derniere")
    if maroc:
        d = json.loads(maroc)
        st.caption(f"Données officielles marocaines lues le {d['date']} : catalogues {d['catalogues']}, "
                   + ", ".join(f"{t['institution']} — {t['titre']}" for t in d["tableaux"]) + " (licence ODbL)."
                   + (f" Rotation : {d['couverture']['lus']} tableaux lus sur {d['couverture']['total']}."
                      if d.get("couverture") else "")
                   + (f" Remis au format « dernier chiffre publié » : {d['reformates']} cette fois, "
                      f"{d['a_reformater']} encore à relire." if d.get("reformates") or d.get("a_reformater") else ""))
        if d.get("nb_sans_xlsx"):
            jeux_sans_xlsx(d)
    derniere = mem.reglage("donnees_ouvertes:derniere")
    if derniere:
        d = json.loads(derniere)
        st.caption(f"Données ouvertes : {d['indicateurs']} indicateurs de la Banque mondiale, lus le {d['date']} "
                   "(mises à jour chaque semaine, licence CC BY 4.0).")
    repas = historique(mem)
    if repas:
        st.dataframe(pd.DataFrame([{"Jour": r["date"], "Lacune": r["lacune"], "Article lu": r["source"],
                                    "Concepts": r["concepts"], "Résolue": "✅" if r["resolue"] else "—",
                                    "Raison": r.get("raison") or "",
                                    "Appel au moteur": "oui" if r["moteur_utilise"] else "non"} for r in repas]),
                     hide_index=True, width="stretch")
        with st.expander(f"🧭 Chemin suivi le {repas[0]['date']}"):
            chemin_du_repas(repas[0])


def chemin_du_repas(r):
    """Le chemin suivi pour une lacune (titres essayés, article, articles liés) et la raison d'un échec."""
    if r.get("chemin"):
        st.markdown("\n".join(f"{i}. {etape}" for i, etape in enumerate(r["chemin"], 1)))
    if r.get("raison"):
        st.caption(f"Pourquoi ce n'est pas résolu : {r['raison']}.")
    elif not r.get("chemin"):
        st.caption("Chemin non noté pour ce repas (repas antérieur au 02/12/2026).")


# ==========================================
# 👥 Visiteurs et accès
# ==========================================
def visiteurs(mem):
    from .interface import QUOTA_VISITEUR
    acces = admin.valeur_app(mem, "ACCES_VISITEURS") or "ouvert"
    choix = st.radio("Espace visiteurs", ["ouvert", "reserve"], index=["ouvert", "reserve"].index(acces),
                     format_func=lambda v: "🌍 Ouvert à tous" if v == "ouvert" else "🔒 Réservé aux comptes autorisés",
                     horizontal=True)
    if choix != acces:
        admin.definir_valeur_app(mem, "ACCES_VISITEURS", choix)
        st.rerun()
    moteur = (admin.valeur_app(mem, "VISITEURS_MOTEUR") or "oui") != "non"
    if st.toggle("Les visiteurs profitent du grand moteur (clé de l'application)", value=moteur) != moteur:
        admin.definir_valeur_app(mem, "VISITEURS_MOTEUR", "non" if moteur else "oui")
        st.rerun()
    quota = int(admin.valeur_app(mem, "QUOTA_VISITEUR") or QUOTA_VISITEUR)
    nouveau = st.number_input("Messages par visiteur et par jour avec le grand moteur", 0, 1000, quota)
    if nouveau != quota:
        admin.definir_valeur_app(mem, "QUOTA_VISITEUR", nouveau)
    st.caption("Au-delà du quota, IA AISSA répond avec son propre cerveau. Les conversations des visiteurs restent "
               "privées : ici, seulement des comptes.")


# ==========================================
# Traçabilité des rapports et barèmes historiques
# ==========================================
def tracabilite(mem):
    """Journal des rapports de simulation émis (démarche qualité) et vérification de l'intégrité d'un rapport."""
    from .rapports import journal, verifier
    st.subheader("🧾 Journal des rapports de simulation")
    st.caption("Chaque PDF téléchargé est enregistré avec son numéro, sa date, sa version et son empreinte SHA-256.")
    lignes = journal(mem)
    if lignes:
        st.dataframe(pd.DataFrame(lignes), hide_index=True, width="stretch")
    else:
        st.caption("Aucun rapport émis pour l'instant.")
    c1, c2, c3 = st.columns([2, 3, 1])
    numero = c1.text_input("N° du rapport", key="verif_num", placeholder="IAA-20261030-…")
    empreinte = c2.text_input("Empreinte SHA-256 lue sur le PDF", key="verif_sha")
    if c3.button("Vérifier") and numero and empreinte:
        if verifier(mem, numero, empreinte):
            st.success("✅ Rapport authentique : numéro et empreinte correspondent au journal.")
        else:
            st.error("❌ Rapport inconnu ou modifié : l'empreinte ne correspond pas.")


def banc_d_essai(mem):
    """Le banc d'essai permanent : questions libres jamais vues, aux deux niveaux, et l'évolution séance après séance."""
    from . import banc
    st.subheader("🧪 Banc d'essai des questions libres")
    st.caption(f"{len(banc.TOUTES)} questions en français et en darija, jamais vues telles quelles. « Pensée propre » = "
               "ce qu'un visiteur reçoit sans clé ; « cerveaux d'école » = l'aiguilleur et les matières seuls.")
    seances = banc.historique(mem)
    if seances:
        suivi = pd.DataFrame([{"Séance": s["date"], "Pensée propre (%)": round(100 * s["pensee"] / s["questions"], 1),
                               "Cerveaux d'école (%)": round(100 * s["ecole"] / s["questions"], 1)} for s in seances])
        st.line_chart(suivi.set_index("Séance"), y_label="Réussite (%)")
        derniere = seances[-1]
        st.caption(f"Dernière séance ({derniere['date']}) : pensée propre {derniere['pensee']}/{derniere['questions']}, "
                   f"cerveaux d'école {derniere['ecole']}/{derniere['questions']}.")
    if st.button("▶️ Lancer le banc d'essai maintenant"):
        with st.spinner("IA AISSA répond aux questions du banc…"):
            r = banc.evaluer(memoire=mem)
            banc.garder(r, mem)
        st.success(f"Pensée propre {r['pensee']}/{r['questions']} · cerveaux d'école {r['ecole']}/{r['questions']}")
        if r["ratees_pensee"]:
            st.warning("Ratées par la pensée propre : " + " ; ".join(r["ratees_pensee"]))
        st.dataframe(pd.DataFrame(r["lignes"]), hide_index=True, width="stretch")


def lire_la_loi_de_finances(mem):
    """Déposer la loi de finances (PDF) : IA AISSA propose les nouveaux taux trouvés, l'administrateur valide."""
    from . import lecture_loi as L
    from . import parametres as P
    st.markdown("#### 📜 Lire la loi de finances de l'année")
    st.caption("Chaque janvier, déposez la loi de finances (PDF du Bulletin officiel ou de la DGI) : je cherche les "
               "taux et seuils qui ont changé et je vous les propose avec l'article et l'extrait. Rien n'est appliqué "
               "sans votre validation.")
    c = st.columns([3, 1])
    fichier = c[0].file_uploader("Loi de finances (PDF)", type=["pdf"], key="lf_pdf")
    annee = c[1].number_input("Année", 2024, 2100, datetime.now(timezone.utc).year, key="lf_annee")
    if fichier is not None and st.button("🔎 Lire et proposer", key="lf_lire"):
        with st.spinner("Je lis la loi de finances…"):
            try:
                trouvees = L.analyser(mem, fichier.getvalue(), fichier.name, annee)
                st.success(f"{len(trouvees)} proposition(s) trouvée(s)." if trouvees else
                           "Aucun taux ou seuil suivi n'a changé dans ce texte.")
                lecture = json.loads(mem.reglage("loi:derniere_lecture") or "{}")
                if lecture.get("ocr"):
                    numeros = lecture.get("numeros") or []
                    tri = (f" — pages qui parlent d'impôts : {L.plages(numeros)}"
                           if numeros and len(numeros) < lecture["pages"] else "")
                    st.info(f"PDF scanné : lu par reconnaissance de caractères ({lecture['pages_lues']} page(s) sur "
                            f"{lecture['pages']}{tri}). Relisez chaque extrait : l'OCR peut confondre un chiffre.")
            except L.PdfScanne as e:
                st.warning(str(e))
            except Exception as e:
                st.error(f"Lecture impossible : {e}")
    for i, p in enumerate(L.en_attente(mem)):
        with st.container(border=True):
            if p.get("type") == "bareme_ir":
                st.markdown(f"**Nouveau barème de l'IR pour {p['annee']}** (en vigueur jusqu'ici : "
                            f"{p['actuelle'] or 'aucun barème vérifié'}) — loi de finances {p['annee']}"
                            + (f", article {p['article']}" if p["article"] else ""))
                st.dataframe([{"Tranche jusqu'à (DH)": "au-delà" if t[0] is None else f"{t[0]:,.0f}".replace(",", " "),
                               "Taux": f"{t[1]:.0%}", "Somme à déduire (DH)": f"{t[2]:,.0f}".replace(",", " ")}
                              for t in p["valeur"]], hide_index=True)
            else:
                unite = P.PAR_CLE[p["cle"]][4]
                st.markdown(f"**{P.PAR_CLE[p['cle']][3]}** : {P.afficher_valeur(p['actuelle'], unite)} → "
                            f"**{P.afficher_valeur(p['valeur'], unite)}** — loi de finances {p['annee']}"
                            + (f", article {p['article']}" if p["article"] else ""))
            st.caption(("🔎 Lu par OCR — vérifiez les chiffres. " if p.get("ocr") else "") + f"« {p['extrait']} »")
            c = st.columns(2)
            if c[0].button("✅ Valider et appliquer", key=f"lf_ok_{i}_{p['cle']}_{str(p['valeur'])[:40]}", width="stretch"):
                try:
                    L.decider(mem, i, True)
                    st.rerun()
                except ValueError as e:
                    st.error(f"Refusé : {e}")
            if c[1].button("✖ Rejeter", key=f"lf_non_{i}_{p['cle']}_{str(p['valeur'])[:40]}", width="stretch"):
                L.decider(mem, i, False)
                st.rerun()


def mises_a_jour_des_taux(mem):
    """Mettre à jour un taux ou un seuil (SMIG, CNSS, AMO…) avec son texte légal et sa source : appliqué aussitôt."""
    from . import parametres as P
    st.subheader("📅 Mises à jour des taux et seuils")
    for alerte in P.alertes(mem):
        st.warning(alerte)
    st.dataframe(P.registre(mem).drop(columns=["Clé"]), hide_index=True, width="stretch")
    lire_la_loi_de_finances(mem)
    with st.form("mise_a_jour_taux"):
        cles = [p[0] for p in P.PARAMETRES]
        cle = st.selectbox("Paramètre", cles, format_func=lambda k: P.PAR_CLE[k][3])
        c = st.columns(2)
        valeur = c[0].number_input("Nouvelle valeur (un taux en décimal : 0,0448 pour 4,48 %)", 0.0, value=0.0,
                                   format="%.4f")
        depuis = c[1].text_input("En vigueur depuis (ex. 01/01/2027)")
        texte = st.text_input("Texte légal (décret, loi de finances, article…)")
        source = st.text_input("Source consultée (Bulletin officiel n° …, site de la DGI, de la CNSS…)")
        if st.form_submit_button("Enregistrer et appliquer"):
            try:
                P.mettre_a_jour(mem, cle, valeur, depuis or "—", texte, source)
                st.success(f"{P.PAR_CLE[cle][3]} : {P.afficher_valeur(valeur, P.PAR_CLE[cle][4])} appliqué à toutes "
                           "les simulations.")
            except ValueError as e:
                st.error(f"Mise à jour refusée : {e}")
    modifies = [k for k in P.PAR_CLE if P.historique(mem, k)]
    if modifies:
        c = st.columns([3, 1])
        cle = c[0].selectbox("Annuler la dernière mise à jour de", modifies, format_func=lambda k: P.PAR_CLE[k][3])
        if c[1].button("↩️ Annuler", width="stretch"):
            P.annuler(mem, cle)
            st.rerun()


def baremes_historiques(mem):
    """Ajouter un barème d'IR d'une autre période, lu dans un texte officiel, avec sa source (obligatoire)."""
    from .baremes import ajouter_bareme_ir, annees_couvertes
    st.subheader("📏 Barèmes historiques de l'IR")
    st.caption("Années couvertes : " + ", ".join(map(str, annees_couvertes("ir", mem))) + ". Pour une autre période "
               "(années 90, 2000…), recopiez le barème du Bulletin officiel ou de la loi de finances, avec sa référence.")
    with st.form("bareme_ir"):
        c = st.columns(2)
        de = c[0].number_input("De l'année", 1950, 2100, 1996)
        a = c[1].number_input("À l'année", 1950, 2100, 1996)
        loi = st.text_input("Texte de loi (ex. : loi de finances n° …, article …)")
        source = st.text_input("Source consultée (ex. : Bulletin officiel n° … du …)")
        tranches = st.text_area("Tranches : une par ligne « plafond ; taux % ; somme à déduire » (dernière tranche : "
                                "plafond vide)", "30000 ; 0 ; 0\n50000 ; 10 ; 3000\n ; 38 ; 24400")
        if st.form_submit_button("Ajouter ce barème"):
            try:
                lues = []
                for ligne in tranches.splitlines():
                    if ligne.strip():
                        p, t, d = [x.strip().replace(" ", "") for x in ligne.split(";")]
                        lues.append((float(p) if p else None, float(t.replace(",", ".")) / 100, float(d or 0)))
                ajouter_bareme_ir(mem, de, a, loi, source, lues)
                st.success(f"Barème {de}–{a} ajouté avec sa source.")
            except ValueError as e:
                st.error(f"Barème refusé : {e}")
