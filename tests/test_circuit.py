"""Tests du calcul de circuit contre des résultats théoriques connus."""

import pytest

from simulateur.circuit import couple, courants_fils, fem_batterie, luminosite, puissance, resoudre
from simulateur.composants import (
    Batterie, Borne, Interrupteur, Lampe, Montage, MoteurDC, Resistance,
)


def B(composant, nom):
    """Raccourci : borne `nom` du composant."""
    return Borne(composant.id, nom)


def batterie_ideale(montage, tension=12.0):
    return montage.ajouter(Batterie(tension=tension, r_interne=0.0))


def test_12V_sur_6_ohms_donne_2A():
    m = Montage()
    bat = batterie_ideale(m)
    r = m.ajouter(Resistance(resistance=6.0))
    m.relier(B(bat, "+"), B(r, "a"))
    m.relier(B(r, "b"), B(bat, "-"))

    res = resoudre(m)
    assert res.valide
    assert res.courant(bat.id) == pytest.approx(2.0)
    assert res.courant(r.id) == pytest.approx(2.0)
    assert res.tension(B(bat, "+")) == pytest.approx(12.0)
    assert res.tension(B(bat, "-")) == pytest.approx(0.0)


def test_resistance_interne_de_la_batterie():
    m = Montage()
    bat = m.ajouter(Batterie(tension=12.0, r_interne=0.5))
    r = m.ajouter(Resistance(resistance=5.5))
    m.relier(B(bat, "+"), B(r, "a"))
    m.relier(B(r, "b"), B(bat, "-"))

    res = resoudre(m)
    assert res.courant(bat.id) == pytest.approx(2.0)              # 12 / (0,5 + 5,5)
    assert res.tension(B(bat, "+")) == pytest.approx(11.0)        # 12 − 0,5 × 2


def test_deux_resistances_en_serie():
    m = Montage()
    bat = batterie_ideale(m)
    r1 = m.ajouter(Resistance(resistance=4.0))
    r2 = m.ajouter(Resistance(resistance=2.0))
    m.relier(B(bat, "+"), B(r1, "a"))
    m.relier(B(r1, "b"), B(r2, "a"))
    m.relier(B(r2, "b"), B(bat, "-"))

    res = resoudre(m)
    assert res.courant(bat.id) == pytest.approx(2.0)              # 12 / 6
    assert res.courant(r1.id) == pytest.approx(2.0)
    assert res.courant(r2.id) == pytest.approx(2.0)
    assert res.tension(B(r1, "b")) == pytest.approx(4.0)          # pont diviseur


def test_deux_resistances_en_parallele():
    m = Montage()
    bat = batterie_ideale(m)
    r1 = m.ajouter(Resistance(resistance=12.0))
    r2 = m.ajouter(Resistance(resistance=6.0))
    for r in (r1, r2):
        m.relier(B(bat, "+"), B(r, "a"))
        m.relier(B(r, "b"), B(bat, "-"))

    res = resoudre(m)
    assert res.courant(r1.id) == pytest.approx(1.0)
    assert res.courant(r2.id) == pytest.approx(2.0)
    assert res.courant(bat.id) == pytest.approx(3.0)              # 12 / (12 ∥ 6 = 4 Ω)


def test_sens_du_courant_resistance_inversee():
    m = Montage()
    bat = batterie_ideale(m)
    r = m.ajouter(Resistance(resistance=6.0))
    m.relier(B(bat, "+"), B(r, "b"))      # branchée « à l'envers »
    m.relier(B(r, "a"), B(bat, "-"))

    res = resoudre(m)
    assert res.courant(r.id) == pytest.approx(-2.0)
    assert res.courant(bat.id) == pytest.approx(2.0)


def test_batterie_seule_ne_debite_pas():
    m = Montage()
    bat = batterie_ideale(m)
    res = resoudre(m)
    assert res.valide
    assert res.courant(bat.id) == pytest.approx(0.0)
    assert res.tension(B(bat, "+")) == pytest.approx(12.0)


def test_montage_vide():
    res = resoudre(Montage())
    assert res.valide
    assert res.courants == {}


# ------------------------------------------------------------------------------------
# Diagnostics (F7)
# ------------------------------------------------------------------------------------

