"""
Le temps d'ouverture de chaque page, mesuré à chaque affichage (objectif : moins de 3 secondes).

Deux mesures distinctes :
- l'affichage d'une page : du début à la fin du script Streamlit pour cette page (ce que vit chaque visiteur) ;
- le démarrage à froid du serveur : de la naissance du processus à la fin du premier affichage (imports de PyTorch,
  pandas…, payé une seule fois quand Streamlit Cloud réveille l'application).

Les affichages qui préparent une réponse au visiteur (message envoyé) sont comptés à part (« — réponse ») : leur durée
est celle de la réflexion d'IA AISSA, pas celle de l'ouverture de la page.

Alerte : quand le 95e centile des ouvertures d'une page dépasse 3 s sur les dernières 24 heures (au moins 5 mesures).
Les mesures restent en mémoire du serveur (horodatées, au plus 2 000 par page) : rien n'est écrit en base à chaque
affichage.
"""

import importlib.abc
import importlib.machinery
import os
import re
import statistics
import sys
import threading
import time
from collections import deque

OBJECTIF_S = 3.0
OBJECTIF_REPONSE_S = 15.0       # une réponse (réflexion, calcul, lecture) : 95e centile sous 15 s


def objectif(page):
    return OBJECTIF_REPONSE_S if page.endswith(SUFFIXE_REPONSE) else OBJECTIF_S
GARDER = 2_000                  # par page : de quoi couvrir une journée chargée
FENETRE_ALERTE_S = 86_400       # une journée
MIN_MESURES_ALERTE = 5          # pas d'alerte sur une seule ouverture lente
SUFFIXE_REPONSE = " — réponse"
_MESURES = {}
_DEMARRAGE = {}
_PARTS = {}                     # page — réponse → (quand, durée totale, part du grand moteur) par réponse
_COURANT = threading.local()    # le chronomètre de l'affichage en cours (un fil par session Streamlit)


def age_du_processus():
    """Secondes depuis la naissance du processus, lues dans /proc (Linux) ; None ailleurs."""
    try:
        with open("/proc/self/stat") as f:
            debut_ticks = int(f.read().rsplit(")", 1)[1].split()[19])
        with open("/proc/uptime") as f:
            uptime = float(f.read().split()[0])
        return max(0.0, uptime - debut_ticks / os.sysconf("SC_CLK_TCK"))
    except (OSError, ValueError, IndexError):
        return None


def enregistrer(page, duree, quand=None):
    _MESURES.setdefault(page, deque(maxlen=GARDER)).append((quand or time.time(), float(duree)))
    if "secondes" not in _DEMARRAGE:                 # premier affichage depuis le démarrage du serveur
        age = age_du_processus()
        _DEMARRAGE.update(secondes=age, page=page)


class Chrono:
    """with Chrono("IA AISSA"): … — mesure l'affichage de la page, même si elle s'interrompt (rerun, switch_page)."""

    def __init__(self, page):
        self.page = page

    def __enter__(self):
        self.debut = time.perf_counter()
        self.reponse = False
        self.moteur = 0.0               # secondes passées à attendre le grand moteur (appels réseau)
        _COURANT.chrono = self
        return self

    def __exit__(self, *exc):
        _COURANT.chrono = None
        duree = time.perf_counter() - self.debut
        enregistrer(self.page + (SUFFIXE_REPONSE if self.reponse else ""), duree)
        if self.reponse:
            _PARTS.setdefault(self.page + SUFFIXE_REPONSE, deque(maxlen=GARDER)).append(
                (time.time(), duree, min(self.moteur, duree)))
        return False


def marquer_reponse():
    """Cet affichage prépare une réponse à un message : il est compté à part (pas dans l'ouverture de la page)."""
    chrono = getattr(_COURANT, "chrono", None)
    if chrono is not None:
        chrono.reponse = True


