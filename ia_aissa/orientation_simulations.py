"""
Orienter une question de la vie courante vers la bonne simulation (« je vends mon appartement », « SARL ou
auto-entrepreneur ? », « combien je touche si je démissionne ? »), en français et en darija.

Chaque piste est une expression reconnue → une simulation de la liste (espace_simulations.CATEGORIES) et la raison
en une phrase. Une question qui demande une explication de loi (« mon patron veut me licencier ») n'est pas détournée :
seules les questions de montant ou de choix mènent à une simulation.
"""

import re

PISTES = [
    (r"(sarl|soci[ée]t[ée]|charika).{0,40}\b(ou|wla|wela|vs|contre)\b.{0,40}(auto[- ]?entrepreneur|personne physique)"
     r"|(auto[- ]?entrepreneur|personne physique).{0,40}\b(ou|wla|wela|vs|contre)\b.{0,40}(sarl|soci[ée]t[ée]|charika)"
     r"|compar\w*.{0,30}(sarl|soci[ée]t[ée]|auto[- ]?entrepreneur).{0,30}\bet\b.{0,30}(sarl|soci[ée]t[ée]|"
     r"auto[- ]?entrepreneur|personne physique)"
     r"|quel statut (choisir|juridique)|(chno|ach) (ndir|nkhtar).{0,20}(sarl|statut|charika)",
     "Choisir son statut (comparaison)",
     "elle compare, pour la même activité, l'impôt, les cotisations et ce qu'il vous reste selon chaque statut"),
    (r"(vente|vendre|vends|nbi3|bi3t|cession|c[ée]der).{0,40}(appartement|maison|\bdar\b|terrain|\bard\b|"
     r"bien immobilier|immeuble|villa|lbo9|lmanzil)|plus[- ]value immobili|profit foncier",
     "Plus-value immobilière (profit foncier)",
     "elle calcule l'impôt sur la vente (20 % du profit ou 3 % du prix), avec le coefficient de réévaluation officiel"),
    (r"solde de tout compte|(quitt|d[ée]mission|nkhrej|khrejt|nkhli).{0,40}(travail|boulot|khdma|entreprise|"
     r"charika).{0,60}(combien|touche|chhal|indemnit|nakhod)|(combien|chhal).{0,40}(touche|nakhod).{0,40}"
     r"(quitt|d[ée]mission|d[ée]part)",
     "Solde de tout compte",
     "elle additionne le dernier salaire, les congés non pris, le préavis et les indemnités dues au départ"),
    (r"indemnit[ée] de licenciement|(licenci|tredouni|jrani|ytredni).{0,60}(combien|chhal|calcul|montant)",
     "Indemnité de licenciement",
     "elle calcule l'indemnité selon l'ancienneté et le salaire (Code du travail, art. 52 à 53)"),
    (r"rembours\w* anticip|(rembourser|solder|nkhles|nsedd).{0,30}(cr[ée]dit|kredi|pr[êe]t).{0,30}(avant|t[ôo]t|"
     r"kamel|bekri|d.un coup)",
     "Remboursement anticipé d'un crédit",
     "elle chiffre ce que vous économisez en intérêts et l'indemnité de remboursement anticipé"),
    (r"business plan|plan d.affaires|[ée]tude de (projet|faisabilit[ée])|bghit (ndir|nbda|n7el) (machrou3|projet)|"
     r"lancer (un|mon) projet",
     "Business plan sur 5 ans",
     "il projette chiffre d'affaires, charges, résultat et trésorerie sur 5 ans, avec le seuil de rentabilité"),
    (r"(combien|chhal).{0,30}(emprunter|nsellef|kredi|cr[ée]dit).{0,40}(salaire|gagne|revenu|chahriya)|"
     r"(salaire|revenu|chahriya|gagne).{0,40}(combien|chhal).{0,30}(emprunter|nsellef|kredi|cr[ée]dit)|"
     r"capacit[ée] d.emprunt",
     "Capacité d'emprunt",
     "elle calcule le montant que la banque peut vous prêter d'après vos revenus et vos charges"),
    (r"acheter ou louer|louer ou acheter|nchri wla nkri|nkri wla nchri",
     "Acheter ou louer",
     "elle compare sur la durée le coût d'un achat à crédit et celui d'une location"),
    (r"leasing ou cr[ée]dit|cr[ée]dit ou leasing",
     "Leasing ou crédit",
     "elle compare le coût total d'un leasing et d'un crédit pour le même bien"),
    # Séance du 01/12/2026 : paie, TVA, seuil de rentabilité, amortissement (français et darija). Une demande
    # d'explication (« c'est quoi le seuil de rentabilité ? ») reste aux fiches : il faut un mot de calcul ou un cas.
    (r"bulletin de (paie|salaire)|fiche de paie|wra9a dyal (lkhlas|lpaie)|ورقة الأداء|"
     r"(faire|pr[ée]parer|[ée]tablir|ndir|nwejjed|n7seb|nhseb|nkhrrej) (la |le |l)?(paie|lpaie|lkhlas|salaire)"
     r".{0,20}(de mon |de mes |d.un |dyal |l)(employ|salari|ouvrier|khdam|lkhdam|lkhdama|secr[ée]taire)",
     "Bulletin de paie complet",
     "il calcule le brut, la CNSS, l'AMO, les frais professionnels, l'IR et le net à payer, ligne par ligne"),
    (r"tva (due|[àa] payer|[àa] reverser|[àa] d[ée]clarer|dyal had (chhar|trimestre))|cr[ée]dit de tva|"
     r"(combien|chhal|ch7al).{0,30}tva.{0,30}(payer|reverser|nkhelles|nkhlles|ndfe3|n3tiha|d[ée]clarer)|"
     r"tva collect[ée]e.{0,40}tva d[ée]ductible|tva d[ée]ductible.{0,40}tva collect[ée]e",
     "TVA due ou crédit de TVA",
     "elle soustrait la TVA déductible de la TVA collectée : TVA à payer, ou crédit de TVA à reporter"),
    (r"(calcul\w*|combien|chhal|ch7al|n7seb|nhseb|quel est (mon|notre)|mon|notre).{0,25}"
     r"(seuil de rentabilit|point mort)|(seuil de rentabilit|point mort).{0,40}(combien|chhal|\d)|"
     r"(mn|men|[àa] partir de) (chhal|ch7al|combien).{0,40}(nrbe7|nerbe7|rentable|b[ée]n[ée]fice)|"
     r"(chhal|ch7al|combien).{0,30}(khassni|khasni|faut).{0,15}(nbi3|vendre).{0,40}(rbe7|rentab|b[ée]n[ée]fice|"
     r"nghetti|couvrir)",
     "Seuil de rentabilité",
     "il calcule la quantité et le chiffre d'affaires à partir desquels vos ventes couvrent toutes vos charges"),
    (r"(calcul\w*|dotation\w*|plan) d.amortissement|tableau d.amortissement(?!.{0,20}(cr[ée]dit|pr[êe]t|emprunt|"
     r"kredi|leasing))|amortir.{0,40}(machine|mat[ée]riel|v[ée]hicule|voiture|camion|tomobil|ordinateur|bien|"
     r"[ée]quipement|local)|(chhal|ch7al|combien|kifach|comment).{0,30}(n?amorti|amortissement)",
     "Amortissement",
     "elle établit le plan d'amortissement linéaire ou dégressif, au prorata de la première année (CGI, art. 10)"),
    (r"(je ne sais rien|d[ée]butant|je d[ée]bute|par o[ùu] commencer|ma 3reft walou).{0,60}(imp[ôo]t|fiscal|"
     r"entreprise|soci[ée]t[ée]|d[ée]clar|charika)",
     "Feuille de route du débutant",
     "elle vous guide pas à pas : immatriculation, obligations, déclarations, dans l'ordre"),
]
_COMPILEES = [(re.compile(m, re.I), nom, raison) for m, nom, raison in PISTES]


