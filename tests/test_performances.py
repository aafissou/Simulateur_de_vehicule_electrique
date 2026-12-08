"""Exigence non fonctionnelle : au moins 30 images par seconde avec 15 composants."""

import pygame

from outils.mesure_performances import mesurer, vehicule_15_composants


def test_vehicule_de_15_composants():
    assert len(vehicule_15_composants().composants) == 15


def test_au_moins_30_images_par_seconde():
    try:
        assert mesurer(nb_images=120) >= 30
    finally:
        pygame.quit()