class appel_moteur:
    """with appel_moteur(): client.….create(…) — le temps d'attente du grand moteur s'ajoute à la réponse en cours,
    pour séparer ce qui vient du réseau de ce qui vient de la pensée propre (cerveaux, lecture, calculs)."""

    def __enter__(self):
        self.debut = time.perf_counter()
        return self

    def __exit__(self, *exc):
        chrono = getattr(_COURANT, "chrono", None)
        if chrono is not None:
            chrono.moteur += time.perf_counter() - self.debut
        return False


def parts(page, maintenant=None, fenetre_s=FENETRE_ALERTE_S):
    """Réponses de la page sur la fenêtre : 95e centile du grand moteur et de la pensée propre, et part du moteur
    dans le temps total. None sans réponse mesurée."""
    maintenant = maintenant or time.time()
    d = [(t, m) for quand, t, m in _PARTS.get(page, ()) if maintenant - quand <= fenetre_s]
    if not d:
        return None
    total = sum(t for t, _ in d)
    return {"n": len(d), "moteur_p95": round(centile_95([m for _, m in d]), 2),
            "propre_p95": round(centile_95([t - m for t, m in d]), 2),
            "part_moteur": round(sum(m for _, m in d) / total, 3) if total else 0.0}


def coupable(p):
    """Qui ralentit : le grand moteur s'il prend plus de la moitié du temps des réponses, sinon la pensée propre."""
    return "le grand moteur (appel réseau)" if p["part_moteur"] > 0.5 else "la pensée propre (cerveaux, lecture, calculs)"


def centile_95(valeurs):
    v = sorted(valeurs)
    return v[min(len(v) - 1, int(round(0.95 * (len(v) - 1))))]


def demarrage_a_froid():
    return _DEMARRAGE.get("secondes")


def tableau():
    """Par page : nombre d'affichages, médiane, 95e centile, maximum, et respect de l'objectif."""
    lignes = []
    for page, d in sorted(_MESURES.items()):
        v = sorted(duree for _, duree in d)
        p95 = centile_95(v)
        lignes.append({"Page": page, "Affichages mesurés": len(v), "Médiane (s)": round(statistics.median(v), 2),
                       "95e centile (s)": round(p95, 2), "Maximum (s)": round(v[-1], 2),
                       "Objectif": f"{'✅' if p95 < objectif(page) else '⚠️'} < {objectif(page):.0f} s",
                       **({"Grand moteur p95 (s)": p["moteur_p95"], "Pensée propre p95 (s)": p["propre_p95"],
                           "Part du grand moteur": f"{p['part_moteur'] * 100:.0f} %"}
                          if (p := parts(page, fenetre_s=float("inf"))) else {})})
    import pandas as pd                               # au premier tableau seulement : pas au démarrage
    return pd.DataFrame(lignes)


# ==========================================
# Temps d'import des gros modules (mesuré au premier import, dans le processus du serveur)
# ==========================================
SURVEILLES = ("pandas", "numpy", "pyarrow", "sqlalchemy", "streamlit", "plotly", "openpyxl", "faster_whisper", "torch",
              "cv2", "openai", "anthropic", "pypdf", "fpdf", "reportlab", "edge_tts", "gtts")
SEUIL_IMPORT_S = 0.3            # au-delà, le module doit être importé à la demande (paresseux)
_IMPORTS = {}                   # module → (secondes, horodatage)
_local = threading.local()


class _Chronometre(importlib.abc.MetaPathFinder):
    """Chronomètre l'exécution des modules surveillés (sous-modules compris : temps cumulé)."""

    def find_spec(self, nom, chemin, cible=None):
        if nom not in SURVEILLES or nom in _IMPORTS or getattr(_local, "actif", False):
            return None
        _local.actif = True
        try:
            spec = importlib.machinery.PathFinder.find_spec(nom, chemin, cible)
        finally:
            _local.actif = False
        if spec is None or spec.loader is None or not hasattr(spec.loader, "exec_module"):
            return None
        executer = spec.loader.exec_module

        def exec_module(module):
            debut = time.perf_counter()
            try:
                executer(module)
            finally:
                _IMPORTS[nom] = (time.perf_counter() - debut, time.time())
        spec.loader.exec_module = exec_module
        return spec


