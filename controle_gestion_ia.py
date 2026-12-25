"""
Contrôle de Gestion IA — un agent "tabula rasa" qui apprend seul à surveiller les écarts budgétaires.

L'agent naît sans aucune connaissance en contrôle de gestion. Il observe chaque ligne
(centre de coûts × période), choisit une décision, reçoit une récompense ou une pénalité,
et range chaque expérience dans sa mémoire profonde (replay memory) pour la réapprendre.

Lancement (l'espace unique d'IA AISSA) :
    pip install -r requirements.txt
    streamlit run controle_gestion_ia.py

Données brutes acceptées quelle que soit leur structure (voir montage.py) : journal comptable,
tableau mensuel avec les mois en colonnes, classeur Budget / Réalisé, tableau par indicateurs…
Elles sont ramenées au format standard : periode, centre, budget, reel, revenus.
"""

import random
from collections import deque

from ia_aissa import chrono

chrono.surveiller_imports()             # temps d'import de pandas, numpy, PyTorch… (tableau de bord de l'administration)

from ia_aissa.reseaux import Paresseux, classe_cerveau_controle, nn, torch   # noqa: E402 — PyTorch au premier usage

np = Paresseux("numpy")                 # numpy et pandas au premier calcul : la page s'ouvre sans les attendre
pd = Paresseux("pandas")

optim = Paresseux("torch.optim")


# ==========================================
# 1. Règles du métier (la "loi du monde" que l'agent doit découvrir)
# ==========================================
ACTIONS = {0: "🚨 Alerte écart", 1: "✅ Statu quo", 2: "✂️ Optimiser coûts"}
SEUIL_ALERTE = 0.10     # écart > 10 % du budget : dérive grave
SEUIL_VIGILANCE = 0.03  # écart > 3 % du budget : dérive modérée
FEATURES = ["ecart_pct", "tendance", "marge_pct", "ratio_cout_revenus"]

# Récompenses selon (situation réelle, décision prise)
RECOMPENSES = {
    "grave":   {0: 10.0, 2: 4.0, 1: -10.0},
    "moderee": {2: 6.0, 0: 2.0, 1: -4.0},
    "normale": {1: 5.0, 2: -1.0, 0: -3.0},
}
DECISION_IDEALE = {"grave": 0, "moderee": 2, "normale": 1}