def orienter(texte):
    """(nom de la simulation, raison) ou None."""
    for motif, nom, raison in _COMPILEES:
        if motif.search(texte or ""):
            return nom, raison
    return None


# ==========================================
# Les chiffres de la question, pour préremplir la simulation ouverte
# ==========================================
_MONTANT = re.compile(r"(?<![\d.,])(\d{1,3}(?:[ \u00a0\u202f.]\d{3})+|\d+(?:[.,]\d+)?)\s*"
                      r"(millions?|mdh|m\b|k\b|mille\b|alf\b)?", re.I)
_ANNEE = re.compile(r"(?<![\d.,])(19[4-9]\d|20[0-4]\d)(?![\d.,])")
_VENTE = re.compile(r"vend|vente|nbi3|bi3|c[èée]d|cession", re.I)
_ACHAT = re.compile(r"achet|acqui|chrit|chri\b|pay[ée]", re.I)
_REVENU = re.compile(r"salaire|gagne|revenu|chahriya|touche|khlas", re.I)
_DUREE_ANS = re.compile(r"(?:sur|pendant|f|3la)\s+(\d{1,2})\s*(?:ans|ann[ée]es|3am)", re.I)
_ANCIENNETE = re.compile(r"(\d{1,2}(?:[.,]5)?)\s*(?:ans|ann[ée]es|3am)\b(?:.{0,25}anciennet|.{0,25}"
                         r"(?:dans|f|chez|m3a))|anciennet[ée].{0,20}?(\d{1,2}(?:[.,]5)?)\s*(?:ans|ann[ée]es)", re.I)