def surveiller_imports():
    """Installe le chronomètre (une seule fois) ; à appeler avant les imports à mesurer."""
    if not any(isinstance(f, _Chronometre) for f in sys.meta_path):
        sys.meta_path.insert(0, _Chronometre())


def temps_imports():
    """[{module, état, secondes}] : mesuré au premier import, « déjà chargé » s'il l'était avant le chronomètre,
    « pas encore chargé » s'il attend son premier usage (paresseux)."""
    lignes = []
    for nom in SURVEILLES:
        if nom in _IMPORTS:
            s = _IMPORTS[nom][0]
            lignes.append({"Module": nom, "Import (s)": round(s, 2),
                           "État": "⚠️ lent (> 0,3 s)" if s > SEUIL_IMPORT_S else "✅ rapide"})
        elif nom in sys.modules:
            lignes.append({"Module": nom, "Import (s)": None, "État": "chargé avant la mesure (Streamlit)"})
        else:
            lignes.append({"Module": nom, "Import (s)": None, "État": "💤 pas encore chargé (à la demande)"})
    return sorted(lignes, key=lambda l: -(l["Import (s)"] or 0))


# ==========================================
# Résumé du soir, gardé en base : la tendance d'un redémarrage du serveur à l'autre
# ==========================================
CLE_RESUMES = "chrono:resumes"
HEURE_DU_SOIR = 20               # heure du Maroc à partir de laquelle la journée est résumée
GARDER_JOURS = 90


# Heure légale du Maroc : GMT+1 (décret 2.18.855 de 2018, retour à GMT pendant le Ramadan) jusqu'au 20/09/2026 à 2 h,
# puis GMT (décret 2.26.530, Bulletin officiel du 29/06/2026 ; vérifié le 25/11/2026 dans Médias24, Hespress, Le Brief).
# La base des fuseaux du serveur peut ignorer ce changement (versions antérieures à 2026e) : elle est alors corrigée.
RETOUR_GMT = 1_789_866_000       # 20/09/2026 à 2 h du matin (GMT+1), soit 01:00 UTC


def heure_du_maroc(maintenant=None):
    import datetime
    instant = maintenant or time.time()
    try:
        from zoneinfo import ZoneInfo
        local = datetime.datetime.fromtimestamp(instant, ZoneInfo("Africa/Casablanca"))
    except Exception:                                   # sans base des fuseaux
        local = None
    if instant >= RETOUR_GMT:
        if local is None or local.utcoffset() != datetime.timedelta(0):   # base trop ancienne : GMT, sans exception
            local = datetime.datetime.fromtimestamp(instant, datetime.timezone.utc)
    elif local is None:
        local = datetime.datetime.fromtimestamp(instant, datetime.timezone(datetime.timedelta(hours=1)))
    return local


def aujourdhui_au_maroc(maintenant=None):
    """La date du jour au Maroc (le serveur tourne en UTC : vers minuit, date.today() peut se tromper d'un jour)."""
    return heure_du_maroc(maintenant).date()


def nom_du_fuseau(local):
    """« GMT » ou « GMT+1 » selon le décalage réellement appliqué."""
    heures = int(local.utcoffset().total_seconds() // 3600)
    return "GMT" if heures == 0 else f"GMT{heures:+d}"


JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre",
        "décembre")
QUESTION_HEURE = re.compile(r"(quelle heure|l'heure (qu'il est|actuelle|au maroc|exacte)|il est quelle heure|"
                            r"\bheure est[- ]il\b|ch(h|ch)?al (f|fi) ssa3a|chhal ssa3a|ach (hiya|hia) ssa3a|"
                            r"(quel jour|quelle date) (sommes[- ]nous|on est|est[- ]on|aujourd'hui))", re.I)


