import io
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from montage import analyser, en_nombres, mois_depuis_entete, monter  # noqa: E402

EXEMPLES = Path(__file__).resolve().parents[1] / "exemples"


def monter_fichier(contenu, nom):
    analyses = analyser(contenu, nom)
    return monter(analyses)


def excel(feuilles):
    tampon = io.BytesIO()
    with pd.ExcelWriter(tampon, engine="openpyxl") as w:
        for nom, (df, debut) in feuilles.items():
            df.to_excel(w, sheet_name=nom, index=False, startrow=debut)
            if debut:
                w.sheets[nom].cell(row=1, column=1, value="Tableau de bord — Société X")
    return tampon.getvalue()


def test_nombres_formats_francais():
    s = pd.Series(["1 234,56 €", "(500)", "1.234.567", "12,5", "Production", "01/02/2024", None])
    assert en_nombres(s).tolist()[:4] == [1234.56, -500.0, 1234567.0, 12.5]
    assert en_nombres(s)[4:].isna().all()


@pytest.mark.parametrize("entete,attendu", [
    ("Janv 2024", "2024-01"), ("févr.-24", "2024-02"), ("2024-03", "2024-03"), ("04/2024", "2024-04"),
    ("M05", "M05"), ("Juin", "M06"), ("Production", None), (pd.Timestamp("2024-07-01"), "2024-07"),
])
def test_mois_depuis_entete(entete, attendu):
    assert mois_depuis_entete(entete)[0] == attendu


def test_format_colonnes_avec_alias_et_accents():
    csv = "Mois;Service;Budget prévu;Réalisé;CA\n2024-01;Achats;1000;1200;1500\n2024-02;Achats;1000;980;1400\n"
    out, _ = monter_fichier(csv.encode("utf-8"), "a.csv")
    assert out[["budget", "reel", "revenus"]].values.tolist() == [[1000, 1200, 1500], [1000, 980, 1400]]


def test_journal_comptable_debit_credit_sans_budget():
    csv = (
        "Date;Compte;Libellé;Section;Débit;Crédit\n"
        "05/01/2024;601000;Achat matières;Production;1 000,00;\n"
        "12/01/2024;706000;Facture client;Commercial;;2 500,00\n"
        "20/01/2024;623000;Publicité;Commercial;300,00;\n"
        "15/01/2024;512000;Banque;;2 500,00;\n"
        "03/02/2024;601000;Achat matières;Production;1 300,00;\n"
        "10/02/2024;641000;Salaires;Production;500,00;\n"
    )
    out, rapport = monter_fichier(csv.encode("cp1252"), "journal.csv")
    prod = out[out.centre == "Production"].set_index("periode")
    assert prod.loc["2024-01", "reel"] == 1000 and prod.loc["2024-02", "reel"] == 1800
    assert prod.loc["2024-02", "budget"] == 1000           # reconstruit : moyenne des mois précédents
    assert out[out.centre == "Commercial"]["revenus"].iloc[0] == 2500
    assert "512" not in out.to_string()                      # compte de banque exclu
    assert any("reconstruit" in r for r in rapport)


def test_excel_large_feuilles_budget_et_reel_avec_titre_et_total():
    mois = ["Janv", "Févr", "Mars"]
    budget = pd.DataFrame({"Centre": ["Production", "R&D", "Total"], **{m: [100, 50, 150] for m in mois}})
    reel = pd.DataFrame({"Centre": ["Production", "R&D", "Total"],
                         **{m: [110 + i, 40, 150] for i, m in enumerate(mois)}})
    out, _ = monter_fichier(excel({"Budget 2024": (budget, 2), "Réalisé 2024": (reel, 2)}), "b.xlsx")
    assert set(out.centre) == {"Production", "R&D"}            # ligne Total exclue
    assert out.periode.unique().tolist() == ["2024-01", "2024-02", "2024-03"]  # année du nom de feuille
    p = out[out.centre == "Production"]
    assert p.budget.tolist() == [100, 100, 100] and p.reel.tolist() == [110, 111, 112]


