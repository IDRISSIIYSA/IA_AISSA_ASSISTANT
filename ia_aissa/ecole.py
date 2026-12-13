"""
L'école d'IA AISSA : chaque matière génère des exercices, et un cerveau né vide apprend seul,
par essais et récompenses (+1 bonne réponse, -1 mauvaise), avec une mémoire de ses expériences.

Les bonnes réponses viennent des règles de connaissances.py : IA AISSA ne lit pas les règles,
elle les découvre en se trompant puis en se corrigeant.
"""

import io
import itertools
import random
import re
import unicodedata
import zlib
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np

from .reseaux import classe_cerveau_ecole, nn, torch      # PyTorch importé au premier usage seulement

from . import connaissances as K
from .langues import LANGUES

DOSSIER_CERVEAUX = Path(__file__).resolve().parent / "cerveaux"
DIM_TEXTE = 512


# ==========================================
# Perception du texte : mots et paires de mots -> vecteur (hachage)
# ==========================================
def mots(texte):
    """Mots en minuscules, sans accents ; garde les lettres arabes (darija et arabe) comme les lettres latines."""
    texte = "".join(c for c in unicodedata.normalize("NFD", texte.lower()) if unicodedata.category(c) != "Mn")
    return [m for m in re.split(r"[\W_]+", texte) if len(m) > 1]


def vectoriser(texte, dim=DIM_TEXTE):
    v = np.zeros(dim, dtype=np.float32)
    m = mots(texte)
    for jeton in m + [a + "_" + b for a, b in zip(m, m[1:])]:
        v[zlib.crc32(jeton.encode()) % dim] += 1.0
    n = np.linalg.norm(v)
    return v / n if n else v


def vectoriser_caracteres(texte, dim=DIM_TEXTE):
    """Trigrammes de caractères : reconnaît une langue à ses sons écrits, même sur un mot inconnu."""
    t = f"  {texte.lower()}  "
    v = np.zeros(dim, dtype=np.float32)
    for i in range(len(t) - 2):
        v[zlib.crc32(t[i:i + 3].encode()) % dim] += 1.0
    n = np.linalg.norm(v)
    return v / n if n else v


def vectoriser_mixte(texte):
    """Mots et lettres à la fois : comprend le français comme l'arabe, les mots connus comme les nouveaux."""
    return np.concatenate([vectoriser(texte), vectoriser_caracteres(texte)])


def exercice_langue(rng, categories):
    """Un extrait de phrase (2 mots ou plus) : il faut deviner la langue."""
    y = int(rng.integers(len(categories)))
    m = categories[y][int(rng.integers(len(categories[y])))].split()
    debut = int(rng.integers(0, max(1, len(m) - 1)))
    extrait = " ".join(m[debut:debut + int(rng.integers(2, len(m) + 1))])
    return vectoriser_caracteres(extrait), y, extrait


BRUIT = ["", "", " pour 3 500 dh", " le 12 mars", " facture n° 245", " exercice 2026", " selon pièce jointe",
         " montant 18 000 dirhams", " à casablanca", " du mois dernier"]
PREFIXES = ["", "", "opération : ", "enregistrement de ", "comptabiliser ", "question : ", "cas : "]


def exercice_texte(rng, categories, perception=None):
    """Tire une formulation au hasard, ajoute du bruit et retire parfois un mot."""
    perception = perception or vectoriser
    y = int(rng.integers(len(categories)))
    phrase = categories[y][int(rng.integers(len(categories[y])))]
    m = phrase.split()
    if len(m) > 3 and rng.random() < 0.3:
        del m[int(rng.integers(len(m)))]
    texte = PREFIXES[int(rng.integers(len(PREFIXES)))] + " ".join(m) + BRUIT[int(rng.integers(len(BRUIT)))]
    return perception(texte), y, texte


# ==========================================
# Les matières
# ==========================================
@dataclass
class Matiere:
    cle: str
    nom: str
    domaine: str
    actions: list
    dim: int
    generer: Callable          # rng -> (vecteur, bonne_reponse, énoncé lisible)
    texte: bool = False
    note: str = ""
    perception: Callable = vectoriser
    exemples: list = None      # matières textuelles : formulations connues pour chaque réponse


def _matiere_texte(cle, nom, domaine, dictionnaire, note, libelle=lambda k, v: k, perception=None):
    """Par défaut, le cerveau lit les mots ET les lettres : il comprend le français, l'arabe et la darija
    (écrite en lettres latines ou arabes), même avec des fautes ou des variantes d'orthographe."""
    noms = list(dictionnaire)
    categories = [dictionnaire[k] if isinstance(dictionnaire[k], list) else dictionnaire[k][1] for k in noms]
    actions = [libelle(k, dictionnaire[k]) for k in noms]
    perception = perception or vectoriser_mixte
    dim = 2 * DIM_TEXTE if perception is vectoriser_mixte else DIM_TEXTE
    return Matiere(cle, nom, domaine, actions, dim, lambda rng: exercice_texte(rng, categories, perception),
                   True, note, perception, categories)


def _ir(rng):
    revenu = float(np.exp(rng.uniform(np.log(15_000), np.log(600_000))))
    return np.array([revenu / 200_000, np.log(revenu) / 13], np.float32), K.tranche_ir(revenu), \
        f"Revenu net imposable annuel : {revenu:,.0f} DH"


def _is(rng):
    benefice = float(np.exp(rng.uniform(np.log(1e5), np.log(1e9)))) * (1 if rng.random() > 0.15 else -1)
    y = 0 if benefice <= 0 else (2 if benefice >= K.SEUIL_IS else 1)
    return np.array([np.sign(benefice), np.log10(abs(benefice)) / 9], np.float32), y, \
        f"Bénéfice fiscal : {benefice:,.0f} DH"


def _paie(rng):
    brut = float(rng.uniform(3_000, 12_000))
    y = int(brut > K.PLAFOND_CNSS_MENSUEL)
    return np.array([brut / 10_000], np.float32), y, f"Salaire brut mensuel : {brut:,.0f} DH"


def _rh(rng):
    absent, turnover, hsup, satisf = rng.uniform(0, 12), rng.uniform(0, 30), rng.uniform(0, 20), rng.uniform(2, 10)
    if absent > 6 or satisf < 5:
        y = 1
    elif turnover > 15:
        y = 2
    elif hsup > 10:
        y = 3
    else:
        y = 0
    return np.array([absent / 10, turnover / 20, hsup / 10, satisf / 10], np.float32), y, \
        f"Absentéisme {absent:.1f} %, turnover {turnover:.1f} %, heures sup {hsup:.1f} %, satisfaction {satisf:.1f}/10"


def _stock(rng):
    demande, delai, securite = rng.uniform(5, 50), rng.uniform(2, 20), rng.uniform(0, 300)
    point = demande * delai + securite
    stock = rng.uniform(0.3, 1.7) * point
    return np.array([stock / point, demande / 50, delai / 20, securite / 300], np.float32), int(stock <= point), \
        f"Stock {stock:.0f} u, demande {demande:.0f} u/jour, délai {delai:.0f} j, stock de sécurité {securite:.0f} u"


