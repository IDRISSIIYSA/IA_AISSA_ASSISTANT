"""
La mémoire de lecture d'IA AISSA : ce qu'elle lit, elle le garde mot pour mot, et elle sait le retrouver.

- Découper : chaque livre ou document lu est rangé en passages d'environ 900 caractères (coupés entre deux phrases),
  dans la base de données (durable avec MEMOIRE_URL).
- Retrouver : pour une question, un index BM25 (le classement des moteurs de recherche) sur les mots et les
  morceaux de mots désigne les passages les plus proches ; elle en extrait les phrases qui répondent, et cite le
  document. Plusieurs documents (ex. CGI 2021 et CGI 2026) : un passage par document, pour comparer.
- S'examiner : un examen de lecture tire des phrases de ses lectures, en cache un mot-clé, et vérifie qu'elle
  retrouve le bon passage et le mot caché. Le score est gardé : on suit ce qu'elle a vraiment retenu.
"""

import collections
from array import array
import json
import math
import random
import re
import threading
import time

from .ecole import mots

TAILLE_PASSAGE = 900
VIDES = set("""le la les de des du un une et en au aux pour par sur dans avec sans sont est été être ce cette ces son sa
ses leur leurs qui que quoi dont plus moins ainsi comme mais il ils elle elles nous vous on se ne pas ou où entre tout
tous toute toutes peut doit être été article articles alinéa the of and to in is are for with quel quelle quels quelles
comment combien pourquoi quand evolution historique entre depuis jusqu dis moi explique""".split())
SYNONYMES = {"tva": "taxe valeur ajoutee", "is": "impot societes", "ir": "impot revenu", "cnss": "securite sociale",
             "cgi": "code general impots", "sarl": "societe responsabilite limitee"}
COMMUN = ("IA AISSA", "Bibliothèque")      # savoir commun : lu seule sur le web, ou déposé par l'administrateur


def decouper(texte, taille=TAILLE_PASSAGE):
    """Passages d'environ `taille` caractères, coupés entre deux phrases (ou deux articles de loi)."""
    texte = " ".join(texte.split())
    phrases = re.split(r"(?<=[.;:!?])\s+(?=[A-ZÀ-ÖØ-Þ0-9«(])|(?=\bArticle\s+\d)", texte)
    passages, courant = [], ""
    for p in phrases:
        if courant and len(courant) + len(p) > taille:
            passages.append(courant.strip())
            courant = ""
        courant += " " + p
    if courant.strip():
        passages.append(courant.strip())
    return [p for p in passages if len(p) > 40]


def jetons(texte):
    m = []
    for x in mots(texte):
        m += mots(SYNONYMES[x]) if x in SYNONYMES else [x]
    m = [x for x in m if x not in VIDES and (len(x) > 2 or x.isdigit())]
    return m + [f"<{x[:5]}" for x in m if len(x) > 6]          # racines : « exonérée » ~ « exonération »