def test_large_une_feuille_type_en_ligne_et_ca():
    df = pd.DataFrame({
        "Poste": ["Production", "Production", "Chiffre d'affaires"],
        "Type": ["Budget", "Réel", "Réel"],
        "2024-01": [100, 120, 300], "2024-02": [100, 90, 280],
    })
    out, _ = monter_fichier(excel({"Suivi": (df, 0)}), "c.xlsx")
    prod = out[out.centre == "Production"]
    assert prod.budget.tolist() == [100, 100] and prod.reel.tolist() == [120, 90]


def test_exemples_fournis_se_montent():
    for fichier in sorted(EXEMPLES.glob("*")):
        out, _ = monter_fichier(fichier.read_bytes(), fichier.name)
        assert len(out) > 0 and out["reel"].notna().all() and out["budget"].notna().all(), fichier.name


def test_prevision_du_mois_suivant_avec_intervalle():
    import controle_gestion_ia as cg
    df = cg.preparer(cg.generer_donnees_exemple(36))
    p = cg.prevoir(df)
    assert len(p) == df["centre"].nunique() and (p["periode"] == "2026-01").all()
    assert ((p["bas_95"] < p["prevision"]) & (p["prevision"] < p["haut_95"])).all()
    assert (p["saisonnalite"] == "oui").all()
    assert (cg.prevoir(cg.preparer(cg.generer_donnees_exemple(12)))["saisonnalite"] != "oui").all()


def test_prevision_robuste_aux_derives_et_couverture_mesuree():
    """Une dérive récente est suivie (tendance sur 12 périodes) ; la couverture de l'intervalle est mesurée en
    rejouant le passé et l'intervalle est élargi s'il s'est montré trop étroit."""
    import numpy as np
    import pandas as pd
    import controle_gestion_ia as cg
    rng = np.random.default_rng(0)
    periodes = [str(p) for p in pd.period_range("2023-01", periods=36, freq="M")]
    stable = 100_000 + rng.normal(0, 1_000, 36)
    derive = stable.copy()
    derive[24:] += np.arange(1, 13) * 5_000                    # un centre qui dérape sur la dernière année
    df = pd.DataFrame({"periode": periodes * 2, "centre": ["Stable"] * 36 + ["Dérive"] * 36,
                       "reel": np.concatenate([stable, derive])})
    p = cg.prevoir(df).set_index("centre")
    assert p.loc["Dérive", "prevision"] > 160_000                # la droite sur 36 mois prévoirait ~140 000
    assert p.loc["Stable", "bas_95"] < 100_000 < p.loc["Stable", "haut_95"]
    couverture, essais, _ = cg.couverture_reelle(stable)
    assert essais == 30 and couverture >= 0.8                     # un intervalle à 95 % qui couvre vraiment
    assert "sur 30 essai(s)" in p.loc["Stable", "couverture_reelle"]
    ruptures = np.r_[np.full(20, 100.0), np.full(20, 300.0)] + rng.normal(0, 1, 40)
    trop_etroit, _, rapports = cg.couverture_reelle(ruptures)
    assert trop_etroit < 0.95
    large = cg.prevoir(pd.DataFrame({"periode": [str(x) for x in pd.period_range("2023-01", periods=40, freq="M")],
                                     "centre": "Rupture", "reel": ruptures}))
    assert "élargi" in large["couverture_reelle"].iloc[0]


