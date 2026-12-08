"""Régulation tout-ou-rien avec hystérésis : plein gaz sous la consigne, coupé au-dessus.

Nécessite un capteur de vitesse. Simple, mais la vitesse oscille autour de la consigne.
"""

HYSTERESIS = 0.2  # m/s


def commande(entrees, memoire):
    v = entrees["vitesse"]
    if v is None:
        return 0.0                    # pas de capteur : par sécurité, on n'accélère pas
    if v < entrees["consigne"] - HYSTERESIS:
        memoire["marche"] = True
    elif v > entrees["consigne"] + HYSTERESIS:
        memoire["marche"] = False
    return 1.0 if memoire.get("marche", True) else 0.0
