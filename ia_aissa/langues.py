"""Langues étudiées par IA AISSA : phrases d'apprentissage et voix de synthèse du navigateur."""

LANGUES = {
    "Arabe": {
        "voix": "ar-SA",
        "phrases": ["كيف حالك اليوم", "ما هو رقم معاملات الشركة", "هذا التقرير المالي للسنة", "أين يوجد مكتب المدير",
                    "سوف نجتمع غدا في الصباح", "ما هي نسبة الضريبة على القيمة المضافة", "الشركة حققت أرباحا مهمة",
                    "أريد أن أفهم الميزانية", "شكرا جزيلا على مساعدتك", "متى سيتم دفع الأجور",
                    "يجب علينا تخفيض التكاليف", "ما هو الربح الصافي"],
    },
    "Darija": {
        "voix": "ar-MA",
        "phrases": ["كيداير لاباس عليك", "واش كاين شي مشكل", "بغيت نفهم هاد الحساب", "شحال كيخلص فالشهر",
                    "دابا غادي نصيفط ليك الفاتورة", "هادشي زوين بزاف", "فين كاين البيرو ديال المدير",
                    "kidayr labas 3lik", "wach kayn chi mochkil", "bghit nfhem had l7sab", "chhal kaykhles f chhar",
                    "daba ghadi nsifet lik la facture", "hadchi zwin bzaf", "safi mzyan nchoufou ghda",
                    # au travail et les chiffres
                    "عندنا اجتماع مع المدير مع العشرة", "الكليان باقي ما خلصش الفاتورة", "خاصنا نقصو من المصاريف",
                    "الميزانية ديال هاد العام طلعات", "عطيني الحساب ديال الشهر لي فات", "واحد جوج ثلاثة ربعة خمسة",
                    "ستة سبعة ثمنية تسعود عشرة", "الف ومية درهم", "عشرين الف ريال",
                    "3ndna ijtima3 m3a lmoudir m3a l3achra", "lclient ba9i ma khlsch la facture",
                    "khasna n9ess mn lmasarif", "lbudget dyal had l3am tla3", "3tini l7sab dyal chhar li fat",
                    "wa7ed jouj tlata reb3a khamsa", "stta seb3a tmenya ts3oud 3achra", "alf w mya dirham",
                    "3echrin alf ryal", "l'commande wslat lyoum", "sift lia devis 3afak"],
    },
    "Français": {
        "voix": "fr-FR",
        "phrases": ["bonjour comment allez-vous", "quel est le chiffre d'affaires de la société",
                    "voici le rapport financier de l'année", "nous devons réduire les coûts",
                    "merci beaucoup pour votre aide", "quand les salaires seront-ils payés",
                    "le bénéfice net a augmenté", "je voudrais comprendre le budget", "où se trouve le bureau du directeur",
                    "la réunion aura lieu demain matin"],
    },
    "English": {
        "voix": "en-US",
        "phrases": ["hello how are you today", "what is the company's turnover", "here is the annual financial report",
                    "we need to reduce our costs", "thank you very much for your help", "when will salaries be paid",
                    "net profit has increased", "I would like to understand the budget", "where is the manager's office",
                    "the meeting will take place tomorrow morning"],
    },
    "Español": {
        "voix": "es-ES",
        "phrases": ["hola cómo estás hoy", "cuál es la facturación de la empresa", "aquí está el informe financiero anual",
                    "tenemos que reducir los costes", "muchas gracias por tu ayuda", "cuándo se pagarán los salarios",
                    "el beneficio neto ha aumentado", "quiero entender el presupuesto", "dónde está la oficina del director",
                    "la reunión será mañana por la mañana"],
    },
}