class Index:
    """BM25 sur les passages : [(id, utilisateur, source, numero, texte)].
    Index inversé compact (mot → tableaux de numéros de passage et de fréquences) : environ 10 fois moins de mémoire
    qu'un compteur de mots par passage, ce qui compte quand sa bibliothèque grandit chaque jour (le serveur en ligne
    a peu de mémoire). Les scores sont calculés d'un bloc avec numpy ; les mots retrouvés ne sont recomptés que pour
    les meilleurs passages."""

    def __init__(self, lignes, k1=1.4, b=0.75, lecteur=None):
        """lecteur(ids) → {id: texte} : les textes ne restent pas en mémoire, ils sont relus dans la base pour les
        seuls meilleurs résultats d'une recherche (environ un tiers de mémoire en moins). Sans lecteur (tests,
        petites listes), les textes sont gardés."""
        import numpy as np
        self.k1, self.b = k1, b
        self.champs = ("id", "utilisateur", "source", "numero")
        self.meta, self._textes, self.lecteur = [], [], lecteur
        self._noms = {}                                    # une seule copie de chaque source et de chaque utilisateur
        self.postings, self.longueurs = {}, np.zeros(0, np.float32)
        self.morts = set()                                 # positions des passages supprimés depuis la construction
        self._morts = np.zeros(0, np.int64)
        self.dernier_id = 0
        self.ajouter(lignes)

    def ajouter(self, lignes):
        """Ajoute des passages sans relire les anciens : seuls les mots des nouveaux passages sont comptés, leurs
        tableaux mis bout à bout avec les anciens. Renvoie le nombre de passages ajoutés."""
        import numpy as np
        import time as _time
        debut = len(self.meta)
        postings = collections.defaultdict(lambda: (array("I"), array("H")))
        longueurs = array("I")
        noms = self._noms
        for i, l in enumerate(lignes, start=debut):        # lignes : une liste ou un flux (lu une seule fois)
            texte = l["texte"]
            self.meta.append((l["id"], noms.setdefault(l["utilisateur"], l["utilisateur"]),
                              noms.setdefault(l["source"], l["source"]), l["numero"]))
            if self.lecteur is None:
                self._textes.append(texte)
            if i % 500 == 499:
                _time.sleep(0)                             # laisse respirer la page pendant une longue construction
            compte = collections.Counter(jetons(texte))
            longueurs.append(sum(compte.values()))
            for t, f in compte.items():
                ids, tfs = postings[t]
                ids.append(i)
                tfs.append(min(f, 65535))
        ajoutes = len(self.meta) - debut
        if ajoutes:
            self.dernier_id = max(self.dernier_id, max(m[0] for m in self.meta[debut:]))
            anciens = self.postings
            nouveaux = dict(anciens)                       # les recherches en cours gardent l'ancien dictionnaire
            for t, (ids, tfs) in postings.items():
                ids, tfs = np.frombuffer(ids, dtype=np.uint32), np.frombuffer(tfs, dtype=np.uint16)
                if t in anciens:
                    ids, tfs = np.concatenate([anciens[t][0], ids]), np.concatenate([anciens[t][1], tfs])
                nouveaux[t] = (ids, tfs)
            self.postings = nouveaux
            self.longueurs = np.concatenate([self.longueurs,
                                             np.frombuffer(longueurs, dtype=np.uint32).astype(np.float32)])
        if ajoutes or debut == 0:
            self._recalculer()
        return ajoutes

    def retirer(self, ids):
        """Les passages supprimés de la base (document relu) ne sortent plus dans les résultats. Renvoie le nombre."""
        import numpy as np
        ids = set(ids)
        if not ids:
            return 0
        positions = {i for i, m in enumerate(self.meta) if m[0] in ids} - self.morts
        self.morts |= positions
        self._morts = np.fromiter(sorted(self.morts), dtype=np.int64)
        return len(positions)

    def _recalculer(self):
        n = len(self.meta)
        self.moyenne = float(self.longueurs.mean()) if n else 0.0
        self.idf = {t: math.log(1 + (n - len(ids) + .5) / (len(ids) + .5)) for t, (ids, _) in self.postings.items()}

    def __len__(self):
        return len(self.meta) - len(self.morts)

    def memoire_mo(self):
        """Mémoire occupée par l'index, estimée sans tout parcourir : tableaux numpy exacts, plus un coût moyen par
        mot (clé, entrées des dictionnaires postings et idf) et par passage (tuple de métadonnées, textes gardés)."""
        tableaux = self.longueurs.nbytes + sum(ids.nbytes + tfs.nbytes for ids, tfs in self.postings.values())
        mots = len(self.postings) * 1200                   # mesuré (tracemalloc) : objets numpy, array, dicts
        passages = len(self.meta) * 90 + sum(len(t) for t in self._textes)
        return (tableaux + mots + passages) / 2**20

    def sauver(self, chemin, cle=""):
        """Enregistre l'index dans un fichier numpy compressé (écriture dans un fichier voisin puis renommage : un
        serveur arrêté en pleine écriture ne laisse pas de fichier à moitié écrit). Les textes n'y sont pas."""
        import numpy as np
        import os
        noms = sorted({m[1] for m in self.meta} | {m[2] for m in self.meta})
        rang = {n: i for i, n in enumerate(noms)}
        mots = list(self.postings)
        tailles = np.fromiter((len(self.postings[t][0]) for t in mots), dtype=np.int64, count=len(mots))
        vide_i, vide_f = np.zeros(0, np.uint32), np.zeros(0, np.uint16)
        provisoire = f"{chemin}.{os.getpid()}.tmp.npz"
        np.savez_compressed(
            provisoire, format=np.array(FORMAT_INDEX_DISQUE), cle=np.array(cle), noms=np.array(json.dumps(noms)),
            mots=np.array(json.dumps(mots, ensure_ascii=False)), tailles=tailles,
            ids=np.concatenate([self.postings[t][0] for t in mots]) if mots else vide_i,
            tfs=np.concatenate([self.postings[t][1] for t in mots]) if mots else vide_f,
            longueurs=self.longueurs, morts=self._morts, dernier_id=np.array(self.dernier_id),
            meta_id=np.array([m[0] for m in self.meta], dtype=np.int64),
            meta_utilisateur=np.array([rang[m[1]] for m in self.meta], dtype=np.int32),
            meta_source=np.array([rang[m[2]] for m in self.meta], dtype=np.int32),
            meta_numero=np.array([m[3] for m in self.meta], dtype=np.int64))
        os.replace(provisoire, chemin)

    @classmethod
    def charger(cls, chemin, cle="", lecteur=None):
        """L'index relu depuis le disque, ou None (fichier absent, abîmé, d'un autre format ou d'une autre clé)."""
        import numpy as np
        try:
            with np.load(chemin) as f:
                if int(f["format"]) != FORMAT_INDEX_DISQUE or str(f["cle"]) != cle:
                    return None
                noms, mots = json.loads(str(f["noms"])), json.loads(str(f["mots"]))
                bornes = np.concatenate([[0], np.cumsum(f["tailles"])])
                ids, tfs = f["ids"], f["tfs"]
                idx = cls([], lecteur=lecteur)
                idx.postings = {t: (ids[bornes[k]:bornes[k + 1]], tfs[bornes[k]:bornes[k + 1]])
                                for k, t in enumerate(mots)}
                idx.longueurs = f["longueurs"].astype(np.float32)
                idx._morts = f["morts"].astype(np.int64)
                idx.morts = set(int(i) for i in idx._morts)
                idx.dernier_id = int(f["dernier_id"])
                idx._noms = {n: n for n in noms}
                idx.meta = [(int(i), noms[u], noms[s], int(n)) for i, u, s, n in
                            zip(f["meta_id"], f["meta_utilisateur"], f["meta_source"], f["meta_numero"])]
        except Exception:                                  # fichier absent ou abîmé : l'index sera rebâti
            return None
        if len(idx.meta) != len(idx.longueurs):
            return None
        idx._recalculer()
        return idx

    def textes_de(self, indices):
        """Les textes des passages demandés (positions dans l'index), relus dans la base au besoin."""
        if self.lecteur is None:
            return {i: self._textes[i] for i in indices}
        lus = self.lecteur([self.meta[i][0] for i in indices])
        return {i: lus.get(self.meta[i][0], "") for i in indices}

    def chercher(self, question, n=5):
        import numpy as np
        idf, postings, longueurs = self.idf, self.postings, self.longueurs   # instantané : un ajout peut arriver
        q = [t for t in set(jetons(question)) if t in idf and t in postings]
        if not q or not len(longueurs):
            return []
        taille = len(longueurs)
        scores = np.zeros(taille, dtype=np.float32)
        normes = self.k1 * (1 - self.b + self.b * longueurs / max(self.moyenne, 1e-9))
        for t in q:
            ids, tfs = postings[t]
            fin = int(np.searchsorted(ids, taille))               # passages ajoutés après l'instantané : ignorés
            ids, f = ids[:fin], tfs[:fin].astype(np.float32)
            scores[ids] += idf[t] * f * (self.k1 + 1) / (f + normes[ids])
        morts = self._morts
        if len(morts):
            scores[morts[morts < taille]] = 0
        touches = np.flatnonzero(scores)
        meilleurs = touches[np.argsort(-scores[touches], kind="stable")[:n]]
        maximum = sum(idf[t] for t in q) * (self.k1 + 1) or 1
        entiers = [t for t in q if not t.startswith("<")]
        resultats = []
        textes = self.textes_de([int(i) for i in meilleurs])
        for i in meilleurs:
            presents = set(jetons(textes[int(i)]))
            s = float(scores[i])
            resultats.append({**dict(zip(self.champs, self.meta[i])), "texte": textes[int(i)], "score": round(s, 3),
                              "couverture": round(s / maximum, 3),
                              "mots_trouves": sum(1 for t in q if t in presents) / max(1, len(q)),
                              "mots_entiers": sum(1 for t in entiers if t in presents),
                              "part_entiers": sum(1 for t in entiers if t in presents) / max(1, len(entiers))})
        return resultats