def reponse_heure(texte, maintenant=None):
    """« Quelle heure est-il ? » : l'heure légale du Maroc, avec son fuseau. None si ce n'est pas la question."""
    if not QUESTION_HEURE.search(texte or "") or re.search(r"\d|\bà quelle heure\b", texte, re.I):   # « à quelle heure ferme… » : autre chose
        return None
    local = heure_du_maroc(maintenant)
    date = f"{JOURS[local.weekday()]} {local.day}{'er' if local.day == 1 else ''} {MOIS[local.month - 1]} {local.year}"
    return f"Il est **{local:%H:%M}**, heure du Maroc ({nom_du_fuseau(local)}) — nous sommes le {date}."


_MOIS_RE = "|".join(MOIS + ("fevrier", "aout", "decembre"))
_DATE_RE = (r"(?P<j>1er|\d{1,2})(?:\s+(?P<m>" + _MOIS_RE + r")|/(?P<mn>\d{1,2}))(?:\s+|/)?(?P<a>\d{4})?")
QUESTION_DATE = re.compile(r"(quel jour|quel jour de la semaine|c'est quel jour|tombe quel jour|combien de jours|"
                           r"ch(h|ch)?al (dyal|men) (l')?yam|ach (men )?nhar)", re.I)


def lire_date(texte, aujourdhui):
    """La première date du texte (« 31 décembre », « 1er mai 2027 », « 25/03 », « 25/03/2028 ») ; sans année, la
    prochaine à venir (aujourd'hui compris). Renvoie (date, année donnée ?) ou None."""
    import datetime
    m = re.search(_DATE_RE, texte or "", re.I)
    if not m:
        return None
    jour = 1 if m["j"].lower() == "1er" else int(m["j"])
    if m["m"]:
        nom = m["m"].lower().replace("fevrier", "février").replace("aout", "août").replace("decembre", "décembre")
        mois = MOIS.index(nom) + 1
    else:
        mois = int(m["mn"])
    try:
        if m["a"]:
            return datetime.date(int(m["a"]), mois, jour), True
        d = datetime.date(aujourdhui.year, mois, jour)
        return (d if d >= aujourdhui else datetime.date(aujourdhui.year + 1, mois, jour)), False
    except ValueError:                              # 30 février, 29 février d'une année non bissextile…
        return None


def nom_de_date(d):
    return f"{JOURS[d.weekday()]} {d.day}{'er' if d.day == 1 else ''} {MOIS[d.month - 1]} {d.year}"


def reponse_date(texte, maintenant=None):
    """Séance du 02/01/2027 : « quel jour tombe le 31 décembre ? », « dans combien de jours est le 1er mai ? » — le
    jour de la semaine et l'écart, comptés depuis la date du Maroc. None si ce n'est pas la question."""
    if not QUESTION_DATE.search(texte or ""):
        return None
    aujourdhui = aujourdhui_au_maroc(maintenant)
    lu = lire_date(texte, aujourdhui)
    if lu is None:
        return None
    d, _ = lu
    ecart = (d - aujourdhui).days
    quand = ("c'est **aujourd'hui**" if ecart == 0 else "c'est **demain**" if ecart == 1 else
             f"dans **{ecart} jours**" if ecart > 0 else f"il y a **{-ecart} jours**")
    verbe = "tombe" if ecart >= 0 else "tombait"
    return (f"Le {d.day}{'er' if d.day == 1 else ''} {MOIS[d.month - 1]} {d.year} {verbe} un **{JOURS[d.weekday()]}** "
            f"— {quand} (nous sommes le {nom_de_date(aujourdhui)}, heure du Maroc).")


def ligne_heure(maintenant=None):
    """Séance du 02/01/2027 : la petite ligne de la barre latérale — l'heure légale du Maroc, son fuseau et la date,
    pour que les visiteurs de l'étranger sachent à quelle heure tombent les échéances."""
    local = heure_du_maroc(maintenant)
    return f"🕐 Au Maroc : **{local:%H:%M}** ({nom_du_fuseau(local)}) · {nom_de_date(local.date())}"