# Atelier de prononciation en darija : phrases du quotidien professionnel (darija en lettres latines, sens en français).
PHRASES_PRO_DARIJA = [
    ("salam, bghit nhder m3a lmoudir 3afak", "Bonjour, je voudrais parler au directeur s'il vous plaît"),
    ("l'facture ghadi nsifetha lik lyoum", "Je vous envoie la facture aujourd'hui"),
    ("chhal taman dyal had l'commande", "Quel est le prix de cette commande ?"),
    ("3ndna ijtima3 ghda m3a l9 dyal sba7", "Nous avons une réunion demain à 9 heures du matin"),
    ("lclient ba9i ma khlsch", "Le client n'a pas encore payé"),
    ("khasna n9ess mn lmasarif had chhar", "Nous devons réduire les dépenses ce mois-ci"),
    ("wach lbudget wajed", "Le budget est-il prêt ?"),
    ("sift lia devis 3afak", "Envoyez-moi un devis s'il vous plaît"),
    ("l'marchandise wslat f lw9t", "La marchandise est arrivée à temps"),
    ("chokran 3la l'khedma dyalkom", "Merci pour votre travail"),
    # Banque
    ("bghit n7el compte f lbanka", "Je voudrais ouvrir un compte à la banque"),
    ("chhal kayn f lcompte dyali", "Combien y a-t-il sur mon compte ?"),
    ("bghit ndir virement", "Je voudrais faire un virement"),
    ("lcarte dyali tblokat", "Ma carte bancaire est bloquée"),
    ("chhal lfayda dyal had lkredi", "Quel est le taux d'intérêt de ce crédit ?"),
    ("khassni carnet dyal chèque", "J'ai besoin d'un chéquier"),
    ("wach lflous wslo", "L'argent est-il arrivé ?"),
    # Administration
    ("fin kayna lmo9ata3a", "Où se trouve l'arrondissement ?"),
    ("khassni nsawb la carte nationale", "Je dois faire ma carte nationale"),
    ("chno lwata2i9 li khassni njib", "Quels documents dois-je apporter ?"),
    ("bghit nsawb chahadat ssokna", "Je voudrais une attestation de résidence"),
    ("imta ghadi ykoun lwra9 wajed", "Quand les papiers seront-ils prêts ?"),
    ("fin ghadi nsini", "Où dois-je signer ?"),
    ("khassni nkhlles ttanber", "Je dois payer le timbre"),
    # Douane et commerce extérieur
    ("had sel3a jat mn lkharij", "Cette marchandise vient de l'étranger"),
    ("chhal ddiwana 3la had sel3a", "Combien de droits de douane sur cette marchandise ?"),
    ("fin l'facture dyal chchira", "Où est la facture d'achat ?"),
    ("sel3a ba9a f lport", "La marchandise est restée au port"),
    ("khassna transitaire", "Nous avons besoin d'un transitaire"),
    ("imta ghadi nkhrjo sel3a mn ddiwana", "Quand allons-nous sortir la marchandise de la douane ?"),
]

# La même phrase en écriture arabe (darija telle qu'on l'écrit au Maroc, mots français gardés tels qu'ils se disent).
# Les 20 phrases ajoutées le 19/11/2026 (banque, administration, douane) sont à relire par un locuteur marocain.
ECRITURE_ARABE = {
    "salam, bghit nhder m3a lmoudir 3afak": "سلام، بغيت نهضر مع المدير عافاك",
    "l'facture ghadi nsifetha lik lyoum": "الفاكتورة غادي نصيفطها ليك اليوم",
    "chhal taman dyal had l'commande": "شحال ثمن ديال هاد الكوموند",
    "3ndna ijtima3 ghda m3a l9 dyal sba7": "عندنا اجتماع غدا مع التسعة ديال الصباح",
    "lclient ba9i ma khlsch": "الكليان باقي ما خلصش",
    "khasna n9ess mn lmasarif had chhar": "خاصنا نقص من المصاريف هاد الشهر",
    "wach lbudget wajed": "واش البودجي واجد",
    "sift lia devis 3afak": "صيفط ليا الدوفي عافاك",
    "l'marchandise wslat f lw9t": "الماركانديز وصلات فالوقت",
    "chokran 3la l'khedma dyalkom": "شكرا على الخدمة ديالكم",
    "bghit n7el compte f lbanka": "بغيت نحل كونط فالبنكة",
    "chhal kayn f lcompte dyali": "شحال كاين فالكونط ديالي",
    "bghit ndir virement": "بغيت ندير فيرمون",
    "lcarte dyali tblokat": "لاكارط ديالي تبلوكات",
    "chhal lfayda dyal had lkredi": "شحال الفايدة ديال هاد الكريدي",
    "khassni carnet dyal chèque": "خاصني كارني ديال الشيك",
    "wach lflous wslo": "واش الفلوس وصلو",
    "fin kayna lmo9ata3a": "فين كاينة المقاطعة",
    "khassni nsawb la carte nationale": "خاصني نصاوب لاكارط ناسيونال",
    "chno lwata2i9 li khassni njib": "شنو الوثائق اللي خاصني نجيب",
    "bghit nsawb chahadat ssokna": "بغيت نصاوب شهادة السكنى",
    "imta ghadi ykoun lwra9 wajed": "إمتى غادي يكون الوراق واجد",
    "fin ghadi nsini": "فين غادي نسيني",
    "khassni nkhlles ttanber": "خاصني نخلص التنبر",
    "had sel3a jat mn lkharij": "هاد السلعة جات من الخارج",
    "chhal ddiwana 3la had sel3a": "شحال الديوانة على هاد السلعة",
    "fin l'facture dyal chchira": "فين الفاكتورة ديال الشرية",
    "sel3a ba9a f lport": "السلعة باقة فالبور",
    "khassna transitaire": "خاصنا ترانزيتير",
    "imta ghadi nkhrjo sel3a mn ddiwana": "إمتى غادي نخرجو السلعة من الديوانة",
}
SCORE_INCONNU = 60      # une phrase jamais essayée : ni facile ni difficile, elle passe avant une phrase bien maîtrisée


