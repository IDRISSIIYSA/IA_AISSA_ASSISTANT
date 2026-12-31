"""
La voix d'IA AISSA : synthèse vocale et reconnaissance de la parole du navigateur (Web Speech API).
Fonctionne au mieux dans Chrome ou Edge. Les voix disponibles dépendent de l'appareil : la darija
utilise une voix arabe marocaine (ar-MA) si elle existe, sinon une voix arabe.
"""

import html
import json

_SCRIPT_COMMUN = """
<style>
  body { font-family: system-ui, sans-serif; margin: 0; color: #1f2328; }
  button { font-size: 15px; padding: 7px 14px; margin: 3px 6px 3px 0; border-radius: 8px;
           border: 1px solid #c7ccd1; background: #fff; cursor: pointer; }
  button.principal { background: #1f6feb; color: #fff; border-color: #1f6feb; }
  .note { font-size: 13px; color: #59636e; margin-top: 6px; }
  .score { font-size: 22px; font-weight: 600; margin-top: 8px; }
  .mot-ok { color: #1a7f37; } .mot-ko { color: #cf222e; text-decoration: underline; }
  @media (prefers-color-scheme: dark) {
    body { color: #e6edf3; } button { background: #161b22; color: #e6edf3; border-color: #30363d; }
    .note { color: #9198a1; }
  }
</style>
<script>
function choisirVoix(code) {
  const voix = speechSynthesis.getVoices();
  return voix.find(v => v.lang.replace('_', '-') === code)
      || voix.find(v => v.lang.startsWith(code.split('-')[0]));
}
function parler(texte, code, vitesse, suite) {
  if (!suite) speechSynthesis.cancel();      // suite : à la file des paroles (mot par mot)
  const u = new SpeechSynthesisUtterance(texte);
  u.lang = code; u.rate = vitesse || 1;
  const v = choisirVoix(code); if (v) u.voice = v;
  speechSynthesis.speak(u);
}
function motParMot(mots, code, vitesse) {
  speechSynthesis.cancel(); mots.forEach(m => parler(m, code, vitesse, true));
}
speechSynthesis.onvoiceschanged = () => speechSynthesis.getVoices();
</script>
"""


SEUIL_MOT_PAR_MOT = 70     # en dessous de ce score, l'atelier fait répéter les mots ratés un par un
LENT_MOT_PAR_MOT = 0.5     # chaque mot raté est lu seul, lentement (× la vitesse choisie par le visiteur)


def js(valeur):
    """Valeur Python -> littéral JavaScript sûr, même dans une balise <script> (texte venant de l'IA)."""
    return json.dumps(valeur).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def facteur_vitesse(vitesse):
    """La vitesse choisie par le visiteur (−30 % à +30 %) en facteur de la voix du navigateur (0,7 à 1,3)."""
    return round(1 + max(-30, min(30, int(vitesse or 0))) / 100, 2)


def bouton_ecouter(texte, code_voix, libelle="🔊 Écouter IA AISSA", vitesse=0):
    f = facteur_vitesse(vitesse)
    return f"""{_SCRIPT_COMMUN}
<script>const TEXTE = {js(texte)}, VOIX = {js(code_voix)};</script>
<button class="principal" onclick="parler(TEXTE, VOIX, {round(1 * f, 2)})">{html.escape(libelle)}</button>
<button onclick="parler(TEXTE, VOIX, {round(0.7 * f, 2)})">🐢 Plus lentement</button>
<button onclick="speechSynthesis.cancel()">⏹</button>"""


