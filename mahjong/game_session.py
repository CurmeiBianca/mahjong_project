"""Logica de sesiune si control al progresiei pentru Mahjong Solitaire."""

from __future__ import annotations

import copy
import random

from mahjong.board import Board, Coord
from mahjong.models import Tile

# Stari posibile ale sesiunii de joc
STATE_IN_PROGRESS = "in_progress"
STATE_VICTORY = "victory"
STATE_DEFEAT = "defeat"


class GameSession:
    """Gestioneaza starea unei partide, istoricul si actiunile de control."""

    DEFAULT_MAX_SHUFFLES = 2
    DEFAULT_MAX_HINTS = 5

    # Punctaj si penalizari pentru actiunile jucatorului
    PAIR_POINTS = 100
    HINT_PENALTY = 20
    SHUFFLE_PENALTY = 50

    def __init__(
        self, 
        board: Board, 
        max_shuffles: int = DEFAULT_MAX_SHUFFLES,
        max_hints: int = DEFAULT_MAX_HINTS,
    ) -> None:
        """Initializeaza sesiunea pentru tabla primita."""
        self.board: Board = board
        self.history: list[dict[Coord, Tile]] = []
        self.hinted_coords: set[Coord] = set()

        # Limita de amestecari pe sesiune si starea initiala a partidei
        self.max_shuffles: int = max(0, max_shuffles)
        self.shuffles_remaining: int = self.max_shuffles

        # Limita de indicii per runda, resetata la repornirea tablei
        self.max_hints: int = max(0, max_hints)
        self.hints_remaining: int = self.max_hints

        # Scorul curent al rundei, mentinut mereu >= 0
        self.score: int = 0

        # Cronometrul rundei (secunde scurse cat timp partida este in desfasurare)
        self.elapsed_seconds: int = 0

        self.game_state: str = STATE_IN_PROGRESS
        self.status_message: str = "Selecteaza doua piese libere compatibile"

    def reset_board(self, board: Board) -> None:
        """Inlocuieste tabla curenta si reseteaza istoricul si indiciile."""
        self.board = board
        self.history.clear()
        self.hinted_coords.clear()

        # Reinitializam contorul de Shuffle si starea pentru o partida noua
        self.shuffles_remaining = self.max_shuffles
        self.hints_remaining = self.max_hints
        self.score = 0
        self.elapsed_seconds = 0
        self.game_state = STATE_IN_PROGRESS
        self.status_message = "Joc repornit. Selecteaza doua piese libere compatibile"

    def can_afford(self, delta: int) -> bool:
        """Verifica daca o modificare de scor (pozitiva sau negativa) pastreaza scorul >= 0."""
        if delta >= 0:
            return True
        return (self.score + delta) >= 0

    def _adjust_score(self, delta: int) -> None:
        """Modifica scorul fara a permite valori negative."""
        self.score = max(0, self.score + delta)

    def tick_timer(self, seconds: int = 1) -> bool:
        """Avanseaza cronometrul doar cat timp partida este in desfasurare."""
        if self.game_state != STATE_IN_PROGRESS:
            return False
        if seconds > 0:
            self.elapsed_seconds += seconds
        return True

    @staticmethod
    def format_time(total_seconds: int) -> str:
        """Formateaza secundele ca MM:SS (sau HH:MM:SS daca depaseste o ora)."""
        safe_seconds = max(0, int(total_seconds))
        hours, remainder = divmod(safe_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        if hours > 0:
            return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        return f"{minutes:02d}:{seconds:02d}"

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

    def can_shuffle(self) -> bool:
        """Verifica daca Shuffle poate fi folosit in starea curenta."""
        return (
            self.game_state == STATE_IN_PROGRESS
            and self.shuffles_remaining > 0
            and self.is_stalled()
            and self.can_afford(-self.SHUFFLE_PENALTY)
        )

    def remove_pair(self, first_coord: Coord, second_coord: Coord) -> bool:
        """Elimina o pereche valida dupa salvarea starii anterioare in istoric."""
        if self.game_state != STATE_IN_PROGRESS:
            return False

        if not self.board.can_match_pair(first_coord, second_coord):
            return False

        # Salvam o copie completa inainte de stergere pentru a permite Undo
        self.history.append(copy.deepcopy(self.board.tiles_by_coord))
        del self.board.tiles_by_coord[first_coord]
        del self.board.tiles_by_coord[second_coord]
        self.hinted_coords.clear()

        # Recompensam eliminarea unei perechi valide
        self._adjust_score(self.PAIR_POINTS)

        self.refresh_game_state("Pereche eliminata!")
        return True

    def undo(self) -> bool:
        """Revine cu o mutare inapoi, daca exista istoric salvat."""
        if self.game_state == STATE_VICTORY:
            self.status_message = "Partida este castigata. Foloseste Restart"
            return False

        if not self.history:
            self.status_message = "Nu exista mutari de anulat"
            return False

        # Blocam Undo daca scaderea punctelor ar duce scorul sub 0
        if not self.can_afford(-self.PAIR_POINTS):
            self.status_message = "Scor insuficient pentru Undo"
            return False

        # Revenim la configuratia anterioara si scadem punctele acordate pe perechea anulata
        self.board.tiles_by_coord = self.history.pop()
        self.hinted_coords.clear()
        self._adjust_score(-self.PAIR_POINTS)
        self.refresh_game_state("Mutare anulata")
        return True

    def shuffle(self, attempts: int = 25) -> bool:
        """Amesteca piesele ramase pe coordonatele ocupate in prezent."""
        if self.game_state != STATE_IN_PROGRESS:
            return False
        if self.shuffles_remaining <= 0:
            self.refresh_game_state()
            return False

        coords = list(self.board.tiles_by_coord.keys())
        if len(coords) < 2:
            self.status_message = "Nu sunt suficiente piese pentru Shuffle"
            return False

        # Blocam Shuffle daca penalizarea ar duce scorul sub 0
        if not self.can_afford(-self.SHUFFLE_PENALTY):
            self.status_message = "Scor insuficient pentru Shuffle"
            return False

        # Consumam o incercare si golim istoricul pentru ca pozitiile s-au schimbat
        self.shuffles_remaining -= 1

        # Aplicam penalizarea pentru folosirea unui Shuffle
        self._adjust_score(-self.SHUFFLE_PENALTY)

        self.history.clear()
        shuffled_tiles = list(self.board.tiles_by_coord.values())

        # Incercam de mai multe ori sa obtinem o configuratie cu cel putin o mutare valida
        for _ in range(attempts):
            random.shuffle(shuffled_tiles)
            self.board.tiles_by_coord = dict(zip(coords, shuffled_tiles))
            if self.has_any_valid_move():
                break

        self.hinted_coords.clear()
        self.refresh_game_state(
            f"Piese amestecate! Shuffle ramase: {self.shuffles_remaining}"
        )
        return True

    def request_hint(self) -> bool:
        """Cauta si marcheaza prima pereche libera compatibila."""
        if self.game_state != STATE_IN_PROGRESS:
            return False

        # Blocam cererea de indiciu daca limita din runda curenta a fost atinsa
        if self.hints_remaining <= 0:
            self.status_message = "Nu mai ai indicii disponibile in aceasta runda"
            return False

        removable = self.board.get_removable_coords()
        for i, coord_a in enumerate(removable):
            for coord_b in removable[i + 1 :]:
                if self.board.can_match_pair(coord_a, coord_b):
                    # Blocam indiciul daca penalizarea ar duce scorul sub 0
                    if not self.can_afford(-self.HINT_PENALTY):
                        self.status_message = "Scor insuficient pentru Hint"
                        return False

                    self.hints_remaining -= 1

                    # Aplicam penalizarea pentru folosirea unui indiciu
                    self._adjust_score(-self.HINT_PENALTY)

                    self.hinted_coords = {coord_a, coord_b}
                    self.status_message = (
                        f"Indiciu: perechea compatibila este evidentiata cu albastru "
                        f"(ramase: {self.hints_remaining})"
                    )
                    return True

        self.hinted_coords.clear()
        self.refresh_game_state("")
        return False

    def refresh_game_state(self, prefix: str = "") -> str:
        """Actualizeaza starea explicita a jocului si mesajul."""
        remaining = len(self.board.tiles_by_coord)
        if remaining == 0:
            self.game_state = STATE_VICTORY
            self.status_message = "Victorie! Ai eliminat toate piesele de pe tabla"
            return self.status_message

        if not self.has_any_valid_move():
            if self.shuffles_remaining > 0:
                self.game_state = STATE_IN_PROGRESS
                msg = (
                    f"Blocaj! Piese ramase: {remaining}. Mai ai "
                    f"{self.shuffles_remaining} Shuffle disponibil(e)"
                )
            else:
                # Fara mutari valide si fara Shuffle ramas: partida este pierduta
                self.game_state = STATE_DEFEAT
                msg = (
                    "Infrangere! Nu mai sunt mutari valide si ai epuizat Shuffle-urile"
                )
            self.status_message = f"{prefix} {msg}".strip()
            return self.status_message

        self.game_state = STATE_IN_PROGRESS
        if prefix:
            self.status_message = f"{prefix} Piese ramase: {remaining}"
        return self.status_message