# Thèmes de l'atelier, choisis dans le chat (« apprends-moi le darija de la banque ») : tranches de PHRASES_PRO_DARIJA
THEMES_ATELIER = {"bureau": (0, 10), "banque": (10, 17), "administration": (17, 24), "douane": (24, 30)}
MOTS_THEMES = {
    "banque": r"banque|bancaire|banka|compte|virement|crédit|kredi|chéquier",
    "administration": r"administration|administratif|mo9ata3a|moqata3a|arrondissement|commune|papiers|wra9|"
                      r"carte nationale|attestation",
    "douane": r"douane|douanier|diwana|ddiwana|commerce extérieur|import\w*|export\w*|transitaire|port\b",
    "bureau": r"bureau|travail|entreprise|boulot|khedma|khdma|réunion|client",
}


def theme_atelier(texte):
    """Le thème demandé dans le chat (banque, administration, douane, bureau), ou None (toutes les phrases)."""
    return next((t for t, motif in MOTS_THEMES.items()
                 if _re.search(r"\b(?:" + motif + r")", texte or "", _re.I)), None)


def phrases_du_theme(theme):
    """Les phrases d'un thème de l'atelier (toutes si le thème est inconnu ou absent)."""
    if theme not in THEMES_ATELIER:
        return list(PHRASES_PRO_DARIJA)
    debut, fin = THEMES_ATELIER[theme]
    return PHRASES_PRO_DARIJA[debut:fin]


DU_THEME = {"bureau": "du bureau", "banque": "de la banque", "administration": "de l'administration",
            "douane": "de la douane"}   # « apprends-moi le darija de la douane »
ESSAIS_PAR_THEME = 10          # la moyenne d'un thème porte sur ses 10 derniers essais : le niveau d'aujourd'hui


def moyennes_par_theme(essais, recents=ESSAIS_PAR_THEME):
    """La moyenne des derniers essais de chaque thème de l'atelier : [(thème, moyenne, nombre d'essais)], le plus
    faible d'abord (celui à travailler). Les thèmes jamais essayés et les phrases hors thème (série de mots
    difficiles, phrase de l'élève) ne comptent pas."""
    theme_de = {p: t for t in THEMES_ATELIER for p, _ in phrases_du_theme(t)}
    par_theme = {}
    for e in essais:
        if e.get("phrase") in theme_de:
            par_theme.setdefault(theme_de[e["phrase"]], []).append(e["score"])
    moyennes = [(t, sum(s[-recents:]) / len(s[-recents:]), len(s[-recents:])) for t, s in par_theme.items()]
    return sorted(moyennes, key=lambda x: (x[1], x[0]))


