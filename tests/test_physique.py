"""Tests de la physique du véhicule et du terrain."""

import math

import pytest

from simulateur.composants import Chassis, Montage, Roue
from simulateur.physique import (
    G, RHO_AIR, Bosse, ParametresVehicule, Terrain, Vehicule,
)

DT = 1 / 120


def simuler(vehicule, couple, duree):
    for _ in range(round(duree / DT)):
        vehicule.pas(couple, DT)


# ---- Terrain -------------------------------------------------------------------------

def test_terrain_plat():
    t = Terrain()
    assert t.hauteur(10.0) == 0.0
    assert t.angle(10.0) == 0.0


def test_terrain_en_pente():
    t = Terrain(pente_deg=10.0)
    assert t.hauteur(100.0) == pytest.approx(100.0 * math.tan(math.radians(10)))
    assert t.angle(42.0) == pytest.approx(math.radians(10))


def test_bosse():
    t = Terrain(bosses=[Bosse(position=20.0, hauteur=1.0, largeur=3.0)])
    assert t.hauteur(20.0) == pytest.approx(1.0)
    assert t.angle(20.0) == pytest.approx(0.0)          # sommet plat
    assert t.angle(18.0) > 0                            # montée avant le sommet
    assert t.angle(22.0) < 0                            # descente après
    assert t.hauteur(100.0) == pytest.approx(0.0, abs=1e-9)


def test_derivee_coherente_avec_hauteur():
    t = Terrain(pente_deg=3.0, bosses=[Bosse(10.0, 0.5, 2.0), Bosse(30.0, -0.3, 4.0)])
    for x in (0.0, 8.5, 11.0, 29.0, 33.3):
        h = 1e-5
        numerique = (t.hauteur(x + h) - t.hauteur(x - h)) / (2 * h)
        assert t.derivee(x) == pytest.approx(numerique, rel=1e-5)


# ---- Transmission --------------------------------------------------------------------

def test_transmission():
    veh = Vehicule(ParametresVehicule(rayon_roue=0.3, reduction=10.0))
    veh.etat.v = 3.0
    assert veh.omega_moteur() == pytest.approx(100.0)       # 10 × 3 / 0,3
    assert veh.force_motrice(1.5) == pytest.approx(50.0)    # 10 × 1,5 / 0,3


def test_parametres_depuis_montage():
    m = Montage()
    assert ParametresVehicule.depuis_montage(m) is None
    m.ajouter(Chassis(masse=200.0, crr=0.02, cx_s=0.6))
    assert ParametresVehicule.depuis_montage(m) is None     # pas de roue
    m.ajouter(Roue(rayon=0.25, reduction=8.0))
    p = ParametresVehicule.depuis_montage(m)
    assert (p.masse, p.crr, p.cx_s, p.rayon_roue, p.reduction) == (200.0, 0.02, 0.6, 0.25, 8.0)


# ---- Dynamique -----------------------------------------------------------------------

def test_reste_immobile_sans_couple_sur_le_plat():
    veh = Vehicule()
    simuler(veh, 0.0, 5.0)
    assert veh.etat.v == 0.0
    assert veh.etat.x == 0.0


def test_acceleration_sans_frottement():
    params = ParametresVehicule(masse=100.0, crr=0.0, cx_s=0.0, rayon_roue=0.5, reduction=1.0)
    veh = Vehicule(params)
    simuler(veh, 10.0, 2.0)                                  # F = 20 N → a = 0,2 m/s²
    assert veh.etat.v == pytest.approx(0.4)
    assert veh.etat.x == pytest.approx(0.4, rel=0.01)        # ½·a·t²


def test_vitesse_limite_roulement_et_trainee():
    params = ParametresVehicule()
    veh = Vehicule(params)
    couple = 3.0
    simuler(veh, couple, 300.0)
    f = veh.force_motrice(couple)
    f_roul = params.masse * G * params.crr
    v_theorique = math.sqrt((f - f_roul) / (0.5 * RHO_AIR * params.cx_s))
    assert veh.etat.v == pytest.approx(v_theorique, rel=1e-3)


def test_couple_trop_faible_ne_demarre_pas():
    veh = Vehicule()
    f_roul = veh.force_roulement_max()
    couple = 0.9 * f_roul * veh.params.rayon_roue / veh.params.reduction
    simuler(veh, couple, 2.0)
    assert veh.etat.v == 0.0


def test_roue_libre_ralentit_et_s_arrete_sans_reculer():
    veh = Vehicule()
    veh.etat.v = 5.0
    simuler(veh, 0.0, 120.0)
    assert veh.etat.v == 0.0
    assert veh.etat.x > 0.0


def test_pente_forte_fait_reculer():
    veh = Vehicule(terrain=Terrain(pente_deg=5.0))           # tan 5° ≫ Crr
    simuler(veh, 0.0, 2.0)
    assert veh.etat.v < 0
    assert veh.etat.x < 0


def test_pente_faible_retenue_par_le_roulement():
    veh = Vehicule(terrain=Terrain(pente_deg=0.5))           # tan 0,5° < Crr = 0,015
    simuler(veh, 0.0, 2.0)
    assert veh.etat.v == 0.0


def test_montee_plus_lente_que_le_plat():
    plat = Vehicule()
    cote = Vehicule(terrain=Terrain(pente_deg=3.0))
    simuler(plat, 3.0, 20.0)
    simuler(cote, 3.0, 20.0)
    assert 0 < cote.etat.v < plat.etat.v


def test_reinitialiser():
    veh = Vehicule()
    veh.etat.v = 4.0
    veh.etat.x = 12.0
    veh.reinitialiser()
    assert (veh.etat.x, veh.etat.v) == (0.0, 0.0)
