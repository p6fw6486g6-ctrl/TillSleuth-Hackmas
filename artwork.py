"""Exact V2 layers. Guest servers never load the cherry."""
from pathlib import Path
LAYERS=('01_bowl_back_shadow.png','02_mint_detective.png','03_vanilla_mr_chill.png',
        '04_chocolate_toppings.png','05_bowl_front_rim.png','06_single_cherry.png')
GUEST={'/art/'+name:name for name in LAYERS[:-1]}
CHERRY='/art/'+LAYERS[-1]
def read(name):
    path=Path(__file__).resolve().parent/name
    if name not in LAYERS or path.is_symlink():
        raise ValueError('Invalid layer')
    return path.read_bytes()
