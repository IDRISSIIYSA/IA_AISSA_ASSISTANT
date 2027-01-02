"""Ressources partagées entre les pages : secrets et mémoire durable (avec les cerveaux révisés)."""

import os
from datetime import datetime, timezone

import streamlit as st

from .corrections import brancher
from .memoire import Memoire

AIDE_MEMOIRE = (
    "**Pour qu'IA AISSA se souvienne pour toujours** (5 minutes, gratuit) :\n"
    "1. Créez un compte sur [neon.tech](https://neon.tech), puis un projet (région Europe).\n"
    "2. Cliquez sur **Connect** et copiez l'adresse de connexion (elle commence par `postgresql://`).\n"
    "3. Sur [share.streamlit.io](https://share.streamlit.io) : votre application → **Settings → Secrets**, "
    "ajoutez la ligne `MEMOIRE_URL = \"postgresql://…\"` (l'adresse copiée), puis **Save**."
)


def _secrets_a_plat():
    """Tous les secrets de Streamlit, y compris ceux rangés par erreur dans une section ([general], [secrets]…)."""
    a_plat = {}
    try:
        for cle, valeur in st.secrets.items():
            if hasattr(valeur, "items"):
                for sous_cle, sous_valeur in valeur.items():
                    a_plat.setdefault(str(sous_cle), sous_valeur)
            else:
                a_plat[str(cle)] = valeur
    except Exception:
        pass
    return a_plat


def noms_des_secrets():
    """Les noms (jamais les valeurs) des secrets que l'application voit : pour le diagnostic de l'administrateur."""
    return sorted(_secrets_a_plat())


def secret(nom):
    """Secrets de Streamlit Cloud (même rangés dans une section, majuscules ou non), puis variables d'environnement,
    puis réglages enregistrés par l'administrateur."""
    secrets = _secrets_a_plat()
    trouve = next((v for k, v in secrets.items() if k.strip().upper() == nom.upper()), None)
    valeur = (str(trouve).strip() if trouve not in (None, "") else None) or os.environ.get(nom) or fichier_env().get(nom)
    if valeur or nom in ADRESSES_BASE:
        return valeur
    from .admin import valeur_app
    try:
        return valeur_app(memoire(), nom)
    except Exception:
        return None


ADRESSES_BASE = ("MEMOIRE_URL", "DATABASE_URL")     # DATABASE_URL : le nom donné par Neon (neon deploy, intégrations)
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def fichier_env():
    """Variables de .env.local ou .env à la racine du projet (écrits par « neon deploy »), pour un lancement local.
    Ces fichiers ne sont jamais envoyés sur GitHub (.gitignore)."""
    valeurs = {}
    if os.environ.get("IA_AISSA_TESTS"):               # les tests ne touchent jamais la vraie base
        return valeurs
    for nom in (".env", ".env.local"):                  # .env.local l'emporte
        try:
            with open(os.path.join(RACINE, nom), encoding="utf-8") as f:
                for ligne in f:
                    ligne = ligne.strip()
                    if ligne and not ligne.startswith("#") and "=" in ligne:
                        k, v = ligne.removeprefix("export ").split("=", 1)
                        valeurs[k.strip()] = v.strip().strip('"').strip("'")
        except OSError:
            pass
    return valeurs


def adresse_memoire():
    return next((u for u in (secret(n) for n in ADRESSES_BASE) if u), None)


@st.cache_resource(show_spinner="IA AISSA se connecte à sa mémoire…")
def memoire():
    url = adresse_memoire()
    try:
        m = Memoire(url)
        m.erreur = None
    except Exception as e:                      # adresse erronée ou base injoignable : on ne bloque pas l'application
        m = Memoire(None)
        m.erreur = f"{type(e).__name__} : {str(e).splitlines()[0][:200]}"
        m.panne_depuis = datetime.now(timezone.utc)   # début de la panne, gardé dans la base à son retour
    brancher(m)
    try:                                          # taux mis à jour par l'administrateur : appliqués à tous les calculs
        from .parametres import appliquer
        appliquer(m)
    except Exception:
        pass
    try:                                          # tableaux annuels des coefficients du profit foncier ajoutés par l'admin
        from .coefficients_fonciers import charger as charger_coefficients
        charger_coefficients(m)
    except Exception:
        pass
    try:                                          # mots darija ajoutés par l'administratrice (choix de la voix)
        from .langues import charger_mots_darija
        charger_mots_darija(m)
    except Exception:
        pass
    return m