_ANS_SEULS = re.compile(r"(?<![\d.,])(\d{1,2}(?:[.,]5)?)\s*(?:ans|ann[ée]es|3am)\b", re.I)
_CREDIT = re.compile(r"cr[ée]dit|kredi|pr[êe]t|emprunt|capital|sellef", re.I)
_PAR_AVANCE = re.compile(r"rembours|anticip|avance|nkhles|nsedd|solder", re.I)
# Le motif du départ, dans l'ordre : « faute grave » avant « licenci » (« licencié pour faute grave »).
MOTIFS_DEPART = [(r"faute grave", "Faute grave"), (r"fin (de|du) (cdd|contrat)|cdd (fini|termin)", "Fin de CDD"),
                 (r"d[ée]mission|quitt|nkhrej|khrejt|nkhli|استقال", "Démission"),
                 (r"licenci|tredouni|jrani|ytredni", "Licenciement (hors faute grave)")]


def montants(texte):
    """[(valeur, début, fin)] des montants écrits dans le texte (« 1 500 000 », « 1.500.000 », « 1,5 million »,
    « 800k »), sans les années seules (1940 à 2049)."""
    trouves = []
    for x in _MONTANT.finditer(texte or ""):
        brut, unite = x.group(1), (x.group(2) or "").lower()
        if _ANNEE.fullmatch(brut) and not unite:
            continue
        if re.fullmatch(r"\d{1,3}(?:[ \u00a0\u202f.]\d{3})+", brut):
            v = float(re.sub(r"[ \u00a0\u202f.]", "", brut))
        else:
            v = float(brut.replace(",", "."))
        v *= {"million": 1e6, "millions": 1e6, "mdh": 1e6, "m": 1e6, "k": 1e3, "mille": 1e3, "alf": 1e3}.get(unite, 1)
        trouves.append((v, x.start(), x.end()))
    return trouves


def _avant(texte, debut, motif, portee=45):
    """Vrai si le motif apparaît dans les `portee` caractères qui précèdent la position."""
    return bool(motif.search(texte[max(0, debut - portee):debut]))


def _mot_le_plus_proche(texte, debut, motifs, portee=40):
    """La clé du motif trouvé le plus près avant la position (« TVA collectée 80 000 et déductible 30 000 » : 30 000
    va à « déductible », pas à « collectée » plus loin derrière) ; None si aucun dans la portée."""
    avant = texte[max(0, debut - portee):debut]
    fins = {cle: max((x.end() for x in m.finditer(avant)), default=-1) for cle, m in motifs.items()}
    cle, fin = max(fins.items(), key=lambda kv: kv[1])
    return cle if fin >= 0 else None


# Séance du 19/12/2026 : seuil de rentabilité et TVA due. Le coût variable est cherché avant le prix (« coût »).
_MOTS_SEUIL = {"sr_cv": re.compile(r"co[ûu]t\w* variable|charges? variables?|co[ûu]te|kaykellef|kayklefni|"
                                   r"kayt9a(m|l)|ychri|achat|chri\b|chrit", re.I),
               "sr_p": re.compile(r"prix|vend\w*|nbi3|kanbi3|bi3|vente", re.I),
               "sr_cf": re.compile(r"charges? fixes?|frais fixes?|fixes?\b|masarif|masrouf|loyer|lkra", re.I)}
