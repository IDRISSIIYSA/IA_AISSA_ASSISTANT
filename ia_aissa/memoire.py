"""
La mémoire d'IA AISSA : conversations et souvenirs, séparés pour chaque utilisateur.

- Conversations : chaque échange est enregistré et peut être repris plus tard.
- Souvenirs : faits durables qu'IA AISSA retient sur la personne (métier, entreprise, préférences…)
  et qu'elle relit au début de chaque conversation.

Stockage : la base indiquée par le secret MEMOIRE_URL (PostgreSQL recommandé sur Streamlit Cloud,
ex. Neon ou Supabase : postgresql+psycopg://utilisateur:motdepasse@hote/base), sinon un fichier
SQLite local, qui sur Streamlit Cloud est effacé à chaque redémarrage de l'application.
"""

import json
import re
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import (Boolean, Column, DateTime, Float, ForeignKey, Integer, LargeBinary, MetaData, String, Table,
                        Text, create_engine, delete, func, insert, select, update)

FICHIER_LOCAL = Path(__file__).resolve().parent.parent / "memoire_ia_aissa.db"

meta = MetaData()
conversations = Table(
    "conversations", meta,
    Column("id", Integer, primary_key=True),
    Column("utilisateur", String(80), index=True, nullable=False),
    Column("titre", String(200), nullable=False),
    Column("cree_le", DateTime(timezone=True), nullable=False),
    Column("modifie_le", DateTime(timezone=True), nullable=False),
)
messages = Table(
    "messages", meta,
    Column("id", Integer, primary_key=True),
    Column("conversation_id", Integer, ForeignKey("conversations.id", ondelete="CASCADE"), index=True),
    Column("role", String(20), nullable=False),
    Column("texte", Text, nullable=False),
    Column("cree_le", DateTime(timezone=True), nullable=False),
)
souvenirs = Table(
    "souvenirs", meta,
    Column("id", Integer, primary_key=True),
    Column("utilisateur", String(80), index=True, nullable=False),
    Column("fait", Text, nullable=False),
    Column("cree_le", DateTime(timezone=True), nullable=False),
)

# Apprentissage par les corrections (partagé : c'est le même cerveau d'IA AISSA pour tous ses utilisateurs)
corrections = Table(
    "corrections", meta,
    Column("id", Integer, primary_key=True),
    Column("utilisateur", String(80), nullable=False),
    Column("matiere", String(60), index=True, nullable=False),
    Column("question", Text, nullable=False),
    Column("bonne_reponse", String(200), nullable=False),
    Column("source", String(20), nullable=False),          # « assistante » ou « utilisateur »
    Column("apprise", Boolean, nullable=False, default=False),
    Column("cree_le", DateTime(timezone=True), nullable=False),
)
cerveaux = Table(
    "cerveaux", meta,
    Column("matiere", String(60), primary_key=True),
    Column("donnees", LargeBinary, nullable=False),
    Column("modifie_le", DateTime(timezone=True), nullable=False),
)
revisions = Table(
    "revisions", meta,
    Column("id", Integer, primary_key=True),
    Column("matiere", String(60), index=True, nullable=False),
    Column("nb_corrections", Integer, nullable=False),
    Column("examen_avant", Float, nullable=False),
    Column("examen_apres", Float, nullable=False),
    Column("corrections_avant", Float, nullable=False),
    Column("corrections_apres", Float, nullable=False),
    Column("adoptee", Boolean, nullable=False),
    Column("cree_le", DateTime(timezone=True), nullable=False),
)

