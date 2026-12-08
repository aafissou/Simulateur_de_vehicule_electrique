"""Extension F15 : capteur de vitesse et microcontrôleur programmable."""

import pytest

from simulateur.circuit import courants_fils, resoudre
from simulateur.composants import (
    Batterie, Borne, CapteurVitesse, Chassis, Controleur, Montage, MoteurDC, Resistance, Roue,
)
from simulateur.editeur import regler
from simulateur.programmes import ErreurProgramme, charger_programme, lister_programmes
from simulateur.simulation import Simulation


def B(c, nom):
    return Borne(c.id, nom)


# ---- Modèle électrique (source commandée) ---------------------------------------------

def circuit_variateur(charge_ohms=6.0):
    m = Montage()
    bat = m.ajouter(Batterie(tension=12.0, r_interne=0.0))
    ctrl = m.ajouter(Controleur())
    r = m.ajouter(Resistance(resistance=charge_ohms))
    m.relier(B(bat, "+"), B(ctrl, "+"))
    m.relier(B(bat, "-"), B(ctrl, "-"))
    m.relier(B(ctrl, "s+"), B(r, "a"))
    m.relier(B(r, "b"), B(ctrl, "s-"))
    return m, bat, ctrl, r


@pytest.mark.parametrize("d", [0.0, 0.25, 0.5, 1.0])
def test_tension_de_sortie_proportionnelle_au_rapport_cyclique(d):
    m, bat, ctrl, r = circuit_variateur()
    res = resoudre(m, commandes={ctrl.id: d})
    assert res.valide
    u_sortie = res.tension(B(ctrl, "s+")) - res.tension(B(ctrl, "s-"))
    assert u_sortie == pytest.approx(12.0 * d)
    assert res.courant(r.id) == pytest.approx(2.0 * d)


def test_conservation_de_la_puissance():
    m, bat, ctrl, r = circuit_variateur()
    res = resoudre(m, commandes={ctrl.id: 0.5})
    # Sortie : 6 V × 1 A = 6 W ; entrée : 12 V × 0,5 A = 6 W
    assert res.courant(bat.id) == pytest.approx(0.5)
    p_entree = 12.0 * res.courant(bat.id)
    p_sortie = 6.0 * res.courant(r.id)
    assert p_entree == pytest.approx(p_sortie)


def test_rapport_cyclique_borne():
    m, bat, ctrl, r = circuit_variateur()
    res = resoudre(m, commandes={ctrl.id: 3.0})
    assert res.courant(r.id) == pytest.approx(2.0)


def test_courant_dans_les_fils_du_controleur():
    m, bat, ctrl, r = circuit_variateur()
    res = resoudre(m, commandes={ctrl.id: 0.5})
    courants = [abs(c) for c in courants_fils(m, res)]
    assert courants == pytest.approx([0.5, 0.5, 1.0, 1.0])


def test_sortie_du_controleur_en_court_circuit():
    m = Montage()
    bat = m.ajouter(Batterie())
    ctrl = m.ajouter(Controleur())
    m.relier(B(bat, "+"), B(ctrl, "+"))
    m.relier(B(bat, "-"), B(ctrl, "-"))
    m.relier(B(ctrl, "s+"), B(ctrl, "s-"))
    res = resoudre(m, commandes={ctrl.id: 0.5})
    assert not res.valide
    assert "Court-circuit" in res.erreurs[0]


def test_controleur_non_alimente():
    m, bat, ctrl, r = circuit_variateur()
    m.supprimer(bat.id)
    res = resoudre(m, commandes={ctrl.id: 1.0})
    assert res.courant(r.id) == pytest.approx(0.0)


# ---- Programmes ------------------------------------------------------------------------

def test_programmes_fournis():
    assert {"plein_gaz", "demarrage_progressif", "tout_ou_rien"} <= set(lister_programmes())
    assert charger_programme("plein_gaz")({}, {}) == 1.0


def test_programme_introuvable():
    with pytest.raises(ErreurProgramme, match="introuvable"):
        charger_programme("n_existe_pas")
    with pytest.raises(ErreurProgramme, match="introuvable"):
        charger_programme("../main")


def test_choix_du_programme_dans_le_panneau():
    ctrl = Controleur(programme="plein_gaz")
    programmes = lister_programmes()
    regler(ctrl, "programme", +1)
    assert ctrl.programme == programmes[(programmes.index("plein_gaz") + 1) % len(programmes)]
    regler(ctrl, "programme", -1)
    assert ctrl.programme == "plein_gaz"


# ---- Véhicule piloté -------------------------------------------------------------------

def vehicule_pilote(programme, capteur=True, consigne=4.0):
    """Batterie → contrôleur → moteur, avec châssis, roue et capteur de vitesse."""
    m = Montage()
    bat = m.ajouter(Batterie(x=100, y=100, capacite_ah=5.0))
    ctrl = m.ajouter(Controleur(x=250, y=100, programme=programme, consigne=consigne))
    mot = m.ajouter(MoteurDC(x=400, y=200))
    m.ajouter(Chassis(x=300, y=300))
    m.ajouter(Roue(x=440, y=220))
    if capteur:
        m.ajouter(CapteurVitesse(x=500, y=300))
    m.relier(B(bat, "+"), B(ctrl, "+"))
    m.relier(B(bat, "-"), B(ctrl, "-"))
    m.relier(B(ctrl, "s+"), B(mot, "+"))
    m.relier(B(mot, "-"), B(ctrl, "s-"))
    return m, ctrl


