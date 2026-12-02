"""
La parole d'IA AISSA côté serveur :
- elle écoute : transcription de la voix (Whisper, modèle « base », multilingue, exécuté sur le serveur) ;
- elle parle : synthèse vocale neuronale (voix Microsoft Edge via edge-tts, dont des voix marocaines ar-MA).
edge-tts utilise le service de lecture à voix haute du navigateur Edge : il faut un accès internet.
"""

import asyncio
import base64
import io
import re

# Silence MP3 de ~0,3 s (15 trames de 24 ms), au même format que les voix edge-tts (24 kHz, mono, 48 kbit/s, sans
# en-tête ID3 ni Xing) : glissé entre deux langues d'une réponse mixte pour que le changement de voix soit naturel.
# Fabriqué par : ffmpeg -f lavfi -i anullsrc=r=24000:cl=mono -t 0.3 -c:a libmp3lame -b:a 48k -write_xing 0
# -id3v2_version 0
SILENCE_MP3 = base64.b64decode(
    "//NkxAAAAANIAAAAAExBTUVVVVVMQU1FMy4xMDBVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV"
    "VVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV//NkxHwAAANIAAAAAFVVVVVVVVVM"
    "QU1FMy4xMDBVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV"
    "VVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV//NkxHwAAANIAAAAAFVVVVVVVVVMQU1FMy4xMDBVVVVVVVVVVVVVVVVV"
    "VVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV"
    "VVVVVVVVVVVVVVVVVVVVVVVVVV//NkxHwAAANIAAAAAFVVVVVVVVVMQU1FMy4xMDBVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV"
    "VVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV//"
    "NkxHwAAANIAAAAAFVVVVVVVVVMQU1FMy4xMDBVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV"
    "VVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV//NkxHwAAANIAAAAAFVVVVVVVVVMQU"
    "1FMy4xMDBVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV"
    "VVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV//NkxHwAAANIAAAAAFVVVVVVVVVMQU1FMy4xMDBVVVVVVVVVVVVVVVVVVV"
    "VVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV"
    "VVVVVVVVVVVVVVVVVVVVVVVV//NkxHwAAANIAAAAAFVVVVVVVVVMQU1FMy4xMDBVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV"
    "VVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV//Nk"
    "xHwAAANIAAAAAFVVVVVVVVVMQU1FMy4xMDBVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV"
    "VVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV//NkxHwAAANIAAAAAFVVVVVVVVVMQU1F"
    "My4xMDBVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV"
    "VVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV//NkxHwAAANIAAAAAFVVVVVVVVVMQU1FMy4xMDBVVVVVVVVVVVVVVVVVVVVV"
    "VVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV"
    "VVVVVVVVVVVVVVVVVVVVVV//NkxHwAAANIAAAAAFVVVVVVVVVMQU1FMy4xMDBVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV"
    "VVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV//NkxH"
    "wAAANIAAAAAFVVVVVVVVVMQU1FMy4xMDBVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV"
    "VVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV//NkxHwAAANIAAAAAFVVVVVVVVVMQU1FMy"
    "4xMDBVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV"
    "VVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV//NkxHwAAANIAAAAAFVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV"
    "VVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV"
    "VVVVVVVVVVVVVVVVVVVV")


VOIX_NEURONALES = {
    "Arabe": "ar-SA-ZariyahNeural",
    "Darija": "ar-MA-MounaNeural",
    "Français": "fr-FR-DeniseNeural",
    "English": "en-US-AvaNeural",
    "Español": "es-ES-ElviraNeural",
}


def charger_oreille(taille="base"):
    from faster_whisper import WhisperModel
    return WhisperModel(taille, device="cpu", compute_type="int8")


def transcrire(oreille, audio):
    """audio : bytes ou fichier (wav, mp3…). Renvoie (texte, code langue détectée)."""
    donnees = io.BytesIO(audio if isinstance(audio, bytes) else audio.read())
    segments, info = oreille.transcribe(donnees, beam_size=1, vad_filter=True)
    return "".join(s.text for s in segments).strip(), info.language


def texte_a_dire(texte, limite=2500):
    """Retire la mise en forme Markdown pour une lecture naturelle."""
    t = re.sub(r"```.*?```", " ", texte, flags=re.S)
    t = re.sub(r"[*_#>`|]", " ", t)
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t[:limite]


def extrait_a_lire(texte, limite=700):
    """Le début de la réponse, coupé à une fin de phrase : la voix se fabrique vite et ne fait pas de monologue
    (le texte complet reste affiché)."""
    t = texte_a_dire(texte, limite + 200)
    if len(t) <= limite:
        return t
    coupe = max(t.rfind(f, 0, limite) for f in (". ", "! ", "? ", " : "))
    return t[:coupe + 1] if coupe > limite // 3 else t[:limite]


TRAME_MP3 = 144                  # octets d'une trame MP3 à 48 kbit/s et 24 kHz (24 ms)
DUREE_TRAME_S = 0.024


def duree_mp3(audio):
    """Durée d'un MP3 des voix (48 kbit/s, débit constant) d'après sa taille : 144 octets = 24 ms."""
    return len(audio or b"") / TRAME_MP3 * DUREE_TRAME_S


def premiere_phrase(texte, minimum=15, reste_minimum=20):
    """(première phrase, suite) : la première se fabrique et se lit pendant que la suite se fabrique. Une réponse
    d'une seule phrase (ou une suite trop courte) : (texte, "")."""
    import re
    for m in re.finditer(r"[.!?؟…](?=\s)", texte or ""):
        debut, suite = texte[:m.end()].strip(), texte[m.end():].strip()
        if len(debut) >= minimum:
            return (debut, suite) if len(suite) >= reste_minimum else (texte.strip(), "")
    return (texte or "").strip(), ""
PAUSES = {"virgule": 10, "défaut": 15, "point": 20}     # en trames : ~0,24 s, ~0,36 s, ~0,48 s
VITESSES = (-30, 30)             # bornes de la vitesse des voix, en %


def silence(trames):
    """Un silence de `trames` × 24 ms, au format des voix (trames du silence de référence mises bout à bout)."""
    unites = [SILENCE_MP3[i:i + TRAME_MP3] for i in range(0, len(SILENCE_MP3), TRAME_MP3)]
    return b"".join(unites[i % len(unites)] for i in range(trames))


def pause_apres(texte):
    """La pause qui suit un morceau : plus longue après un point (ou ? !), plus courte après une virgule."""
    fin = (texte or "").rstrip()[-1:]
    if fin in ".!?…؟":
        return silence(PAUSES["point"])
    if fin in ",;:،؛":
        return silence(PAUSES["virgule"])
    return silence(PAUSES["défaut"])


def synthetiser(texte, langue, vitesse=0):
    """Renvoie l'audio MP3 de la réponse dite par IA AISSA dans la langue demandée. vitesse : -30 à +30 (en %)."""
    import edge_tts
    vitesse = max(VITESSES[0], min(VITESSES[1], int(vitesse or 0)))

    async def _parler():
        tampon = io.BytesIO()
        async for morceau in edge_tts.Communicate(texte_a_dire(texte), VOIX_NEURONALES[langue],
                                                  rate=f"{vitesse:+d}%").stream():
            if morceau["type"] == "audio":
                tampon.write(morceau["data"])
        return tampon.getvalue()

    return asyncio.run(_parler())