def etat_memoire(st_):
    """Affiche l'état de la mémoire : durable, en erreur (avec la cause) ou temporaire (avec la marche à suivre)."""
    m = memoire()
    if m.persistante:
        recopie = _RETENTATIVE.get("recopie")
        st_.caption("🟢 Mémoire durable connectée : IA AISSA se souvient de tout, même après un redémarrage."
                    + (f" Après la dernière panne : {recopie[0]} conversation(s) et {recopie[1]} message(s) écrits "
                       "pendant la mémoire temporaire recopiés dans la base." if isinstance(recopie, tuple)
                       and any(recopie) else f" Recopie après la panne : {recopie}." if isinstance(recopie, str)
                       else ""))
    elif m.erreur:
        st_.error(f"🔴 La mémoire durable `MEMOIRE_URL` est configurée mais IA AISSA n'arrive pas à s'y connecter "
                  f"({m.erreur}). Vérifiez l'adresse copiée (mot de passe compris). En attendant, sa mémoire est "
                  f"temporaire ; les visiteurs en sont prévenus et une nouvelle connexion est tentée au plus tous les "
                  f"{RETENTER_BASE_S // 60} min{' (dernier échec : ' + _RETENTATIVE['cause'] + ')' if _RETENTATIVE['cause'] else ''}."
                  f"\n\n{AIDE_MEMOIRE}")
    else:
        st_.warning("⚠️ La mémoire d'IA AISSA est temporaire : visages, conversations et apprentissages sont effacés "
                    f"à chaque redémarrage de l'application.\n\n{AIDE_MEMOIRE}")


LIGNE_MEMOIRE_TEMPORAIRE = ("🟠 Mémoire temporaire : ma mémoire durable est injoignable pour le moment ; tes "
                            "conversations y seront recopiées à son retour, sauf si je redémarre d'ici là.")


def ligne_memoire_visiteur(st_):
    """Base configurée mais injoignable (quota Neon dépassé, panne) : une ligne discrète prévient le visiteur au lieu
    de se taire. Renvoie True si la ligne est affichée."""
    if not getattr(memoire(), "erreur", None):
        return False
    st_.caption(LIGNE_MEMOIRE_TEMPORAIRE)
    return True


RETENTER_BASE_S = 900         # base injoignable : une nouvelle tentative au plus tous les quarts d'heure
_RETENTATIVE = {"quand": None, "fil": None, "cause": None, "recopie": None}


PREFIXE_PANNES = "panne:"
GARDER_PANNES = 50


def noter_panne(durable, debut, fin, cause, recopie=None):
    """Garde une panne de la base dans la base revenue : début, fin, cause, recopie ; les 50 dernières seulement."""
    import json
    debut = debut or fin
    durable.definir_reglage(f"{PREFIXE_PANNES}{debut.strftime('%Y%m%d%H%M%S')}", json.dumps(
        {"debut": debut.isoformat(), "fin": fin.isoformat(), "cause": cause,
         "recopie": list(recopie) if isinstance(recopie, tuple) else recopie}, ensure_ascii=False))
    for cle in sorted(durable.reglages(PREFIXE_PANNES))[:-GARDER_PANNES]:
        durable.supprimer_reglage(cle)


def historique_pannes(memoire_):
    """Les pannes de la base, la plus récente d'abord : [{debut, fin (datetime), duree_min, cause, recopie}]."""
    import json
    pannes = []
    for valeur in memoire_.reglages(PREFIXE_PANNES).values():
        p = json.loads(valeur)
        debut, fin = datetime.fromisoformat(p["debut"]), datetime.fromisoformat(p["fin"])
        pannes.append({**p, "debut": debut, "fin": fin, "duree_min": round((fin - debut).total_seconds() / 60)})
    return sorted(pannes, key=lambda p: p["debut"], reverse=True)


def resume_pannes(pannes, maintenant=None, jours=30):
    """Une phrase : nombre de pannes et durée totale sur les `jours` derniers jours, part due au quota."""
    maintenant = maintenant or datetime.now(timezone.utc)
    recentes = [p for p in pannes if (maintenant - p["fin"]).days < jours]
    if not recentes:
        return f"Aucune panne de la base enregistrée sur les {jours} derniers jours."
    quota = sum(1 for p in recentes if "quota" in (p.get("cause") or "").lower()
                or "exceeded" in (p.get("cause") or "").lower())
    total = sum(p["duree_min"] for p in recentes)
    return (f"{len(recentes)} panne(s) de la base sur les {jours} derniers jours, {total // 60} h {total % 60:02d} min "
            f"en tout" + (f", dont {quota} pour un quota dépassé" if quota else "") + ".")


