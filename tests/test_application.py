"""Tests de l'application complète (fenêtre factice, événements simulés)."""

import pygame
import pytest

import main
from simulateur.composants import Batterie, Borne, Chassis, Interrupteur, Montage, MoteurDC, Roue


def vehicule():
    m = Montage()
    bat = m.ajouter(Batterie(x=200, y=120))
    inter = m.ajouter(Interrupteur(x=380, y=120, ferme=True))
    mot = m.ajouter(MoteurDC(x=560, y=280))
    m.ajouter(Chassis(x=450, y=380))
    m.ajouter(Roue(x=620, y=300))
    m.relier(Borne(bat.id, "+"), Borne(inter.id, "a"))
    m.relier(Borne(inter.id, "b"), Borne(mot.id, "+"))
    m.relier(Borne(mot.id, "-"), Borne(bat.id, "-"))
    return m


@pytest.fixture
def app():
    application = main.Application(vehicule())
    yield application
    pygame.quit()


def cliquer_bouton(app, libelle):
    (bouton,) = [b for b in app.boutons if b.libelle == libelle]
    app.gerer_evenement(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=bouton.rect.center, button=1))


def avancer(app, nb_images):
    for _ in range(nb_images):
        app.mettre_a_jour(1 / 60)
        app.dessiner()


def test_lancer_pause_reinitialiser(app):
    avancer(app, 10)
    assert app.simulation.vitesse == 0.0          # pas encore lancé
    cliquer_bouton(app, "Lancer")
    avancer(app, 60)
    assert app.simulation.vitesse > 0
    cliquer_bouton(app, "Pause")
    x = app.simulation.position
    avancer(app, 30)
    assert app.simulation.position == x
    cliquer_bouton(app, "Réinitialiser")
    assert app.simulation.position == 0.0
    assert not app.en_marche


def test_reglage_de_la_pente_et_des_bosses(app):
    cliquer_bouton(app, "Pente +")
    cliquer_bouton(app, "Pente +")
    assert app.simulation.terrain.pente_deg == 2.0
    for _ in range(40):
        cliquer_bouton(app, "Pente −")
    assert app.simulation.terrain.pente_deg == -main.PENTE_MAX
    cliquer_bouton(app, "Bosses")
    assert app.simulation.terrain.bosses
    cliquer_bouton(app, "Lancer")
    avancer(app, 30)


def test_boucle_complete():
    main.Application(vehicule()).executer(nb_images_max=5)