def phrase_a_travailler(essais, phrases=None, rng=None):
    """Répétition espacée : la phrase dont le score récent (moyenne des 2 derniers essais) est le plus faible ; une
    phrase jamais essayée compte pour SCORE_INCONNU ; la phrase qui vient d'être essayée attend son tour.
    Renvoie (phrase, sens, score récent ou None)."""
    import random as _random
    phrases = phrases or PHRASES_PRO_DARIJA
    rng = rng or _random.Random()
    par_phrase = {}
    for e in essais:
        par_phrase.setdefault(e["phrase"], []).append(e["score"])
    recent = {p: sum(par_phrase[p][-2:]) / len(par_phrase[p][-2:]) for p, _ in phrases if p in par_phrase}
    derniere = essais[-1]["phrase"] if essais else None
    candidates = [(p, s) for p, s in phrases if p != derniere] or list(phrases)
    plus_faible = min(recent.get(p, SCORE_INCONNU) for p, _ in candidates)
    phrase, sens = rng.choice([(p, s) for p, s in candidates if recent.get(p, SCORE_INCONNU) == plus_faible])
    return phrase, sens, recent.get(phrase)


# ==========================================
# Langue d'une réponse, pour choisir la voix (écriture d'abord, puis mots caractéristiques)
# ==========================================
import re as _re

MOTS = {
    "Français": {"le", "la", "les", "des", "du", "de", "est", "et", "vous", "je", "tu", "pour", "avec", "une", "un",
                 "sur", "dans", "pas", "que", "qui", "au", "aux", "ce", "cette", "à", "il", "elle", "sont", "par",
                 "mais", "ou", "votre", "mon", "ton", "bonjour", "bonsoir", "merci", "impôt", "taux", "être", "avez"},
    "English": {"the", "is", "and", "you", "of", "to", "in", "for", "with", "this", "that", "are", "it", "your",
                "what", "how", "hello", "thanks", "can", "will", "have", "has", "be"},
    "Español": {"el", "los", "las", "es", "y", "usted", "para", "con", "una", "por", "del", "está", "son", "como",
                "pero", "muy", "hola", "gracias", "tiene", "su", "más", "qué"},
    "Darija": {"wach", "kifach", "bghit", "dyal", "mzyan", "bzaf", "labas", "chno", "chnou", "daba", "kayn", "walakin",
               "safi", "hna", "nta", "nti", "ana", "3lik", "3lach", "fin", "kidayr", "ghadi", "machi", "had", "hadchi",
               "smahli", "baraka", "chokran", "salam", "zwin", "khoya", "khti", "mezyan", "kolchi", "dima"},
}
# Mots propres au darija (absents de l'arabe standard, ou presque) : un seul suffit pour choisir la voix marocaine.
# Les mots communs aux deux (كيف، غدا، في، هذا…) n'y sont pas, pour qu'un texte en arabe standard garde sa voix.
DARIJA_ARABE = {
    # mots de liaison et questions
    "واش", "ديال", "كيفاش", "دابا", "هاد", "هادشي", "هادي", "هادا", "هادوك", "هاديك", "هاداك", "شنو", "شنا", "شكون",
    "فين", "منين", "فاش", "علاش", "شحال", "بشحال", "بزاف", "شوية", "شويا", "شي", "والو", "ياك", "راه", "راها", "راني",
    "راك", "راكي", "واخا", "كاين", "كاينة", "كاينين", "ماشي", "غادي", "غادية", "ديما", "البارح", "مزيان",
    "مزيانة", "زوين", "زوينة", "بصح", "لاباس", "داز", "نهارك", "دغيا", "حيت", "باش", "مورا",
    # possessifs « ديال… »
    "ديالك", "ديالي", "ديالو", "ديالها", "ديالنا", "ديالكم", "ديالهم",
    # pronoms
    "نتا", "نتي", "نتوما", "حنا", "هوما",
    # verbes courants (préfixes ك / غ du darija)
    "بغيت", "بغيتي", "بغينا", "بغيتو", "كنبغي", "كتبغي", "كيبغي", "كيداير", "كيدايرة", "كيدايرين", "كندير", "كتدير",
    "كيدير", "كنقول", "كتقول", "كيقول", "كنعرف", "كتعرف", "عرفتي", "فهمتي", "كنهضر", "كتهضر", "هضر", "نهضرو", "جيت",
    "جيتي", "مشيت", "مشيتي", "خاصني", "خاصك", "خاصنا",
    # personnes et choses du quotidien
    "خويا", "ختي", "الدراري", "عافاك", "صيفط", "صيفطي",
}
# « ف + ال » collés (فالوقت، فالبور، فالدار…) : en darija, « dans le / à la » devant un lieu ou un moment. Seulement
# devant ces noms-là : en arabe standard, « فال… » se lit aussi « fa-l… » (« donc le… », comme فالحل).
LIEUX_ET_MOMENTS = ("وقت", "بور", "دار", "ديور", "مغرب", "صباح", "عشية", "ليل", "خدمة", "سوق", "بنك", "إدارة", "ادارة",
                    "مكتب", "طريق", "مدينة", "بلاد", "شهر", "عام", "سيمانة", "كار", "طوموبيل", "حانوت", "قهوة")