def _van(rng):
    investissement = rng.uniform(100_000, 1_000_000)
    flux = rng.uniform(0.1, 0.35, 5) * investissement
    taux = rng.uniform(0.03, 0.15)
    y = int(K.calculer_van(investissement, flux, taux)["van"] > 0)
    return np.array([*(flux / investissement), taux * 5], np.float32), y, \
        f"Investissement {investissement:,.0f} DH, flux {', '.join(f'{f:,.0f}' for f in flux)}, taux {taux:.1%}"


def _ratios(rng):
    liquidite, autonomie, rentabilite = rng.uniform(0.5, 2.5), rng.uniform(0.05, 0.7), rng.uniform(-0.15, 0.2)
    if liquidite < 1 or autonomie < 0.15 or rentabilite < -0.05:
        y = 2
    elif liquidite >= 1.2 and autonomie >= 0.3 and rentabilite > 0:
        y = 0
    else:
        y = 1
    return np.array([liquidite / 2, autonomie * 2, rentabilite * 5], np.float32), y, \
        f"Liquidité générale {liquidite:.2f}, autonomie financière {autonomie:.0%}, rentabilité nette {rentabilite:.1%}"


def _placements(rng):
    r1, n1, r2, n2 = rng.uniform(0.01, 0.08), rng.integers(1, 15), rng.uniform(0.01, 0.08), rng.integers(1, 15)
    y = int((1 + r2) ** n2 > (1 + r1) ** n1)
    return np.array([r1 * 10, n1 / 10, r2 * 10, n2 / 10, (n1 * np.log1p(r1) - n2 * np.log1p(r2)) * 5], np.float32), y, \
        f"Placement A : {r1:.2%} pendant {n1} ans ; placement B : {r2:.2%} pendant {n2} ans"


def _seuil(rng):
    prix = rng.uniform(50, 500)
    cvu = prix * rng.uniform(0.3, 0.95)
    charges_fixes = rng.uniform(1e5, 2e6)
    volume = rng.uniform(1e3, 5e4)
    y = int(volume * (prix - cvu) > charges_fixes)
    return np.array([prix / 500, cvu / prix, charges_fixes / 2e6, volume / 5e4,
                     volume * (prix - cvu) / 2e6], np.float32), y, \
        f"Prix {prix:.0f} DH, coût variable {cvu:.0f} DH, charges fixes {charges_fixes:,.0f} DH, volume {volume:,.0f}"


def _politique_monetaire(rng):
    inflation, ecart_production = rng.uniform(-0.5, 7), rng.uniform(-4, 3)
    if inflation > 3 and ecart_production >= -1:
        y = 0
    elif inflation < 1.5 or (ecart_production < -2 and inflation < 2.5):
        y = 2
    else:
        y = 1
    return np.array([inflation / 5, ecart_production / 3], np.float32), y, \
        f"Inflation {inflation:.1f} %, écart de production {ecart_production:+.1f} %"


def _ecarts(rng):
    from controle_gestion_ia import DECISION_IDEALE, classer_situation
    ecart, tendance = rng.normal(0.03, 0.08), rng.normal(0, 0.03)
    y = DECISION_IDEALE[classer_situation({"ecart_pct": ecart, "tendance": tendance})]
    return np.array([ecart * 5, tendance * 20], np.float32), y, f"Écart budgétaire {ecart:+.1%}, tendance {tendance:+.1%}"


def _forme_juridique(rng):
    associes = int(rng.choice([1, 1, 1, 2, 3, 4, 5, 8, 20, 60]))
    services = int(rng.random() < 0.5)
    ca = float(np.exp(rng.uniform(np.log(5e4), np.log(2e7))))
    levee_fonds = int(rng.random() < 0.3)
    plafond = K.PLAFOND_AE["services" if services else "commerce"]
    if associes == 1:
        y = 0 if ca <= plafond and not levee_fonds else 1
    elif associes > K.ASSOCIES_MAX_SARL or (associes >= K.ACTIONNAIRES_MIN_SA and levee_fonds):
        y = 3
    else:
        y = 2
    return np.array([min(associes, 60) / 10, associes == 1, services, np.log10(ca) / 7, ca / plafond / 10, levee_fonds],
                    np.float32), y, \
        f"{associes} associé(s), {'services' if services else 'commerce'}, CA prévu {ca:,.0f} DH" + \
        (", besoin de lever des fonds" if levee_fonds else "")


def _cycle_de_vie(rng):
    croissance, part_marche = rng.uniform(-30, 60), rng.uniform(0, 40)
    if croissance < -5:
        y = 3
    elif croissance > 20:
        y = 0 if part_marche < 5 else 1
    elif part_marche < 5:
        y = 0
    else:
        y = 2
    return np.array([croissance / 30, part_marche / 20], np.float32), y, \
        f"Croissance des ventes {croissance:+.0f} %, part de marché {part_marche:.0f} %"


def _wilson(rng):
    demande, cout_commande, stockage = rng.uniform(500, 50_000), rng.uniform(50, 2_000), rng.uniform(1, 50)
    optimale = K.quantite_wilson(demande, cout_commande, stockage)["quantite_economique"]
    proposee = optimale * float(np.exp(rng.uniform(np.log(0.4), np.log(2.5))))
    y = 0 if proposee < 0.85 * optimale else (2 if proposee > 1.15 * optimale else 1)
    return np.array([np.log(demande) / 10, np.log(cout_commande) / 7, np.log(stockage) / 4,
                     np.log(proposee) / 9], np.float32), y, \
        f"Demande {demande:,.0f} u/an, coût d'une commande {cout_commande:,.0f} DH, stockage {stockage:.1f} DH/u/an, " \
        f"commande proposée {proposee:,.0f} u"


def _bcg(rng):
    croissance, part = rng.uniform(-0.05, 0.30), float(np.exp(rng.uniform(np.log(0.1), np.log(5))))
    y = ["Vedette", "Vache à lait", "Dilemme", "Poids mort"].index(K.position_bcg(croissance, part))
    return np.array([croissance * 5, np.log(part)], np.float32), y, \
        f"Croissance du marché {croissance:.0%}, part de marché relative {part:.2f}"


def _credit(rng):
    revenu = rng.uniform(4_000, 40_000)
    capital, taux, duree = rng.uniform(20_000, 1_500_000), rng.uniform(0.04, 0.09), int(rng.choice([60, 120, 180, 240, 300]))
    autres = rng.uniform(0, 0.25) * revenu
    m = K.mensualite_credit(capital, taux, duree)["mensualite"]
    ratio = (m + autres) / revenu
    y = 0 if ratio <= 0.33 else (1 if ratio <= 0.40 else 2)
    return np.array([ratio * 2, revenu / 40_000, np.log(capital) / 14], np.float32), y, \
        f"Revenu {revenu:,.0f} DH/mois, crédit {capital:,.0f} DH à {taux:.1%} sur {duree} mois, autres charges {autres:,.0f} DH"