def test_plein_gaz_equivaut_au_branchement_direct():
    m, ctrl = vehicule_pilote("plein_gaz")
    sim = Simulation(m)
    sim.avancer(5.0)
    assert sim.commandes[ctrl.id] == 1.0
    assert sim.vitesse > 3.0


def test_demarrage_progressif_limite_le_courant_d_appel():
    m1, _ = vehicule_pilote("plein_gaz")
    m2, _ = vehicule_pilote("demarrage_progressif")
    s1, s2 = Simulation(m1), Simulation(m2)
    pic1 = pic2 = 0.0
    for _ in range(120):
        s1.avancer(1 / 60)
        s2.avancer(1 / 60)
        pic1 = max(pic1, s1.mesures()["courant"])
        pic2 = max(pic2, s2.mesures()["courant"])
    assert pic2 < 0.5 * pic1


def test_tout_ou_rien_maintient_la_vitesse_autour_de_la_consigne():
    m, ctrl = vehicule_pilote("tout_ou_rien", consigne=3.0)
    sim = Simulation(m)
    sim.avancer(20.0)
    vitesses = []
    for _ in range(300):
        sim.avancer(1 / 60)
        vitesses.append(sim.vitesse)
    assert 2.5 < min(vitesses) and max(vitesses) < 3.5


def test_sans_capteur_la_vitesse_vaut_none():
    m, ctrl = vehicule_pilote("tout_ou_rien", capteur=False)
    sim = Simulation(m)
    assert any("Aucun capteur de vitesse" in msg for msg in sim.messages)
    sim.avancer(3.0)
    assert sim.vitesse == 0.0                     # le programme n'accélère pas par sécurité


def test_programme_qui_plante_ne_plante_pas_la_simulation(tmp_path):
    (tmp_path / "bogue.py").write_text("def commande(e, m):\n    return 1 / 0\n", encoding="utf-8")
    (tmp_path / "sans_commande.py").write_text("x = 1\n", encoding="utf-8")
    for nom, message in (("bogue", "ZeroDivisionError"), ("sans_commande", "doit définir")):
        m, ctrl = vehicule_pilote(nom)
        sim = Simulation(m, dossier_programmes=tmp_path)
        sim.avancer(1.0)
        assert sim.commandes[ctrl.id] == 0.0
        assert any(message in e for e in sim.erreurs)


def test_le_programme_est_appele_a_sa_periode(tmp_path):
    (tmp_path / "compteur.py").write_text(
        "def commande(e, m):\n    m['n'] = m.get('n', 0) + 1\n    return 0.0\n", encoding="utf-8")
    m, ctrl = vehicule_pilote("compteur")
    ctrl.periode = 0.1
    sim = Simulation(m, dossier_programmes=tmp_path)
    sim.avancer(1.0)
    assert sim.memoires[ctrl.id]["n"] == pytest.approx(10, abs=1)


def test_sortie_unidirectionnelle_roue_libre():
    """Moteur entraîné plus vite que la tension de sortie : pas de courant négatif."""
    m = Montage()
    bat = m.ajouter(Batterie(tension=12.0, r_interne=0.0))
    ctrl = m.ajouter(Controleur())
    mot = m.ajouter(MoteurDC(r_induit=0.2, k=0.05))
    m.relier(B(bat, "+"), B(ctrl, "+"))
    m.relier(B(bat, "-"), B(ctrl, "-"))
    m.relier(B(ctrl, "s+"), B(mot, "+"))
    m.relier(B(mot, "-"), B(ctrl, "s-"))
    # E = 0,05 × 200 = 10 V > d·U = 6 V : la sortie s'ouvre
    res = resoudre(m, vitesses={mot.id: 200.0}, commandes={ctrl.id: 0.5})
    assert res.valide
    assert res.courant(mot.id) == pytest.approx(0.0)
    assert res.courant(bat.id) == pytest.approx(0.0)
    assert not any("Circuit ouvert" in a for a in res.avertissements)
    # Moteur plus lent : la sortie conduit normalement
    res = resoudre(m, vitesses={mot.id: 40.0}, commandes={ctrl.id: 0.5})
    assert res.courant(mot.id) == pytest.approx((6.0 - 2.0) / 0.2)


def test_rapport_cyclique_nul_roue_libre():
    m, ctrl = vehicule_pilote("plein_gaz")
    sim = Simulation(m)
    sim.avancer(5.0)
    v = sim.vitesse
    (mot,) = m.de_type(MoteurDC)
    sim.commandes[ctrl.id] = 0.0
    ctrl.programme = "n_existe_pas"            # d forcé à 0 (programme introuvable)
    sim.avancer(1.0)
    assert sim.resultat.courant(mot.id) == 0.0
    assert 0.8 * v < sim.vitesse < v            # ralentit doucement (roue libre), sans freinage brutal