def generer_donnees_exemple(n_mois=36, seed=42):
    """Données réalistes : saisonnalité, dérives progressives et pics ponctuels."""
    rng = np.random.default_rng(seed)
    centres = {"Production": 120_000, "Commercial": 60_000, "Administration": 35_000, "R&D": 45_000}
    periodes = pd.period_range("2023-01", periods=n_mois, freq="M").astype(str)
    lignes = []
    for centre, base in centres.items():
        debut_derive = rng.integers(n_mois // 4, max(n_mois // 4 + 1, n_mois - 6))
        for i, periode in enumerate(periodes):
            saison = 1 + 0.08 * np.sin(2 * np.pi * i / 12)
            budget = base * saison
            derive = 0.012 * max(0, i - debut_derive)        # dérive qui s'aggrave
            pic = rng.choice([0, 0.18], p=[0.93, 0.07])       # incident ponctuel
            reel = budget * (1 + rng.normal(0, 0.025) + derive + pic)
            revenus = budget * rng.uniform(1.25, 1.45)
            lignes.append((periode, centre, round(budget, 2), round(reel, 2), round(revenus, 2)))
    return pd.DataFrame(lignes, columns=["periode", "centre", "budget", "reel", "revenus"])


def preparer(df):
    """Transforme les chiffres bruts en 'sens' que l'agent peut percevoir."""
    df = df.copy()
    for col in ("budget", "reel", "revenus"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["budget", "reel"])
    df = df[df["budget"] > 0].sort_values(["centre", "periode"]).reset_index(drop=True)

    df["ecart"] = df["reel"] - df["budget"]
    df["ecart_pct"] = df["ecart"] / df["budget"]
    # Sans revenus connus, les indicateurs de marge restent neutres
    df["marge_pct"] = np.where(df["revenus"].isna(), 0.0,
                               np.where(df["revenus"] > 0, (df["revenus"] - df["reel"]) / df["revenus"], -1.0))
    df["ratio_cout_revenus"] = np.where(df["revenus"].isna(), 1.0,
                                        np.where(df["revenus"] > 0, df["reel"] / df["revenus"], 2.0))
    # Tendance : évolution de l'écart sur les 3 dernières périodes du même centre
    moyenne_glissante = df.groupby("centre")["ecart_pct"].transform(lambda s: s.rolling(3, min_periods=1).mean())
    df["tendance"] = moyenne_glissante.groupby(df["centre"]).diff().fillna(0.0)

    df["situation"] = df.apply(classer_situation, axis=1)
    return df


FENETRE_TENDANCE = 12          # la tendance suit les 12 dernières périodes : une dérive récente n'est pas noyée
MIN_HISTOIRE_TEST = 6          # périodes minimum avant de rejouer une prévision pour mesurer la couverture


def prevision_un_pas(y, z=1.96, fenetre=FENETRE_TENDANCE, pas=1, methode="tendance", saison=None):
    """Prévision de la valeur à `pas` périodes d'avance (1 = la suivante) et marge de l'intervalle : saisonnalité
    mensuelle estimée sur tout l'historique (dès 24 périodes), tendance linéaire sur les `fenetre` dernières périodes
    désaisonnalisées. La marge s'élargit avec le pas (incertitude sur la pente).
    methode = "moyenne" : la moyenne des `fenetre` dernières périodes désaisonnalisées, sans pente (série stable).
    saison : 12 coefficients déjà estimés (indice = position dans y modulo 12), par exemple sur tout l'historique
    après une rupture ; sinon estimés ici."""
    y = np.asarray(y, dtype=float)
    n = len(y)
    t = np.arange(n, dtype=float)
    if saison is not None:
        saison = np.asarray(saison, dtype=float)
    elif n >= 24:
        pente, origine = np.polyfit(t, y, 1)
        residus = y - (origine + pente * t)
        saison = np.array([residus[t % 12 == m].mean() for m in range(12)])
    else:
        saison = np.zeros(12)
    corrige = y - saison[t.astype(int) % 12]
    w = min(n, fenetre)
    tw, yw = t[-w:], corrige[-w:]
    cible = n - 1 + pas
    if methode == "moyenne":
        ecart_type = float(yw.std(ddof=1)) if w > 1 else 0.0
        return float(yw.mean() + saison[cible % 12]), float(z * ecart_type * np.sqrt(1 + 1 / w))
    pente, origine = np.polyfit(tw, yw, 1)
    residus = yw - (origine + pente * tw)
    ecart_type = float(np.sqrt((residus ** 2).sum() / max(1, w - 2)))
    prevision = origine + pente * cible + saison[cible % 12]
    marge = z * ecart_type * np.sqrt(1 + 1 / w + (cible - tw.mean()) ** 2 / max(1e-9, ((tw - tw.mean()) ** 2).sum()))
    return float(prevision), float(marge)


# Les méthodes rejouées sur le passé : (fenêtre, méthode de prevision_un_pas) ; None = tout l'historique
METHODES = {"tendance récente (12 périodes)": (FENETRE_TENDANCE, "tendance"),
            "droite sur tout l'historique": (None, "tendance"),
            "moyenne des 12 dernières périodes": (FENETRE_TENDANCE, "moyenne")}


def erreurs_par_methode(y, debut=MIN_HISTOIRE_TEST, pas=1, saison=None):
    """Erreur absolue moyenne de chaque méthode (METHODES), en rejouant le passé avec les seules périodes d'avant.
    Renvoie ({méthode: erreur}, essais) ; ({}, 0) si l'historique est trop court."""
    y = np.asarray(y, dtype=float)
    erreurs = {nom: [] for nom in METHODES}
    for k in range(debut, len(y) - pas + 1):
        for nom, (fenetre, methode) in METHODES.items():
            prevision = prevision_un_pas(y[:k], fenetre=fenetre or k, pas=pas, methode=methode, saison=saison)[0]
            erreurs[nom].append(abs(y[k + pas - 1] - prevision))
    essais = len(erreurs[next(iter(METHODES))])
    return ({nom: float(np.mean(e)) for nom, e in erreurs.items()} if essais else {}), essais


def meilleure_methode(y, saison=None):
    """La méthode qui a le moins erré sur le passé (la tendance récente à égalité, ou si l'historique est trop
    court) : (nom, fenêtre, méthode, {erreurs}, essais)."""
    erreurs, essais = erreurs_par_methode(y, saison=saison)
    nom = min(erreurs, key=lambda m: (erreurs[m], list(METHODES).index(m))) if essais else next(iter(METHODES))
    fenetre, methode = METHODES[nom]
    return nom, fenetre or len(y), methode, erreurs, essais


def erreurs_rejouees(y, debut=MIN_HISTOIRE_TEST):
    """Erreur absolue moyenne, en rejouant le passé, de la tendance récente (12 périodes) et de la droite sur tout
    l'historique : laquelle prévoit le mieux cette série ? Renvoie (erreur récente, erreur tout l'historique, essais)."""
    y = np.asarray(y, dtype=float)
    recentes, globales = [], []
    for k in range(debut, len(y)):
        recentes.append(abs(y[k] - prevision_un_pas(y[:k])[0]))
        globales.append(abs(y[k] - prevision_un_pas(y[:k], fenetre=k)[0]))
    if not recentes:
        return None, None, 0
    return float(np.mean(recentes)), float(np.mean(globales)), len(recentes)


SEUIL_RUPTURE_T = 5.0          # écart entre les deux niveaux, en erreurs types : au-dessous, c'est du bruit
SEUIL_RUPTURE_PART = 0.10      # et au moins 10 % de changement de niveau
SEGMENT_MIN = 4                # chaque côté de la rupture dure au moins 4 périodes


def detecter_rupture(y):
    """Le changement brutal de niveau le plus net d'une série : (indice de la première période du nouveau niveau,
    niveau avant, niveau après, statistique t) ou None. Une dérive lente (pente régulière) n'est pas une rupture :
    la série est d'abord redressée de sa tendance, puis on cherche le point qui sépare le mieux deux niveaux."""
    y = np.asarray(y, dtype=float)
    n = len(y)
    if n < 2 * SEGMENT_MIN:
        return None
    if n >= 24:                                            # la saisonnalité n'est pas une rupture
        t = np.arange(n, dtype=float)
        pente, origine = np.polyfit(t, y, 1)
        residus = y - (origine + pente * t)
        y = y - np.array([residus[t % 12 == m].mean() for m in range(12)])[t.astype(int) % 12]
    meilleure = None
    for k in range(SEGMENT_MIN, n - SEGMENT_MIN + 1):
        a, b = y[:k], y[k:]
        residus = np.concatenate([a - a.mean(), b - b.mean()])
        sd = float(np.sqrt((residus ** 2).sum() / max(1, n - 2)))
        t_stat = abs(b.mean() - a.mean()) / (sd * np.sqrt(1 / len(a) + 1 / len(b))) if sd > 0 else float("inf")
        # une dérive lente donne aussi un écart de niveaux : on exige que chaque côté soit plat (pas de pente forte)
        pentes = [abs(np.polyfit(np.arange(len(c)), c, 1)[0]) * len(c) for c in (a, b)]
        if max(pentes) > 0.5 * abs(b.mean() - a.mean()):
            continue
        # brutal : autour du point, 3 périodes avant / 3 après portent l'essentiel du changement (pas un coude)
        if abs(y[k:k + 3].mean() - y[k - 3:k].mean()) < 0.6 * abs(b.mean() - a.mean()):
            continue
        if meilleure is None or t_stat > meilleure[3]:
            meilleure = (k, float(a.mean()), float(b.mean()), float(t_stat))
    if meilleure is None:
        return None
    k, avant, apres, t_stat = meilleure
    if t_stat < SEUIL_RUPTURE_T or abs(apres - avant) < SEUIL_RUPTURE_PART * max(abs(avant), 1e-9):
        return None
    return meilleure


def ruptures(df):
    """Les ruptures de niveau de chaque centre, avec la période où elles ont eu lieu."""
    lignes = []
    for centre, groupe in df.sort_values("periode").groupby("centre"):
        y = groupe["reel"].to_numpy(dtype=float)
        r = detecter_rupture(y)
        if r:
            k, avant, apres, t_stat = r
            lignes.append({"centre": centre, "a_partir_de": str(groupe["periode"].iloc[k]),
                           "niveau_avant": round(avant, 2), "niveau_apres": round(apres, 2),
                           "variation": f"{(apres - avant) / avant:+.0%}" if avant else "—",
                           "nettete": round(t_stat, 1)})
    return pd.DataFrame(lignes, columns=["centre", "a_partir_de", "niveau_avant", "niveau_apres", "variation",
                                         "nettete"])


SEUIL_SAISON_F = 4.0           # écart des moyennes des mois, rapporté à celui du bruit seul : au-dessus, une vraie saison


def saison_apres_rupture(y, k):
    """La saisonnalité mesurée sur tout l'historique malgré une rupture en k (chaque côté ramené à son propre
    niveau, pour que le saut ne passe pas pour une saison), décalée pour la série coupée y[k:] ; None si
    l'historique a moins de 24 périodes (trop court pour la mesurer)."""
    y = np.asarray(y, dtype=float)
    n = len(y)
    if n < 24:
        return None
    t = np.arange(n, dtype=float)
    residus = np.empty(n)
    for debut, fin in ((0, k), (k, n)):        # chaque côté est plat (detecter_rupture l'exige) : son propre niveau
        residus[debut:fin] = y[debut:fin] - y[debut:fin].mean()   # une droite sur 8 périodes mangerait la saison
    mois = t.astype(int) % 12
    saison = np.array([residus[mois == m].mean() for m in range(12)])
    # une saison réelle : les moyennes des mois s'écartent bien plus que le bruit seul ne le ferait (sinon, reprise
    # sur tout l'historique, elle ne ferait qu'ajouter ce bruit à la prévision)
    bruit = float(((residus - saison[mois]) ** 2).sum() / max(1, n - 12 - 2))
    if saison.var(ddof=1) <= SEUIL_SAISON_F * bruit / (n / 12):
        return None
    return np.roll(saison, -k)                      # indice = position dans y[k:] modulo 12


def depuis_la_rupture_et_saison(y, periodes=None):
    """depuis_la_rupture, plus la saisonnalité de tout l'historique décalée pour la série coupée (None sans
    rupture : la série entière la mesure elle-même)."""
    y = np.asarray(y, dtype=float)
    coupe, mention = depuis_la_rupture(y, periodes)
    return coupe, mention, (saison_apres_rupture(y, len(y) - len(coupe)) if mention else None)


def depuis_la_rupture(y, periodes=None):
    """Après une rupture de niveau, les seules périodes du nouveau niveau (celles d'avant faussent la tendance et
    l'intervalle) : (série à prévoir, mention « prévu depuis la rupture de … » ou "")."""
    y = np.asarray(y, dtype=float)
    r = detecter_rupture(y)
    if not r or len(y) - r[0] < 3:
        return y, ""
    k = r[0]
    quand = str(periodes[k]) if periodes is not None else f"la période {k + 1}"
    return y[k:], f" ; prévu depuis la rupture de {quand} ({len(y) - k} périodes)"


def prevoir_trimestre(df, z=1.96, horizon=3):
    """Les `horizon` périodes suivantes par centre (intervalle qui s'élargit à chaque pas), et la méthode qui a le
    moins erré sur le passé."""
    lignes = []
    for centre, groupe in df.sort_values("periode").groupby("centre"):
        y = groupe["reel"].to_numpy(dtype=float)
        if len(y) < 3:
            continue
        y, rupture, saison = depuis_la_rupture_et_saison(y, groupe["periode"].tolist())   # saison : tout l'historique
        try:
            derniere = pd.Period(str(groupe["periode"].iloc[-1]), freq="M")
        except (ValueError, TypeError):
            derniere = None
        nom, fenetre, methode, erreurs, essais = meilleure_methode(y, saison)   # la méthode qui a le moins erré
        meilleure = nom if essais else "—"
        recente = erreurs.get("tendance récente (12 périodes)")
        globale = erreurs.get("droite sur tout l'historique")
        moyenne = erreurs.get("moyenne des 12 dernières périodes")
        marge_avant = 0.0
        for h in range(1, horizon + 1):
            prevision, marge = prevision_un_pas(y, z, fenetre=fenetre, pas=h, methode=methode, saison=saison)
            couverture, essais_h, rapports = couverture_reelle(y, z, pas=h, fenetre=fenetre, methode=methode,
                                                               saison=saison)
            facteur = facteur_elargissement(couverture, essais_h, rapports)   # même règle que pour le mois suivant
            marge = max(marge * facteur, marge_avant)          # l'incertitude ne rétrécit jamais avec le pas
            marge_avant = marge
            lignes.append((str(derniere + h) if derniere is not None else f"+{h}", centre, h, round(prevision, 2),
                           round(prevision - marge, 2), round(prevision + marge, 2),
                           round(recente, 2) if essais else None, round(globale, 2) if essais else None,
                           round(moyenne, 2) if essais else None, meilleure,
                           (f"{couverture:.0%} sur {essais_h} essai(s)"
                            + (f" — intervalle élargi ×{facteur:.2f}" if facteur > 1 else ""))
                           + rupture if essais_h else "historique trop court" + rupture))
    return pd.DataFrame(lignes, columns=["periode", "centre", "pas", "prevision", "bas_95", "haut_95",
                                         "erreur_recente", "erreur_historique", "erreur_moyenne", "meilleure_methode",
                                         "couverture_reelle"])


def couverture_reelle(y, z=1.96, pas=1, fenetre=FENETRE_TENDANCE, methode="tendance", saison=None):
    """Rejoue le passé : chaque période (après MIN_HISTOIRE_TEST) est prévue `pas` périodes à l'avance avec les
    seules périodes d'avant. Renvoie (part des réalisés tombés dans l'intervalle, nombre d'essais,
    rapports |erreur| / marge)."""
    y = np.asarray(y, dtype=float)
    rapports = []
    for k in range(MIN_HISTOIRE_TEST, len(y) - pas + 1):
        prevision, marge = prevision_un_pas(y[:k], z, fenetre=min(fenetre, k), pas=pas, methode=methode, saison=saison)
        reel = y[k + pas - 1]
        rapports.append(abs(reel - prevision) / marge if marge > 0 else (0.0 if reel == prevision else np.inf))
    if not rapports:
        return None, 0, []
    return float(np.mean(np.array(rapports) <= 1)), len(rapports), rapports


def facteur_elargissement(couverture, essais, rapports):
    """Intervalle trop étroit sur le passé (moins de 95 % des réalisés dedans, sur au moins 10 essais) : le facteur
    qui y aurait mis 95 % d'entre eux ; sinon 1."""
    if essais < 10 or couverture >= 0.95:
        return 1.0
    return max(1.0, float(np.quantile([r for r in rapports if np.isfinite(r)] or [1.0], 0.95)))


def prevoir(df, z=1.96):
    """Prévision du réalisé de la période suivante, par centre : saisonnalité mensuelle (dès 24 périodes), tendance
    sur les 12 dernières périodes (robuste aux dérives), intervalle de confiance à 95 %. La couverture réelle de
    l'intervalle est mesurée en rejouant le passé ; s'il s'est montré trop étroit (moins de 95 % des réalisés
    dedans, sur au moins 10 essais), il est élargi d'après les erreurs constatées. Après une rupture de niveau,
    seules les périodes du nouveau niveau servent."""
    lignes = []
    for centre, groupe in df.sort_values("periode").groupby("centre"):
        y = groupe["reel"].to_numpy(dtype=float)
        if len(y) < 3:
            continue
        y, rupture, saison = depuis_la_rupture_et_saison(y, groupe["periode"].tolist())   # saison : tout l'historique
        n = len(y)
        nom, fenetre, methode, _, _ = meilleure_methode(y, saison)   # séance du 25/12/2026 : la méthode qui erre le moins
        prevision, marge = prevision_un_pas(y, z, fenetre=fenetre, methode=methode, saison=saison)
        couverture, essais, rapports = couverture_reelle(y, z, fenetre=fenetre, methode=methode, saison=saison)
        elargi = ""
        facteur = facteur_elargissement(couverture, essais, rapports)
        if facteur > 1:
            marge *= facteur
            elargi = f" — intervalle élargi ×{facteur:.2f}"
        try:
            suivante = str(pd.Period(str(groupe["periode"].iloc[-1]), freq="M") + 1)
        except (ValueError, TypeError):
            suivante = "suivante"
        lignes.append((suivante, centre, round(prevision, 2), round(prevision - marge, 2), round(prevision + marge, 2),
                       "oui" if n >= 24 else "oui (tout l'historique, malgré la rupture)" if saison is not None
                       else "non (moins de 24 périodes)",
                       (f"{couverture:.0%} sur {essais} essai(s){elargi}" if essais else "historique trop court")
                       + rupture))
    return pd.DataFrame(lignes, columns=["periode", "centre", "prevision", "bas_95", "haut_95", "saisonnalite",
                                         "couverture_reelle"])


def classer_situation(ligne):
    e, t = ligne["ecart_pct"], ligne["tendance"]
    if e > SEUIL_ALERTE or (e > SEUIL_VIGILANCE and t > 0.03):
        return "grave"
    if e > SEUIL_VIGILANCE:
        return "moderee"
    return "normale"


def etats(df):
    return np.clip(df[FEATURES].to_numpy(dtype=np.float32), -3, 3)


# ==========================================
# 2. L'univers de l'agent
# ==========================================
class ControleGestionEnv:
    """Chaque épisode parcourt les lignes dans un ordre aléatoire."""

    def __init__(self, df):
        self.etats = etats(df)
        self.situations = df["situation"].tolist()
        self.ordre = []
        self.pos = 0

    def reset(self):
        self.ordre = np.random.permutation(len(self.etats))
        self.pos = 0
        return self.etats[self.ordre[0]]

    def step(self, action):
        reward = RECOMPENSES[self.situations[self.ordre[self.pos]]][action]
        self.pos += 1
        done = self.pos >= len(self.ordre)
        next_state = self.etats[self.ordre[min(self.pos, len(self.ordre) - 1)]]
        return next_state, reward, done


# ==========================================
# 3. Le cerveau vide et la mémoire profonde
# ==========================================
def Cerveau(n_entrees=None, n_actions=None):
    """Un cerveau né vide (classe créée au premier usage : voir ia_aissa/reseaux.py)."""
    classe = classe_cerveau_controle(len(FEATURES), len(ACTIONS))
    return classe(n_entrees or len(FEATURES), n_actions or len(ACTIONS))


class MemoireProfonde:
    def __init__(self, capacite=10_000):
        self.buffer = deque(maxlen=capacite)

    def stocker(self, *experience):
        self.buffer.append(experience)

    def echantillon(self, taille):
        s, a, r, s2, d, m = zip(*random.sample(self.buffer, taille))
        return (torch.tensor(np.array(s)), torch.tensor(a), torch.tensor(r, dtype=torch.float32),
                torch.tensor(np.array(s2)), torch.tensor(d, dtype=torch.float32), torch.tensor(np.array(m)))

    def __len__(self):
        return len(self.buffer)


# ==========================================
# 3 bis. Méta-intelligence : Sutton (curiosité), Dalio (conseil pondéré par la crédibilité),
#        Hofstadter / GEB (boucle étrange : l'agent apprend à juger sa propre pensée)
# ==========================================
N_CERVEAUX = 5
STATUTS = {"sur": "✅ Sûr", "confirmer": "🟡 À confirmer", "doute": "🤔 Je ne sais pas"}


class Conseil:
    """Plusieurs cerveaux nés vides, chacun formé sur une partie différente de la mémoire (bootstrap).
    Leur désaccord mesure ce que l'agent ignore ; leur crédibilité pondère leur vote (Dalio)."""

    def __init__(self, n=N_CERVEAUX):
        self.cerveaux = [Cerveau() for _ in range(n)]
        self.credibilite = np.ones(n) / n
        self.meta = nn.Sequential(nn.Linear(len(FEATURES) + 2, 32), nn.ReLU(), nn.Linear(32, 1))

    def votes(self, x):
        with torch.no_grad():
            return torch.stack([c(x) for c in self.cerveaux])          # (cerveaux, lignes, actions)

    def deliberer(self, x):
        q = self.votes(x)
        choix = q.argmax(-1).numpy()                                    # (cerveaux, lignes)
        poids = np.zeros((x.shape[0], len(ACTIONS)))
        for k in range(len(self.cerveaux)):
            poids[np.arange(x.shape[0]), choix[k]] += self.credibilite[k]
        poids /= poids.sum(1, keepdims=True)
        decision = poids.argmax(1)
        accord = poids.max(1)                                           # 1 = unanimité
        marge = torch.softmax(q.mean(0), -1).max(-1).values.numpy()
        return decision, accord, marge

    def desaccord(self, x):
        return 1 - self.deliberer(x)[1]

    def entree_meta(self, x, accord, marge):
        return torch.cat([x, torch.tensor(accord, dtype=torch.float32)[:, None],
                          torch.tensor(marge, dtype=torch.float32)[:, None]], 1)

    def auto_evaluation(self, x):
        """La boucle étrange : l'agent estime la probabilité que sa propre décision soit juste."""
        decision, accord, marge = self.deliberer(x)
        with torch.no_grad():
            p = torch.sigmoid(self.meta(self.entree_meta(x, accord, marge))).squeeze(1).numpy()
        return decision, p, accord

    def state_dict(self):
        return {"cerveaux": [c.state_dict() for c in self.cerveaux], "credibilite": self.credibilite.tolist(),
                "meta": self.meta.state_dict()}


def statut(p):
    return STATUTS["sur"] if p >= 0.8 else STATUTS["confirmer"] if p >= 0.5 else STATUTS["doute"]


def entrainer(df, n_episodes=30, gamma=0.5, lr=1e-3, batch=64, seed=0, curiosite=1.0, callback=None):
    """Bootstrapped DQN + bonus de curiosité + méta-cerveau qui apprend des erreurs de l'agent."""
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)
    env = ControleGestionEnv(df)
    conseil = Conseil()
    cibles = [Cerveau() for _ in conseil.cerveaux]
    for c, t in zip(conseil.cerveaux, cibles):
        t.load_state_dict(c.state_dict())
    optimiseurs = [optim.Adam(c.parameters(), lr=lr) for c in conseil.cerveaux]
    opt_meta = optim.Adam(conseil.meta.parameters(), lr=3e-3)
    memoire = MemoireProfonde()
    epsilon, eps_min = 0.5, 0.02
    eps_decay = (eps_min / epsilon) ** (1 / max(1, n_episodes * 0.6))
    historique, journal, pas = [], [], 0
    tous_etats = torch.from_numpy(etats(df))
    ideal = df["situation"].map(DECISION_IDEALE).to_numpy()

    for episode in range(n_episodes):
        etat, total, bonus_total, done = env.reset(), 0.0, 0.0, False
        guide = random.randrange(len(conseil.cerveaux))                # exploration profonde : un cerveau mène l'épisode
        beta = curiosite * (1 - episode / n_episodes)                   # la curiosité s'apaise avec l'expérience
        while not done:
            x = torch.from_numpy(etat)
            if random.random() < epsilon:
                action = random.randrange(len(ACTIONS))
            else:
                with torch.no_grad():
                    action = int(conseil.cerveaux[guide](x).argmax())
            etat_suivant, reward, done = env.step(action)
            bonus = beta * float(conseil.desaccord(x[None])[0])         # récompense intrinsèque : la curiosité
            masque = (np.random.rand(len(conseil.cerveaux)) < 0.5).astype(np.float32)
            memoire.stocker(etat, action, reward + bonus, etat_suivant, done, masque)
            etat, total, bonus_total, pas = etat_suivant, total + reward, bonus_total + bonus, pas + 1

            if len(memoire) >= batch:
                s, a, r, s2, d, m = memoire.echantillon(batch)
                for k, (c, t, o) in enumerate(zip(conseil.cerveaux, cibles, optimiseurs)):
                    with torch.no_grad():
                        objectif = r + gamma * t(s2).max(1).values * (1 - d)
                    prediction = c(s).gather(1, a.unsqueeze(1)).squeeze(1)
                    perte = (nn.functional.smooth_l1_loss(prediction, objectif, reduction="none") * m[:, k]).mean()
                    o.zero_grad(); perte.backward(); o.step()
            if pas % 200 == 0:
                for c, t in zip(conseil.cerveaux, cibles):
                    t.load_state_dict(c.state_dict())

        epsilon = max(eps_min, epsilon * eps_decay)
        # Dalio : chaque cerveau gagne en crédibilité selon ses résultats
        votes = conseil.votes(tous_etats).argmax(-1).numpy()
        justesse = (votes == ideal).mean(1)
        conseil.credibilite = np.exp(8 * justesse) / np.exp(8 * justesse).sum()
        # GEB : le méta-cerveau apprend à reconnaître quand l'agent se trompe
        decision, accord, marge = conseil.deliberer(tous_etats)
        juste = torch.tensor((decision == ideal).astype(np.float32))
        entree = conseil.entree_meta(tous_etats, accord, marge)
        for _ in range(30):
            perte_meta = nn.functional.binary_cross_entropy_with_logits(conseil.meta(entree).squeeze(1), juste)
            opt_meta.zero_grad(); perte_meta.backward(); opt_meta.step()
        erreurs = int((decision != ideal).sum())
        journal.append({"episode": episode + 1, "erreurs": erreurs,
                        "confusions": pd.Series([f"{ACTIONS[i]} → {ACTIONS[d]}" for i, d in zip(ideal, decision) if i != d])
                        .value_counts().head(3).to_dict()})
        precision = float((decision == ideal).mean())
        historique.append({"episode": episode + 1, "recompense": total, "curiosite": bonus_total,
                           "epsilon": epsilon, "precision": precision, "desaccord": float((1 - accord).mean())})
        if callback:
            callback(episode + 1, n_episodes, historique[-1])

    return conseil, pd.DataFrame(historique), journal


