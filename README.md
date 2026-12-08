# Simulateur de véhicule électrique

Simulateur 2D « bac à sable » : on assemble un véhicule à partir de composants électriques
et mécaniques reliés par des fils, puis on lance la simulation. Le comportement du véhicule
découle du circuit (analyse nodale modifiée) couplé à la physique.

> Projet en cours de développement — voir [DECISIONS.md](DECISIONS.md) pour les choix de
> conception et le plan d'étapes.

## Installation

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Lancement

```bash
python main.py
```

## Tests

```bash
pytest
```