_INDEX = {}
_VERROU_INDEX = threading.Lock()
# Au démarrage du processus, comment l'index a été obtenu (relu du disque ou rebâti), noté une seule fois : affiché
# dans « Santé du serveur » (séance du 30/12/2026)
DEMARRAGE_INDEX = {}


def _noter_demarrage(mode, debut, idx, chemin):
    if not DEMARRAGE_INDEX:
        DEMARRAGE_INDEX.update(mode=mode, duree_s=round(time.time() - debut, 2), passages=len(idx.meta),
                               chemin=str(chemin) if chemin else None, quand=time.time())


def ligne_index_au_demarrage(etat=None):
    """« Index de lecture au démarrage : relu du disque en 0,8 s (40 000 passages, fichier de 85 Mo) », ou None si
    l'index n'a pas encore servi depuis le démarrage. La taille est lue au moment de l'affichage : un index rebâti est
    sauvé en arrière-plan."""
    import os
    etat = DEMARRAGE_INDEX if etat is None else etat
    if not etat:
        return None
    mode = "relu du disque" if etat["mode"] == "relu" else "rebâti (aucun fichier valable sur le disque)"
    passages = f"{etat['passages']:,}".replace(",", " ")
    chemin = etat.get("chemin")
    taille = (f", fichier de {os.path.getsize(chemin) / 1e6:.1f} Mo".replace(".", ",") if chemin and os.path.exists(chemin)
              else ", pas encore sauvé sur le disque" if chemin else ", sans fichier (pas de base persistante)")
    duree = f"{etat['duree_s']:.1f}".replace(".", ",")
    return f"Index de lecture au démarrage : {mode} en {duree} s ({passages} passages{taille})."