def retenter_memoire(attendre=False):
    """La mémoire est gardée pour toute la vie du serveur : une base injoignable au démarrage (quota Neon dépassé, panne)
    le restait jusqu'au redémarrage, même revenue. À chaque visite, au plus tous les RETENTER_BASE_S, un fil de fond
    réessaie la connexion ; si la base répond, la mémoire temporaire est abandonnée et la visite suivante retrouve la
    mémoire durable. Renvoie True si une tentative est lancée. Les tests attendent le fil avec attendre=True."""
    import threading
    import time
    m = memoire()
    url = adresse_memoire()
    if not getattr(m, "erreur", None) or not url:
        return False
    fil = _RETENTATIVE["fil"]
    if fil is not None and fil.is_alive():
        return False
    if _RETENTATIVE["quand"] is not None and time.monotonic() - _RETENTATIVE["quand"] < RETENTER_BASE_S:
        return False
    _RETENTATIVE["quand"] = time.monotonic()

    def essayer():
        try:
            durable = Memoire(url)
        except Exception as e:                    # toujours injoignable : on réessaiera plus tard
            _RETENTATIVE["cause"] = f"{type(e).__name__} : {str(e).splitlines()[0][:200]}"
            return
        try:                                      # conversations écrites pendant la panne : recopiées, pas perdues
            recopier = getattr(m, "recopier_conversations", None)
            if recopier is not None:
                _RETENTATIVE["recopie"] = recopier(durable)
        except Exception as e:                    # la recopie échoue : la base revient quand même
            _RETENTATIVE["recopie"] = f"échec : {type(e).__name__}"
        finally:
            durable.moteur.dispose()
        try:
            noter_panne(durable, getattr(m, "panne_depuis", None), datetime.now(timezone.utc), m.erreur,
                        _RETENTATIVE.get("recopie"))
        except Exception:
            pass
        _RETENTATIVE["cause"] = None
        memoire.clear()                           # la prochaine visite se reconnecte à la base durable

    fil = threading.Thread(target=essayer, daemon=True, name="ia-aissa-retenter-memoire")
    _RETENTATIVE["fil"] = fil
    fil.start()
    if attendre:
        fil.join()
    return True


DELAI_TACHES_S = 300      # tâches de fond repoussées après le démarrage : la première page passe d'abord


def serveur_tout_juste_demarre():
    """Vrai pendant les DELAI_TACHES_S premières secondes du serveur : au démarrage (réveil, nouvelle version), la page,
    le préchauffage et les tâches de fond se disputaient le processeur et la mémoire du petit serveur gratuit (site en
    erreur 502 plusieurs fois). Les tâches de fond attendent la première visite qui suit ce délai."""
    from .chrono import age_du_processus
    age = age_du_processus()
    return age is not None and age < DELAI_TACHES_S


def broutage_autonome():
    """Démarre le broutage autonome d'IA AISSA (un travailleur par serveur), avec le grand moteur si une clé API de
    l'application existe, sinon seule (rumination locale) ; appelé régulièrement, il ne démarre qu'une fois.
    Secrets facultatifs : BROUTAGE_AUTONOME = "non" pour l'arrêter, BROUTAGE_PAR_JOUR = 6 (repas par jour)."""
    from .assistant import MOTEURS, client_moteur
    from .broutage import ETAT, demarrer
    if str(secret("BROUTAGE_AUTONOME") or "oui").lower() in ("non", "false", "0") or os.environ.get("IA_AISSA_TESTS"):
        return ETAT
    if serveur_tout_juste_demarre():
        return ETAT
    moteur = next((m for m, c in MOTEURS.items() if secret(c["secret"]) and not c.get("local")), None)
    par_jour = int(secret("BROUTAGE_PAR_JOUR") or 6)
    if moteur is None:                  # sans clé : elle broute, rumine et s'exerce seule (aucun coût d'appel)
        return demarrer(memoire(), None, lambda: None, int(secret("BROUTAGE_PAR_JOUR") or 24))
    cle = secret(MOTEURS[moteur]["secret"])
    return demarrer(memoire(), MOTEURS[moteur], lambda: client_moteur(moteur, cle), par_jour)