FI_AL_DARIJA = _re.compile(r"^فال(?:" + "|".join(LIEUX_ET_MOMENTS) + r")$")
# La négation du darija « ما…ش » en un seul mot : ماعرفتش، ماكاينش، مافهمتش… (écrite en deux mots, « ما خلصش », elle
# n'est pas retenue : « ما يعيش » est aussi de l'arabe standard)
NEGATION_DARIJA = _re.compile(r"^ما[؀-ۿ]{2,}ش$")
ARABE = _re.compile(r"[؀-ۿ]")
LATIN = _re.compile(r"[A-Za-zÀ-ÿ]")


# Mots darija ajoutés par l'administratrice depuis l'administration (gardés en base, chargés au démarrage)
CLE_MOTS_DARIJA = "langues:mots_darija"
MOTS_AJOUTES = set()
# Mots intégrés (DARIJA_ARABE) que l'administratrice a écartés, car aussi employés en arabe standard
CLE_MOTS_ECARTES = "langues:mots_darija_ecartes"
MOTS_ECARTES = set()
_MOT_ARABE = _re.compile(r"^[؀-ۿ]{2,20}$")


def charger_mots_darija(memoire):
    """Charge les mots ajoutés (au démarrage du serveur). Renvoie leur nombre."""
    import json
    brut = memoire.reglage(CLE_MOTS_DARIJA) if memoire is not None else None
    MOTS_AJOUTES.clear()
    MOTS_AJOUTES.update(json.loads(brut) if brut else [])
    ecartes = memoire.reglage(CLE_MOTS_ECARTES) if memoire is not None else None
    MOTS_ECARTES.clear()
    MOTS_ECARTES.update(m for m in (json.loads(ecartes) if ecartes else []) if m in DARIJA_ARABE)
    return len(MOTS_AJOUTES)


def mots_darija_actifs():
    """Les mots qui font choisir la voix marocaine : intégrés (sauf écartés) et ajoutés."""
    return (DARIJA_ARABE - MOTS_ECARTES) | MOTS_AJOUTES


def integres_aussi_standard():
    """Mots intégrés de DARIJA_ARABE trouvés aussi dans les textes de référence en arabe standard :
    [(mot, occurrences, écarté ?)], les plus fréquents d'abord, pour que l'administratrice décide de les garder."""
    trouves = [(m, aussi_standard(m), m in MOTS_ECARTES) for m in DARIJA_ARABE]
    return sorted((t for t in trouves if t[1]), key=lambda t: (-t[1], t[0]))


def ecarter_mot_integre(memoire, mot, ecarter=True):
    """Écarte (ou remet) un mot intégré : écarté, il ne fait plus choisir la voix marocaine. Gardé en base."""
    import json
    if mot not in DARIJA_ARABE:
        raise ValueError(f"« {mot} » n'est pas un mot darija intégré")
    (MOTS_ECARTES.add if ecarter else MOTS_ECARTES.discard)(mot)
    memoire.definir_reglage(CLE_MOTS_ECARTES, json.dumps(sorted(MOTS_ECARTES), ensure_ascii=False))


_REFERENCE_STANDARD = {}


FICHIERS_STANDARD = ("arabe_standard_cgi.json.gz",      # langue juridique et fiscale (CGI 2026 en arabe)
                     "arabe_standard_courant.json.gz")  # langue de tous les jours (phrases Tatoeba, CC BY 2.0 FR)
_VOYELLES_BREVES = _re.compile("[\u064B-\u0652\u0670\u0640]")