def test_circuit_ouvert_donne_courant_nul():
    m = Montage()
    bat = batterie_ideale(m)
    r = m.ajouter(Resistance(resistance=6.0))
    m.relier(B(bat, "+"), B(r, "a"))          # la borne b de la résistance reste libre

    res = resoudre(m)
    assert res.valide
    assert res.courant(bat.id) == pytest.approx(0.0)
    assert res.courant(r.id) == pytest.approx(0.0)
    assert any("Circuit ouvert" in msg for msg in res.avertissements)
    assert any("Borne libre" in msg and "« b »" in msg for msg in res.avertissements)


def test_borne_libre_signalee():
    m = Montage()
    bat = batterie_ideale(m)
    r = m.ajouter(Resistance(resistance=6.0))
    m.relier(B(bat, "+"), B(r, "a"))
    m.relier(B(r, "b"), B(bat, "-"))
    libre = m.ajouter(Resistance(resistance=3.0))
    m.relier(B(bat, "+"), B(libre, "a"))

    res = resoudre(m)
    assert res.valide
    assert res.courant(bat.id) == pytest.approx(2.0)   # la résistance pendante ne change rien
    assert res.avertissements == [f"Borne libre : resistance n°{libre.id}, borne « b » non connectée."]


def test_court_circuit_batterie_ideale():
    m = Montage()
    bat = batterie_ideale(m)
    m.relier(B(bat, "+"), B(bat, "-"))

    res = resoudre(m)
    assert not res.valide
    assert "Court-circuit" in res.erreurs[0]
    assert res.courant(bat.id) == 0.0


def test_court_circuit_batterie_avec_resistance_interne():
    m = Montage()
    bat = m.ajouter(Batterie(tension=12.0, r_interne=0.05))
    r = m.ajouter(Resistance(resistance=6.0))
    m.relier(B(bat, "+"), B(r, "a"))
    m.relier(B(r, "b"), B(bat, "-"))
    m.relier(B(r, "a"), B(r, "b"))              # fil qui court-circuite la résistance

    res = resoudre(m)
    assert not res.valide
    assert any("Court-circuit" in e for e in res.erreurs)
    assert res.courant(bat.id) == pytest.approx(240.0)  # 12 / 0,05


def test_deux_batteries_ideales_en_parallele_sans_plantage():
    m = Montage()
    b1 = batterie_ideale(m, 12.0)
    b2 = batterie_ideale(m, 9.0)
    m.relier(B(b1, "+"), B(b2, "+"))
    m.relier(B(b1, "-"), B(b2, "-"))

    res = resoudre(m)                           # tensions incompatibles : pas de solution
    assert not res.valide
    assert "impossible" in res.erreurs[0]


def test_sous_circuit_isole_sans_source():
    m = Montage()
    bat = batterie_ideale(m)
    r = m.ajouter(Resistance(resistance=6.0))
    m.relier(B(bat, "+"), B(r, "a"))
    m.relier(B(r, "b"), B(bat, "-"))
    # Boucle de deux résistances sans source, séparée du reste
    r1 = m.ajouter(Resistance(resistance=1.0))
    r2 = m.ajouter(Resistance(resistance=1.0))
    m.relier(B(r1, "a"), B(r2, "a"))
    m.relier(B(r1, "b"), B(r2, "b"))

    res = resoudre(m)
    assert res.valide
    assert res.courant(bat.id) == pytest.approx(2.0)
    assert res.courant(r1.id) == pytest.approx(0.0)
    assert res.courant(r2.id) == pytest.approx(0.0)


def test_deux_circuits_independants():
    m = Montage()
    b1, b2 = batterie_ideale(m, 12.0), batterie_ideale(m, 6.0)
    r1, r2 = m.ajouter(Resistance(resistance=6.0)), m.ajouter(Resistance(resistance=3.0))
    for b, r in ((b1, r1), (b2, r2)):
        m.relier(B(b, "+"), B(r, "a"))
        m.relier(B(r, "b"), B(b, "-"))

    res = resoudre(m)
    assert res.valide
    assert res.courant(b1.id) == pytest.approx(2.0)
    assert res.courant(b2.id) == pytest.approx(2.0)


# ------------------------------------------------------------------------------------
# Interrupteur et lampe
# ------------------------------------------------------------------------------------


def circuit_batterie_interrupteur_lampe(ferme):
    m = Montage()
    bat = batterie_ideale(m)
    inter = m.ajouter(Interrupteur(ferme=ferme))
    lampe = m.ajouter(Lampe(resistance=12.0, puissance_nominale=12.0))
    m.relier(B(bat, "+"), B(inter, "a"))
    m.relier(B(inter, "b"), B(lampe, "a"))
    m.relier(B(lampe, "b"), B(bat, "-"))
    return m, bat, inter, lampe