_SAUVEGARDE_EN_COURS = {"fil": None}


def sauvegarde_auto():
    """À chaque visite : si les secrets du stockage objet sont fournis et que la dernière sauvegarde automatique a plus
    de 7 jours, elle est faite en arrière-plan (export, restauration de test, envoi). Jamais au démarrage du serveur."""
    import threading
    if os.environ.get("IA_AISSA_TESTS") or serveur_tout_juste_demarre():
        return False
    fil = _SAUVEGARDE_EN_COURS["fil"]
    if fil is not None and fil.is_alive():
        return False
    from .sauvegarde import PERIODE_AUTO_JOURS, config_s3, derniere_auto, sauvegarde_hebdomadaire
    config = config_s3(secret)
    if config is None:
        return False
    mem = memoire()
    d = derniere_auto(mem)
    if d and d.get("statut") == "envoyée":
        from datetime import datetime, timezone
        if (datetime.now(timezone.utc) - datetime.fromisoformat(d["date"])).days < PERIODE_AUTO_JOURS:
            return False

    def travailler():
        from .sauvegarde import elaguer_stockage, tester_depuis_le_stockage
        for etape in (sauvegarde_hebdomadaire, elaguer_stockage, tester_depuis_le_stockage):
            try:                        # envoi, puis 8 sauvegardes gardées, puis relecture mensuelle du stockage
                etape(mem, config)
            except Exception:
                pass
    _SAUVEGARDE_EN_COURS["fil"] = threading.Thread(target=travailler, daemon=True, name="sauvegarde-auto")
    _SAUVEGARDE_EN_COURS["fil"].start()
    return True


def memoire_du_serveur():
    """À chaque visite : un point par heure de la courbe de mémoire du processus (tableau de bord). Jamais bloquant."""
    from .sauvegarde import noter_bibliotheque, noter_memoire
    try:
        point = noter_memoire(memoire())
    except Exception:
        point = None
    if point:                                  # une fois par heure : la mémoire monte-t-elle ? libérer d'abord le cache
        try:
            from .sauvegarde import liberer_si_alerte
            liberer_si_alerte(memoire())
        except Exception:
            pass
    try:
        noter_bibliotheque(memoire())          # un point par jour : passages et mémoire de l'index
    except Exception:
        pass
    return point


def resume_du_soir():
    """À chaque visite : le soir, le résumé des temps d'ouverture de la journée est gardé en base (une fois par jour).
    Une erreur de base ne gêne jamais la page."""
    from .chrono import garder_resume_du_soir
    try:
        return garder_resume_du_soir(memoire())
    except Exception:
        return None


def demarrage_garde():
    """À chaque visite : le démarrage à froid de ce serveur est gardé en base (une fois, après le pré-chauffage), pour
    suivre son évolution dans l'administration. Une erreur de base ne gêne jamais la page."""
    from .assistant import MODULES_PRECHAUFFES, PRECHAUFFAGE
    from .chrono import garder_demarrage
    try:
        return garder_demarrage(memoire(), PRECHAUFFAGE, MODULES_PRECHAUFFES)
    except Exception:
        return None


def repas_du_jour():
    """À chaque visite : si IA AISSA n'a pas encore mangé aujourd'hui, elle lit en arrière-plan l'article de Wikipédia
    qui répond à une de ses lacunes (au plus un appel au grand moteur par jour). Secret facultatif :
    REPAS_DU_JOUR = "non" pour l'arrêter."""
    if os.environ.get("IA_AISSA_TESTS") or str(secret("REPAS_DU_JOUR") or "oui").lower() in ("non", "false", "0"):
        return False
    if serveur_tout_juste_demarre():
        return False
    from .assistant import MOTEURS, client_moteur
    from .nourrir import nourrir_en_arriere_plan
    moteur = next((m for m, c in MOTEURS.items() if secret(c["secret"]) and not c.get("local")), None)
    if moteur is None:
        return nourrir_en_arriere_plan(memoire())
    cle = secret(MOTEURS[moteur]["secret"])
    return nourrir_en_arriere_plan(memoire(), MOTEURS[moteur], lambda: client_moteur(moteur, cle))