def liberer_index():
    """Oublie l'index de lecture en mémoire vive (il est rechargé depuis son fichier, ou rebâti, au prochain usage).
    Renvoie vrai s'il y en avait un."""
    with _VERROU_INDEX:
        present = _INDEX.get("index") is not None
        _INDEX.clear()
    return present
PART_MORTS_MAX = 0.2             # au-delà de 20 % de passages supprimés dans l'index, il est rebâti en entier
FORMAT_INDEX_DISQUE = 1
NOUVEAUX_AVANT_SAUVEGARDE = 500  # l'index enrichi est réenregistré tous les 500 passages nouveaux


def fichier_index(memoire, visibles):
    """Où garder l'index sur disque, et sa clé : seulement pour la base persistante du serveur (une base locale de
    test se rebâtit en un instant). Le dossier temporaire du serveur, jamais le dépôt ; l'adresse de la base n'y
    figure qu'en empreinte (elle contient un mot de passe)."""
    import hashlib
    import os
    import tempfile
    if not getattr(memoire, "persistante", False) or not getattr(memoire, "url", None):
        return None, ""
    cle = hashlib.sha256(json.dumps([memoire.url, sorted(visibles or [])]).encode()).hexdigest()[:24]
    dossier = os.path.join(tempfile.gettempdir(), "ia_aissa_index")
    try:
        os.makedirs(dossier, exist_ok=True)
    except OSError:
        return None, ""
    chemin = os.path.join(dossier, f"index_{cle}.npz")
    try:
        if os.path.exists(chemin):
            os.utime(chemin)                    # servi aujourd'hui : il ne sera pas effacé par nettoyer_index
    except OSError:
        pass
    aujourd_hui = time.strftime("%Y-%m-%d")
    if _NETTOYAGE.get("jour") != aujourd_hui:     # une fois par jour et par processus
        _NETTOYAGE["jour"] = aujourd_hui
        _NETTOYAGE["effaces"] = nettoyer_index(dossier, garder=chemin)
    return chemin, cle


JOURS_INDEX_INUTILISE = 7
_NETTOYAGE = {}


def nettoyer_index(dossier, garder=None, jours=JOURS_INDEX_INUTILISE, maintenant=None):
    """Efface du dossier des index les fichiers qui n'ont servi à aucune base ni à aucune visibilité depuis `jours`
    jours (ancienne adresse de base, visiteur parti) et les restes d'enregistrements interrompus : le dossier
    temporaire du serveur ne grossit pas sans fin (séance du 30/12/2026). Seuls « index_*.npz » et « *.tmp.npz » de ce
    dossier sont touchés, jamais `garder`. Renvoie les noms effacés."""
    import os
    maintenant = time.time() if maintenant is None else maintenant
    effaces = []
    try:
        noms = os.listdir(dossier)
    except OSError:
        return effaces
    for nom in noms:
        chemin = os.path.join(dossier, nom)
        if not (nom.startswith("index_") and nom.endswith(".npz")) or chemin == garder:
            continue
        try:
            if maintenant - os.path.getmtime(chemin) > jours * 86400:
                os.remove(chemin)
                effaces.append(nom)
        except OSError:                          # effacé par un autre processus entre-temps
            pass
    return effaces


def _sauver_en_fond(idx, chemin, cle):
    """Enregistre l'index sans faire attendre la réponse ; une erreur d'écriture ne gêne pas la lecture."""
    def travail():
        try:
            idx.sauver(chemin, cle)
            idx.sauve_a = len(idx.meta)
        except Exception:
            pass
    threading.Thread(target=travail, daemon=True).start()


def _signature(memoire, visibles):
    if hasattr(memoire, "signature_passages"):
        return memoire.signature_passages(visibles)       # (nombre, plus grand numéro) : un document relu la change
    comptes = memoire.compter_passages()
    return sum(c["passages"] for c in comptes), len(comptes)


def mettre_a_jour(idx, memoire, visibles):
    """Enrichit l'index des seuls passages nouveaux et masque ceux qui ont disparu. False s'il vaut mieux le rebâtir
    (base sans ces fonctions, ou trop de passages supprimés)."""
    if not hasattr(memoire, "ids_passages") or not hasattr(memoire, "iter_passages"):
        return False
    presents = memoire.ids_passages(visibles, jusqu_a=idx.dernier_id)
    disparus = {m[0] for i, m in enumerate(idx.meta) if i not in idx.morts} - presents
    if len(idx.morts) + len(disparus) > PART_MORTS_MAX * max(len(idx.meta), 1):
        return False
    idx.retirer(disparus)
    idx.ajouter(memoire.iter_passages(visibles, apres_id=idx.dernier_id))
    return True