def reference_standard():
    """Les formes de mots de l'arabe standard de textes de référence (le CGI 2026 en arabe et des phrases de la vie
    courante), avec leur nombre d'occurrences additionné : {"source": …, "sources": [...], "mots": {mot: n}}.
    Chargé au premier usage."""
    if not _REFERENCE_STANDARD:
        import gzip
        import json
        from pathlib import Path
        sources, mots = [], {}
        for nom in FICHIERS_STANDARD:
            with gzip.open(Path(__file__).with_name(nom), "rt", encoding="utf-8") as f:
                ref = json.load(f)
            sources.append(ref["source"])
            for m, n in ref["mots"].items():
                mots[m] = mots.get(m, 0) + n
        _REFERENCE_STANDARD.update(source=" ; ".join(sources), sources=sources, mots=mots)
    return _REFERENCE_STANDARD


def aussi_standard(mot):
    """Nombre d'occurrences du mot (ou de sa forme avec l'article « ال ») dans les textes de référence en arabe
    standard. Les voyelles brèves et la tatouil sont ignorées (« عِنْدَكَ » = « عندك »)."""
    mots = reference_standard()["mots"]
    mot = _VOYELLES_BREVES.sub("", mot or "")
    return mots.get(mot, 0) + (mots.get("ال" + mot, 0) if not mot.startswith("ال") else 0)


def ajouter_mots_darija(memoire, texte, forcer=()):
    """Ajoute les mots en écriture arabe du texte (séparés par des espaces, virgules ou retours à la ligne).
    Un mot trouvé dans le texte de référence en arabe standard est mis de côté (il ferait lire l'arabe standard avec
    la voix marocaine), sauf s'il est dans `forcer`. Renvoie (ajoutés, refusés, déjà connus, aussi standard
    {mot: occurrences})."""
    import json
    candidats = [m.strip() for m in _re.split(r"[\s,،;؛]+", texte or "") if m.strip()]
    ajoutes, refuses, connus, standard = [], [], [], {}
    for m in candidats:
        if not _MOT_ARABE.match(m):
            refuses.append(m)
        elif m in mots_darija_actifs():
            connus.append(m)
        elif aussi_standard(m) and m not in forcer:
            standard[m] = aussi_standard(m)
        else:
            MOTS_AJOUTES.add(m)
            ajoutes.append(m)
    if ajoutes:
        memoire.definir_reglage(CLE_MOTS_DARIJA, json.dumps(sorted(MOTS_AJOUTES), ensure_ascii=False))
    return ajoutes, refuses, connus, standard


def retirer_mot_darija(memoire, mot):
    import json
    MOTS_AJOUTES.discard(mot)
    memoire.definir_reglage(CLE_MOTS_DARIJA, json.dumps(sorted(MOTS_AJOUTES), ensure_ascii=False))


_TANWIN = _re.compile("[\u064B-\u064D]")
_FINALE_CASUELLE = _re.compile("[\u064E-\u0650]\u0651?$|\u0651[\u064E-\u0650]$")


def voyelle_a_la_standard(mots):
    """Vrai si les mots sont voyellés comme l'arabe standard : un tanwin (ـٌ ـً ـٍ), ou au moins la moitié des mots
    voyellés (deux au moins) finissant par une voyelle brève. La darija voyellée finit plutôt par un soukoun
    (« وَاشْ كَايْنْ »)."""
    voyelles = [m for m in mots if _VOYELLES_BREVES.search(m)]
    if any(_TANWIN.search(m) for m in voyelles):
        return True
    finales = sum(1 for m in voyelles if _FINALE_CASUELLE.search(m))
    return len(voyelles) >= 2 and finales * 2 >= len(voyelles)