def resume(maintenant=None, fenetre_s=FENETRE_ALERTE_S):
    """Par page (réponses comprises, à part) : nombre d'affichages, médiane, 95e centile et maximum sur la fenêtre."""
    maintenant = maintenant or time.time()
    pages = {}
    for page, d in sorted(_MESURES.items()):
        v = sorted(duree for quand, duree in d if maintenant - quand <= fenetre_s)
        if v:
            pages[page] = {"n": len(v), "mediane": round(statistics.median(v), 2), "p95": round(centile_95(v), 2),
                           "max": round(v[-1], 2)}
    return pages


def resumes(memoire):
    import json
    brut = memoire.reglage(CLE_RESUMES) if memoire is not None else None
    return json.loads(brut) if brut else {}


def garder_resume_du_soir(memoire, maintenant=None):
    """À chaque visite : après HEURE_DU_SOIR (heure du Maroc), garde une fois par jour le résumé des dernières 24 h,
    avec l'âge du serveur et son démarrage à froid. Renvoie la date gardée, ou None (déjà fait, trop tôt, rien mesuré)."""
    import json
    local = heure_du_maroc(maintenant)
    if local.hour < HEURE_DU_SOIR:
        return None
    jour = local.date().isoformat()
    tous = resumes(memoire)
    if jour in tous:
        return None
    pages = resume(maintenant)
    if not pages:
        return None
    for page, m in pages.items():          # séance du 02/01/2027 : part du grand moteur et pensée propre des réponses
        p = parts(page, maintenant)
        if p:
            m.update(moteur_p95=p["moteur_p95"], propre_p95=p["propre_p95"], part_moteur=p["part_moteur"])
    age = age_du_processus()
    tous[jour] = {"pages": pages, "serveur_age_h": round(age / 3600, 1) if age else None,
                  "demarrage_a_froid_s": round(_DEMARRAGE["secondes"], 1) if _DEMARRAGE.get("secondes") else None}
    for vieux in sorted(tous)[:-GARDER_JOURS]:
        del tous[vieux]
    memoire.definir_reglage(CLE_RESUMES, json.dumps(tous, ensure_ascii=False))
    return jour


CLE_DEMARRAGES = "chrono:demarrages"
GARDER_DEMARRAGES = 60            # les 60 derniers démarrages à froid (environ deux mois de réveils)
ATTENTE_PRECHAUFFAGE_S = 120      # au-delà, le démarrage est gardé même si le pré-chauffage n'a pas fini


def demarrages(memoire):
    """Les démarrages à froid gardés, du plus ancien au plus récent : [{"quand", "secondes", "page", "prechauffage"}]."""
    import json
    brut = memoire.reglage(CLE_DEMARRAGES) if memoire is not None else None
    return json.loads(brut) if brut else []


def garder_demarrage(memoire, prechauffage, modules_attendus=(), maintenant=None):
    """Séance du 02/01/2027 : à chaque visite, garde UNE fois par processus le démarrage à froid mesuré (date du Maroc,
    secondes, première page, pré-chauffage module par module), dès que le pré-chauffage a fini (ou après
    ATTENTE_PRECHAUFFAGE_S). Renvoie l'entrée gardée, ou None (déjà gardé, rien mesuré, pré-chauffage en cours)."""
    import json
    if _DEMARRAGE.get("garde") or not _DEMARRAGE.get("secondes"):
        return None
    maintenant = maintenant or time.time()
    _DEMARRAGE.setdefault("premier_affichage", maintenant)
    fini = all(m in prechauffage for m in modules_attendus)
    if not fini and maintenant - _DEMARRAGE["premier_affichage"] < ATTENTE_PRECHAUFFAGE_S:
        return None
    entree = {"quand": heure_du_maroc(maintenant).strftime("%Y-%m-%d %H:%M"),
              "secondes": round(_DEMARRAGE["secondes"], 1), "page": _DEMARRAGE.get("page"),
              "prechauffage": {m: prechauffage.get(m) for m in modules_attendus}}
    _DEMARRAGE["garde"] = True                    # même si l'écriture échoue : pas de nouvelle tentative à chaque page
    tous = (demarrages(memoire) + [entree])[-GARDER_DEMARRAGES:]
    memoire.definir_reglage(CLE_DEMARRAGES, json.dumps(tous, ensure_ascii=False))
    return entree