def index(memoire, utilisateur=None):
    """L'index des passages visibles par la personne (ses documents + le savoir commun). Bâti une fois, puis enrichi
    des seuls nouveaux passages (au lieu de tout relire et tout recompter à chaque ajout)."""
    visibles = None if utilisateur is None else {utilisateur, *COMMUN}
    cle = (id(memoire), tuple(sorted(visibles or [])))
    signature = _signature(memoire, visibles)
    if _INDEX.get("cle") == cle and _INDEX.get("signature") == signature:
        return _INDEX["index"]
    with _VERROU_INDEX:                                    # deux visiteurs ne bâtissent pas l'index en même temps
        if _INDEX.get("cle") == cle and _INDEX.get("signature") == signature:
            return _INDEX["index"]
        lecteur = memoire.textes_passages if hasattr(memoire, "textes_passages") else None
        chemin, cle_disque = fichier_index(memoire, visibles)
        idx = _INDEX.get("index")
        debut = time.time()
        if (_INDEX.get("cle") != cle or idx is None) and chemin and lecteur is not None:
            idx = Index.charger(chemin, cle_disque, lecteur=lecteur)   # après un redémarrage : relu en un instant
            if idx is not None:
                _noter_demarrage("relu", debut, idx, chemin)
                idx.sauve_a = len(idx.meta)
                _INDEX.update(cle=cle, signature=None, index=idx)
        if _INDEX.get("cle") == cle and idx is not None and mettre_a_jour(idx, memoire, visibles):
            _INDEX.update(signature=signature)
            if chemin and len(idx.meta) - getattr(idx, "sauve_a", 0) >= NOUVEAUX_AVANT_SAUVEGARDE:
                _sauver_en_fond(idx, chemin, cle_disque)
            return idx
        flux = memoire.iter_passages(visibles) if hasattr(memoire, "iter_passages") else memoire.passages(visibles)
        _INDEX.update(cle=cle, signature=None, index=None)  # l'ancien index est libéré avant d'en bâtir un nouveau
        idx = Index(flux, lecteur=lecteur)
        _noter_demarrage("rebati", debut, idx, chemin)
        _INDEX.update(cle=cle, signature=signature, index=idx)
        if chemin and lecteur is not None:
            _sauver_en_fond(idx, chemin, cle_disque)
    return _INDEX["index"]


def phrases_utiles(passage, question, n=3):
    """Les phrases du passage qui portent le plus de mots de la question (sans répétition)."""
    q = set(jetons(question))
    phrases, vues = [], set()
    # une ligne de tableau (« … : 12,9 (2025) ; avant : 13,3 (2024) ; … ») reste entière : pas de coupe avant
    # « avant : » ou une autre valeur
    for p in re.split(r"(?<=[.!?])\s+|(?<=;)\s+(?!avant :|-?\d)", passage):
        cle = "".join(p.split()).lower()                  # même phrase, espaces près (extraction PDF)
        if len(p.strip()) > 25 and cle not in vues:
            vues.add(cle)
            phrases.append(p.strip())
    # Un mot de la question présent dans toutes les phrases (le sujet : « Japon ») compte peu ; un mot rare dans le
    # passage (« capitale ») désigne la phrase qui répond
    jetons_phrases = [set(jetons(p)) for p in phrases]
    frequence = collections.Counter(j for js in jetons_phrases for j in js & q)
    poids = {j: math.log(1 + len(phrases) / f) for j, f in frequence.items()}
    notes = {p: sum(poids[j] for j in js & q) for p, js in zip(phrases, jetons_phrases)}
    notees = sorted(phrases, key=lambda p: -notes[p])
    return [p for p in notees[:n] if notes[p] > 0] or phrases[:1]      # la phrase qui répond en premier


ENSEMBLES = {"national", "ensemble", "total", "maroc", "tous", "toutes", "global", "total général", "royaume"}


def agregation(texte):
    """Part des étiquettes d'une ligne de tableau (« … — National, Total : … ») qui désignent un ensemble plutôt
    qu'une région ou une catégorie : « Ensemble, Total » → 1 ; « National, Casablanca » → 0,5 ; autre texte → 0."""
    etiquettes = re.findall(r" — ([^—:]+) : ", texte)
    if not etiquettes:
        return 0.0
    mots = [e.strip().lower() for e in etiquettes[-1].split(",") if e.strip() not in ("", "-")]
    return sum(m in ENSEMBLES for m in mots) / len(mots) if mots else 0.0


_VALEUR_DATEE = re.compile(r"(-?\d[\d   ]*(?:,\d+)?) \(((?:T[1-4]-)?(?:19|20)\d\d)\)")


