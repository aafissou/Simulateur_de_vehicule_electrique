"""Extension F16 : régulateur de vitesse PID."""

import pytest

from simulateur.composants import Controleur
from simulateur.physique import Terrain
from simulateur.regulateur import PID
from simulateur.simulation import Simulation
from tests.test_controleur import vehicule_pilote

DT = 0.02


# ---- Régulateur seul ---------------------------------------------------------------

def test_action_proportionnelle():
    pid = PID(kp=0.5, sortie_min=-10, sortie_max=10)
    assert pid.calculer(4.0, 3.0, DT) == pytest.approx(0.5)


def test_action_integrale():
    pid = PID(kp=0.0, ki=1.0, sortie_min=-10, sortie_max=10)
    for _ in range(50):                        # 1 s avec une erreur de 2
        sortie = pid.calculer(2.0, 0.0, DT)
    assert sortie == pytest.approx(2.0)


def test_sortie_bornee():
    pid = PID(kp=10.0)
    assert pid.calculer(10.0, 0.0, DT) == 1.0
    assert pid.calculer(0.0, 10.0, DT) == 0.0


def test_anti_emballement_de_l_integrale():
    """Saturé pendant longtemps, l'intégrale ne doit pas grossir sans limite."""
    pid = PID(kp=0.1, ki=1.0)
    for _ in range(1000):                      # 20 s d'erreur positive, sortie saturée à 1
        pid.calculer(10.0, 0.0, DT)
    assert pid.integrale <= 1.0
    # Dès que la mesure dépasse la consigne, la commande redescend aussitôt.
    assert pid.calculer(10.0, 10.5, DT) < 1.0


def test_pas_de_coup_de_derivee_au_changement_de_consigne():
    pid = PID(kp=0.0, kd=1.0, sortie_min=-10, sortie_max=10)
    pid.calculer(0.0, 1.0, DT)
    assert pid.calculer(5.0, 1.0, DT) == pytest.approx(0.0)   # mesure constante → dérivée nulle


def test_derivee_s_oppose_a_la_variation_de_mesure():
    pid = PID(kp=0.0, kd=1.0, sortie_min=-10, sortie_max=10, tau_d=0.0)
    pid.calculer(0.0, 1.0, DT)
    assert pid.calculer(0.0, 1.1, DT) == pytest.approx(-5.0)  # −Kd · 0,1 / 0,02


def test_reinitialiser():
    pid = PID(kp=0.1, ki=1.0)
    pid.calculer(1.0, 0.0, DT)
    pid.reinitialiser()
    assert (pid.integrale, pid.derivee, pid.mesure_precedente) == (0.0, 0.0, None)


def test_bornes_incoherentes_refusees():
    with pytest.raises(ValueError):
        PID(kp=1.0, sortie_min=1.0, sortie_max=0.0)


# ---- Régulation de vitesse du véhicule ----------------------------------------------

def simuler(sim, secondes):
    vitesses = []
    for _ in range(round(secondes * 60)):
        sim.avancer(1 / 60)
        vitesses.append(sim.vitesse)
    return vitesses


def test_le_vehicule_suit_la_consigne():
    m, ctrl = vehicule_pilote("regulateur_pid", consigne=4.0)
    vitesses = simuler(Simulation(m), 20.0)
    assert max(vitesses) < 4.0 * 1.10                     # dépassement < 10 %
    assert all(abs(v - 4.0) < 0.1 for v in vitesses[-5 * 60:])


@pytest.mark.parametrize("pente", [-1.0, 1.0])
def test_la_consigne_est_tenue_en_pente(pente):
    """L'action intégrale compense la pente (erreur statique nulle)."""
    m, ctrl = vehicule_pilote("regulateur_pid", consigne=4.0)
    vitesses = simuler(Simulation(m, Terrain(pente_deg=pente)), 25.0)
    assert all(abs(v - 4.0) < 0.1 for v in vitesses[-5 * 60:])


def test_en_descente_raide_le_controleur_ne_peut_pas_freiner():
    """Le hacheur à diode ne fait que propulser : en forte descente, la commande tombe
    à 0 mais le véhicule dépasse la consigne (il faudrait un freinage)."""
    m, ctrl = vehicule_pilote("regulateur_pid", consigne=4.0)
    sim = Simulation(m, Terrain(pente_deg=-3.0))
    simuler(sim, 20.0)
    assert sim.commandes[ctrl.id] == 0.0
    assert sim.vitesse > 4.5


def test_changement_de_consigne():
    m, ctrl = vehicule_pilote("regulateur_pid", consigne=3.0)
    sim = Simulation(m)
    simuler(sim, 15.0)
    ctrl.consigne = 5.0
    vitesses = simuler(sim, 15.0)
    assert all(abs(v - 5.0) < 0.15 for v in vitesses[-5 * 60:])


def test_pid_meilleur_que_tout_ou_rien():
    """Le PID oscille beaucoup moins que la régulation tout-ou-rien."""
    ecarts = {}
    for programme in ("tout_ou_rien", "regulateur_pid"):
        m, _ = vehicule_pilote(programme, consigne=4.0)
        vitesses = simuler(Simulation(m), 25.0)[-10 * 60:]
        ecarts[programme] = max(vitesses) - min(vitesses)
    assert ecarts["regulateur_pid"] < 0.5 * ecarts["tout_ou_rien"]


def test_gains_par_defaut():
    ctrl = Controleur()
    assert (ctrl.kp, ctrl.ki, ctrl.kd) == (0.5, 0.5, 0.0)


def test_vehicule_d_exemple_regule():
    from pathlib import Path

    from simulateur.composants import Interrupteur
    from simulateur.sauvegarde import charger
    m, terrain = charger(Path(__file__).parent.parent / "vehicules" / "regulateur_pid.json")
    sim = Simulation(m, terrain)
    assert not sim.erreurs
    m.de_type(Interrupteur)[0].basculer()
    vitesses = simuler(sim, 40.0)
    # Sur les ondulations douces du terrain, la vitesse reste à ±0,3 m/s de la consigne.
    assert all(abs(v - 4.0) < 0.3 for v in vitesses[10 * 60:])