def atelier_prononciation(phrase, code_voix):
    """IA AISSA prononce la phrase, l'utilisateur la répète, le navigateur la transcrit et note la prononciation."""
    return f"""{_SCRIPT_COMMUN}
<script>const cible = {js(phrase)}, VOIX = {js(code_voix)}, SEUIL = {SEUIL_MOT_PAR_MOT}, LENT = {LENT_MOT_PAR_MOT};</script>
<div>
  <button class="principal" onclick="parler(cible, VOIX, 0.9)">🔊 IA AISSA prononce</button>
  <button onclick="parler(cible, VOIX, 0.6)">🐢 Lentement</button>
  <button id="micro" onclick="ecouter()">🎙️ À vous : répétez</button>
</div>
<div id="resultat" class="note">Cliquez sur 🎙️, autorisez le micro, puis répétez la phrase.</div>
<script>
function normaliser(t) {{
  return t.toLowerCase().normalize('NFD').replace(/[\\u0300-\\u036f\\u064B-\\u0655]/g, '')
          .replace(/[^\\p{{L}}\\p{{N}}\\s]/gu, ' ').split(/\\s+/).filter(Boolean);
}}
function distance(a, b) {{
  const d = Array.from({{length: a.length + 1}}, (_, i) => [i, ...Array(b.length).fill(0)]);
  for (let j = 1; j <= b.length; j++) d[0][j] = j;
  for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++)
    d[i][j] = Math.min(d[i-1][j] + 1, d[i][j-1] + 1, d[i-1][j-1] + (a[i-1] === b[j-1] ? 0 : 1));
  return d[a.length][b.length];
}}
function ecouter() {{
  const R = window.SpeechRecognition || window.webkitSpeechRecognition;
  const zone = document.getElementById('resultat');
  if (!R) {{ zone.textContent = "La reconnaissance vocale n'est pas disponible dans ce navigateur (utilisez Chrome ou Edge)."; return; }}
  const rec = new R(); rec.lang = VOIX; rec.maxAlternatives = 1;
  zone.textContent = "🎙️ Je vous écoute…";
  rec.onresult = e => {{
    const dit = e.results[0][0].transcript;
    const a = normaliser(cible).join(' '), b = normaliser(dit).join(' ');
    const score = Math.max(0, Math.round(100 * (1 - distance(a, b) / Math.max(a.length, b.length, 1))));
    const entendus = new Set(normaliser(dit));
    const mots = normaliser(cible).map(m => entendus.has(m) ? `<span class="mot-ok">${{m}}</span>`
      : `<span class="mot-ko" title="Écouter ce mot" onclick="parler(this.textContent, VOIX, LENT)">${{m}}</span>`).join(' ');
    const rates = normaliser(cible).filter(m => !entendus.has(m) && m.length > 1);   // « l' » seul ne se relit pas
    const repeter = score < SEUIL && rates.length
      ? `<button id="motparmot">🔁 Mot par mot (${{rates.length}})</button>` : '';
    const conseil = score >= 90 ? "Excellent ! 🎉" : score >= SEUIL ? "Très bien, retravaillez les mots soulignés."
                  : "Écoutez chaque mot raté, lu seul et lentement, puis réessayez la phrase.";
    zone.innerHTML = `<div class="score">Prononciation : ${{score}} / 100</div>
      <div>Entendu : « ${{dit}} »</div><div>${{mots}}</div><div class="note">${{conseil}}</div>${{repeter}}`;
    if (repeter) {{ const b = document.getElementById('motparmot');
      b.onclick = () => motParMot(rates, VOIX, LENT); motParMot(rates, VOIX, LENT); }}
  }};
  rec.onerror = e => zone.textContent = "Erreur du micro : " + e.error;
  rec.start();
}}
</script>"""