def _fractions(rng):
    a, b, c, d = (int(v) for v in rng.integers(1, 13, 4))
    if rng.random() < 0.15:
        k = int(rng.integers(2, 4))
        c, d = a * k, b * k                                           # fractions égales
    diff = a / b - c / d
    y = 1 if abs(diff) < 1e-9 else (0 if diff > 0 else 2)
    return np.array([a / 12, b / 12, c / 12, d / 12, np.log(a / b), np.log(c / d)], np.float32), y, \
        f"Comparer {a}/{b} et {c}/{d}"


def _discriminant(rng):
    a = int(rng.choice([v for v in range(-6, 7) if v]))
    if rng.random() < 0.25:
        r = int(rng.integers(-5, 6))
        b, c = -2 * a * r, a * r * r                                  # racine double
    else:
        b, c = int(rng.integers(-12, 13)), int(rng.integers(-12, 13))
    delta = b * b - 4 * a * c
    y = 2 if delta > 0 else (1 if delta == 0 else 0)
    return np.array([a / 6, b / 12, c / 12, b * b / 144, a * c / 72, np.sign(delta) * np.log1p(abs(delta)) / 6],
                    np.float32), y, f"Équation {a}x² {b:+d}x {c:+d} = 0"


def _derivee(rng):
    a = float(rng.choice([-1, 1]) * rng.uniform(0.2, 3))
    b, x0 = float(rng.uniform(-6, 6)), float(rng.uniform(-4, 4))
    if rng.random() < 0.2:
        x0 = -b / (2 * a)                                             # au sommet de la parabole
    pente = 2 * a * x0 + b
    y = 1 if abs(pente) < 0.05 else (0 if pente > 0 else 2)
    return np.array([a / 3, b / 6, x0 / 4, a * x0 / 6, pente / 10], np.float32), y, \
        f"f(x) = {a:.2f}x² {b:+.2f}x : sens de variation en x = {x0:.2f}"


def _suites(rng):
    u0 = float(rng.uniform(1, 20))
    genre = int(rng.integers(3))
    if genre == 0:
        r = float(rng.choice([-1, 1]) * rng.uniform(0.5, 5))
        termes = [u0 + n * r for n in range(4)]
    elif genre == 1:
        q = float(rng.choice([rng.uniform(0.3, 0.8), rng.uniform(1.3, 3)]))
        termes = [u0 * q ** n for n in range(4)]
    else:
        termes = list(u0 + np.cumsum(rng.uniform(-5, 8, 4)) * rng.uniform(0.5, 2))
    t = np.array(termes)
    d, q = np.diff(t), t[1:] / np.where(t[:-1] == 0, 1e-9, t[:-1])
    return np.array([*(t / np.abs(t).max()), np.std(d) / (np.abs(d).mean() + 1e-9), np.std(q) / (np.abs(q).mean() + 1e-9)],
                    np.float32), genre, f"Suite : {', '.join(f'{v:.2f}' for v in termes)}"


def _mouvement(rng):
    v1 = float(rng.uniform(6, 30))
    genre = int(rng.integers(3))
    a = 0.0 if genre == 0 else (rng.uniform(1, 5) if genre == 1 else -rng.uniform(1, v1 / 3))
    vitesses = [v1 + a * t for t in range(3)]
    return np.array([v / 30 for v in vitesses] + [(vitesses[2] - vitesses[0]) / 10], np.float32), genre, \
        f"Vitesses relevées chaque seconde : {', '.join(f'{v:.1f}' for v in vitesses)} m/s"


def _ph(rng):
    ph = float(rng.choice([rng.uniform(0, 14), 7.0])) if rng.random() < 0.2 else float(rng.uniform(0, 14))
    y = 1 if abs(ph - 7) < 1e-9 else (0 if ph < 7 else 2)
    return np.array([ph / 14, (ph - 7) / 7, float(abs(ph - 7) < 1e-9)], np.float32), y, f"Solution de pH {ph:.2f} (25 °C)"


def _elasticite(rng):
    dp = float(rng.choice([-1, 1]) * rng.uniform(1, 20))
    e = float(rng.choice([rng.uniform(-3, -1.05), -1.0, rng.uniform(-0.95, -0.05)]))
    dq = e * dp
    y = 1 if abs(abs(e) - 1) < 1e-9 else (0 if abs(e) > 1 else 2)
    return np.array([dp / 20, dq / 60, np.log(abs(dq / dp)), float(abs(abs(e) - 1) < 1e-9)], np.float32), y, \
        f"Le prix varie de {dp:+.1f} %, la quantité demandée de {dq:+.1f} %"


def _genetique(rng):
    """Croisement de deux parents (allèle A dominant, a récessif) : part des descendants au phénotype dominant."""
    genotypes = ["AA", "Aa", "aa"]
    p1, p2 = int(rng.integers(3)), int(rng.integers(3))
    part_a = [0.0, 0.5, 1.0]                                   # proportion d'allèles récessifs a chez le parent
    dominant = 1 - part_a[p1] * part_a[p2]
    y = {1.0: 0, 0.75: 1, 0.5: 2, 0.0: 3}[dominant]
    return np.array([part_a[p1], part_a[p2], part_a[p1] * part_a[p2]], np.float32), y, \
        f"Croisement {genotypes[p1]} × {genotypes[p2]} : part des descendants au phénotype dominant ?"


def _probabilite(rng):
    rouges, bleues = int(rng.integers(0, 11)), int(rng.integers(0, 11))
    if rouges + bleues == 0:
        bleues = 1
    if rng.random() < 0.15:
        bleues = rouges = max(1, rouges)                       # cas équiprobable
    p = rouges / (rouges + bleues)
    y = 0 if p == 0 else 4 if p == 1 else 2 if p == 0.5 else (1 if p < 0.5 else 3)
    return np.array([rouges / 10, bleues / 10, np.log1p(rouges) - np.log1p(bleues), float(rouges == 0),
                     float(bleues == 0), float(rouges == bleues)], np.float32), y, \
        f"Urne : {rouges} boule(s) rouge(s) et {bleues} bleue(s). Tirer une rouge est…"


def _ohm(rng):
    tension, resistance = float(np.exp(rng.uniform(np.log(0.5), np.log(400)))), float(np.exp(rng.uniform(np.log(1), np.log(5000))))
    intensite = tension / resistance
    y = 0 if intensite < 0.1 else 1 if intensite < 1 else 2 if intensite < 10 else 3
    return np.array([np.log10(tension) / 3, np.log10(resistance) / 4, np.log10(intensite) / 3], np.float32), y, \
        f"Tension {tension:.1f} V aux bornes d'une résistance de {resistance:.0f} Ω : intensité I = U / R ?"


def _limites(rng):
    """Limite en +∞ d'une fraction rationnelle : on compare les degrés et le signe des termes de plus haut degré."""
    p, q = int(rng.integers(0, 4)), int(rng.integers(0, 4))
    a, b = int(rng.choice([-5, -3, -2, -1, 1, 2, 3, 4, 7])), int(rng.choice([1, 2, 3, 5]))
    if rng.random() < 0.5:
        b = -b
    signe = 1 if a * b > 0 else -1
    y = 0 if p < q else 1 if p == q else (2 if signe > 0 else 3)
    monome = lambda c, d: f"{c}" if d == 0 else f"{c}x" if d == 1 else f"{c}x^{d}"
    return np.array([p / 3, q / 3, (p - q) / 3, float(signe), float(p > q), float(p == q), float(p < q)], np.float32), y, \
        f"Limite en +∞ de ({monome(a, p)} + …) / ({monome(b, q)} + …) ?"