def tableau_demarrages(memoire):
    """Les démarrages gardés pour l'administration (les plus récents d'abord), avec le total du pré-chauffage."""
    lignes = []
    for d in reversed(demarrages(memoire)):
        chauffe = d.get("prechauffage") or {}
        duree = sum(v for v in chauffe.values() if v is not None)
        lignes.append({"Quand (heure du Maroc)": d["quand"], "Démarrage à froid (s)": d["secondes"],
                       "Première page": d.get("page") or "", "Pré-chauffage (s)": round(duree, 1) if chauffe else None,
                       "Échecs du pré-chauffage": ", ".join(m for m, v in chauffe.items() if v is None)})
    return lignes


def tendance(memoire, jours=14):
    """Les résumés gardés, une ligne par jour et par page (les plus récents d'abord), pour l'administration."""
    lignes = []
    for jour, r in sorted(resumes(memoire).items(), reverse=True)[:jours]:
        for page, m in r["pages"].items():
            lignes.append({"Jour": jour, "Page": page, "Affichages": m["n"], "Médiane (s)": m["mediane"],
                           "95e centile (s)": m["p95"], "Maximum (s)": m["max"],
                           "Grand moteur p95 (s)": m.get("moteur_p95"), "Pensée propre p95 (s)": m.get("propre_p95"),
                           "Part du grand moteur (%)": round(m["part_moteur"] * 100) if "part_moteur" in m else None,
                           "Serveur démarré depuis (h)": r.get("serveur_age_h"),
                           "Démarrage à froid (s)": r.get("demarrage_a_froid_s")})
    return lignes


def alertes(maintenant=None):
    """Pages dont le 95e centile dépasse son objectif sur les dernières 24 heures : ouverture (< 3 s) et, à part,
    réponses aux messages (< 15 s)."""
    maintenant = maintenant or time.time()
    messages = []
    for page, d in sorted(_MESURES.items()):
        jour = [duree for quand, duree in d if maintenant - quand <= FENETRE_ALERTE_S]
        if len(jour) < MIN_MESURES_ALERTE or (p95 := centile_95(jour)) <= objectif(page):
            continue
        if page.endswith(SUFFIXE_REPONSE):
            p = parts(page, maintenant)
            detail = (f" Grand moteur : {p['moteur_p95']:.1f} s, pensée propre : {p['propre_p95']:.1f} s (95e "
                      f"centiles) ; le grand moteur prend {p['part_moteur'] * 100:.0f} % du temps : c'est {coupable(p)} qui "
                      "ralentit." if p else "")
            messages.append(f"🐌 Réponses de « {page[:-len(SUFFIXE_REPONSE)]} » : 95e centile de {p95:.1f} s sur les "
                            f"dernières 24 heures ({len(jour)} réponses, objectif < {OBJECTIF_REPONSE_S:.0f} s).{detail} "
                            "Pistes : grand moteur lent ou en panne (dernier appel ci-dessous), cerveaux chargés au "
                            "premier usage, index de lecture reconstruit, analyse d'un gros fichier.")
        else:
            messages.append(f"🐢 « {page} » : 95e centile d'ouverture de {p95:.1f} s sur les dernières 24 heures "
                            f"({len(jour)} ouvertures, objectif < {OBJECTIF_S:.0f} s). Pistes : serveur réveillé "
                            "récemment, tâches de fond (broutage, révisions), mémoire du serveur.")
    return messages


def reinitialiser():
    _MESURES.clear()
    _DEMARRAGE.clear()
    _PARTS.clear()
