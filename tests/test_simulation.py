"""Tests du couplage circuit ↔ physique (critères de réussite du cahier des charges)."""

import pytest

from simulateur.composants import (
    Batterie, Borne, Chassis, Interrupteur, Montage, MoteurDC, Roue,
)
from simulateur.physique import Terrain
from simulateur.simulation import DISTANCE_LIEN_MECANIQUE, Historique, Simulation, roues_liees


def B(composant, nom):
    return Borne(composant.id, nom)


def vehicule_de_base(ferme=True, distance_moteur_roue=40.0):
    """Batterie + interrupteur + moteur + châssis + roue."""
    m = Montage()
    bat = m.ajouter(Batterie(x=100, y=100))
    inter = m.ajouter(Interrupteur(x=200, y=100, ferme=ferme))
    mot = m.ajouter(MoteurDC(x=300, y=200))
    m.ajouter(Chassis(x=250, y=150))
    m.ajouter(Roue(x=300 + distance_moteur_roue, y=200))
    m.relier(B(bat, "+"), B(inter, "a"))
    m.relier(B(inter, "b"), B(mot, "+"))
    m.relier(B(mot, "-"), B(bat, "-"))
    return m, bat, inter, mot


def test_lien_mecanique_par_proximite():
    m, _, _, mot = vehicule_de_base(distance_moteur_roue=40.0)
    assert roues_liees(m)[mot.id] is not None
    m2, _, _, mot2 = vehicule_de_base(distance_moteur_roue=DISTANCE_LIEN_MECANIQUE + 1)
    assert roues_liees(m2)[mot2.id] is None


def test_avance_interrupteur_ferme_et_s_arrete_quand_on_l_ouvre():
    m, bat, inter, mot = vehicule_de_base(ferme=True)
    sim = Simulation(m)
    sim.avancer(5.0)
    assert sim.vitesse > 1.0
    assert sim.position > 0.0
    x_ouverture = sim.position

    inter.basculer()                       # ouverture
    sim.avancer(1.0)
    assert sim.resultat.courant(mot.id) == 0.0
    sim.avancer(60.0)
    assert sim.vitesse == 0.0
    assert sim.position > x_ouverture      # il a continué sur sa lancée puis s'est arrêté


def test_interrupteur_ouvert_ne_bouge_pas():
    m, *_ = vehicule_de_base(ferme=False)
    sim = Simulation(m)
    sim.avancer(3.0)
    assert sim.vitesse == 0.0
    assert sim.position == 0.0


def test_courant_moteur_diminue_quand_la_vitesse_augmente():
    m, bat, inter, mot = vehicule_de_base()
    sim = Simulation(m)
    vitesses, courants = [], []
    for _ in range(10):
        sim.avancer(0.5)
        vitesses.append(sim.vitesse)
        courants.append(sim.resultat.courant(mot.id))
    assert all(v1 < v2 for v1, v2 in zip(vitesses, vitesses[1:]))
    assert all(i1 > i2 for i1, i2 in zip(courants, courants[1:]))


def test_vitesse_bornee_par_la_vitesse_a_vide():
    m, bat, inter, mot = vehicule_de_base()
    sim = Simulation(m)
    sim.avancer(60.0)
    roue = sim.liens[mot.id]
    v_a_vide = bat.tension / mot.k * roue.rayon / roue.reduction
    assert 0 < sim.vitesse < v_a_vide
    assert sim.resultat.courant(mot.id) > 0


def test_moteur_branche_a_l_envers_recule():
    m = Montage()
    bat = m.ajouter(Batterie(x=100, y=100))
    mot = m.ajouter(MoteurDC(x=300, y=200))
    m.ajouter(Chassis())
    m.ajouter(Roue(x=320, y=200))
    m.relier(B(bat, "+"), B(mot, "-"))
    m.relier(B(mot, "+"), B(bat, "-"))
    sim = Simulation(m)
    sim.avancer(3.0)
    assert sim.vitesse < 0


def test_pente_ralentit_le_vehicule():
    m1, *_ = vehicule_de_base()
    m2, *_ = vehicule_de_base()
    plat = Simulation(m1)
    cote = Simulation(m2, Terrain(pente_deg=1.0))
    plat.avancer(10.0)
    cote.avancer(10.0)
    assert 0 < cote.vitesse < plat.vitesse


def test_moteur_sans_roue_tourne_a_vide():
    m, bat, inter, mot = vehicule_de_base(distance_moteur_roue=500.0)
    sim = Simulation(m)
    assert any("n'entraîne aucune roue" in msg for msg in sim.messages)
    courant_initial = sim.resultat.courant(mot.id)
    sim.avancer(3.0)
    assert sim.vitesse == 0.0                               # le véhicule ne bouge pas
    assert sim.vitesses_moteurs()[mot.id] == pytest.approx(bat.tension / mot.k, rel=0.05)
    assert abs(sim.resultat.courant(mot.id)) < 0.05 * courant_initial