ACTIONS_EQUILIBRE = ["1 A₂ + 1 B₂ → 2 AB", "2 A₂ + 1 B₂ → 2 A₂B", "1 A₂ + 2 B₂ → 2 AB₂", "3 A₂ + 1 B₂ → 2 A₃B",
                     "1 A₂ + 3 B₂ → 2 AB₃", "1 A₂ + 1 B₂ → 1 A₂B₂", "3 A₂ + 2 B₂ → 2 A₃B₂", "2 A₂ + 3 B₂ → 2 A₂B₃"]
EXEMPLES_EQUILIBRE = {(1, 1): "H₂ + Cl₂ → HCl", (2, 1): "H₂ + O₂ → H₂O", (1, 2): "N₂ + O₂ → NO₂",
                      (3, 1): "lettres génériques", (1, 3): "N₂ + H₂ → NH₃", (2, 2): "H₂ + O₂ → H₂O₂",
                      (3, 2): "lettres génériques", (2, 3): "N₂ + O₂ → N₂O₃"}
PAIRES_EQUILIBRE = list(EXEMPLES_EQUILIBRE)


def _equilibrer(rng):
    """Synthèse a A₂ + b B₂ → c AₓBᵧ : les plus petits coefficients entiers qui conservent chaque élément."""
    cible = int(rng.integers(len(PAIRES_EQUILIBRE)))
    x, y = PAIRES_EQUILIBRE[cible]
    return np.array([x / 3, y / 3, float(x % 2), float(y % 2), (x - y) / 3], np.float32), cible, \
        f"Équilibrer A₂ + B₂ → A{x}B{y} (exemple : {EXEMPLES_EQUILIBRE[(x, y)]})"


def _transport(rng):
    """Choix du mode de transport : délai, masse, distance, mer à traverser, valeur de la marchandise."""
    masse = float(np.exp(rng.uniform(np.log(0.05), np.log(40))))        # tonnes
    distance = float(np.exp(rng.uniform(np.log(50), np.log(12000))))    # km
    urgent, outre_mer = bool(rng.random() < 0.3), bool(rng.random() < 0.4)
    valeur = float(np.exp(rng.uniform(np.log(2), np.log(2000))))       # DH par kg
    if urgent and (valeur > 200 or masse < 1) and (outre_mer or distance > 800):
        y = 3                                                            # aérien
    elif outre_mer:
        y = 2                                                            # maritime
    elif masse > 15 and distance > 500 and not urgent:
        y = 1                                                            # ferroviaire
    else:
        y = 0                                                            # routier
    return np.array([np.log10(masse) / 2, np.log10(distance) / 4, float(urgent), float(outre_mer),
                     np.log10(valeur) / 3], np.float32), y, \
        (f"{masse:.1f} t sur {distance:.0f} km{' outre-mer' if outre_mer else ''}, "
         f"{'urgent' if urgent else 'sans urgence'}, {valeur:.0f} DH/kg : quel mode de transport ?")