def decider(conseil, df):
    decision, p, _ = conseil.auto_evaluation(torch.from_numpy(etats(df)))
    return decision, p


def principes_decouverts(conseil, df):
    """Dalio + GEB : l'agent décrit lui-même les règles qu'il a découvertes, en balayant l'écart budgétaire."""
    base = np.median(etats(df), axis=0)
    principes = []
    for tendance, contexte in ((0.0, "quand l'écart est stable"), (0.05, "quand l'écart s'aggrave vite")):
        grille = np.linspace(-0.2, 0.4, 241)
        x = np.tile(base, (len(grille), 1)).astype(np.float32)
        x[:, 0], x[:, 1] = grille, tendance
        decision, _, _ = conseil.deliberer(torch.from_numpy(x))
        for i in range(1, len(grille)):
            if decision[i] != decision[i - 1]:
                principes.append(f"{contexte.capitalize()}, au-delà d'un écart de {grille[i]:+.1%}, "
                                 f"je passe de « {ACTIONS[decision[i - 1]]} » à « {ACTIONS[decision[i]]} ».")
    return principes


def curiosites(df, n=8):
    """Ce qui intrigue l'agent : des écarts inhabituels pour leur centre, même sous les seuils d'alerte."""
    z = df.groupby("centre")["ecart_pct"].transform(lambda s: (s - s.mean()) / (s.std() or 1))
    intrigant = df.assign(singularite=z.abs())
    intrigant = intrigant[(intrigant["singularite"] > 1.5) & (intrigant["situation"] != "grave")]
    return intrigant.sort_values("singularite", ascending=False).head(n)


# ==========================================
# 4. Le tableau de bord (Streamlit)
# ==========================================
def main():
    """L'application tient désormais dans un seul espace : l'alien IA AISSA et une ligne de conversation.
    Le contrôle de gestion s'y fait en déposant un fichier de chiffres dans la conversation."""
    from ia_aissa.interface import application
    application()


if __name__ == "__main__":
    main()
