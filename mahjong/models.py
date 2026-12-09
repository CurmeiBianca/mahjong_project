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
    """Genereaza setul complet de 144 de piese de Mahjong si il amesteca.

    - 108 piese de suita (bamboo, characters, circles x 1..9 x 4 copii)
    - 28 piese de onoare (4 vanturi si 3 dragoni x 4 copii)
    - 8 piese bonus (4 flori si 4 sezoane)

    Args:
        seed: Valoare optionala pentru a obtine aceeasi amestecare la testare.

    Returns:
        O lista cu 144 de obiecte Tile amestecate aleatoriu.
    """
    suits = ("bamboo", "characters", "circles")
    values = ("1", "2", "3", "4", "5", "6", "7", "8", "9")
    winds = ("east", "south", "west", "north")
    dragons = ("red", "green", "white")
    bonus_values = ("1", "2", "3", "4")

    tiles: list[Tile] = []
    tile_id = 0

    # 1. Suite (3 x 9 x 4 = 108 piese) - se potrivesc doar piese identice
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

    # 2. Vanturi (4 x 4 = 16 piese) - se potrivesc doar piese identice
    for wind in winds:
        key = f"wind:{wind}"
        for _ in range(4):
            tiles.append(
                Tile(
                    tile_id=tile_id,
                    suit="wind",
                    value=wind,
                    match_key=key,
                )
            )
            tile_id += 1

    # 3. Dragoni (3 x 4 = 12 piese) - se potrivesc doar piese identice
    for dragon in dragons:
        key = f"dragon:{dragon}"
        for _ in range(4):
            tiles.append(
                Tile(
                    tile_id=tile_id,
                    suit="dragon",
                    value=dragon,
                    match_key=key,
                )
            )
            tile_id += 1

    # 4. Flori (4 piese) - orice doua flori fac pereche intre ele
    for value in bonus_values:
        tiles.append(
            Tile(
                tile_id=tile_id,
                suit="flower",
                value=value,
                match_key="flower",
            )
        )
        tile_id += 1

    # 5. Sezoane (4 piese) - orice doua sezoane fac pereche intre ele
    for value in bonus_values:
        tiles.append(
            Tile(
                tile_id=tile_id,
                suit="season",
                value=value,
                match_key="season",
            )
        )
        tile_id += 1

    rng = random.Random(seed)
    rng.shuffle(tiles)
    return tiles