MATIERES = [
    _matiere_texte("comptabilite", "Imputation au Plan Comptable Marocain", "Comptabilité", K.PCM,
                   "Trouver le compte du CGNC correspondant à une opération.", lambda k, v: f"{k} {v[0]}"),
    _matiere_texte("tva", "Régime de TVA 2026", "Fiscalité", K.TVA_OPERATIONS,
                   "20 %, 10 % ou exonéré selon l'opération."),
    Matiere("ir", "Tranche d'IR", "Fiscalité",
            [f"{t:.0%}" for _, t, _ in K.BAREME_IR], 2, _ir, note="Barème IR annuel LF 2025-2026."),
    Matiere("is", "Taux d'IS", "Fiscalité", ["Déficit : cotisation minimale", "IS 20 %", "IS 35 %"], 2, _is,
            note="Taux proportionnels 2026."),
    Matiere("paie", "Plafond CNSS", "Ressources humaines",
            ["CNSS sur tout le salaire", "CNSS plafonnée à 6 000 DH"], 1, _paie, note="Assiette de la cotisation CNSS."),
    Matiere("rh", "Diagnostic social", "Ressources humaines",
            ["RAS", "Enquête climat social", "Plan de fidélisation", "Recrutement"], 4, _rh,
            note="Règles pédagogiques simplifiées."),
    Matiere("production", "Réapprovisionnement", "Gestion de production",
            ["Attendre", "Passer commande"], 4, _stock, note="Point de commande = demande × délai + stock de sécurité."),
    Matiere("investissement", "Décision d'investissement (VAN)", "Finance",
            ["Rejeter", "Accepter"], 6, _van, note="Accepter si la VAN est positive."),
    Matiere("analyse_financiere", "Analyse financière", "Finance",
            ["Situation saine", "Situation fragile", "Entreprise en difficulté"], 3, _ratios,
            note="Seuils pédagogiques simplifiés."),
    Matiere("maths_financieres", "Mathématiques financières", "Mathématiques",
            ["Placement A", "Placement B"], 5, _placements, note="Comparer deux placements à intérêts composés."),
    Matiere("commercial", "Seuil de rentabilité", "Commercial",
            ["Non rentable", "Rentable"], 5, _seuil, note="Marge sur coût variable × volume > charges fixes."),
    Matiere("economie", "Politique monétaire (Bank Al-Maghrib)", "Économie",
            ["Hausse du taux directeur", "Maintien", "Baisse du taux directeur"], 2, _politique_monetaire,
            note="Règle de Taylor stylisée, à visée pédagogique."),
    Matiere("controle_gestion", "Pilotage des écarts", "Contrôle de gestion",
            ["Alerte écart", "Statu quo", "Optimiser coûts"], 2, _ecarts, note="Mêmes règles que le tableau de bord."),
    _matiere_texte("juridique", "Texte de loi applicable", "Juridique", K.TEXTES_DE_LOI,
                   "Identifier la loi marocaine qui régit une situation."),
    Matiere("creation", "Choix de la forme juridique", "Création d'entreprise",
            ["Auto-entrepreneur", "SARL AU", "SARL", "SA"], 6, _forme_juridique,
            note="Recommandation pédagogique selon associés, activité, CA et besoin de financement."),
    Matiere("langues", "Reconnaître la langue", "Langues", list(LANGUES), DIM_TEXTE,
            lambda rng: exercice_langue(rng, [v["phrases"] for v in LANGUES.values()]), True,
            "Arabe, darija (écriture arabe et latine), français, anglais, espagnol.", vectoriser_caracteres),
    _matiere_texte("histoire", "Dynasties du Maroc", "Histoire", K.DYNASTIES,
                   "Rattacher un événement de l'histoire du Maroc à sa dynastie."),
    _matiere_texte("sciences", "Disciplines scientifiques", "Sciences", K.DISCIPLINES,
                   "Reconnaître la discipline d'une notion scientifique."),
    _matiere_texte("epistemologie", "Épistémologie", "Épistémologie", K.EPISTEMOLOGUES,
                   "Reconnaître le penseur derrière une idée sur la connaissance scientifique."),
    _matiere_texte("marketing", "Mix marketing (4P)", "Marketing", K.MIX_MARKETING,
                   "Classer une décision dans le bon « P » du mix marketing."),
    Matiere("cycle_de_vie", "Cycle de vie du produit", "Marketing",
            ["Lancement", "Croissance", "Maturité", "Déclin"], 2, _cycle_de_vie,
            note="Selon la croissance des ventes et la part de marché (seuils pédagogiques)."),
    _matiere_texte("incoterms", "Incoterms 2020", "Commerce international", K.INCOTERMS,
                   "Reconnaître l'Incoterm d'après la répartition des frais et des risques."),
    _matiere_texte("transit", "Documents de transit et de douane", "Transit", K.TRANSIT,
                   "Identifier le document ou la procédure de dédouanement au Maroc."),
    Matiere("logistique", "Quantité économique (Wilson)", "Logistique",
            ["Commande trop petite", "Commande optimale (±15 %)", "Commande trop grande"], 4, _wilson,
            note="Comparer la commande proposée à Q* = √(2 × demande × coût de commande / coût de stockage)."),
    _matiere_texte("familles_sciences", "Grandes familles de sciences", "Sciences", K.FAMILLES_SCIENCES,
                   "Sciences formelles, naturelles, humaines et sociales, appliquées."),
    _matiere_texte("droit_marocain", "Droit civil, pénal et bancaire marocain", "Juridique", K.DROIT_MAROCAIN,
                   "DOC, Moudawana, Code pénal, loi bancaire 103-12, loi 43-05."),
    _matiere_texte("droit_compare", "Systèmes juridiques comparés", "Juridique", K.SYSTEMES_JURIDIQUES,
                   "Droit français, droit musulman, droits arabes modernes, droit marocain, common law."),
    _matiere_texte("quel_impot", "Quel impôt s'applique ?", "Fiscalité", K.QUEL_IMPOT,
                   "IS, IR, TVA, droits d'enregistrement, impôts locaux, retenue à la source, cotisation minimale."),
    _matiere_texte("gestion", "Fonctions de l'entreprise", "Gestion d'entreprise", K.FONCTIONS_ENTREPRISE,
                   "Rattacher une tâche à la bonne fonction de l'entreprise."),
    _matiere_texte("strategie", "Outils du management stratégique", "Stratégie", K.OUTILS_STRATEGIQUES,
                   "SWOT, PESTEL, Porter, BCG, chaîne de valeur, Ansoff."),
    Matiere("bcg", "Matrice BCG", "Stratégie", ["Vedette", "Vache à lait", "Dilemme", "Poids mort"], 2, _bcg,
            note="Croissance du marché ≥ 10 % et part de marché relative ≥ 1."),
    _matiere_texte("banque", "Opérations bancaires", "Banque et finance", K.OPERATIONS_BANCAIRES,
                   "Crédit, dépôts, paiements, international, marchés, prudentiel."),
    Matiere("credit", "Décision de crédit", "Banque et finance", ["Accord", "Accord sous conditions", "Refus"], 3, _credit,
            note="Taux d'endettement : ≤ 33 % accord, ≤ 40 % sous conditions (seuils pédagogiques)."),
    _matiere_texte("statistiques", "Notions de statistiques", "Statistiques", K.NOTIONS_STATISTIQUES,
                   "Reconnaître la notion statistique décrite."),
    _matiere_texte("faits_economiques", "Faits économiques et sociaux", "Économie", K.FAITS_ECONOMIQUES,
                   "Reconnaître le phénomène économique ou social décrit."),
    _matiere_texte("visa", "Dossier de visa", "Visa et voyage", K.DOSSIER_VISA,
                   "Classer une pièce dans la bonne rubrique du dossier de visa."),
    Matiere("fractions", "Comparer des fractions", "École — primaire",
            ["La première est plus grande", "Elles sont égales", "La seconde est plus grande"], 6, _fractions,
            note="Mathématiques, primaire."),
    _matiere_texte("regions", "Régions du Maroc", "École — primaire", K.REGIONS_MAROC,
                   "Géographie : retrouver la région d'une ville (découpage en 12 régions)."),
    Matiere("discriminant", "Équation du second degré", "École — collège et lycée",
            ["Aucune solution réelle", "Une solution double", "Deux solutions"], 6, _discriminant,
            note="Mathématiques : signe du discriminant Δ = b² − 4ac."),
    _matiere_texte("corps_humain", "Le corps humain", "École — collège", K.SYSTEMES_CORPS,
                   "SVT : rattacher un organe à son système."),
    _matiere_texte("unites", "Grandeurs et unités", "École — collège", K.UNITES_SI,
                   "Physique-chimie : l'unité du système international d'une grandeur."),
    Matiere("grammaire_fr", "Nature des mots", "École — collège", list(K.NATURE_MOTS), DIM_TEXTE,
            lambda rng: exercice_texte(rng, list(K.NATURE_MOTS.values()), vectoriser_caracteres), True,
            "Français : nom, verbe, adjectif, adverbe, préposition, pronom.", vectoriser_caracteres),
    Matiere("nahw", "النحو : اسم، فعل، حرف", "École — collège", list(K.NAHW_ARABE), DIM_TEXTE,
            lambda rng: exercice_texte(rng, list(K.NAHW_ARABE.values()), vectoriser_caracteres), True,
            "Arabe : reconnaître الاسم والفعل والحرف.", vectoriser_caracteres),
    _matiere_texte("anglais", "English tenses", "École — collège et lycée", K.TEMPS_ANGLAIS,
                   "Anglais : reconnaître le temps d'une phrase."),
    _matiere_texte("philosophie", "Philosophes", "École — lycée", K.PHILOSOPHES,
                   "Philosophie (baccalauréat) : retrouver le philosophe d'une idée."),
    _matiere_texte("matiere_scolaire", "Quelle matière ?", "École — orientation", K.MATIERES_SCOLAIRES,
                   "Reconnaître la matière scolaire d'un exercice (pour l'aide aux devoirs)."),
    Matiere("derivee", "Dérivée et sens de variation", "École — lycée",
            ["Fonction croissante", "Extremum (dérivée nulle)", "Fonction décroissante"], 5, _derivee,
            note="Mathématiques : signe de f'(x) = 2ax + b."),
    Matiere("suites", "Suites numériques", "École — lycée", ["Arithmétique", "Géométrique", "Ni l'une ni l'autre"],
            6, _suites, note="Mathématiques : différence constante ou rapport constant."),
    Matiere("mouvement", "Nature d'un mouvement", "École — lycée", ["Uniforme", "Accéléré", "Décéléré"], 4, _mouvement,
            note="Physique : évolution de la vitesse."),
    Matiere("ph", "Acide, neutre ou basique", "École — lycée", ["Acide", "Neutre", "Basique"], 3, _ph,
            note="Chimie : pH par rapport à 7 (à 25 °C)."),
    Matiere("genetique", "Génétique : croisements", "École — lycée", ["100 % dominant", "75 % dominant",
            "50 % dominant", "0 % dominant"], 3, _genetique, note="SVT : échiquier de croisement (A dominant, a récessif)."),
    Matiere("probabilite", "Probabilités : tirage dans une urne", "École — lycée",
            ["Impossible", "Peu probable", "Équiprobable", "Probable", "Certain"], 6, _probabilite,
            note="Mathématiques : probabilité = cas favorables / cas possibles."),
    Matiere("ohm", "Loi d'Ohm : ordre de grandeur de l'intensité", "École — lycée",
            ["Moins de 0,1 A", "0,1 à 1 A", "1 à 10 A", "Plus de 10 A"], 3, _ohm, note="Physique : I = U / R."),
    Matiere("limites", "Limites en l'infini", "École — lycée", ["0", "Limite finie non nulle (a/b)", "+∞", "−∞"],
            7, _limites, note="Mathématiques : fraction rationnelle, on compare les degrés du numérateur et du dénominateur."),
    Matiere("equilibrer", "Équilibrer une réaction chimique", "École — lycée", ACTIONS_EQUILIBRE, 5, _equilibrer,
            note="Chimie : conservation des éléments, plus petits coefficients entiers."),
    _matiere_texte("epoques", "Les grandes époques de l'histoire", "École — lycée", K.EPOQUES,
                   "Histoire : situer un événement dans son époque."),
    _matiere_texte("litterature_fr", "Œuvres littéraires françaises", "École — lycée", K.OEUVRES_FR,
                   "Français : reconnaître une œuvre du programme d'après son histoire."),
    _matiere_texte("adab", "الأدب العربي", "École — lycée", K.ADAB_ARABE,
                   "Arabe : reconnaître l'auteur d'après son œuvre ou son surnom.", perception=vectoriser_caracteres),
    _matiere_texte("ecoles_eco", "Écoles de pensée économique", "Université — économie", K.ECOLES_ECONOMIQUES,
                   "Rattacher une idée à son école de pensée."),
    Matiere("elasticite", "Élasticité-prix de la demande", "Université — économie",
            ["Demande élastique", "Élasticité unitaire", "Demande inélastique"], 4, _elasticite,
            note="Microéconomie : |variation de la quantité / variation du prix| par rapport à 1."),
    _matiere_texte("compta_analytique", "Méthodes de calcul des coûts", "Université — gestion", K.METHODES_COUTS,
                   "Comptabilité analytique : reconnaître la méthode."),
    _matiere_texte("finance_entreprise", "Outils de la finance d'entreprise", "Université — gestion", K.OUTILS_FINANCE,
                   "Finance : reconnaître l'outil ou l'indicateur décrit."),
    _matiere_texte("structures_donnees", "Structures de données", "Université — informatique", K.STRUCTURES_DONNEES,
                   "Informatique : reconnaître la structure décrite."),
    _matiere_texte("complexite", "Complexité des algorithmes", "Université — informatique", K.COMPLEXITES,
                   "Informatique : complexité en temps d'un algorithme classique."),
    _matiere_texte("branches_droit", "Branches du droit", "Université — droit", K.BRANCHES_DROIT,
                   "Droit : rattacher une question à sa branche (publique ou privée)."),
    _matiere_texte("theories_orga", "Théories des organisations", "Université — management", K.THEORIES_ORGANISATIONS,
                   "Management : reconnaître l'auteur d'une théorie."),
    _matiere_texte("sciences_sociales", "Auteurs des sciences sociales", "Université — sciences humaines",
                   K.AUTEURS_SCIENCES_SOCIALES, "Sociologie et psychologie : reconnaître l'auteur d'un concept."),
    _matiere_texte("compta_generale", "Écritures de comptabilité générale", "Université — gestion", K.ECRITURES,
                   "Comptabilité générale (CGNC) : passer l'écriture débit / crédit d'une opération, hors TVA."),
    _matiere_texte("controle_interne", "Audit et contrôle interne", "Université — gestion", K.CONTROLE_INTERNE,
                   "Audit : trouver le contrôle interne qui couvre un risque."),
    _matiere_texte("marketing_digital", "Marketing digital", "Université — gestion", K.MARKETING_DIGITAL,
                   "Marketing : reconnaître le levier ou l'indicateur digital."),
    Matiere("transport", "Choix du mode de transport", "Université — logistique",
            ["Routier", "Ferroviaire", "Maritime", "Aérien"], 5, _transport,
            note="Logistique : délai, masse, distance, mer à traverser et valeur au kilo."),
    _matiere_texte("triz", "Principes inventifs TRIZ", "Invention", K.PRINCIPES_TRIZ,
                   "Invention : reconnaître le principe inventif d'Altshuller derrière une invention."),
    _matiere_texte("ia", "Types d'intelligence artificielle", "Intelligence artificielle", K.TYPES_IA,
                   "Reconnaître le type d'apprentissage adapté à un problème (dont le sien : le renforcement)."),
]