def detecter_langue(texte, defaut="Français"):
    """Langue de la voix pour un texte : Arabe ou Darija pour l'écriture arabe (mots darija reconnus), sinon Français,
    English ou Español selon les mots caractéristiques. Français par défaut (langue de l'application)."""
    texte = texte or ""
    nb_arabe, nb_latin = len(ARABE.findall(texte)), len(LATIN.findall(texte))
    if nb_arabe > nb_latin:
        bruts = [m.strip("؟،؛٪.") for m in _re.findall(r"[؀-ۿ]+", texte)]  # sans la ponctuation arabe
        mots_arabes = {_VOYELLES_BREVES.sub("", m) for m in bruts} - {""}   # « وَاشْ » = « واش »
        reconnus = mots_arabes & mots_darija_actifs()
        darija = reconnus or any(NEGATION_DARIJA.match(m) or FI_AL_DARIJA.match(m) for m in mots_arabes)
        # Voyellé à la manière de l'arabe standard (tanwin, terminaisons casuelles « ـَ ـُ ـِ ») : arabe standard, sauf
        # deux mots darija différents au moins (« هَلْ مَشَيْتَ إِلَى السُّوقِ » n'est pas de la darija)
        if darija and voyelle_a_la_standard(bruts) and len(reconnus) < 2:
            return "Arabe"
        return "Darija" if darija else "Arabe"
    # Écriture latine : la voix marocaine lit mal le darija en lettres latines (3lik, l7sab) ; on choisit la voix
    # française, anglaise ou espagnole qui lit le mieux le texte
    mots = _re.findall(r"[a-zà-ÿ0-9']+", texte.lower())
    scores = {langue: sum(1 for m in mots if m in liste) for langue, liste in MOTS.items() if langue != "Darija"}
    meilleure = max(scores, key=scores.get)
    return meilleure if scores[meilleure] > 0 else defaut


# « apprends-moi à dire : … », « comment prononcer « … » » : la phrase de l'élève, marquée par « : » ou des guillemets
# (sans marque, « apprends-moi à dire bonjour en anglais » demande une traduction, pas un atelier)
_PHRASE_CHOISIE = _re.compile(
    r"(?:apprends?[- ]moi à (?:dire|prononcer)|comment (?:dire|prononcer|on prononce)|aide[- ]moi à prononcer|"
    r"je veux (?:dire|prononcer)|kifach ngoul)\s*(?:en ([a-zà-ÿ]+)\s*)?"
    r"(?::\s*[«\"“]?\s*(?P<a>.+?)|[«\"“]\s*(?P<b>.+?))\s*[»\"”]?\s*[?.!]?\s*$", _re.I | _re.S)
NOMS_DE_LANGUES = {"darija": "Darija", "arabe": "Arabe", "français": "Français", "francais": "Français",
                   "anglais": "English", "english": "English", "espagnol": "Español"}
LONGUEUR_MAX_PHRASE = 200      # une phrase à travailler, pas un texte entier


def phrase_choisie(texte):
    """La phrase que l'élève veut travailler (« apprends-moi à dire : wach kayn chi bank 9rib ? ») et sa langue :
    celle qu'il nomme (« … à dire en anglais : … »), sinon le darija s'il y en a les marques (3, 7, 9 dans un mot,
    « dyal », « wach »…), sinon la langue reconnue. None sans phrase marquée."""
    m = _PHRASE_CHOISIE.search(texte or "")
    if not m:
        return None
    phrase = (m.group("a") or m.group("b") or "").strip(" «»\"“”")
    if not _re.search(r"\w", phrase) or len(phrase) > LONGUEUR_MAX_PHRASE:
        return None
    nommee = NOMS_DE_LANGUES.get((m.group(1) or "").lower())
    if nommee:
        return phrase, nommee
    mots = _re.findall(r"[a-zà-ÿ0-9']+", phrase.lower())
    if any(x in MOTS["Darija"] or (_re.search(r"[379]", x) and _re.search(r"[a-z]", x)) for x in mots):
        return phrase, "Darija"
    return phrase, detecter_langue(phrase)


PART_MIN_VOIX_PHRASE = 0.3     # part des mots caractéristiques pour dire qu'une phrase est en français ou en anglais


def voix_de_la_phrase(phrase, langue):
    """La voix qui doit prononcer une phrase d'atelier : celle de la langue choisie, sauf une phrase en écriture
    latine vraiment française ou anglaise (au moins 30 % de mots caractéristiques, aucun mot de darija comme
    « dyal » ou « 3lik ») proposée en arabe ou en darija : elle est lue par la voix fr-FR ou en-US, pas ar-MA.
    Un mot français dans une phrase darija (« la facture ») ne change pas la voix."""
    defaut = LANGUES[langue]["voix"]
    if langue not in ("Darija", "Arabe") or len(ARABE.findall(phrase or "")) >= len(LATIN.findall(phrase or "")):
        return defaut
    mots = _re.findall(r"[a-zà-ÿ0-9']+", (phrase or "").lower())
    if not mots or any(m in MOTS["Darija"] or (_re.search(r"[379]", m) and _re.search(r"[a-z]", m)) for m in mots):
        return defaut
    parts = {l: sum(m in MOTS[l] for m in mots) / len(mots) for l in ("Français", "English")}
    meilleure = max(parts, key=parts.get)
    return LANGUES[meilleure]["voix"] if parts[meilleure] >= PART_MIN_VOIX_PHRASE else defaut