def test_interrupteur_ferme_laisse_passer_le_courant():
    m, bat, inter, lampe = circuit_batterie_interrupteur_lampe(ferme=True)
    res = resoudre(m)
    assert res.valide
    assert res.courant(lampe.id) == pytest.approx(1.0, rel=1e-3)   # 12 / (12 + 0,001)
    assert res.courant(inter.id) == pytest.approx(1.0, rel=1e-3)
    assert puissance(lampe, res) == pytest.approx(12.0, rel=1e-3)
    assert luminosite(lampe, res) == pytest.approx(1.0, rel=1e-3)


def test_interrupteur_ouvert_coupe_le_courant():
    m, bat, inter, lampe = circuit_batterie_interrupteur_lampe(ferme=False)
    res = resoudre(m)
    assert res.valide
    assert res.courant(bat.id) == pytest.approx(0.0)
    assert res.courant(lampe.id) == pytest.approx(0.0)
    assert luminosite(lampe, res) == 0.0
    assert any("Circuit ouvert" in msg for msg in res.avertissements)
    # Tout le potentiel se retrouve aux bornes de l'interrupteur ouvert
    assert res.tension(B(inter, "a")) - res.tension(B(inter, "b")) == pytest.approx(12.0)


def test_basculer_interrupteur():
    m, bat, inter, lampe = circuit_batterie_interrupteur_lampe(ferme=False)
    inter.basculer()
    assert resoudre(m).courant(lampe.id) == pytest.approx(1.0, rel=1e-3)
    inter.basculer()
    assert resoudre(m).courant(lampe.id) == pytest.approx(0.0)


def test_lampe_sous_alimentee_brille_moins():
    m = Montage()
    bat = batterie_ideale(m, tension=6.0)
    lampe = m.ajouter(Lampe(resistance=12.0, puissance_nominale=12.0))
    m.relier(B(bat, "+"), B(lampe, "a"))
    m.relier(B(lampe, "b"), B(bat, "-"))
    res = resoudre(m)
    assert luminosite(lampe, res) == pytest.approx(0.25)            # P = 36 / 12 = 3 W


def test_interrupteur_ferme_directement_sur_batterie_est_un_court_circuit():
    m = Montage()
    bat = m.ajouter(Batterie(tension=12.0, r_interne=0.05))
    inter = m.ajouter(Interrupteur(ferme=True))
    m.relier(B(bat, "+"), B(inter, "a"))
    m.relier(B(inter, "b"), B(bat, "-"))
    res = resoudre(m)
    assert not res.valide
    assert any("Court-circuit" in e for e in res.erreurs)


# ------------------------------------------------------------------------------------
# Moteur DC
# ------------------------------------------------------------------------------------

def circuit_moteur(r_interne=0.0, inverse=False):
    m = Montage()
    bat = m.ajouter(Batterie(tension=12.0, r_interne=r_interne))
    mot = m.ajouter(MoteurDC(r_induit=0.5, k=0.05))
    plus, moins = ("-", "+") if inverse else ("+", "-")
    m.relier(B(bat, "+"), B(mot, plus))
    m.relier(B(mot, moins), B(bat, "-"))
    return m, bat, mot


def test_moteur_bloque_se_comporte_comme_sa_resistance():
    m, bat, mot = circuit_moteur(r_interne=0.1)
    res = resoudre(m)                                   # ω = 0
    assert res.valide
    assert res.courant(mot.id) == pytest.approx(12.0 / 0.6)
    assert couple(mot, res) == pytest.approx(0.05 * 20.0)


def test_force_contre_electromotrice():
    m, bat, mot = circuit_moteur()
    res = resoudre(m, vitesses={mot.id: 100.0})        # E = 0,05 × 100 = 5 V
    assert res.courant(mot.id) == pytest.approx((12.0 - 5.0) / 0.5)


def test_courant_moteur_diminue_quand_la_vitesse_augmente():
    m, bat, mot = circuit_moteur(r_interne=0.05)
    courants = [resoudre(m, vitesses={mot.id: w}).courant(mot.id) for w in (0, 50, 100, 150, 200)]
    assert all(c1 > c2 for c1, c2 in zip(courants, courants[1:]))