# ==========================================
# Atelier suivi : le score revient à l'application et est gardé dans le temps
# ==========================================
ATELIER_JS = """
export default function(component) {
  const { data, parentElement, setTriggerValue } = component;
  const cible = data.phrase, VOIX = data.voix, F = data.facteur || 1;    // vitesse choisie par le visiteur
  parentElement.innerHTML = `<style>__CSS__</style>
    <div class="atelier">
      <div class="phrase">« ${cible.replace(/</g, '&lt;')} »</div>
      ${data.arabe ? `<div class="phrase" dir="rtl" lang="ar">« ${data.arabe.replace(/</g, '&lt;')} »</div>` : ''}
      ${data.sens ? `<div class="sens">${data.sens.replace(/</g, '&lt;')}</div>` : ''}
      <button class="principal" data-v="0.9">🔊 IA AISSA prononce</button>
      <button data-v="0.6">🐢 Lentement</button>
      <button class="micro">🎙️ À vous : répétez</button>
      <div class="resultat">Cliquez sur 🎙️, autorisez le micro, puis répétez la phrase.</div>
    </div>`;
  const zone = parentElement.querySelector('.resultat');
  const dire = (texte, v) => { const u = new SpeechSynthesisUtterance(texte); u.lang = VOIX; u.rate = v;
    const voix = speechSynthesis.getVoices(); const choix = voix.find(x => x.lang.replace('_', '-') === VOIX)
      || voix.find(x => x.lang.startsWith(VOIX.split('-')[0])); if (choix) u.voice = choix; speechSynthesis.speak(u); };
  const parler = v => { speechSynthesis.cancel(); dire(cible, v); };
  // score bas : chaque mot raté lu seul, lentement, l'un après l'autre (file des paroles du navigateur)
  const motParMot = mots => { speechSynthesis.cancel(); mots.forEach(m => dire(m, __LENT__ * F)); };
  parentElement.querySelectorAll('button[data-v]').forEach(b => b.onclick = () => parler(parseFloat(b.dataset.v) * F));
  const normaliser = t => t.toLowerCase().normalize('NFD').replace(/[\\u0300-\\u036f\\u064B-\\u0655]/g, '')
    .replace(/[^\\p{L}\\p{N}\\s]/gu, ' ').split(/\\s+/).filter(Boolean);
  const distance = (a, b) => { const d = Array.from({length: a.length + 1}, (_, i) => [i, ...Array(b.length).fill(0)]);
    for (let j = 1; j <= b.length; j++) d[0][j] = j;
    for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++)
      d[i][j] = Math.min(d[i-1][j] + 1, d[i][j-1] + 1, d[i-1][j-1] + (a[i-1] === b[j-1] ? 0 : 1));
    return d[a.length][b.length]; };
  parentElement.querySelector('.micro').onclick = () => {
    const R = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!R) { zone.textContent = "La reconnaissance vocale n'est pas disponible dans ce navigateur (utilisez Chrome ou Edge)."; return; }
    const rec = new R(); rec.lang = VOIX; rec.maxAlternatives = 1; zone.textContent = '🎙️ Je vous écoute…';
    rec.onresult = e => {
      const dit = e.results[0][0].transcript, b = normaliser(dit).join(' ');
      const noter = t => { const a = normaliser(t).join(' ');
        return Math.max(0, Math.round(100 * (1 - distance(a, b) / Math.max(a.length, b.length, 1)))); };
      // le darija est transcrit en écriture arabe (ar-MA) : on note contre les deux écritures, la meilleure compte
      const scoreLatin = noter(cible), scoreArabe = data.arabe ? noter(data.arabe) : -1;
      const ecriture = scoreArabe > scoreLatin ? 'arabe' : 'latine';
      const score = Math.max(scoreLatin, scoreArabe), modele = ecriture === 'arabe' ? data.arabe : cible;
      const entendus = new Set(normaliser(dit));
      const rates = normaliser(modele).filter(m => !entendus.has(m) && m.length > 1);  // « l' » seul ne se relit pas
      const repeter = score < __SEUIL__ && rates.length;
      // lu en écriture arabe : chaque mot raté porte sa forme latine à côté (« خدمة — khedma »)
      const latin = m => ecriture === 'arabe' && !entendus.has(m) && (data.latin || {})[m]
        ? ` <small class="latin" dir="ltr">— ${data.latin[m]}</small>` : '';
      zone.innerHTML = `<div class="score">Prononciation : ${score} / 100 (écriture ${ecriture})</div>
        <div>Entendu : « ${dit.replace(/</g, '&lt;')} »</div>
        <div>${normaliser(modele).map(m => `<span class="${entendus.has(m) ? 'ok' : 'ko'}" data-mot="${m}">${m}</span>${latin(m)}`).join(' ')}</div>
        ${repeter ? `<div class="conseil">Écoutez chaque mot raté, lu seul et lentement, puis réessayez la phrase.</div>
          <button class="motparmot">🔁 Mot par mot (${rates.length})</button>` : ''}`;
      zone.querySelectorAll('.ko').forEach(s => { s.title = 'Écouter ce mot'; s.onclick = () => {
        speechSynthesis.cancel(); dire(s.dataset.mot, __LENT__ * F); }; });
      if (repeter) { zone.querySelector('.motparmot').onclick = () => motParMot(rates); motParMot(rates); }
      setTriggerValue('score', {score, dit, phrase: cible, ecriture, score_latin: scoreLatin,
                                score_arabe: scoreArabe, rates, quand: Date.now()});
    };
    rec.onerror = e => zone.textContent = 'Erreur du micro : ' + e.error;
    rec.start();
  };
}
"""
ATELIER_CSS = """
.atelier { font-family: inherit; }
.phrase { font-size: 18px; font-weight: 600; margin-bottom: 2px; }
.sens { font-size: 13.5px; color: #475569; margin-bottom: 8px; }
button { font-size: 15px; padding: 7px 14px; margin: 3px 6px 3px 0; border-radius: 999px; cursor: pointer;
         border: 1px solid #cbd5e1; background: #fff; color: #0f172a; }
button.principal { background: linear-gradient(180deg, #0369a1, #075985); color: #fff; border: none; }  /* blanc ≥ 5,9:1 */
.resultat { font-size: 14px; margin-top: 8px; color: #334155; }
.score { font-size: 22px; font-weight: 700; }
.ok { color: #15803d; } .ko { color: #b91c1c; text-decoration: underline; cursor: pointer; }
.conseil { font-size: 13.5px; color: #475569; margin-top: 4px; }
.latin { color: #475569; font-size: 12.5px; margin-right: 4px; }
"""
_atelier = None