def comparaison_annees(texte, question):
    """« chômage 2024 contre 2025 » : l'écart entre les deux années, calculé sur la ligne de tableau trouvée
    (en points pour un pourcentage). Une année absente du tableau est dite, rien n'est inventé."""
    annees = list(dict.fromkeys(re.findall(r"(?<![\d.,])((?:19|20)\d\d)(?![\d.,])", question)))
    if len(annees) != 2:
        return ""
    valeurs = {}
    for brut, periode in _VALEUR_DATEE.findall(texte):
        annee = periode[-4:]
        if annee not in valeurs or not periode.startswith("T"):     # l'année entière avant un trimestre
            valeurs[annee] = (float(re.sub(r"[   ]", "", brut).replace(",", ".")), periode)
    a, b = sorted(annees)
    manquantes = [x for x in (a, b) if x not in valeurs]
    if manquantes:
        return f" _(pas de valeur pour {' ni '.join(manquantes)} dans ce tableau : je ne compare pas)_"
    (va, pa), (vb, pb) = valeurs[a], valeurs[b]
    return f" → **de {pa} à {pb} : {_ecart(va, vb, texte)}**"


def _ecart(va, vb, texte):
    """L'écart de va à vb : en points pour un pourcentage, sinon en valeur et en pourcentage."""
    ecart = vb - va
    nombre = lambda v: f"{v:+,.2f}".replace(",", " ").replace(".", ",").rstrip("0").rstrip(",")
    if abs(ecart) < 1e-9:
        return "stable (même valeur)"
    if re.search(r"%|pourcentage|taux", texte, re.I):
        return f"{nombre(ecart)} point(s)"
    return nombre(ecart) + (f" ({nombre(100 * ecart / va)} %)" if va else "")


def evolution_sur_un_an(texte, question):
    """« dernier chiffre publié : 12,9 (2025) ; avant : 13,3 (2024) » → « -0,4 point(s) par rapport à 2024 » (le même
    trimestre de l'année d'avant pour une série trimestrielle). Rien si l'année d'avant manque, ou si la question
    demande une autre année ou compare deux années."""
    m = re.search(r"dernier chiffre publié : " + _VALEUR_DATEE.pattern, texte)
    if not m:
        return ""
    periode = m.group(2)
    annees = set(re.findall(r"(?<![\d.,])((?:19|20)\d\d)(?![\d.,])", question))
    if annees and annees != {periode[-4:]}:
        return ""
    precedente = periode[:-4] + str(int(periode[-4:]) - 1)
    valeurs = {p: v for v, p in _VALEUR_DATEE.findall(texte)}
    if precedente not in valeurs:
        return ""
    nombre = lambda brut: float(re.sub(r"[   ]", "", brut).replace(",", "."))
    return (f" → **{_ecart(nombre(valeurs[precedente]), nombre(m.group(1)), texte)} par rapport à {precedente}**"
            + tendance_sur_cinq_ans(periode, {p: nombre(v) for v, p in _VALEUR_DATEE.findall(texte)}))


def tendance_sur_cinq_ans(periode, valeurs, ans=5):
    """« (en baisse depuis 2021) » quand les cinq dernières années (le même trimestre pour une série trimestrielle),
    sans trou, vont toutes dans le même sens ; rien sinon (une année manquante ou stable, un sens qui change)."""
    fin = int(periode[-4:])
    serie = [valeurs.get(periode[:-4] + str(a)) for a in range(fin - ans + 1, fin + 1)]
    if None in serie:
        return ""
    ecarts = [b - a for a, b in zip(serie, serie[1:])]
    if all(e > 0 for e in ecarts):
        return f" (en hausse depuis {periode[:-4]}{fin - ans + 1})"
    if all(e < 0 for e in ecarts):
        return f" (en baisse depuis {periode[:-4]}{fin - ans + 1})"
    return ""


def nomme_une_partie(question, par_source):
    """La question nomme-t-elle une région ou une catégorie d'une des lignes trouvées (« à Fès ») ? Alors cette
    ligne passe avant la ligne d'ensemble."""
    return any(agregation(r["texte"]) < 1 and re.findall(r" — ([^—:]+) : ", r["texte"])
               and not avertissement_partiel(r["texte"], question) for r in par_source.values())


# « par rapport à la moyenne nationale », « comparé au pays » : la région nommée face à la ligne d'ensemble
FACE_AU_PAYS = re.compile(r"\bnationale?s?\b|\b(?:ensemble|reste|moyenne|total) du (?:pays|maroc)\b|\btout le (?:pays|maroc)\b"
                          r"|\bniveau national\b|\b(?:au|du|le) pays\b", re.I)