def test_vitesse_a_vide_courant_nul():
    m, bat, mot = circuit_moteur()
    res = resoudre(m, vitesses={mot.id: 12.0 / 0.05})  # k·ω = V
    assert res.courant(mot.id) == pytest.approx(0.0, abs=1e-9)
    assert couple(mot, res) == pytest.approx(0.0, abs=1e-9)


def test_moteur_en_generatrice_au_dela_de_la_vitesse_a_vide():
    m, bat, mot = circuit_moteur()
    res = resoudre(m, vitesses={mot.id: 300.0})        # E = 15 V > 12 V
    assert res.courant(mot.id) < 0                      # le moteur recharge la batterie
    assert res.courant(bat.id) < 0
    assert couple(mot, res) < 0                         # couple de freinage


def test_moteur_branche_a_l_envers_tourne_dans_l_autre_sens():
    m, bat, mot = circuit_moteur(inverse=True)
    res = resoudre(m)
    assert res.courant(mot.id) == pytest.approx(-24.0)
    assert couple(mot, res) < 0


def test_moteur_avec_interrupteur_ouvert():
    m = Montage()
    bat = batterie_ideale(m)
    inter = m.ajouter(Interrupteur(ferme=False))
    mot = m.ajouter(MoteurDC())
    m.relier(B(bat, "+"), B(inter, "a"))
    m.relier(B(inter, "b"), B(mot, "+"))
    m.relier(B(mot, "-"), B(bat, "-"))
    res = resoudre(m, vitesses={mot.id: 50.0})         # le véhicule roule encore sur sa lancée
    assert res.valide
    assert res.courant(mot.id) == pytest.approx(0.0)
    assert couple(mot, res) == pytest.approx(0.0)


# ------------------------------------------------------------------------------------
# État de charge de la batterie
# ------------------------------------------------------------------------------------


def test_fem_selon_la_charge():
    bat = Batterie(tension=12.0)
    assert fem_batterie(bat, 1.0) == pytest.approx(12.0)
    assert fem_batterie(bat, 0.5) == pytest.approx(12.0 * 0.925)
    assert fem_batterie(bat, 0.0) == 0.0
    assert 0 < fem_batterie(bat, 0.01) < fem_batterie(bat, 0.02)   # effondrement progressif


def test_batterie_vide_ne_debite_plus():
    m = Montage()
    bat = m.ajouter(Batterie(tension=12.0, r_interne=0.05))
    r = m.ajouter(Resistance(resistance=6.0))
    m.relier(B(bat, "+"), B(r, "a"))
    m.relier(B(r, "b"), B(bat, "-"))
    res = resoudre(m, charges={bat.id: 0.0})
    assert res.valide
    assert res.courant(r.id) == pytest.approx(0.0)
    assert any("Batterie vide" in msg for msg in res.avertissements)


# ------------------------------------------------------------------------------------
# Courant dans les fils (affichage)
# ------------------------------------------------------------------------------------


def test_courant_dans_les_fils_d_une_boucle_simple():
    m = Montage()
    bat = batterie_ideale(m)
    r = m.ajouter(Resistance(resistance=6.0))
    m.relier(B(bat, "+"), B(r, "a"))
    m.relier(B(r, "b"), B(bat, "-"))
    courants = courants_fils(m, resoudre(m))
    assert [abs(c) for c in courants] == pytest.approx([2.0, 2.0])
    assert courants[0] == pytest.approx(2.0)      # de « + » vers la résistance


def test_courant_dans_les_fils_en_parallele():
    m = Montage()
    bat = batterie_ideale(m)
    r1 = m.ajouter(Resistance(resistance=12.0))
    r2 = m.ajouter(Resistance(resistance=6.0))
    f1 = m.relier(B(bat, "+"), B(r1, "a"))
    f2 = m.relier(B(r1, "a"), B(r2, "a"))         # en chaîne : 3 A puis 2 A
    m.relier(B(r1, "b"), B(bat, "-"))
    m.relier(B(r2, "b"), B(bat, "-"))
    courants = courants_fils(m, resoudre(m))
    assert courants[m.fils.index(f1)] == pytest.approx(3.0)
    assert courants[m.fils.index(f2)] == pytest.approx(2.0)


def test_pas_de_courant_dans_les_fils_si_circuit_ouvert():
    m, bat, inter, lampe = circuit_batterie_interrupteur_lampe(ferme=False)
    assert courants_fils(m, resoudre(m)) == pytest.approx([0.0, 0.0, 0.0])
