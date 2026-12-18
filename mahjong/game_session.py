"""Logica de sesiune si control al progresiei pentru Mahjong Solitaire."""

from __future__ import annotations

import copy
import random

from mahjong.board import Board, Coord
from mahjong.models import Tile


class GameSession:
    """Gestioneaza starea unei partide, istoricul si actiunile de control."""

    def __init__(self, board: Board) -> None:
        """Initializeaza sesiunea pentru tabla primita."""
        self.board: Board = board
        self.history: list[dict[Coord, Tile]] = []
        self.hinted_coords: set[Coord] = set()
        self.status_message: str = "Selecteaza doua piese libere compatibile."

    def reset_board(self, board: Board) -> None:
        """Inlocuieste tabla curenta si reseteaza istoricul si indiciile."""
        self.board = board
        self.history.clear()
        self.hinted_coords.clear()
        self.status_message = "Joc repornit. Selecteaza doua piese libere compatibile"

    def clear_hint(self) -> None:
        """Sterge perechea evidentiata temporar de indiciu."""
        self.hinted_coords.clear()

    def has_any_valid_move(self) -> bool:
        """Verifica daca exista cel putin o pereche de piese libere compatibile."""
        removable = self.board.get_removable_coords()
        for i, coord_a in enumerate(removable):
            for coord_b in removable[i + 1 :]:
                if self.board.can_match_pair(coord_a, coord_b):
                    return True
        return False

    def is_stalled(self) -> bool:
        """Indica daca mai exista cel putin doua piese, dar nicio mutare valida."""
        return len(self.board.tiles_by_coord) >= 2 and not self.has_any_valid_move()

    def remove_pair(self, first_coord: Coord, second_coord: Coord) -> bool:
        """Elimina o pereche valida dupa salvarea starii anterioare in istoric."""
        if not self.board.can_match_pair(first_coord, second_coord):
            return False

        self.history.append(copy.deepcopy(self.board.tiles_by_coord))
        del self.board.tiles_by_coord[first_coord]
        del self.board.tiles_by_coord[second_coord]
        self.hinted_coords.clear()
        self.update_status("Pereche eliminata!")
        return True

    def undo(self) -> bool:
        """Revine cu o mutare inapoi, daca exista istoric salvat."""
        if not self.history:
            self.status_message = "Nu exista mutari de anulat"
            return False

        self.board.tiles_by_coord = self.history.pop()
        self.hinted_coords.clear()
        self.update_status("Mutare anulata.")
        return True

    def shuffle(self, attempts: int = 25) -> bool:
        """Amesteca piesele ramase pe coordonatele ocupate in prezent."""
        coords = list(self.board.tiles_by_coord.keys())
        if len(coords) < 2:
            self.status_message = "Nu sunt suficiente piese pentru Shuffle"
            return False

        self.history.clear()
        shuffled_tiles = list(self.board.tiles_by_coord.values())

        for _ in range(attempts):
            random.shuffle(shuffled_tiles)
            self.board.tiles_by_coord = dict(zip(coords, shuffled_tiles))
            if self.has_any_valid_move():
                break

        self.hinted_coords.clear()
        self.update_status("Piese amestacate!")
        return True

    def request_hint(self) -> bool:
        """Cauta si marcheaza prima pereche libera compatibila."""
        removable = self.board.get_removable_coords()
        for i, coord_a in enumerate(removable):
            for coord_b in removable[i + 1 :]:
                if self.board.can_match_pair(coord_a, coord_b):
                    self.hinted_coords = {coord_a, coord_b}
                    self.status_message = (
                        "Indiciu: perechea compatibila este evidentiata cu albastru"
                    )
                    return True

        self.hinted_coords.clear()
        self.update_status("")
        return False

    def update_status(self, prefix: str = "") -> str:
        """Actualizeaza si returneaza mesajul de stare in functie de tabla."""
        remaining = len(self.board.tiles_by_coord)
        if remaining == 0:
            self.status_message = (
                "Victorie! Ai eliminat toate cele 144 de piese de pe tabla"
            )
            return self.status_message

        if not self.has_any_valid_move():
            msg = (
                f"Blocaj! Piese ramase: {remaining} - nu mai sunt mutari valide. "
                "Foloseste Shuffle, Undo sau Restart"
            )
            self.status_message = f"{prefix} {msg}".strip()
            return self.status_message

        if prefix:
            self.status_message = f"{prefix} Piese ramase: {remaining}"
        return self.status_message