# Lacunes : questions auxquelles IA AISSA n'a pas su répondre avec assurance (sa matière d'étude autonome)
lacunes = Table(
    "lacunes", meta,
    Column("id", Integer, primary_key=True),
    Column("question", Text, nullable=False),
    Column("matiere_devinee", String(60)),
    Column("confiance", Float, nullable=False),
    Column("resolue", Boolean, nullable=False, default=False),
    Column("cree_le", DateTime(timezone=True), nullable=False),
)
# Galerie des inventions du laboratoire
idees = Table(
    "idees", meta,
    Column("id", Integer, primary_key=True),
    Column("utilisateur", String(80), index=True, nullable=False),
    Column("probleme", Text, nullable=False),
    Column("titre", String(300), nullable=False),
    Column("description", Text, nullable=False),
    Column("confiance", Float, nullable=False),
    Column("faisabilite", Float, nullable=False),
    Column("details", Text, nullable=False),               # débat et évolution (JSON)
    Column("cree_le", DateTime(timezone=True), nullable=False),
)
# Mémoire de lecture : les passages des livres et documents lus (pour retrouver la règle exacte, avec sa source)
passages = Table(
    "passages", meta,
    Column("id", Integer, primary_key=True),
    Column("utilisateur", String(80), index=True, nullable=False),
    Column("source", String(500), index=True, nullable=False),
    Column("numero", Integer, nullable=False),
    Column("texte", Text, nullable=False),
    Column("cree_le", DateTime(timezone=True), nullable=False),
)
# Bibliothèque : concepts digérés à partir de pages web, de livres et de Wikipédia
digestions = Table(
    "digestions", meta,
    Column("id", Integer, primary_key=True),
    Column("utilisateur", String(80), nullable=False),
    Column("source", String(500), nullable=False),
    Column("famille", String(60), nullable=False),
    Column("concepts", Text, nullable=False),             # JSON : [{"nom", "explication"}]
    Column("analogie", Text, nullable=False),
    Column("confiance", Float, nullable=False),
    Column("cree_le", DateTime(timezone=True), nullable=False),
)
# Réglages de l'application (administration) : empreintes des mots de passe, clés API de l'application…
reglages = Table(
    "reglages", meta,
    Column("cle", String(120), primary_key=True),
    Column("valeur", Text, nullable=False),
    Column("modifie_le", DateTime(timezone=True), nullable=False),
)
# Visages des personnes autorisées (empreintes de 128 nombres, jamais la photo elle-même)
visages = Table(
    "visages", meta,
    Column("id", Integer, primary_key=True),
    Column("utilisateur", String(80), index=True, nullable=False),
    Column("empreinte", LargeBinary, nullable=False),
    Column("cree_le", DateTime(timezone=True), nullable=False),
)
# Médias d'IA AISSA (ex. l'image de son visage d'alien)
medias = Table(
    "medias", meta,
    Column("nom", String(60), primary_key=True),
    Column("donnees", LargeBinary, nullable=False),
    Column("type", String(60), nullable=False),
    Column("modifie_le", DateTime(timezone=True), nullable=False),
)


def normaliser_url(url):
    """Accepte l'adresse telle que la donnent Neon ou Supabase (postgresql://… ou postgres://…)."""
    url = str(url).strip().strip('"').strip("'")
    trouvee = re.search(r"postgres(?:ql)?://[^\s'\"]+", url)      # « psql 'postgresql://…' » copié tel quel depuis Neon
    if trouvee and not url.startswith(("postgres://", "postgresql://")):
        url = trouvee.group(0)
    for prefixe in ("postgres://", "postgresql://"):
        if url.startswith(prefixe):
            url = "postgresql+psycopg://" + url[len(prefixe):]
    if url.startswith("postgresql+psycopg://") and "sslmode=" not in url:
        url += ("&" if "?" in url else "?") + "sslmode=require"
    return url


def maintenant():
    return datetime.now(timezone.utc)