def atelier_js():
    """Le code du composant, avec sa feuille de style, le seuil du « mot par mot » et sa lenteur."""
    return (ATELIER_JS.replace("__CSS__", ATELIER_CSS).replace("__SEUIL__", str(SEUIL_MOT_PAR_MOT))
            .replace("__LENT__", str(LENT_MOT_PAR_MOT)))


ARTICLES_LATINS = {"l": "l'", "f": "f ", "la": "la "}   # « l facture » = « الفاكتورة », « f lw9t » = « فالوقت »


def formes_latines(phrase, arabe):
    """{mot en écriture arabe (normalisé comme dans l'atelier): sa forme latine}, en alignant les mots des deux
    écritures ; un article latin (« l », « f », « la ») collé au mot arabe suivant est joint à son mot. {} si les deux
    écritures ne s'alignent pas."""
    if not arabe:
        return {}
    latins, arabes = normaliser_mots(phrase), normaliser_mots(arabe)
    i = 0
    while len(latins) > len(arabes) and i < len(latins) - 1:
        if latins[i] in ARTICLES_LATINS:
            latins[i:i + 2] = [ARTICLES_LATINS[latins[i]] + latins[i + 1]]
        i += 1
    return dict(zip(arabes, latins)) if len(latins) == len(arabes) else {}


def atelier_suivi(st, phrase, code_voix, sens="", cle="atelier", arabe=None, vitesse=0):
    """Atelier de prononciation dont le score revient à Python ; renvoie le dernier essai (ou None).
    vitesse : celle choisie par le visiteur ; « IA AISSA prononce » (0,9) et « 🐢 Lentement » (0,6) la suivent.
    Sous SEUIL_MOT_PAR_MOT, les mots ratés sont relus un par un, lentement (bouton « 🔁 Mot par mot ») ; chaque mot
    raté se réécoute d'un clic ; l'essai renvoyé porte la liste « rates »."""
    global _atelier
    if _atelier is None:
        _atelier = st.components.v2.component("ia_aissa_atelier", js=atelier_js())
    resultat = _atelier(key=cle, data={"phrase": phrase, "voix": code_voix, "sens": sens, "arabe": arabe or "",
                                       "latin": formes_latines(phrase, arabe),
                                       "facteur": facteur_vitesse(vitesse)},
                        on_score_change=lambda: None)
    try:
        return resultat["score"]
    except (KeyError, TypeError):
        return getattr(resultat, "score", None)