def partie_dans_la_langue(texte, langue):
    """Ce que la voix doit lire : les lignes écrites dans l'écriture de la langue (le salut en darija n'est pas lu
    par la voix française, et inversement)."""
    arabe = langue in ("Arabe", "Darija") and len(ARABE.findall(texte or "")) > 0
    lignes = []
    for ligne in (texte or "").splitlines():
        a, l = len(ARABE.findall(ligne)), len(LATIN.findall(ligne))
        if (arabe and a >= l and a) or (not arabe and l >= a and l) or (not a and not l):
            lignes.append(ligne)
    garde = "\n".join(lignes).strip()
    if not arabe:                      # dans une ligne mixte, retirer les mots en écriture arabe
        garde = _re.sub(r"[؀-ۿ][؀-ۿ\s،؟]*", " ", garde)
    return garde or texte


MAX_SEGMENTS = 6
MIN_CARACTERES_SEGMENT = 12


def segments_par_langue(texte, langue_principale=None):
    """Une réponse mixte découpée pour la voix : [(langue, morceau)], chaque phrase avec sa langue, les phrases
    voisines de même langue regroupées. Écriture arabe → Darija ou Arabe ; écriture latine → langue reconnue par ses
    mots, sinon la langue principale. Au plus MAX_SEGMENTS morceaux (les plus courts rejoignent leur voisin)."""
    texte = (texte or "").strip()
    principale = langue_principale or detecter_langue(texte)
    phrases = [p.strip() for p in _re.split(r"(?<=[.!?؟…])\s+|\n+|\s+[—–]\s+", texte) if p and p.strip()]
    segments = []
    for p in phrases:
        if not (ARABE.search(p) or LATIN.search(p)):          # chiffres, ponctuation : avec le morceau précédent
            langue = segments[-1][0] if segments else principale
        elif len(ARABE.findall(p)) > len(LATIN.findall(p)):
            langue = detecter_langue(p)
        else:
            langue = detecter_langue(p, defaut=principale if principale not in ("Arabe", "Darija") else "Français")
        if segments and segments[-1][0] == langue:
            segments[-1] = (langue, segments[-1][1] + " " + p)
        else:
            segments.append((langue, p))
    # les morceaux trop courts (« OK. », « Salam ! ») rejoignent leur voisin plutôt que changer de voix pour un mot
    i = 0
    while len(segments) > 1 and i < len(segments):
        if len(segments[i][1]) < MIN_CARACTERES_SEGMENT and (ARABE.search(segments[i][1]) is None) == (
                segments[i][0] not in ("Arabe", "Darija")):
            voisin = i - 1 if i > 0 else i + 1
            langue = segments[voisin][0]
            a, b = sorted((i, voisin))
            segments[a:b + 1] = [(langue, segments[a][1] + " " + segments[b][1])]
            i = max(0, a - 1)
            continue
        i += 1
    fusion = []
    for langue, morceau in segments:
        if fusion and fusion[-1][0] == langue:
            fusion[-1] = (langue, fusion[-1][1] + " " + morceau)
        else:
            fusion.append((langue, morceau))
    while len(fusion) > MAX_SEGMENTS:                          # trop de changements : on garde les plus longs morceaux
        i = min(range(len(fusion)), key=lambda k: len(fusion[k][1]))
        voisin = i - 1 if i > 0 else i + 1
        a, b = sorted((i, voisin))
        fusion[a:b + 1] = [(fusion[a if len(fusion[a][1]) >= len(fusion[b][1]) else b][0],
                            fusion[a][1] + " " + fusion[b][1])]
    fusion = [(langue, morceau.strip(" —–-")) for langue, morceau in fusion if morceau.strip(" —–-")]
    return fusion or [(principale, texte)]