# ==========================================
# L'aiguilleur : IA AISSA devine seule de quelle matière relève une question
# ==========================================
HORS_ORIENTATION = {"langues", "matiere_scolaire"}      # s'appliquent à n'importe quel texte


# Questions de la vie courante (darija en lettres latines et arabes, français) et leur matière : l'aiguilleur les
# confondait (banc d'essai du 01/11/2026). Formulations DIFFÉRENTES de celles du banc, qui reste un examen jamais vu.
EXEMPLES_ORIENTATION = {
    "comptabilite": [
        "sajjalt fatoura dyal l'essence dyal charika", "khlast salaire dyal lkhdama dyal charika",
        "chrit sel3a l lmagasin b crédit", "bi3t sel3a l wa7d client", "khlast l'assurance dyal tomobil dyal charika",
        "chrit imprimante jdida l lmaktab", "khlast lfatoura dyal lgaz dyal lmatbakh dyal charika",
        "chrit kursi w tabla l lbureau", "khlast l'avocat dyal charika", "chrit machine jdida l l'usine",
        "khlast lfatoura dyal internet dyal lmaktab", "chrit camion dyal livraison l charika",
        "خلصت فاتورة الما والضو ديال الشركة", "شريت حاسوب جديد للمكتب", "خلصت الكرا ديال المستودع",
        "خلصت الخدامة ديال الشركة", "بعت السلعة للكليان", "شريت السلعة للمحل", "شريت كاميو للشركة",
        "comptabiliser l'achat d'une imprimante", "écriture pour le paiement du loyer de l'entrepôt",
        "enregistrer la facture d'eau et d'électricité du bureau", "achat de marchandises à crédit",
        "paiement des salaires du mois", "passer l'écriture d'une facture de téléphone mobile",
        "imputation d'une facture d'assurance automobile", "achat d'un camion de livraison pour l'entreprise",
        "règlement de la facture d'internet de la société", "achat d'un bureau et de chaises pour l'agence",
        "facture de gaz et d'eau de l'atelier", "khlast fatoura dyal lkahraba dyal l'atelier",
        "paiement de la facture d'électricité de l'usine"],
    "banque": [
        "bghit kredi bach nchri l'appartement", "chhal ghadi nkhles f lkredi dyal tomobil", "bghit nsellef mn lbanka",
        "kredi immobilier b taux mzyan", "bghit n7el compte f lbanka", "bghit kredi dyal lmachrou3",
        "بغيت ناخد قرض باش نشري دار", "بغيت كريدي ديال الطوموبيل", "بغيت نحل حساب فالبنكة",
        "simulation de prêt pour une voiture", "emprunt bancaire pour acheter une maison",
        "taux d'intérêt d'un crédit immobilier", "ouvrir un compte bancaire professionnel",
        "demander un crédit de trésorerie à la banque", "mensualité d'un prêt sur vingt ans"],
    "juridique": [
        "lpatron jrani mn lkhdma bla sbab", "tredouni mn lkhdma wach 3andi l7e9", "chno l7o9o9 dyali ila tredouni",
        "طردوني من الخدمة بلا سبب", "الباطرون بغا يجريني من الخدمة", "le licenciement abusif au Maroc",
        "mon employeur m'a renvoyé sans préavis", "indemnité de licenciement d'un salarié",
        "démission et préavis du salarié", "mon contrat de travail a été rompu sans raison"],
    "histoire": [
        "chkoun li bna sour dyal marrakech", "chkoun li bna jame3 l7assan", "f ina dawla tbnat lmadina dyal fes",
        "chkoun li 7kem lmaghrib 9bel l3alawiyin", "شكون اللي بنا الصومعة ديال حسان", "شكون اللي حكم المغرب قبل العلويين",
        "quelle dynastie a construit la mosquée Hassan", "sous quelle dynastie la Koutoubia de Marrakech a-t-elle été "
        "élevée", "qui a fondé la ville de Fès", "quelle dynastie régnait au Maroc au XIIe siècle"],
    "unites": [
        "b chno kan9iso lkahraba", "l9owa b ina unité kat9as", "بأش كنقيسو القوة", "en quelle unité mesure-t-on "
        "l'énergie", "l'unité de la puissance électrique", "la pression se mesure en quelle unité"],
    "tva": [
        "tva 3la l'medicaments f pharmacie", "chhal tva 3la dwa dyal sbitar", "الضريبة على القيمة المضافة ديال الدوا",
        "taux de TVA sur les produits pharmaceutiques", "TVA applicable aux médicaments en pharmacie",
        "tva 3la lkahraba", "taux de TVA sur la vente de vêtements"],
}
PART_EXEMPLES_ORIENTATION = 0.10


