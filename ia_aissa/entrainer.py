"""Envoie IA AISSA à l'école : python -m ia_aissa.entrainer [--une-graine] [cle ...]

Par défaut, chaque matière est entraînée avec 3 graines (banc.GRAINES) et comparée au cerveau actuel : le meilleur
essai n'est écrit que si la moyenne des trois ne recule pas (examen, questions du banc d'essai). --une-graine : un
seul entraînement, écrit sans comparaison (ancienne manière, plus rapide)."""
import sys
import time

from .ecole import MATIERES, PAR_CLE, entrainer, sauvegarder


def _pc(x):
    return f"{x:6.1%}"


if __name__ == "__main__":
    une_graine = "--une-graine" in sys.argv
    cles = [c for c in sys.argv[1:] if not c.startswith("--")]
    matieres = [PAR_CLE[c] for c in cles] or MATIERES
    for m in matieres:
        debut = time.time()
        if une_graine:
            cerveau, historique = entrainer(m)
            sauvegarder(m, cerveau, historique)
            print(f"{m.domaine:28} {m.nom:42} {historique[0]['precision']:6.1%} -> "
                  f"{historique[-1]['precision']:6.1%}  ({time.time() - debut:.0f}s)")
            continue
        from .banc import comparer_graines
        r = comparer_graines(m)
        a, n, nl = r["actuel"], r["questions"], r["libres"]
        libres = (lambda x: f"  libres {x:.4g}/{nl}") if nl else (lambda x: "")
        print(f"{m.domaine:28} {m.nom:42} ({time.time() - debut:.0f}s)")
        if a:
            print(f"   actuel        : examen {_pc(a['examen'])}  banc {a['banc']}/{n}{libres(a['libres'])}")
        for e in r["essais"]:
            print(f"   graine {e['graine']}      : examen {_pc(e['examen'])}  banc {e['banc']}/{n}{libres(e['libres'])}")
        print(f"   moyenne       : examen {_pc(r['moyenne']['examen'])}  banc {r['moyenne']['banc']:.1f}/{n}"
              f"{libres(r['moyenne']['libres'])}"
              f"  (écart entre graines : {r['ecart_banc']} question(s))")
        if r["adopter"]:
            b = r["meilleur"]
            sauvegarder(m, b["cerveau"], b["historique"])
            print(f"   ✅ adopté : graine {b['graine']} (examen {_pc(b['examen'])}, banc {b['banc']}/{n})")
        else:
            print("   ❌ non adopté : la moyenne des graines ne fait pas mieux que le cerveau actuel")