_MOTS_TVA = {"tva_coll": re.compile(r"collect\w*|ventes?|vend\w*|mbi3at|lbi3", re.I),
             "tva_ded": re.compile(r"d[ée]ductible|r[ée]cup[ée]rable|achats?|chrit|achet\w*|machtarayat", re.I)}


def extraire_valeurs(nom, texte):
    """{clé du champ de la simulation: valeur} tirées de la question (« je vends à 1 500 000 DH un appartement acheté
    800 000 en 2010 »). Seuls les chiffres reconnus sans doute sont repris ; le reste garde ses valeurs par défaut."""
    texte = texte or ""
    valeurs = {}
    if nom == "Plus-value immobilière (profit foncier)":
        for v, debut, _ in montants(texte):
            if v < 10_000:                              # « 3 % », « 5 ans » : pas un prix
                continue
            if _avant(texte, debut, _ACHAT) and "pf_pa" not in valeurs:
                valeurs["pf_pa"] = v
            elif _avant(texte, debut, _VENTE) and "pf_pv" not in valeurs:
                valeurs["pf_pv"] = v
        annees = [int(a.group(1)) for a in _ANNEE.finditer(texte)]
        if annees:
            valeurs["pf_aa"] = min(annees)               # l'année d'achat (la plus ancienne citée)
    elif nom == "Capacité d'emprunt":
        for v, debut, _ in montants(texte):
            if 1_000 <= v <= 1_000_000 and _avant(texte, debut, _REVENU, 60):
                valeurs["ce_r"] = v
                break
        duree = _DUREE_ANS.search(texte)
        if duree and 1 <= int(duree.group(1)) <= 30:
            valeurs["ce_a"] = int(duree.group(1))
    elif nom == "Amortissement":
        prix = [v for v, *_ in montants(texte) if v >= 1_000]
        if prix:
            valeurs["am_v"] = max(prix)                  # la valeur du bien (pas la durée ni l'année)
        duree = _DUREE_ANS.search(texte)
        if duree and 1 <= int(duree.group(1)) <= 40:
            valeurs["am_n"] = int(duree.group(1))
    elif nom == "Indemnité de licenciement":
        anciennete = _ANCIENNETE.search(texte)
        if anciennete:
            valeurs["il_a"] = float((anciennete.group(1) or anciennete.group(2)).replace(",", "."))
    elif nom == "Seuil de rentabilité":
        for v, debut, fin in montants(texte):
            if "%" in texte[fin:fin + 2]:
                continue
            cle = _mot_le_plus_proche(texte, debut, _MOTS_SEUIL)
            if cle and cle not in valeurs:
                valeurs[cle] = v
    elif nom == "TVA due ou crédit de TVA":
        # « ventes de 100 000 DH à 20 % » : un taux donné, les montants sont des bases hors taxe, pas des TVA.
        for v, debut, fin in ([] if "%" in texte else montants(texte)):
            if v < 100 or not _avant(texte, debut, re.compile(r"tva|taxe|الضريبة", re.I), 40):
                continue
            cle = _mot_le_plus_proche(texte, debut, _MOTS_TVA)
            if cle and cle not in valeurs:
                valeurs[cle] = v
    elif nom == "Solde de tout compte":
        # Séance du 19/12/2026 : salaire, ancienneté et motif du départ.
        for v, debut, _ in montants(texte):
            if 1_000 <= v <= 1_000_000 and _avant(texte, debut, _REVENU, 60):
                valeurs["stc_s"] = v
                break
        anciennete = _ANCIENNETE.search(texte)
        if anciennete:
            valeurs["stc_a"] = float((anciennete.group(1) or anciennete.group(2)).replace(",", "."))
        else:                                            # « salaire 9000, 6 ans » : une seule durée, sans doute
            durees = [float(a.group(1).replace(",", ".")) for a in _ANS_SEULS.finditer(texte)]
            if len(durees) == 1 and durees[0] <= 50:
                valeurs["stc_a"] = durees[0]
        for motif, libelle in MOTIFS_DEPART:
            if re.search(motif, texte, re.I):
                valeurs["stc_m"] = libelle
                break
    elif nom == "Remboursement anticipé d'un crédit":
        for v, debut, fin in montants(texte):
            suite = texte[fin:fin + 2]
            if "%" in suite or v < 10_000:
                continue
            if _avant(texte, debut, _PAR_AVANCE, 30) and "ra_m" not in valeurs and "ra_c" in valeurs:
                valeurs["ra_m"] = v                     # « … et je veux rembourser 100 000 par avance »
            elif _avant(texte, debut, _CREDIT, 45) and "ra_c" not in valeurs:
                valeurs["ra_c"] = v
        taux = re.search(r"(\d{1,2}(?:[.,]\d{1,2})?)\s*%", texte)
        if taux and 0 < float(taux.group(1).replace(",", ".")) <= 30:
            valeurs["ra_t"] = float(taux.group(1).replace(",", "."))
        mois = re.search(r"(?:sur|pendant|f|3la)\s+(\d{2,3})\s*(?:mois|chhar|chhor)", texte, re.I)
        duree = _DUREE_ANS.search(texte)
        if mois and 12 <= int(mois.group(1)) <= 360:
            valeurs["ra_d"] = int(mois.group(1))
        elif duree and 1 <= int(duree.group(1)) <= 30:
            valeurs["ra_d"] = int(duree.group(1)) * 12
    return valeurs


