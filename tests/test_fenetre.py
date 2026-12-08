"""Vérifie que la fenêtre s'ouvre et se ferme sans erreur (sans écran réel)."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import main  # noqa: E402


def test_fenetre_demarre_et_se_ferme():
    main.boucle_principale(nb_images_max=3)
