"""Tabla de joc pe straturi si regulile de eliminare a pieselor (Faza 1)."""

from __future__ import annotations

from dataclasses import dataclass

from mahjong.models import Tile, create_shuffled_tiles

# Coordonata unei piese pe tabla: (strat, rand, coloana)
Coord = tuple[int, int, int]


@dataclass
class Board:
    """Reprezinta tabla de Mahjong pe straturi si verifica regulile de mutare.

    Atribute:
        tiles_by_coord: Dictionar care leaga fiecare coordonata (strat, rand, coloana)
            de piesa aflata in acea pozitie.
    """

    tiles_by_coord: dict[Coord, Tile]

    @classmethod
    def create_default(cls, seed: int | None = None) -> Board:
        """Creeaza o tabla pe 3 straturi (104 pozitii) populate cu piese amestecate.

        Args:
            seed: Valoare optionala pentru generare repetabila a tablei.

        Returns:
            O instanta Board gata de folosit.
        """
        coords: list[Coord] = []

        # Stratul 0 (baza): 6 randuri x 10 coloane = 60 pozitii
        for row in range(6):
            for col in range(10):
                coords.append((0, row, col))

        # Stratul 1 (mijloc): 4 randuri x 8 coloane = 32 pozitii (1 rand/coloana contur pe L0)
        for row in range(1, 5):
            for col in range(1, 9):
                coords.append((1, row, col))

        # Stratul 2 (varf): 2 randuri x 6 coloane = 12 pozitii (1 rand/coloana contur pe L1)
        for row in range(2, 4):
            for col in range(2, 8):
                coords.append((2, row, col))

        tiles = create_shuffled_tiles(seed=seed)

        # Asociem fiecare coordonata cu o piesa din setul amestecat
        board_tiles: dict[Coord, Tile] = {
            coord: tile for coord, tile in zip(coords, tiles)
        }
        return cls(tiles_by_coord=board_tiles)

    def is_covered_above(self, coord: Coord) -> bool:
        """Verifica daca exista o piesa direct deasupra (pe stratul layer + 1)."""
        layer, row, col = coord
        return (layer + 1, row, col) in self.tiles_by_coord

    def is_blocked_horizontally(self, coord: Coord) -> bool:
        """Verifica daca piesa are piese atat in stanga, cat si in dreapta pe acelasi rand."""
        layer, row, col = coord
        has_left = (layer, row, col - 1) in self.tiles_by_coord
        has_right = (layer, row, col + 1) in self.tiles_by_coord
        return has_left and has_right

    def is_removable(self, coord: Coord) -> bool:
        """Verifica daca o piesa poate fi eliminata conform regulilor de baza.

        O piesa este eliminabila daca exista pe tabla, nu este acoperita sus si
        are cel putin o latura (stanga sau dreapta) libera.
        """
        if coord not in self.tiles_by_coord:
            return False
        if self.is_covered_above(coord):
            return False
        if self.is_blocked_horizontally(coord):
            return False
        return True

    def get_removable_coords(self) -> list[Coord]:
        """Returneaza toate coordonatele pieselor care pot fi eliminate acum."""
        return [coord for coord in self.tiles_by_coord if self.is_removable(coord)]

    def can_match_pair(self, coord_a: Coord, coord_b: Coord) -> bool:
        """Verifica daca doua piese distincte si libere au aceeasi cheie de potrivire."""
        if coord_a == coord_b:
            return False
        if not (self.is_removable(coord_a) and self.is_removable(coord_b)):
            return False

        tile_a = self.tiles_by_coord[coord_a]
        tile_b = self.tiles_by_coord[coord_b]
        return tile_a.match_key == tile_b.match_key


if __name__ == "__main__":
    # Rulez pt a testa Faza 1 (doar la executia directa a fisierului)
    test_board = Board.create_default(seed=42)
    removable = test_board.get_removable_coords()
    print("Total piese pe tabla:", len(test_board.tiles_by_coord))
    print("Piese eliminabile la inceput:", len(removable))
    for coord in removable[:5]:
        print(" ", coord, "->", test_board.tiles_by_coord[coord])