"""Tests du calcul de circuit contre des résultats théoriques connus."""

import pytest

from simulateur.circuit import resoudre
from simulateur.composants import Batterie, Borne, Montage, Resistance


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
