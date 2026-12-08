"""Tests du modèle de données : composants, bornes, fils, montage."""

import pytest

from simulateur.composants import (
    PALETTE, Batterie, Borne, Chassis, ErreurMontage, Fil, Interrupteur, Lampe,
    Montage, MoteurDC, Resistance, Roue,
)


def test_bornes_par_type():
    assert [b.nom for b in Batterie().bornes] == ["+", "-"]
    assert [b.nom for b in MoteurDC().bornes] == ["+", "-"]
    for classe in (Interrupteur, Resistance, Lampe):
        assert [b.nom for b in classe().bornes] == ["a", "b"]
    assert Chassis().bornes == []
    assert Roue().bornes == []


def test_palette_complete():
    assert set(PALETTE) == {"batterie", "interrupteur", "moteur", "lampe",
                            "resistance", "chassis", "roue", "capteur", "controleur"}
    for nom, classe in PALETTE.items():
        assert classe().TYPE == nom


def test_ajout_attribue_des_identifiants_uniques():
    m = Montage()
    a = m.ajouter(Batterie())
    b = m.ajouter(Resistance())
    assert a.id != b.id
    assert a.bornes[0] == Borne(a.id, "+")


def test_ajout_avec_identifiant_impose():
    m = Montage()
    m.ajouter(Resistance(id=5))
    suivant = m.ajouter(Resistance())
    assert suivant.id == 6
    with pytest.raises(ErreurMontage):
        m.ajouter(Resistance(id=5))


def test_relier_et_supprimer_fil():
    m = Montage()
    bat = m.ajouter(Batterie())
    r = m.ajouter(Resistance())
    fil = m.relier(Borne(bat.id, "+"), Borne(r.id, "a"))
    assert m.fils == [fil]
    assert m.fils_de(Borne(r.id, "a")) == [fil]
    # suppression dans l'autre sens
    m.supprimer_fil(Fil(Borne(r.id, "a"), Borne(bat.id, "+")))
    assert m.fils == []


def test_fils_invalides_refuses():
    m = Montage()
    bat = m.ajouter(Batterie())
    r = m.ajouter(Resistance())
    with pytest.raises(ErreurMontage):
        m.relier(Borne(bat.id, "+"), Borne(bat.id, "+"))      # même borne
    with pytest.raises(ErreurMontage):
        m.relier(Borne(bat.id, "+"), Borne(r.id, "z"))        # borne inconnue
    with pytest.raises(ErreurMontage):
        m.relier(Borne(bat.id, "+"), Borne(99, "a"))          # composant inconnu
    m.relier(Borne(bat.id, "+"), Borne(r.id, "a"))
    with pytest.raises(ErreurMontage):
        m.relier(Borne(r.id, "a"), Borne(bat.id, "+"))        # doublon inversé


def test_supprimer_composant_retire_ses_fils():
    m = Montage()
    bat = m.ajouter(Batterie())
    r1 = m.ajouter(Resistance())
    r2 = m.ajouter(Resistance())
    m.relier(Borne(bat.id, "+"), Borne(r1.id, "a"))
    m.relier(Borne(r1.id, "b"), Borne(r2.id, "a"))
    m.relier(Borne(r2.id, "b"), Borne(bat.id, "-"))
    m.supprimer(r1.id)
    assert r1.id not in m.composants
    assert len(m.fils) == 1
    with pytest.raises(ErreurMontage):
        m.supprimer(r1.id)


def test_composants_mecaniques_sans_borne_electrique():
    m = Montage()
    m.ajouter(Chassis())
    m.ajouter(Roue())
    m.ajouter(Batterie())
    assert len(m.toutes_les_bornes()) == 2
    assert len(m.de_type(Roue)) == 1
