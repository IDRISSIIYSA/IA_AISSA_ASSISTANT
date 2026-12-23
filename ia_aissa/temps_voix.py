"""
Temps d'arrivée de la voix neuronale, mesuré en ligne : du lancement de la fabrication (après l'affichage de la
réponse) jusqu'au premier son prêt (première phrase, ou toute la réponse d'un bloc). Une voix qui n'arrive pas avant
ATTENTE_MAX_VOIX_S est notée « manquée » : c'est alors la voix du navigateur qui a lu.

Les mesures restent dans la mémoire du serveur (500 au plus) : aucune écriture en base à chaque réponse, pour ne pas
réveiller la base. Elles servent à régler ATTENTE_MAX_VOIX_S d'après les vrais temps (séance du 23/12/2026).
"""

import threading
import time
from collections import deque

from .chrono import aujourdhui_au_maroc

ATTENTE_MAX_VOIX_S = 12           # au-delà, la voix du navigateur lit la réponse (interface.py la reprend)
MESURES = deque(maxlen=500)          # (instant, secondes ou None si manquée, langue)
_VERROU = threading.Lock()


def noter(secondes, langue, instant=None):
    """Une voix prête en `secondes` (None : manquée, la voix du navigateur a lu)."""
    with _VERROU:
        MESURES.append((instant or time.time(), None if secondes is None else round(float(secondes), 2), langue))


def resume_du_jour(maintenant=None, attente_max=None):
    """{nombre, arrivees, manquees, moyenne, pire, mediane, au_dela} des mesures du jour (jour du Maroc), ou None.
    au_dela : voix arrivées mais après plus des 3/4 de attente_max (signe qu'il faudrait l'allonger)."""
    jour = aujourdhui_au_maroc(maintenant)
    with _VERROU:
        du_jour = [(s, l) for t, s, l in MESURES if aujourdhui_au_maroc(t) == jour]
    if not du_jour:
        return None
    temps = sorted(s for s, _ in du_jour if s is not None)
    resume = {"nombre": len(du_jour), "arrivees": len(temps), "manquees": len(du_jour) - len(temps),
              "moyenne": round(sum(temps) / len(temps), 1) if temps else None,
              "mediane": temps[len(temps) // 2] if temps else None, "pire": temps[-1] if temps else None,
              "au_dela": sum(1 for s in temps if attente_max and s > 0.75 * attente_max)}
    return resume


def phrase(resume, attente_max):
    """La ligne de l'administration."""
    if not resume:
        return "Pas encore de voix fabriquée aujourd'hui depuis le démarrage du serveur."
    texte = f"Aujourd'hui : {resume['nombre']} voix demandée(s), {resume['arrivees']} arrivée(s)"
    if resume["arrivees"]:
        texte += (f" — moyenne {resume['moyenne']:.1f} s, médiane {resume['mediane']:.1f} s, pire cas "
                  f"{resume['pire']:.1f} s")
    texte += f" ; {resume['manquees']} manquée(s) (lue(s) par la voix du navigateur après {attente_max} s)."
    if resume["manquees"] > resume["arrivees"] / 4 or resume["au_dela"]:
        texte += f" Beaucoup de voix arrivent tard : envisager d'allonger l'attente (aujourd'hui {attente_max} s)."
    elif resume["arrivees"] >= 10 and resume["pire"] < attente_max / 2:
        texte += f" Toutes arrivent vite : l'attente de {attente_max} s pourrait être raccourcie."
    return texte