def noter_prononciation(memoire, utilisateur, langue, essai):
    """Garde un essai (une seule fois, repéré par son instant) ; renvoie True s'il était nouveau."""
    cle = f"prononciation:{utilisateur}:{int(essai['quand'])}"
    if memoire.reglage(cle) is not None:
        return False
    memoire.definir_reglage(cle, json.dumps({"langue": langue, "score": int(essai["score"]), "phrase": essai["phrase"],
                                             "ecriture": essai.get("ecriture", "latine"),
                                             "rates": [str(m) for m in (essai.get("rates") or [])][:20]},
                                            ensure_ascii=False))
    return True


DERNIERS_ESSAIS_DIFFICILES = 30   # les mots ratés comptent sur les 30 derniers essais (un mot maîtrisé sort de la liste)
TAILLE_SERIE_DIFFICILE = 6


def normaliser_mots(texte):
    """Comme le « normaliser » de l'atelier (JS) : minuscules, sans accents, voyelles brèves ni hamzas suscrites (sinon
    « إمتى » se couperait en « ا متى »), sans ponctuation."""
    import re
    import unicodedata
    t = "".join(c for c in unicodedata.normalize("NFD", str(texte or "").lower())
                if not ("\u0300" <= c <= "\u036f" or "\u064b" <= c <= "\u0655"))   # hamzas comprises
    return re.sub(r"[^\w\s]", " ", t).split()


def mots_difficiles(essais, n=TAILLE_SERIE_DIFFICILE):
    """Les mots le plus souvent ratés dans les derniers essais : [(mot, fois)], les plus ratés d'abord (à égalité, le
    plus récemment raté). Un mot réussi depuis (présent dans une phrase notée sans être raté) perd une occurrence."""
    compte, dernier = {}, {}
    for i, e in enumerate(essais[-DERNIERS_ESSAIS_DIFFICILES:]):
        rates = set(e.get("rates") or [])
        for m in rates:
            compte[m] = compte.get(m, 0) + 1
            dernier[m] = i
        for m in set(normaliser_mots(e.get("phrase", ""))) - rates:
            if m in compte:
                compte[m] -= 1
    gardes = [(m, c) for m, c in compte.items() if c > 0]
    return sorted(gardes, key=lambda t: (-t[1], -dernier[t[0]]))[:n]


def serie_difficile(essais, n=TAILLE_SERIE_DIFFICILE):
    """La série « vos mots difficiles » pour l'atelier : (phrase, mots), dans l'écriture du mot le plus raté (latine
    ou arabe : l'atelier note une phrase dans une seule écriture) ; None si aucun mot raté."""
    from .langues import ARABE
    mots = [m for m, _ in mots_difficiles(essais, 3 * n)]
    if not mots:
        return None
    arabe = bool(ARABE.search(mots[0]))
    mots = [m for m in mots if bool(ARABE.search(m)) == arabe][:n]
    return " ".join(mots), mots


def comparer_ecritures(essais):
    """Moyenne des scores par écriture lue (latine, arabe) : {"latine": (moyenne, nombre), "arabe": (…)}."""
    par = {}
    for e in essais:
        par.setdefault(e.get("ecriture", "latine"), []).append(e["score"])
    return {k: (round(sum(v) / len(v)), len(v)) for k, v in par.items()}


def suivi_prononciation(memoire, utilisateur):
    """Essais de prononciation dans l'ordre du temps : [{"quand": ms, "langue", "score", "phrase"}]."""
    prefixe = f"prononciation:{utilisateur}:"
    essais = [{"quand": int(k[len(prefixe):]), **json.loads(v)} for k, v in memoire.reglages(prefixe).items()]
    return sorted(essais, key=lambda e: e["quand"])