def comparaison_regions(resultats, question):
    """« chômage Casablanca contre Fès en 2025 » : deux lignes du même tableau, chacune pour une région (ou une
    catégorie) nommée dans la question, comparées la même année (celle demandée, sinon la plus récente des deux).
    Renvoie une ligne de réponse, ou "" (rien n'est inventé : une année absente d'une des lignes, rien)."""
    q = set(jetons(question))
    ordre_q = jetons(question)
    annees = set(re.findall(r"(?<![\d.,])((?:19|20)\d\d)(?![\d.,])", question))
    par_source = collections.defaultdict(dict)
    face_au_pays = bool(FACE_AU_PAYS.search(question))
    for r in resultats:
        etiquettes = re.findall(r" — ([^—:]+) : ", r["texte"])
        if not etiquettes:
            continue
        if face_au_pays and agregation(r["texte"]) == 1:       # la ligne « Ensemble, Total » du même tableau
            par_source[r["source"]].setdefault("l'ensemble du pays", r)
            continue
        nommees = [e.strip() for e in etiquettes[-1].split(",") if e.strip().lower() not in ENSEMBLES
                   and e.strip() not in ("", "-") and set(jetons(e)) and set(jetons(e)) <= q]
        if len(nommees) == 1:
            par_source[r["source"]].setdefault(nommees[0], r)
    for source, lignes in par_source.items():
        if len(lignes) < 2:
            continue
        rang = lambda e: (min((ordre_q.index(j) for j in jetons(e) if j in ordre_q), default=99)
                          if e != "l'ensemble du pays" else 100)          # le pays en second : « Casablanca … par rapport à »
        (a, ra), (b, rb) = sorted(lignes.items(), key=lambda x: rang(x[0]))[:2]
        va = {p: v for v, p in _VALEUR_DATEE.findall(ra["texte"])}
        vb = {p: v for v, p in _VALEUR_DATEE.findall(rb["texte"])}
        communes = [p for p in va if p in vb and (not annees or p[-4:] in annees)]
        if not communes:
            continue
        periode = max(communes, key=lambda p: (p[-4:], p))
        nombre = lambda brut: float(re.sub(r"[   ]", "", brut).replace(",", "."))
        return (f"**{source}** : {a} {va[periode].strip()} contre {b} {vb[periode].strip()} ({periode}) → "
                f"**{a} : {_ecart(nombre(vb[periode]), nombre(va[periode]), ra['texte'])} par rapport à {b}**")
    return ""


def avertissement_partiel(texte, question):
    """Une ligne de tableau sur une seule région ou catégorie que la question ne nomme pas : le dire, pour qu'un
    chiffre de Taza ne passe pas pour le chiffre national."""
    etiquettes = re.findall(r" — ([^—:]+) : ", texte)
    if not etiquettes or agregation(texte) == 1:
        return ""
    precises = [e.strip() for e in etiquettes[-1].split(",") if e.strip() not in ("", "-")
                and e.strip().lower() not in ENSEMBLES]
    q = set(jetons(question))
    absentes = [e for e in precises if not (set(jetons(e)) & q)]
    if not absentes:
        return ""
    return (f" _(attention : ce chiffre ne concerne que « {', '.join(absentes)} » ; ce tableau ne donne pas de total "
            "national dans ce que j'ai lu)_")


SEUIL_LECTURE = 0.45            # part des mots de la question retrouvés dans le meilleur passage


def familles(texte):
    """Les familles de mots d'un texte (cinq premières lettres) : « employeur » et « employé » n'en font qu'une."""
    return {x[:5] for x in jetons(texte) if not x.startswith("<")}


def une_seule_famille(question, texte):
    """Une question d'au moins trois familles de mots dont le passage n'en partage qu'une (« l'employeur peut-il
    renvoyer un employé sans motif » et un passage sur les pourboires de l'employé) : un mot commun n'est pas une
    réponse (séance du 29/12/2026)."""
    q = familles(question)
    return len(q) >= 3 and len(q & familles(texte)) <= 1


def retenus(resultats, strict=False, question=None):
    """Les passages assez proches pour répondre : assez de mots de la question retrouvés, dont au moins deux vrais
    mots entiers (pas une racine seule) et, si la question est donnée, au moins deux familles de mots."""
    seuil = 0.6 if strict else SEUIL_LECTURE
    return [r for r in resultats if r["mots_trouves"] >= seuil and r["part_entiers"] >= seuil and r["mots_entiers"] >= 2
            and not (question and une_seule_famille(question, r["texte"]))]


def relecture_trouve(question, memoire=None, texte=None, utilisateur=None):
    """Vrai si la relecture trouve la réponse à la question : dans les passages gardés (repondre_par_lecture), ou
    dans le texte qui vient d'être lu (index temporaire, rien n'est écrit dans la base). Une lacune ne se ferme que
    si cette relecture réussit, pas sur une simple ressemblance de mots avec un concept."""
    if texte:
        lignes = [{"id": i + 1, "utilisateur": utilisateur or "IA AISSA", "source": "lecture en cours", "numero": i,
                   "texte": p} for i, p in enumerate(decouper(texte))]
        if lignes and retenus(Index(lignes).chercher(question, n=5), question=question):
            return True
    if memoire is None or not (hasattr(memoire, "iter_passages") or hasattr(memoire, "passages")):
        return False
    try:
        return repondre_par_lecture(question, memoire, utilisateur) is not None
    except Exception:                                   # base injoignable : la lacune reste ouverte
        return False