def _orientation(rng):
    if rng.random() < PART_EXEMPLES_ORIENTATION:          # une question de la vie courante, avec sa matière
        cle = list(EXEMPLES_ORIENTATION)[int(rng.integers(len(EXEMPLES_ORIENTATION)))]
        exemples = EXEMPLES_ORIENTATION[cle]
        texte = exemples[int(rng.integers(len(exemples)))]
        y = next(i for i, m in enumerate(MATIERES_ORIENTABLES) if m.cle == cle)
        return vectoriser_mixte(texte), y, texte
    y = int(rng.integers(len(MATIERES_ORIENTABLES)))
    _, _, texte = MATIERES_ORIENTABLES[y].generer(rng)
    return vectoriser_mixte(texte), y, texte


MATIERES_ORIENTABLES = [m for m in MATIERES if m.texte and m.cle not in HORS_ORIENTATION]
MATIERES.append(Matiere("orientation", "Orientation automatique", "Méta-intelligence",
                        [m.cle for m in MATIERES_ORIENTABLES], 2 * DIM_TEXTE, _orientation, True,
                        "Deviner seule la matière d'une question, pour y répondre sans qu'on la lui indique.",
                        vectoriser_mixte))
PAR_CLE = {m.cle: m for m in MATIERES}


# ==========================================
# Le cerveau et l'apprentissage
# ==========================================
def Cerveau(dim, n_actions, cache=128):
    """Un cerveau né vide (la classe, qui hérite de nn.Module, est créée au premier usage : voir reseaux.py)."""
    return classe_cerveau_ecole()(dim, n_actions, cache)


def examen(matiere, n=400, seed=12345):
    rng = np.random.default_rng(seed)
    x, y, _ = zip(*(matiere.generer(rng) for _ in range(n)))
    return torch.tensor(np.array(x)), np.array(y)


def precision(cerveau, epreuve):
    x, y = epreuve
    with torch.no_grad():
        return float((cerveau(x).argmax(1).numpy() == y).mean())


LR_MIN = 1e-4
PAS_PAR_CLE = {"orientation": 150_000}     # 42 matières : 25 200 pas ne donnent que 70 % ; 150 000 pas, 97 % (5 min)


def pas_initial(n_actions):
    """Pas d'apprentissage de départ : plus il y a de réponses possibles, plus le pas est prudent (orientation à
    42 matières : 96 % avec 1e-3 contre 64 % avec 2e-3, mesuré le 31/10/2026)."""
    return 2e-3 if n_actions <= 10 else 1e-3


def entrainer(matiere, pas=None, batch=64, lr=None, seed=0, callback=None, patience=4, lr_min=LR_MIN):
    """Apprentissage par renforcement (bandit contextuel) avec mémoire profonde.
    Pas d'apprentissage adaptatif : de départ selon le nombre de réponses, divisé par deux quand l'examen ne
    progresse plus pendant `patience` contrôles (tous les 250 pas), jamais sous lr_min. Le meilleur cerveau vu à
    l'examen est gardé (un pas trop grand en fin d'apprentissage ne peut plus défaire ce qui était acquis)."""
    import copy
    pas = pas or PAS_PAR_CLE.get(matiere.cle) or max(4000, 600 * len(matiere.actions))   # plus de réponses = plus d'essais
    lr = lr or pas_initial(len(matiere.actions))
    rng = np.random.default_rng(seed)
    random.seed(seed)
    torch.manual_seed(seed)
    cerveau = Cerveau(matiere.dim, len(matiere.actions))
    optimiseur = torch.optim.Adam(cerveau.parameters(), lr=lr)
    memoire = deque(maxlen=20_000)
    epreuve = examen(matiere)
    historique = [{"pas": 0, "precision": precision(cerveau, epreuve), "lr": lr}]
    meilleure, meilleur_etat, sans_progres = historique[0]["precision"], copy.deepcopy(cerveau.state_dict()), 0
    for t in range(1, pas + 1):
        epsilon = max(0.05, 1 - t / (0.6 * pas))
        x, y, _ = matiere.generer(rng)
        if random.random() < epsilon:
            action = random.randrange(len(matiere.actions))     # curiosité
        else:
            with torch.no_grad():
                action = int(cerveau(torch.from_numpy(x)).argmax())
        memoire.append((x, action, 1.0 if action == y else -1.0))
        if len(memoire) >= batch:
            s, a, r = zip(*random.sample(memoire, batch))
            prediction = cerveau(torch.tensor(np.array(s))).gather(1, torch.tensor(a).unsqueeze(1)).squeeze(1)
            perte = nn.functional.mse_loss(prediction, torch.tensor(r))
            optimiseur.zero_grad()
            perte.backward()
            optimiseur.step()
        if t % 250 == 0:
            p = precision(cerveau, epreuve)
            if p > meilleure + 1e-3:
                meilleure, meilleur_etat, sans_progres = p, copy.deepcopy(cerveau.state_dict()), 0
            else:
                sans_progres += 1
                if sans_progres >= patience and lr > lr_min:          # plateau : un pas plus fin
                    lr = max(lr_min, lr / 2)
                    for groupe in optimiseur.param_groups:
                        groupe["lr"] = lr
                    sans_progres = 0
            historique.append({"pas": t, "precision": p, "lr": lr})
            if callback:
                callback(t, pas, p)
    if historique[-1]["precision"] < meilleure:                      # le meilleur cerveau vu à l'examen
        cerveau.load_state_dict(meilleur_etat)
        historique.append({"pas": pas, "precision": meilleure, "lr": lr, "retenu": "meilleur à l'examen"})
    return cerveau, historique


