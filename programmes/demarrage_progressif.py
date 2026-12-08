"""Démarrage progressif : le rapport cyclique monte de 0 à 1 en 5 secondes.

Limite le courant d'appel au démarrage (moteur bloqué = courant maximal).
"""

DUREE_RAMPE = 5.0  # s


def commande(entrees, memoire):
    return min(1.0, entrees["temps"] / DUREE_RAMPE)