LIBELLES_VALEURS = {"pf_pv": "prix de vente", "pf_pa": "prix d'acquisition", "pf_aa": "année d'acquisition",
                    "ce_r": "revenu net mensuel", "ce_a": "durée", "il_a": "ancienneté",
                    "am_v": "valeur d'acquisition", "am_n": "durée", "stc_s": "salaire brut", "stc_a": "ancienneté",
                    "stc_m": "motif", "ra_c": "capital emprunté", "ra_t": "taux", "ra_d": "durée",
                    "ra_m": "montant remboursé par avance", "sr_p": "prix de vente unitaire",
                    "sr_cv": "coût variable unitaire", "sr_cf": "charges fixes", "tva_coll": "TVA collectée",
                    "tva_ded": "TVA déductible"}


def resume_valeurs(valeurs):
    """« prix de vente 1 500 000 DH, année d'acquisition 2010 » pour la réponse du chat."""
    def f(cle, v):
        if cle in ("pf_aa",):
            return str(int(v))
        if cle in ("ce_a", "am_n"):
            return f"{int(v)} ans"
        if cle == "stc_m":
            return v.lower()
        if cle == "ra_t":
            return f"{v:g} %".replace(".", ",")
        if cle == "ra_d":
            return f"{int(v)} mois"
        if cle in ("il_a", "stc_a"):
            return f"{v:g} ans".replace(".", ",")
        return f"{v:,.0f}".replace(",", " ") + " DH"
    return ", ".join(f"{LIBELLES_VALEURS[k]} {f(k, v)}" for k, v in valeurs.items())


def bouton_simulation(reponse, texte):
    """L'élément « 🧮 Ouvrir la simulation » (prérempli) à joindre à la réponse du chat, ou None. La simulation est
    celle que nomme la réponse de la pensée propre, sinon celle de la question : quand le grand moteur (API) répond
    à « je démissionne, salaire 9000, 6 ans », le visiteur a quand même le bouton (séance du 19/12/2026)."""
    vers = re.search(r"la bonne simulation est \*\*« (.+?) »\*\*", reponse or "")
    nom = vers.group(1) if vers else (orienter(texte) or (None,))[0]
    if not nom:
        return None
    return {"type": "ouvrir_simulation", "nom": nom, "valeurs": extraire_valeurs(nom, texte)}


def reponse_orientation(texte):
    """(réponse, étapes) pour la pensée propre, ou None."""
    trouve = orienter(texte)
    if not trouve:
        return None
    nom, raison = trouve
    from .espace_simulations import categorie_de
    valeurs = extraire_valeurs(nom, texte)
    prerempli = (f" Je l'ai préremplie avec tes chiffres ({resume_valeurs(valeurs)}) ; vérifie-les et complète le "
                 "reste." if valeurs else "")
    return (f"Pour cela, la bonne simulation est **« {nom} »** ({categorie_de(nom)}) : {raison}. "
            "Ouvre-la avec le bouton ci-dessous (ou **🧮 Simulations et guides**, puis la liste) : tu auras le calcul "
            f"détaillé, les textes de loi et un rapport PDF.{prerempli}",
            [f"Ta question décrit une situation que je sais simuler : « {nom} »."])