_CACHE = {}
STOCKAGE = None     # mémoire durable (base de données) où sont gardés les cerveaux révisés, si branchée


def dossier_revises():
    return DOSSIER_CERVEAUX / "revises"


def empreinte_base(cle):
    """Empreinte du cerveau d'origine (celui de l'école) : une révision n'est valable que pour lui."""
    import hashlib
    chemin = DOSSIER_CERVEAUX / f"{cle}.pt"
    return hashlib.sha1(chemin.read_bytes()).hexdigest() if chemin.exists() else None


def sauvegarder(matiere, cerveau, historique, revision=False):
    """École : écrit le cerveau d'origine. Révision : le garde à part (mémoire durable, sinon dossier local),
    avec l'empreinte du cerveau d'origine dont il est issu ; l'original n'est jamais écrasé."""
    _CACHE.pop(matiere.cle, None)
    donnees = {"etat": cerveau.state_dict(), "historique": historique}
    if not revision:
        DOSSIER_CERVEAUX.mkdir(exist_ok=True)
        torch.save(donnees, DOSSIER_CERVEAUX / f"{matiere.cle}.pt")
        return
    donnees["base"] = empreinte_base(matiere.cle)
    if STOCKAGE is not None:
        tampon = io.BytesIO()
        torch.save(donnees, tampon)
        STOCKAGE.sauver_cerveau(matiere.cle, tampon.getvalue())
    else:
        dossier_revises().mkdir(parents=True, exist_ok=True)
        torch.save(donnees, dossier_revises() / f"{matiere.cle}.pt")


def revision_valide(cle):
    """Le cerveau révisé, s'il existe et s'il est issu du cerveau d'origine actuel ; sinon None."""
    brut = STOCKAGE.cerveau(cle) if STOCKAGE is not None else None
    if brut is None:
        chemin = dossier_revises() / f"{cle}.pt"
        brut = chemin.read_bytes() if chemin.exists() else None
    if brut is None:
        return None
    donnees = torch.load(io.BytesIO(brut), weights_only=True)
    return donnees if donnees.get("base") == empreinte_base(cle) else None


DEMI_PRECISION = True     # cerveaux en mémoire en float16 ; les fichiers et les entraînements restent en float32
# int8 (quantification dynamique des couches linéaires) mesuré le 11/12/2026 sur les 74 cerveaux, une question à la
# fois sur le processeur : 7,0 Mo au lieu de 13,4 Mo, mais 88,8 µs par réponse (médiane) contre 41,5 µs en float16
# et 32,0 µs en float32, et l'examen baisse pour 15 cerveaux (dérivée 99,5 → 91,75 %, crédit 98,75 → 94,75 %, IR
# 99 → 96,25 %…). Ces petits réseaux (2 × 128 neurones) ne gagnent rien à l'int8 : il n'est pas utilisé.


_USAGE = {}                             # cerveau → numéro de son dernier usage (le plus grand = le plus récent)
_COMPTEUR = itertools.count()
GARDER_CERVEAUX = 8                     # quand la mémoire monte : on garde les 8 cerveaux les plus récemment utilisés


def liberer_cerveaux(garder=GARDER_CERVEAUX):
    """Oublie les cerveaux chargés les moins récemment utilisés (rechargés depuis le disque au prochain usage).
    Renvoie le nombre de cerveaux libérés."""
    vieux = sorted(_CACHE, key=lambda c: _USAGE.get(c, -1))[:max(0, len(_CACHE) - garder)]
    for cle in vieux:
        _CACHE.pop(cle, None)
        _USAGE.pop(cle, None)
    return len(vieux)


def charger(cle):
    _USAGE[cle] = next(_COMPTEUR)
    if cle in _CACHE:
        return _CACHE[cle]
    chemin = DOSSIER_CERVEAUX / f"{cle}.pt"
    donnees = revision_valide(cle)
    if donnees is None:
        if not chemin.exists():
            return None, None
        donnees = torch.load(chemin, weights_only=True)
    m = PAR_CLE[cle]
    cerveau = Cerveau(m.dim, len(m.actions))
    cerveau.load_state_dict(donnees["etat"])
    cerveau.eval()
    if DEMI_PRECISION:
        cerveau.half()                    # 28 → 14 Mo pour les 74 cerveaux, examen identique (mesuré le 22/11/2026)
    _CACHE[cle] = (cerveau, donnees["historique"])
    return _CACHE[cle]


def repondre(cle, entree, cerveau=None, top=3):
    """IA AISSA répond : entree est un texte (matières textuelles) ou un vecteur de caractéristiques."""
    m = PAR_CLE[cle]
    cerveau = cerveau or charger(cle)[0]
    if cerveau is None:
        raise ValueError(f"IA AISSA n'a pas encore étudié la matière « {m.nom} ».")
    x = m.perception(entree) if m.texte else np.asarray(entree, np.float32)
    with torch.no_grad():
        proba = torch.softmax(cerveau(torch.from_numpy(x)) * 3, dim=0).numpy()
    ordre = proba.argsort()[::-1][:top]
    return [{"reponse": m.actions[i], "confiance": round(float(proba[i]), 3)} for i in ordre]


SEUIL_CONFIANCE = 0.25    # en dessous, IA AISSA dit qu'elle n'est pas sûre et passe la main à l'assistante


def repondre_automatiquement(question, top=3):
    """IA AISSA choisit elle-même la matière, puis répond. Confiance = sûreté de l'orientation × de la réponse."""
    propositions = []
    for orientation in repondre("orientation", question, top=top):
        cle = orientation["reponse"]
        reponse = repondre(cle, question, top=1)[0]
        propositions.append({"matiere": PAR_CLE[cle].nom, "domaine": PAR_CLE[cle].domaine, "cle": cle,
                             "reponse": reponse["reponse"],
                             "confiance": round(orientation["confiance"] * reponse["confiance"], 3)})
    return sorted(propositions, key=lambda p: -p["confiance"])