def repondre_par_lecture(question, memoire, utilisateur=None, n=6, strict=False):
    """Réponse tirée de ses lectures : un extrait par document (comparaison entre éditions), avec la source.
    Renvoie None si rien d'assez proche n'a été lu."""
    if memoire is None:
        return None
    trouves = index(memoire, utilisateur).chercher(question, n=n * 30)
    resultats = retenus(trouves, strict, question)        # lignes d'un même tableau
    if not resultats:
        return None
    par_source = {}
    for r in resultats:                                   # le meilleur passage de chaque document
        meilleur = par_source.setdefault(r["source"], r)
        if r["mots_trouves"] >= meilleur["mots_trouves"] and agregation(r["texte"]) > agregation(meilleur["texte"]):
            par_source[r["source"]] = r                   # question qui ne nomme ni région ni catégorie : l'ensemble
    annees = set(re.findall(r"\b(?:19|20)\d\d\b", question))
    datees = {src: r for src, r in par_source.items() if annees & set(re.findall(r"(?:19|20)\d\d", src))}
    if datees:                                             # « en 2026 », « de 2021 à 2026 » : les éditions de ces années
        par_source = datees
    if any(agregation(r["texte"]) == 1 for r in par_source.values()):    # question nationale : un tableau d'ensemble
        par_source = {src: r for src, r in par_source.items()          # répond, pas un tableau par province
                      if not avertissement_partiel(r["texte"], question)}
    choisis = (sorted(par_source.values(), key=lambda r: (agregation(r["texte"]) == 1 and nomme_une_partie(question, par_source),
                                                    -agregation(r["texte"]), r["source"]))[:n]
               if len(par_source) > 1 else list(par_source.values()))
    sources = {r["source"] for r in resultats}           # la ligne d'ensemble des mêmes tableaux, même moins proche
    ensembles = [r for r in trouves if r["source"] in sources and r not in resultats and agregation(r["texte"]) == 1]
    regions = comparaison_regions(resultats + ensembles, question)
    lignes = ([regions] if regions else []) + [f"**{r['source']}** (passage {r['numero'] + 1}) : « {' '.join(phrases_utiles(r['texte'], question))} »"
              + (comparaison_annees(r["texte"], question) or evolution_sur_un_an(r["texte"], question))
              + avertissement_partiel(r["texte"], question)
              for r in choisis]
    confiance = round(min(0.95, max(r["mots_trouves"] for r in choisis)), 3)
    return {"reponse": "\n\n".join(lignes), "sources": [r["source"] for r in choisis], "confiance": confiance}


# ==========================================
# Examen de lecture : ce qu'elle a vraiment retenu
# ==========================================
def examen_lecture(memoire, n=20, rng=None):
    """Tire n phrases de ses lectures, cache un mot-clé (de préférence un nombre ou un mot rare), lui pose la phrase
    à trous, et vérifie qu'elle retrouve le passage d'origine et le mot caché. Le résultat est gardé."""
    rng = rng or random.Random()
    idx = index(memoire)                    # les passages sont pris dans l'index : la bibliothèque n'est lue qu'une fois
    if not len(idx):
        return {"questions": 0, "passage_retrouve": 0, "mot_retrouve": 0, "score": 0.0, "exemples": []}
    retrouves = mots_ok = 0
    exemples = []
    for i in rng.sample(range(len(idx)), min(n, len(idx))):
        ligne = {**dict(zip(idx.champs, idx.meta[i])), "texte": idx.textes_de([i])[i]}
        phrases = [p for p in re.split(r"(?<=[.;!?])\s+", ligne["texte"]) if len(p.split()) >= 8]
        if not phrases:
            continue
        phrase = rng.choice(phrases)
        candidats = [m for m in re.findall(r"\b\w[\w%,.-]*\b", phrase) if len(m) > 6 or re.search(r"\d", m)]
        if not candidats:
            continue
        cache = max(candidats, key=lambda m: (bool(re.search(r"\d", m)), len(m)))
        question = phrase.replace(cache, "____", 1)
        trouve = idx.chercher(question, n=1)
        bon_passage = bool(trouve) and trouve[0]["id"] == ligne["id"]
        bon_mot = bool(trouve) and cache in trouve[0]["texte"]
        retrouves += bon_passage
        mots_ok += bon_mot
        exemples.append({"question": question[:200], "attendu": cache, "source": ligne["source"],
                         "passage_retrouve": bon_passage, "mot_retrouve": bon_mot})
    total = len(exemples)
    bilan = {"questions": total, "passage_retrouve": retrouves, "mot_retrouve": mots_ok,
             "score": round(mots_ok / total, 3) if total else 0.0, "exemples": exemples}
    memoire.definir_reglage(f"examen_lecture:{int(time.time() * 1000)}", json.dumps(
        {k: v for k, v in bilan.items() if k != "exemples"}))
    return bilan


def historique_examens(memoire):
    return [{"quand": int(k.split(":", 1)[1]) / 1000, **json.loads(v)}
            for k, v in sorted(memoire.reglages("examen_lecture:").items())]