def test_prevision_du_trimestre_et_methode_qui_erre_le_moins():
    """Trois périodes d'avance, intervalle qui s'élargit ; la tendance récente gagne sur une série qui dérive,
    la droite sur tout l'historique sur une série stable bruitée."""
    import numpy as np
    import pandas as pd
    import controle_gestion_ia as cg
    rng = np.random.default_rng(1)
    periodes = [str(p) for p in pd.period_range("2023-01", periods=36, freq="M")]
    stable = 100_000 + rng.normal(0, 3_000, 36)
    derive = 100_000 + rng.normal(0, 1_000, 36)
    derive[24:] += np.arange(1, 13) * 5_000
    df = pd.DataFrame({"periode": periodes * 2, "centre": ["Stable"] * 36 + ["Dérive"] * 36,
                       "reel": np.concatenate([stable, derive])})
    t = cg.prevoir_trimestre(df)
    d = t[t["centre"] == "Dérive"].sort_values("pas")
    assert list(d["periode"]) == ["2026-01", "2026-02", "2026-03"] and list(d["pas"]) == [1, 2, 3]
    largeurs = (d["haut_95"] - d["bas_95"]).tolist()
    assert largeurs[0] < largeurs[1] < largeurs[2]                         # l'incertitude grandit à chaque pas
    assert d["meilleure_methode"].iloc[0].startswith("tendance récente") and d["prevision"].iloc[2] > d["prevision"].iloc[0]
    s = t[t["centre"] == "Stable"].iloc[0]
    assert s["erreur_historique"] <= s["erreur_recente"]
    # séance du 25/12/2026 : sur cette série stable bruitée, la moyenne des 12 dernières périodes erre encore moins
    assert s["erreur_moyenne"] < s["erreur_historique"] and s["meilleure_methode"] == "moyenne des 12 dernières périodes"
    recente, globale, essais = cg.erreurs_rejouees(derive)
    assert essais == 30 and recente < globale
    assert cg.meilleure_methode(derive)[0] == "tendance récente (12 périodes)"   # une dérive : pas la moyenne
    prevision, marge = cg.prevision_un_pas(np.array([10.0, 12, 14, 12]), methode="moyenne")
    assert prevision == 12 and abs(marge - 1.96 * np.std([10, 12, 14, 12], ddof=1) * np.sqrt(1.25)) < 1e-9
    stable_p = cg.prevoir(df[df["centre"] == "Stable"])
    assert stable_p["bas_95"].iloc[0] < 100_000 < stable_p["haut_95"].iloc[0]


def test_prevision_du_trimestre_elargie_d_apres_la_couverture_reelle():
    """Une marche aléatoire : l'intervalle à 3 pas, trop étroit sur le passé, est élargi (comme pour le mois
    suivant) ; assez couvert, ou trop peu d'essais : intervalle gardé."""
    import numpy as np
    import pandas as pd
    import controle_gestion_ia as cg
    periodes = [str(p) for p in pd.period_range("2023-01", periods=36, freq="M")]
    marche = 100_000 + np.cumsum(np.random.default_rng(0).normal(0, 2_000, 36))
    t = cg.prevoir_trimestre(pd.DataFrame({"periode": periodes, "centre": "Marche", "reel": marche}))
    assert all("élargi" in c for c in t["couverture_reelle"])
    couverture, essais, _ = cg.couverture_reelle(marche, pas=3)
    assert essais == 28 and couverture < 0.95
    _, marge_brute = cg.prevision_un_pas(marche, pas=3)
    trois = t[t["pas"] == 3].iloc[0]
    assert trois["haut_95"] - trois["bas_95"] > 2 * marge_brute * 1.5
    largeurs = (t["haut_95"] - t["bas_95"]).tolist()
    assert largeurs[0] <= largeurs[1] <= largeurs[2]
    assert t["couverture_reelle"].iloc[0] == cg.prevoir(
        pd.DataFrame({"periode": periodes, "centre": "Marche", "reel": marche}))["couverture_reelle"].iloc[0]
    assert cg.facteur_elargissement(0.97, 30, [3.0]) == 1.0                # assez couvert : intervalle gardé
    assert cg.facteur_elargissement(0.50, 8, [3.0]) == 1.0                 # trop peu d'essais pour conclure


def test_prevision_apres_une_rupture_part_du_nouveau_niveau():
    """Un saut récent (8 périodes) : la prévision part du nouveau niveau seulement, et le dit ; sans rupture, rien
    ne change."""
    import numpy as np
    import pandas as pd
    import controle_gestion_ia as cg
    periodes = [str(p) for p in pd.period_range("2023-01", periods=36, freq="M")]
    saut = np.r_[np.full(28, 100.0), np.full(8, 130.0)] + np.random.default_rng(0).normal(0, 2, 36)
    df = pd.DataFrame({"periode": periodes, "centre": "Saut", "reel": saut})
    brute, _ = cg.prevision_un_pas(saut)
    p = cg.prevoir(df).iloc[0]
    assert abs(p["prevision"] - 130) < 4 < abs(brute - 130)                # la tendance mêlée aux anciens niveaux erre
    assert "prévu depuis la rupture de 2025-05 (8 périodes)" in p["couverture_reelle"]
    t = cg.prevoir_trimestre(df)
    assert all(abs(v - 130) < 6 for v in t["prevision"]) and "depuis la rupture" in t["couverture_reelle"].iloc[2]
    y, mention = cg.depuis_la_rupture(np.full(36, 100.0) + np.random.default_rng(1).normal(0, 2, 36))
    assert mention == "" and len(y) == 36


