"""Tests de la sauvegarde JSON : un véhicule sauvegardé se recharge à l'identique."""

import json
from pathlib import Path

import pytest

from simulateur.composants import (
    Batterie, Borne, Chassis, Interrupteur, Lampe, Montage, MoteurDC, Resistance, Roue,
)
from simulateur.physique import Bosse, Terrain
from simulateur.sauvegarde import ErreurSauvegarde, charger, depuis_dict, sauvegarder, vers_dict
from simulateur.simulation import Simulation

EXEMPLE = Path(__file__).parent.parent / "vehicules" / "exemple.json"


def montage_complet():
    m = Montage()
    bat = m.ajouter(Batterie(x=100, y=100, tension=24.0, r_interne=0.1, capacite_ah=1.5))
    inter = m.ajouter(Interrupteur(x=200, y=100, ferme=True))
    lampe = m.ajouter(Lampe(x=300, y=100, resistance=20.0, puissance_nominale=5.0))
    r = m.ajouter(Resistance(x=400, y=100, resistance=33.0))
    mot = m.ajouter(MoteurDC(x=300, y=250, r_induit=0.3, k=0.07))
    m.ajouter(Chassis(x=300, y=350, masse=80.0, crr=0.02, cx_s=0.4))
    m.ajouter(Roue(x=350, y=260, rayon=0.25, reduction=12.0))
    m.relier(Borne(bat.id, "+"), Borne(inter.id, "a"))
    m.relier(Borne(inter.id, "b"), Borne(lampe.id, "a"))
    m.relier(Borne(lampe.id, "b"), Borne(r.id, "a"))
    m.relier(Borne(inter.id, "b"), Borne(mot.id, "+"))
    m.relier(Borne(mot.id, "-"), Borne(bat.id, "-"))
    return m


def test_aller_retour_identique(tmp_path):
    m = montage_complet()
    terrain = Terrain(pente_deg=3.0, bosses=[Bosse(10.0, 0.5, 2.0)])
    chemin = tmp_path / "vehicule.json"
    sauvegarder(chemin, m, terrain)
    m2, terrain2 = charger(chemin)
    assert vers_dict(m2, terrain2) == vers_dict(m, terrain)
    assert terrain2 == terrain
    for id_, c in m.composants.items():
        assert m2.composants[id_] == c


def test_le_vehicule_recharge_se_comporte_pareil(tmp_path):
    m = montage_complet()
    chemin = tmp_path / "v.json"
    sauvegarder(chemin, m, Terrain())
    m2, t2 = charger(chemin)
    s1, s2 = Simulation(m, Terrain()), Simulation(m2, t2)
    s1.avancer(3.0)
    s2.avancer(3.0)
    assert s2.position == s1.position
    assert s2.vitesse == s1.vitesse


def test_les_identifiants_continuent_apres_chargement(tmp_path):
    chemin = tmp_path / "v.json"
    sauvegarder(chemin, montage_complet(), Terrain())
    m, _ = charger(chemin)
    nouveau = m.ajouter(Resistance())
    assert nouveau.id == max(m.composants) and list(m.composants).count(nouveau.id) == 1


@pytest.mark.parametrize("donnees, message", [
    ({"format": "autre"}, "n'est pas un véhicule"),
    ({"format": "simulateur-vehicule-electrique", "version": 99}, "plus récente"),
    ({"format": "simulateur-vehicule-electrique", "composants": [{"type": "fusee", "id": 1, "x": 0, "y": 0}]},
     "inconnu"),
    ({"format": "simulateur-vehicule-electrique",
      "composants": [{"type": "batterie", "id": 1, "x": 0, "y": 0, "parametres": {"voltage": 3}}]},
     "voltage"),
    ({"format": "simulateur-vehicule-electrique",
      "composants": [{"type": "batterie", "id": 1, "x": 0, "y": 0}], "fils": [[[1, "+"], [2, "a"]]]},
     "incohérent"),
    ({"format": "simulateur-vehicule-electrique", "composants": [{"type": "batterie"}]}, "mal formé"),
])
def test_fichiers_invalides_donnent_un_message_clair(donnees, message):
    with pytest.raises(ErreurSauvegarde, match=message):
        depuis_dict(donnees)


def test_json_invalide_et_fichier_absent(tmp_path):
    chemin = tmp_path / "casse.json"
    chemin.write_text("{ pas du json", encoding="utf-8")
    with pytest.raises(ErreurSauvegarde, match="JSON invalide"):
        charger(chemin)
    with pytest.raises(ErreurSauvegarde, match="Impossible de lire"):
        charger(tmp_path / "absent.json")


def test_vehicule_d_exemple():
    m, terrain = charger(EXEMPLE)
    sim = Simulation(m, terrain)
    assert sim.vehicule is not None
    (inter,) = m.de_type(Interrupteur)
    sim.avancer(2.0)
    assert sim.vitesse == 0.0                    # interrupteur ouvert au départ
    inter.basculer()
    sim.avancer(5.0)
    assert sim.vitesse > 1.0
    assert json.loads(EXEMPLE.read_text(encoding="utf-8"))["format"] == "simulateur-vehicule-electrique"
