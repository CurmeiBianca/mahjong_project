"""Modelul unei piese de Mahjong si generarea setului amestecat (Faza 1)."""

from __future__ import annotations

from dataclasses import dataclass
import random


@dataclass(frozen=True)
class Tile:
    """Reprezinta o piesa de Mahjong.

    Atribute:
        tile_id: Identificator unic pentru fiecare piesa in parte.
        suit: Categoria piesei (de exemplu: 'bamboo', 'characters', 'circles').
        value: Valoarea piesei (de exemplu: '1'..'9').
        match_key: Cheia dupa care verificam daca doua piese formeaza o pereche valida.
    """

    tile_id: int
    suit: str
    value: str
    match_key: str


def create_shuffled_tiles(seed: int | None = None) -> list[Tile]:
    """Genereaza 108 piese (3 categorii x 9 valori x 4 copii) si le amesteca.

    Args:
        seed: Valoare optionala pentru a obtine aceeasi amestecare la testare.

    Returns:
        O lista cu obiecte Tile amestecate aleatoriu.
    """
    suits = ("bamboo", "characters", "circles")
    values = ("1", "2", "3", "4", "5", "6", "7", "8", "9")

    tiles: list[Tile] = []
    tile_id = 0

    # Parcurgem fiecare categorie si valoare si cream cate 4 copii cu ID unic
    for suit in suits:
        for value in values:
            key = f"{suit}:{value}"
            for _ in range(4):
                tiles.append(
                    Tile(
                        tile_id=tile_id,
                        suit=suit,
                        value=value,
                        match_key=key,
                    )
                )
                tile_id += 1

    # Amestecam lista de piese (cu generator dedicat daca s-a dat un seed)
    rng = random.Random(seed)
    rng.shuffle(tiles)
    return tiles