def test_vehicule_incomplet_sans_plantage():
    m = Montage()
    bat = m.ajouter(Batterie())
    mot = m.ajouter(MoteurDC())
    m.relier(B(bat, "+"), B(mot, "+"))
    m.relier(B(mot, "-"), B(bat, "-"))
    sim = Simulation(m)
    sim.avancer(1.0)
    assert sim.vehicule is None
    assert sim.vitesse == 0.0
    assert any("Véhicule incomplet" in msg for msg in sim.messages)


def test_reinitialiser():
    m, *_ = vehicule_de_base()
    sim = Simulation(m)
    sim.avancer(2.0)
    sim.reinitialiser()
    assert (sim.temps, sim.vitesse, sim.position) == (0.0, 0.0, 0.0)


def test_court_circuit_ne_plante_pas_la_simulation():
    m, bat, inter, mot = vehicule_de_base()
    m.relier(B(bat, "+"), B(bat, "-"))
    sim = Simulation(m)
    sim.avancer(1.0)
    assert any("Court-circuit" in msg for msg in sim.messages)


# ---- Batterie à capacité limitée (F14) ----------------------------------------------

def test_la_batterie_se_decharge_en_roulant():
    m, bat, inter, mot = vehicule_de_base()
    sim = Simulation(m)
    sim.avancer(5.0)
    assert 0.0 < sim.charge(bat) < 1.0


def test_batterie_pleine_au_repos():
    m, bat, *_ = vehicule_de_base(ferme=False)
    sim = Simulation(m)
    sim.avancer(5.0)
    assert sim.charge(bat) == 1.0


def test_le_vehicule_s_arrete_quand_la_batterie_est_vide():
    m, bat, inter, mot = vehicule_de_base()
    bat.capacite_ah = 0.05                  # 180 C : une dizaine de secondes d'autonomie
    sim = Simulation(m)
    sim.avancer(3.0)
    assert sim.vitesse > 0.5
    sim.avancer(60.0)
    assert sim.charge(bat) < 0.02
    assert sim.vitesse == 0.0
    assert any("Batterie vide" in msg for msg in sim.messages)


def test_reinitialiser_recharge_la_batterie():
    m, bat, *_ = vehicule_de_base()
    sim = Simulation(m)
    sim.avancer(5.0)
    sim.reinitialiser()
    assert sim.charge(bat) == 1.0


def test_relire_montage_conserve_l_etat_du_vehicule():
    m, bat, inter, mot = vehicule_de_base()
    sim = Simulation(m)
    sim.avancer(3.0)
    x, v = sim.position, sim.vitesse
    nouvelle = m.ajouter(Batterie(x=700, y=100))
    sim.relire_montage()
    assert (sim.position, sim.vitesse) == (x, v)
    assert sim.charge(nouvelle) == 1.0
    assert sim.charge(bat) < 1.0


def test_relire_montage_apres_suppression_du_chassis():
    m, *_ = vehicule_de_base()
    sim = Simulation(m)
    sim.avancer(1.0)
    m.supprimer(m.de_type(Chassis)[0].id)
    sim.relire_montage()
    assert sim.vehicule is None
    sim.avancer(1.0)                       # pas de plantage


# ---- Mesures et historique (F13) ------------------------------------------------------


def test_mesures_pour_les_graphiques():
    m, bat, inter, mot = vehicule_de_base()
    sim = Simulation(m)
    sim.avancer(2.0)
    mesures = sim.mesures()
    assert mesures["vitesse"] == pytest.approx(sim.vitesse * 3.6)
    assert mesures["courant"] == pytest.approx(sim.resultat.courant(bat.id))
    # Tension aux bornes = E − R_int·I
    attendu = 12.0 * (0.85 + 0.15 * sim.charge(bat)) - bat.r_interne * mesures["courant"]
    assert mesures["tension"] == pytest.approx(attendu, rel=1e-3)
    assert 0 < mesures["charge"] < 100


def test_historique_glissant():
    h = Historique(duree=10.0)
    for i in range(301):
        h.ajouter(i * 0.1, {"vitesse": float(i)})
    assert h.temps[0] >= 20.0 - 1e-9
    assert len(h.serie("vitesse")) == len(h.temps)
    h.ajouter(0.0, {"vitesse": 0.0})            # retour en arrière : réinitialisation
    assert list(h.temps) == [0.0]
