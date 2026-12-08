"""Tests de l'application complète (fenêtre factice, événements simulés)."""

import pygame
import pytest

import main
from simulateur.composants import Batterie, Borne, Chassis, Interrupteur, Montage, MoteurDC, Roue
from simulateur.editeur import PARAMETRES, regler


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


# ---- Panneau des propriétés ------------------------------------------------------------


def test_regler_un_parametre_dans_ses_bornes():
    bat = Batterie(tension=12.0)
    regler(bat, "tension", +1)
    assert bat.tension == 13.0
    for _ in range(100):
        regler(bat, "tension", +1)
    assert bat.tension == 48.0
    inter = Interrupteur(ferme=False)
    regler(inter, "ferme", 0)
    assert inter.ferme


def test_tous_les_parametres_existent():
    from simulateur.composants import PALETTE
    for type_, parametres in PARAMETRES.items():
        composant = PALETTE[type_]()
        for attr, *_ in parametres:
            assert hasattr(composant, attr), (type_, attr)


def test_clic_sur_plus_dans_le_panneau(app):
    bat = app.montage.de_type(Batterie)[0]
    app.editeur.selection = bat
    rect, attr, sens = [c for c in app.panneau._rects_commandes(bat) if c[1] == "tension" and c[2] == 1][0]
    app.gerer_evenement(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=rect.center, button=1))
    assert bat.tension == 13.0
    avancer(app, 2)


def test_affichage_avec_court_circuit(app):
    bat = app.montage.de_type(Batterie)[0]
    app.montage.relier(Borne(bat.id, "+"), Borne(bat.id, "-"))
    app.editeur.structure_modifiee = True
    avancer(app, 2)
    assert any("Court-circuit" in e for e in app.simulation.resultat.erreurs)


# ---- Sauvegarde depuis l'interface ------------------------------------------------------

def test_sauvegarder_puis_charger_depuis_l_application(app, tmp_path):
    chemin = tmp_path / "v.json"
    nb = len(app.montage.composants)
    app.sauvegarder(chemin)
    app.montage.ajouter(Batterie())
    assert app.charger(chemin)
    assert len(app.montage.composants) == nb
    assert app.editeur.montage is app.montage
    assert app.simulation.montage is app.montage
    avancer(app, 2)


def test_charger_un_fichier_invalide_affiche_un_message(app, tmp_path):
    chemin = tmp_path / "casse.json"
    chemin.write_text("[]", encoding="utf-8")
    assert not app.charger(chemin)
    assert "n'est pas un véhicule" in app.editeur.message


def test_bouton_exemple(app):
    cliquer_bouton(app, "Exemple")
    assert "exemple.json" in app.editeur.message
    avancer(app, 2)


def test_le_bouton_exemple_alterne_les_exemples(app):
    cliquer_bouton(app, "Exemple")
    assert "exemple.json" in app.editeur.message
    cliquer_bouton(app, "Exemple")
    assert "regulateur_pid.json" in app.editeur.message
    cliquer_bouton(app, "Exemple")
    assert "exemple.json" in app.editeur.message