class Memoire:
    def __init__(self, url=None):
        self.url = normaliser_url(url) if url else f"sqlite:///{FICHIER_LOCAL}"
        self.persistante = url is not None
        self.moteur = create_engine(self.url, pool_pre_ping=True)
        # Compteur des requêtes : chaque requête réveille la base Neon (facturée au temps éveillé, 5 min après la
        # dernière requête) ; l'administration montre combien en partent par heure.
        self._requetes = deque(maxlen=50_000)
        from sqlalchemy import event
        event.listen(self.moteur, "before_cursor_execute",
                     lambda *a, **k: self._requetes.append(time.monotonic()))
        meta.create_all(self.moteur)
        # Base distante (Neon) : chaque requête traverse le réseau. Les réglages lus à chaque affichage (secrets
        # absents, quotas…) sont gardés 30 s en mémoire du serveur ; toute écriture par ce serveur les met à jour.
        self.cache_reglages_s = 30 if self.url.startswith("postgresql") else 0
        self._cache_reglages = {}

    def requetes(self, fenetre_s=3600):
        """Nombre de requêtes envoyées à la base pendant les `fenetre_s` dernières secondes (par ce serveur)."""
        limite = time.monotonic() - fenetre_s
        return sum(1 for t in self._requetes if t >= limite)

    # ---------- Conversations ----------
    def nouvelle_conversation(self, utilisateur, premiere_question):
        titre = " ".join(premiere_question.split())[:80] or "Conversation"
        with self.moteur.begin() as c:
            return c.execute(insert(conversations).values(
                utilisateur=utilisateur, titre=titre, cree_le=maintenant(), modifie_le=maintenant())).inserted_primary_key[0]

    def ajouter_message(self, utilisateur, conversation_id, role, texte):
        with self.moteur.begin() as c:
            if not self._appartient(c, utilisateur, conversation_id):
                raise PermissionError("Conversation inconnue pour cet utilisateur.")
            c.execute(insert(messages).values(conversation_id=conversation_id, role=role, texte=texte,
                                              cree_le=maintenant()))
            c.execute(update(conversations).where(conversations.c.id == conversation_id)
                      .values(modifie_le=maintenant()))

    def lister_conversations(self, utilisateur, limite=30):
        with self.moteur.connect() as c:
            lignes = c.execute(select(conversations.c.id, conversations.c.titre, conversations.c.modifie_le)
                               .where(conversations.c.utilisateur == utilisateur)
                               .order_by(conversations.c.modifie_le.desc()).limit(limite))
            return [dict(l._mapping) for l in lignes]

    def messages_de(self, utilisateur, conversation_id):
        with self.moteur.connect() as c:
            if not self._appartient(c, utilisateur, conversation_id):
                return []
            lignes = c.execute(select(messages.c.role, messages.c.texte)
                               .where(messages.c.conversation_id == conversation_id).order_by(messages.c.id))
            return [dict(l._mapping) for l in lignes]

    def supprimer_conversation(self, utilisateur, conversation_id):
        with self.moteur.begin() as c:
            if self._appartient(c, utilisateur, conversation_id):
                c.execute(delete(messages).where(messages.c.conversation_id == conversation_id))
                c.execute(delete(conversations).where(conversations.c.id == conversation_id))

    CLE_RECOPIE = "recopie:conversations"

    def recopier_conversations(self, cible):
        """Recopie dans la mémoire `cible` (la base durable revenue après une panne) les conversations écrites ici
        pendant la mémoire temporaire, avec leurs dates. Le suivi {id ici: [id dans la cible, dernier message recopié]}
        est gardé ici : une conversation déjà recopiée n'est pas doublée, seuls ses nouveaux messages sont ajoutés ; une
        conversation recopiée puis supprimée dans la base durable n'est pas recréée.
        Renvoie (conversations, messages) recopiés."""
        suivi = json.loads(self.reglage(self.CLE_RECOPIE) or "{}")
        n_conv = n_msg = 0
        with self.moteur.connect() as c:
            convs = [dict(l._mapping) for l in c.execute(select(conversations).order_by(conversations.c.id))]
            for conv in convs:
                cle = str(conv["id"])
                deja = suivi.get(cle, [None, 0])
                nouveaux = [dict(l._mapping) for l in c.execute(
                    select(messages.c.id, messages.c.role, messages.c.texte, messages.c.cree_le)
                    .where(messages.c.conversation_id == conv["id"], messages.c.id > deja[1]).order_by(messages.c.id))]
                if deja[0] is not None and not nouveaux:
                    continue
                with cible.moteur.begin() as d:
                    cible_id = deja[0]
                    if cible_id is not None and not cible._appartient(d, conv["utilisateur"], cible_id):
                        continue                  # supprimée depuis dans la base durable : on ne la fait pas revivre
                    if cible_id is None:
                        cible_id = d.execute(insert(conversations).values(
                            utilisateur=conv["utilisateur"], titre=conv["titre"], cree_le=conv["cree_le"],
                            modifie_le=conv["modifie_le"])).inserted_primary_key[0]
                        n_conv += 1
                    for m in nouveaux:
                        d.execute(insert(messages).values(conversation_id=cible_id, role=m["role"], texte=m["texte"],
                                                          cree_le=m["cree_le"]))
                    if nouveaux:
                        d.execute(update(conversations).where(conversations.c.id == cible_id)
                                  .values(modifie_le=conv["modifie_le"]))
                n_msg += len(nouveaux)
                suivi[cle] = [cible_id, nouveaux[-1]["id"] if nouveaux else deja[1]]
        if n_conv or n_msg:
            self.definir_reglage(self.CLE_RECOPIE, json.dumps(suivi))
        return n_conv, n_msg

    @staticmethod
    def _appartient(c, utilisateur, conversation_id):
        return c.execute(select(conversations.c.id).where(conversations.c.id == conversation_id,
                                                          conversations.c.utilisateur == utilisateur)).first() is not None

    # ---------- Souvenirs ----------
    def memoriser(self, utilisateur, fait):
        fait = " ".join(str(fait).split())[:500]
        if not fait:
            return None
        with self.moteur.begin() as c:
            existe = c.execute(select(souvenirs.c.id).where(souvenirs.c.utilisateur == utilisateur,
                                                            souvenirs.c.fait == fait)).first()
            if existe:
                return existe[0]
            return c.execute(insert(souvenirs).values(utilisateur=utilisateur, fait=fait,
                                                      cree_le=maintenant())).inserted_primary_key[0]

    def souvenirs_de(self, utilisateur):
        with self.moteur.connect() as c:
            lignes = c.execute(select(souvenirs.c.id, souvenirs.c.fait)
                               .where(souvenirs.c.utilisateur == utilisateur).order_by(souvenirs.c.id))
            return [dict(l._mapping) for l in lignes]

    def oublier(self, utilisateur, souvenir_id):
        with self.moteur.begin() as c:
            c.execute(delete(souvenirs).where(souvenirs.c.id == souvenir_id, souvenirs.c.utilisateur == utilisateur))


    # ---------- Corrections et cerveaux révisés ----------
    def ajouter_correction(self, utilisateur, matiere, question, bonne_reponse, source):
        question = " ".join(str(question).split())[:500]
        with self.moteur.begin() as c:
            existe = c.execute(select(corrections.c.id).where(corrections.c.matiere == matiere,
                                                              corrections.c.question == question,
                                                              corrections.c.bonne_reponse == bonne_reponse)).first()
            if existe:
                return existe[0]
            return c.execute(insert(corrections).values(
                utilisateur=utilisateur, matiere=matiere, question=question, bonne_reponse=bonne_reponse,
                source=source, apprise=False, cree_le=maintenant())).inserted_primary_key[0]

    def corrections_de(self, matiere=None, seulement_nouvelles=False):
        requete = select(corrections).order_by(corrections.c.id)
        if matiere:
            requete = requete.where(corrections.c.matiere == matiere)
        if seulement_nouvelles:
            requete = requete.where(corrections.c.apprise.is_(False))
        with self.moteur.connect() as c:
            return [dict(l._mapping) for l in c.execute(requete)]

    def marquer_non_apprises(self, matiere):
        with self.moteur.begin() as c:
            c.execute(update(corrections).where(corrections.c.matiere == matiere).values(apprise=False))

    def matieres_revisees(self):
        with self.moteur.connect() as c:
            return [l[0] for l in c.execute(select(cerveaux.c.matiere))]

    def oublier_cerveau(self, matiere):
        with self.moteur.begin() as c:
            c.execute(delete(cerveaux).where(cerveaux.c.matiere == matiere))

    def marquer_apprises(self, matiere):
        with self.moteur.begin() as c:
            c.execute(update(corrections).where(corrections.c.matiere == matiere).values(apprise=True))

    def sauver_cerveau(self, matiere, donnees):
        with self.moteur.begin() as c:
            c.execute(delete(cerveaux).where(cerveaux.c.matiere == matiere))
            c.execute(insert(cerveaux).values(matiere=matiere, donnees=donnees, modifie_le=maintenant()))

    def cerveau(self, matiere):
        with self.moteur.connect() as c:
            ligne = c.execute(select(cerveaux.c.donnees).where(cerveaux.c.matiere == matiere)).first()
            return ligne[0] if ligne else None

    def noter_revision(self, **valeurs):
        with self.moteur.begin() as c:
            c.execute(insert(revisions).values(cree_le=maintenant(), **valeurs))

    def revisions(self, limite=50):
        with self.moteur.connect() as c:
            return [dict(l._mapping) for l in c.execute(select(revisions).order_by(revisions.c.id.desc()).limit(limite))]


    # ---------- Lacunes ----------
    def ajouter_lacune(self, question, matiere_devinee, confiance):
        question = " ".join(str(question).split())[:500]
        with self.moteur.begin() as c:
            if c.execute(select(lacunes.c.id).where(lacunes.c.question == question)).first():
                return
            c.execute(insert(lacunes).values(question=question, matiere_devinee=matiere_devinee,
                                             confiance=float(confiance), resolue=False, cree_le=maintenant()))

    def lacunes_ouvertes(self, limite=30):
        with self.moteur.connect() as c:
            return [dict(l._mapping) for l in c.execute(select(lacunes).where(lacunes.c.resolue.is_(False))
                                                        .order_by(lacunes.c.id).limit(limite))]

    def resoudre_lacune(self, lacune_id):
        with self.moteur.begin() as c:
            c.execute(update(lacunes).where(lacunes.c.id == lacune_id).values(resolue=True))

    def croissance(self):
        """Corrections apprises au fil du temps (pour la courbe de croissance)."""
        with self.moteur.connect() as c:
            return [dict(l._mapping) for l in c.execute(
                select(corrections.c.cree_le, corrections.c.source, corrections.c.apprise).order_by(corrections.c.id))]

    # ---------- Galerie des inventions ----------
    def garder_idee(self, utilisateur, probleme, titre, description, confiance, faisabilite, details):
        with self.moteur.begin() as c:
            c.execute(insert(idees).values(utilisateur=utilisateur, probleme=probleme, titre=titre[:300],
                                           description=description, confiance=confiance, faisabilite=faisabilite,
                                           details=details, cree_le=maintenant()))

    def idees_de(self, utilisateur, limite=50):
        with self.moteur.connect() as c:
            return [dict(l._mapping) for l in c.execute(select(idees).where(idees.c.utilisateur == utilisateur)
                                                        .order_by(idees.c.id.desc()).limit(limite))]

    def frequentation(self):
        """Conversations ouvertes (date, utilisateur), sans leur contenu : pour les tableaux de bord."""
        with self.moteur.connect() as c:
            return [dict(l._mapping) for l in c.execute(select(conversations.c.cree_le, conversations.c.utilisateur))]

    def compter_lacunes(self):
        with self.moteur.connect() as c:
            lignes = list(c.execute(select(lacunes.c.resolue)))
        return len(lignes), sum(1 for l in lignes if l.resolue)

    # ---------- Bibliothèque ----------
    # ---------- Mémoire de lecture ----------
    def garder_passages(self, utilisateur, source, textes):
        """Range les passages d'un document (remplace une lecture précédente du même document)."""
        with self.moteur.begin() as c:
            c.execute(delete(passages).where(passages.c.source == source[:500], passages.c.utilisateur == utilisateur))
            if textes:
                quand = maintenant()
                c.execute(insert(passages), [{"utilisateur": utilisateur, "source": source[:500], "numero": i,
                                              "texte": t, "cree_le": quand} for i, t in enumerate(textes)])

    def passages(self, utilisateurs=None):
        requete = select(passages.c.id, passages.c.utilisateur, passages.c.source, passages.c.numero, passages.c.texte)
        if utilisateurs is not None:
            requete = requete.where(passages.c.utilisateur.in_(list(utilisateurs)))
        with self.moteur.connect() as c:
            return [dict(l._mapping) for l in c.execute(requete.order_by(passages.c.id))]

    def iter_passages(self, utilisateurs=None, paquet=2000, apres_id=None):
        """Les passages un par un, lus par paquets (la base n'est jamais chargée d'un bloc en mémoire : pic de
        mémoire bien plus bas quand la bibliothèque est grande). apres_id : seulement les plus récents."""
        requete = select(passages.c.id, passages.c.utilisateur, passages.c.source, passages.c.numero, passages.c.texte)
        if utilisateurs is not None:
            requete = requete.where(passages.c.utilisateur.in_(list(utilisateurs)))
        if apres_id is not None:
            requete = requete.where(passages.c.id > apres_id)
        with self.moteur.connect() as c:
            resultat = c.execution_options(stream_results=True, yield_per=paquet).execute(requete.order_by(passages.c.id))
            for l in resultat:
                yield l._mapping

    def ids_passages(self, utilisateurs=None, jusqu_a=None):
        """Les numéros des passages (jusqu'à `jusqu_a`) : l'index y voit ceux qui ont été supprimés."""
        requete = select(passages.c.id)
        if utilisateurs is not None:
            requete = requete.where(passages.c.utilisateur.in_(list(utilisateurs)))
        if jusqu_a is not None:
            requete = requete.where(passages.c.id <= jusqu_a)
        with self.moteur.connect() as c:
            return set(c.execute(requete).scalars())

    def signature_passages(self, utilisateurs=None):
        """(nombre de passages, plus grand numéro) : change à chaque ajout, suppression ou document relu."""
        requete = select(func.count(), func.max(passages.c.id))
        if utilisateurs is not None:
            requete = requete.where(passages.c.utilisateur.in_(list(utilisateurs)))
        with self.moteur.connect() as c:
            nombre, plus_grand = c.execute(requete).one()
        return int(nombre), int(plus_grand or 0)

    def textes_passages(self, ids):
        """{id: texte} pour les passages demandés (les meilleurs résultats d'une recherche)."""
        if not ids:
            return {}
        with self.moteur.connect() as c:
            return {l.id: l.texte for l in c.execute(select(passages.c.id, passages.c.texte)
                                                      .where(passages.c.id.in_(list(ids))))}

    def compter_passages(self):
        with self.moteur.connect() as c:
            return [dict(l._mapping) for l in c.execute(
                select(passages.c.source, passages.c.utilisateur, func.count().label("passages"))
                .group_by(passages.c.source, passages.c.utilisateur))]

    def garder_digestion(self, utilisateur, source, famille, concepts, analogie, confiance):
        with self.moteur.begin() as c:
            c.execute(insert(digestions).values(utilisateur=utilisateur, source=source[:500], famille=famille,
                                                concepts=concepts, analogie=analogie, confiance=confiance,
                                                cree_le=maintenant()))

    def modifier_concepts(self, digestion_id, concepts):
        with self.moteur.begin() as c:
            c.execute(update(digestions).where(digestions.c.id == digestion_id).values(concepts=concepts))

    def supprimer_digestion(self, digestion_id):
        with self.moteur.begin() as c:
            c.execute(delete(digestions).where(digestions.c.id == digestion_id))

    def digestions(self, limite=2000):
        with self.moteur.connect() as c:
            return [dict(l._mapping) for l in c.execute(select(digestions).order_by(digestions.c.id.desc())
                                                        .limit(limite))]

    # ---------- Réglages (administration) ----------
    def reglage(self, cle):
        if self.cache_reglages_s:
            garde = self._cache_reglages.get(cle)
            if garde and time.monotonic() - garde[0] < self.cache_reglages_s:
                return garde[1]
        with self.moteur.connect() as c:
            l = c.execute(select(reglages.c.valeur).where(reglages.c.cle == cle)).first()
        valeur = l[0] if l else None
        if self.cache_reglages_s:
            self._cache_reglages[cle] = (time.monotonic(), valeur)
        return valeur

    def reglages(self, prefixe=""):
        with self.moteur.connect() as c:
            return {l.cle: l.valeur for l in c.execute(select(reglages).where(reglages.c.cle.startswith(prefixe)))}

    def definir_reglage(self, cle, valeur):
        with self.moteur.begin() as c:
            c.execute(delete(reglages).where(reglages.c.cle == cle))
            c.execute(insert(reglages).values(cle=cle, valeur=valeur, modifie_le=maintenant()))
        self._cache_reglages.pop(cle, None)

    def supprimer_reglage(self, cle):
        with self.moteur.begin() as c:
            c.execute(delete(reglages).where(reglages.c.cle == cle))
        self._cache_reglages.pop(cle, None)

    # ---------- Visages ----------
    def ajouter_visage(self, utilisateur, empreinte):
        import numpy as np
        with self.moteur.begin() as c:
            c.execute(insert(visages).values(utilisateur=utilisateur, cree_le=maintenant(),
                                             empreinte=np.asarray(empreinte, np.float32).tobytes()))

    def visages_connus(self):
        import numpy as np
        connus = {}
        with self.moteur.connect() as c:
            for l in c.execute(select(visages.c.utilisateur, visages.c.empreinte)):
                connus.setdefault(l.utilisateur, []).append(np.frombuffer(l.empreinte, np.float32))
        return connus

    def oublier_visage(self, utilisateur):
        with self.moteur.begin() as c:
            c.execute(delete(visages).where(visages.c.utilisateur == utilisateur))

    # ---------- Médias ----------
    def sauver_media(self, nom, donnees, type_mime):
        with self.moteur.begin() as c:
            c.execute(delete(medias).where(medias.c.nom == nom))
            c.execute(insert(medias).values(nom=nom, donnees=donnees, type=type_mime, modifie_le=maintenant()))

    def media(self, nom):
        with self.moteur.connect() as c:
            l = c.execute(select(medias.c.donnees, medias.c.type).where(medias.c.nom == nom)).first()
            return (l.donnees, l.type) if l else (None, None)

    def supprimer_media(self, nom):
        with self.moteur.begin() as c:
            c.execute(delete(medias).where(medias.c.nom == nom))


def historique_api(lignes):
    """Messages enregistrés -> historique pour l'API (texte seul, en alternant les rôles)."""
    historique = []
    for l in lignes:
        if historique and historique[-1]["role"] == l["role"]:
            historique[-1]["content"] += "\n\n" + l["texte"]
        else:
            historique.append({"role": l["role"], "content": l["texte"]})
    while historique and historique[-1]["role"] != "assistant":
        historique.pop()          # une question restée sans réponse sera reposée
    return historique