def test_rupture_de_niveau_signalee_avec_sa_periode():
    """Un saut brutal et durable est signalé avec sa période ; une dérive lente, un coude ou du bruit ne le sont pas."""
    import numpy as np
    import pandas as pd
    import controle_gestion_ia as cg
    r = np.random.default_rng(0)
    saut = np.r_[np.full(20, 100.0), np.full(16, 130.0)] + r.normal(0, 3, 36)
    assert cg.detecter_rupture(saut)[0] == 20
    assert cg.detecter_rupture(100 + np.arange(36) * 2 + r.normal(0, 3, 36)) is None        # pente régulière
    assert cg.detecter_rupture(np.r_[np.full(18, 100.0), 100 + np.arange(1, 19) * 2.0] + r.normal(0, 2, 36)) is None
    assert cg.detecter_rupture(100 + r.normal(0, 5, 36)) is None                            # bruit
    assert cg.ruptures(cg.preparer(cg.generer_donnees_exemple(36))).empty                   # ni saison ni dérive
    periodes = [str(p) for p in pd.period_range("2023-01", periods=36, freq="M")]
    df = pd.DataFrame({"periode": periodes, "centre": "Usine", "reel": saut})
    t = cg.ruptures(df)
    assert t.iloc[0]["a_partir_de"] == "2024-09" and t.iloc[0]["variation"] == "+30%"


def test_saisonnalite_de_tout_l_historique_gardee_apres_une_rupture():
    """Séance du 25/12/2026 : une série saisonnière qui saute de niveau 8 périodes avant la fin. Le nouveau niveau seul
    est trop court pour mesurer la saison : elle est prise sur tout l'historique (chaque côté ramené à son niveau)."""
    import numpy as np
    import pandas as pd
    import controle_gestion_ia as cg
    rng = np.random.default_rng(0)
    t = np.arange(36)
    y = 100 + 10 * np.sin(2 * np.pi * t / 12) + rng.normal(0, 1, 36)
    y[28:] += 40
    df = pd.DataFrame({"periode": [str(p) for p in pd.period_range("2023-01", periods=36, freq="M")],
                       "centre": "Saison", "reel": y})
    coupe, mention, saison = cg.depuis_la_rupture_et_saison(y)
    assert len(coupe) == 8 and "rupture" in mention
    vraie = 10 * np.sin(2 * np.pi * (np.arange(12) + 28) / 12)          # décalée pour la série coupée
    assert np.abs(saison - vraie).max() < 2
    vrai = 140 + 10 * np.sin(2 * np.pi * np.array([36, 37, 38]) / 12)
    tr = cg.prevoir_trimestre(df)
    assert np.abs(tr["prevision"].to_numpy() - vrai).max() < 3          # sans la saison : environ 7 d'erreur
    p = cg.prevoir(df).iloc[0]
    assert p["saisonnalite"] == "oui (tout l'historique, malgré la rupture)" and abs(p["prevision"] - vrai[0]) < 3
    assert cg.depuis_la_rupture_et_saison(y[:20])[2] is None             # moins de 24 périodes : pas de saison
    assert cg.depuis_la_rupture_et_saison(100 + rng.normal(0, 1, 36))[2] is None   # sans rupture : rien à reprendre
    sans_saison = np.r_[np.full(20, 100.0), np.full(20, 300.0)] + rng.normal(0, 1, 40)
    assert cg.depuis_la_rupture_et_saison(sans_saison)[2] is None       # rupture sans saison : pas de bruit ajouté
