"""Interfata grafica de baza in Tkinter pentru Mahjong Solitaire."""

from __future__ import annotations

# Folosit pentru salvarea snapshot-urilor de tabla in istoricul de Undo
import copy

# Folosit pentru amestecarea pieselor ramase la actiunea Shuffle
import random

import tkinter as tk

from mahjong.board import Board, Coord
from mahjong.models import Tile

from pathlib import Path


class MahjongGUI:
    """Gestioneaza fereastra jocului, desenarea tablei si selectia pieselor.

    Atribute:
        root: Fereastra principala Tkinter.
        board: Obiectul Board cu starea curenta a pieselor.
        selected_coord: Coordonata piesei selectate momentan, sau None.
        canvas: Zona grafica in care sunt desenate piesele.
    """

    # Dimensiuni echilibrate + spatiu de 1 px intre piese pentru lizibilitate
    TILE_WIDTH = 52
    TILE_HEIGHT = 56
    TILE_GAP = 1

    # Decalaj in trepte intre straturi (dreapta si usor in sus pentru efectul de piramida)
    LAYER_OFFSET_X = 6
    LAYER_OFFSET_Y = -6

    # Centrare mai aerisita pe canvas-ul de 780 x 560 pornind de la baza L0 (10 x 8 piese)
    BOARD_PAD_X = 120
    BOARD_PAD_Y = 54

    # Etichete scurte extinse si la Vanturi, Dragoni, Flori si Sezoane
    SUIT_SHORT = {
        "bamboo": "BAM",
        "characters": "CHR",
        "circles": "CIR",
        "wind": "WND",
        "dragon": "DRG",
        "flower": "FLW",
        "season": "SEA",
    }

    # Culori discrete pentru toate categoriile din setul de 144 de piese
    SUIT_COLORS = {
        "bamboo": "#1e8449",
        "characters": "#922b21",
        "circles": "#1f618d",
        "wind": "#6c3483",
        "dragon": "#b9770e",
        "flower": "#ad1457",
        "season": "#00695c",
    }

    def __init__(self, root: tk.Tk, board: Board) -> None:
        """Initializeaza interfata si deseneaza tabla initiala."""
        self.root = root
        self.board = board
        self.selected_coord: Coord | None = None

        # Istoricul cu starile anterioare ale tablei pentru Undo
        self.history: list[dict[Coord, Tile]] = []

        self.root.title("Mahjong Solitaire")

        # Bara superioara cu informatii simple pentru jucator
        # Formularea include perechile compatibile (ex. Flori / Sezoane)
        self.status_var = tk.StringVar(
            value="Selecteaza doua piese libere compatibile."
        )
        status_label = tk.Label(
            self.root,
            textvariable=self.status_var,
            font=("Segoe UI", 11),
            pady=8,
        )
        status_label.pack()

        # Bara de controale pentru actiunile din Faza 3 (Undo / Restart)
        controls_frame = tk.Frame(self.root)
        controls_frame.pack(pady=(0, 4))

        # Pastram referintele la PhotoImage pe instanta ca sa nu fie sterse de GC
        self.icons: dict[str, tk.PhotoImage | None] = {}

        # Buton Undo (activ doar cand exista cel putin o mutare salvata)
        undo_img, undo_text = self._load_button_icon("undo.png", "Undo")
        self.icons["undo"] = undo_img
        self.undo_btn = tk.Button(
            controls_frame,
            text=undo_text,
            image=undo_img if undo_img is not None else "",
            compound=tk.LEFT if undo_img is not None else tk.NONE,
            command=self.undo_move,
            state=tk.DISABLED,
            padx=8,
            pady=4,
        )
        self.undo_btn.pack(side=tk.LEFT, padx=6)

        # Buton Restart pentru reinitializarea tablei
        restart_img, restart_text = self._load_button_icon("restart.png", "Restart")
        self.icons["restart"] = restart_img
        self.restart_btn = tk.Button(
            controls_frame,
            text=restart_text,
            image=restart_img if restart_img is not None else "",
            compound=tk.LEFT if restart_img is not None else tk.NONE,
            command=self.restart_game,
            padx=8,
            pady=4,
        )
        self.restart_btn.pack(side=tk.LEFT, padx=6)

        # Buton Shuffle activ doar cand exista cel putin doua piese si jocul este blocat
        shuffle_img, shuffle_text = self._load_button_icon("shuffle.png", "Shuffle")
        self.icons["shuffle"] = shuffle_img
        self.shuffle_btn = tk.Button(
            controls_frame,
            text=shuffle_text,
            image=shuffle_img if shuffle_img is not None else "",
            compound=tk.LEFT if shuffle_img is not None else tk.NONE,
            command=self.shuffle_tiles,
            state=tk.DISABLED,
            padx=8,
            pady=4,
        )
        self.shuffle_btn.pack(side=tk.LEFT, padx=6)

        # Buton Hint aliniat vizual cu celelalte butoane din bara de controale
        hint_img, hint_text = self._load_button_icon("hint.png", "Hint")
        self.icons["hint"] = hint_img
        self.hint_btn = tk.Button(
            controls_frame,
            text=hint_text,
            image=hint_img if hint_img is not None else "",
            compound=tk.LEFT if hint_img is not None else tk.NONE,
            command=self.show_hint,
            padx=8,
            pady=4,
        )
        self.hint_btn.pack(side=tk.LEFT, padx=6)

        # Perechea evidentiata temporar de butonul Hint
        self.hinted_coords: set[Coord] = set()

        # Canvas de 780 x 560 pentru incadrare mai aerisita sus si jos
        self.canvas = tk.Canvas(
            self.root,
            width=780,
            height=560,
            bg="#1f4e3d",
            highlightthickness=0,
        )
        self.canvas.pack(padx=12, pady=12)

        # Leg clicul stanga de metoda care identifica piesa apasata
        self.canvas.bind("<Button-1>", self.on_canvas_click)

        # Salvam limitele initiale ale straturilor ca piesele sa nu se mute la eliminare
        self.initial_layer_bounds: dict[int, tuple[int, int, int, int]] = {}
        layers = {c[0] for c in self.board.tiles_by_coord}
        for layer in layers:
            self.initial_layer_bounds[layer] = self._layer_bounds(layer)

        self.redraw()

    def _has_any_valid_move(self) -> bool:
        """Verifica daca exista cel putin o pereche de piese libere compatibile."""
        removable = self.board.get_removable_coords()
        for i, coord_a in enumerate(removable):
            for coord_b in removable[i + 1 :]:
                if self.board.can_match_pair(coord_a, coord_b):
                    return True
        return False

    # Formateaza valorile lungi (vanturi/dragoni) si piesele bonus (flori/sezoane)
    def _format_tile_value(self, tile: Tile) -> str:
        """Formateaza valoarea unei piese astfel incat sa incapa clar pe dreptunghi."""
        if tile.suit in ("wind", "dragon"):
            return tile.value[:1].upper()
        if tile.suit == "flower":
            return f"F{tile.value}"
        if tile.suit == "season":
            return f"S{tile.value}"
        return tile.value

    def _layer_bounds(self, layer: int) -> tuple[int, int, int, int]:
        """Returneaza (min_row, max_row, min_col, max_col) pentru un strat."""
        coords = [c for c in self.board.tiles_by_coord if c[0] == layer]
        if not coords:
            return (0, 0, 0, 0)
        rows = [c[1] for c in coords]
        cols = [c[2] for c in coords]
        return (min(rows), max(rows), min(cols), max(cols))

    def coord_to_box(self, coord: Coord) -> tuple[int, int, int, int]:
        """Converteste coordonata (strat, rand, coloana) in dreptunghi pe canvas."""
        layer, row, col = coord
        base_min_r, base_max_r, base_min_c, base_max_c = self.initial_layer_bounds.get(
            0, (0, 0, 0, 0)
        )
        cur_min_r, cur_max_r, cur_min_c, cur_max_c = self.initial_layer_bounds.get(
            layer, (0, 0, 0, 0)
        )

        base_cols = max(1, base_max_c - base_min_c + 1)
        base_rows = max(1, base_max_r - base_min_r + 1)
        cur_cols = max(1, cur_max_c - cur_min_c + 1)
        cur_rows = max(1, cur_max_r - cur_min_r + 1)

        # Centreaza stratul curent pe mijlocul stratului 0 + aplica decalajul de treapta
        center_offset_x = ((base_cols - cur_cols) * self.TILE_WIDTH) // 2
        center_offset_y = ((base_rows - cur_rows) * self.TILE_HEIGHT) // 2

        x1 = (
            self.BOARD_PAD_X
            + (col - cur_min_c) * (self.TILE_WIDTH + self.TILE_GAP)
            + center_offset_x
            + layer * self.LAYER_OFFSET_X
        )
        y1 = (
            self.BOARD_PAD_Y
            + (row - cur_min_r) * (self.TILE_HEIGHT + self.TILE_GAP)
            + center_offset_y
            + layer * self.LAYER_OFFSET_Y
        )
        x2 = x1 + self.TILE_WIDTH
        y2 = y1 + self.TILE_HEIGHT
        return (x1, y1, x2, y2)

    def find_clicked_coord(self, event_x: int, event_y: int) -> Coord | None:
        """Gaseste piesa de sus aflata la pozitia (event_x, event_y) din canvas.

        Parcurgem de la stratul cel mai de sus spre baza, astfel incat daca
        piesele se suprapun vizual, sa alegem piesa vizibila de deasupra.
        """
        sorted_coords = sorted(
            self.board.tiles_by_coord.keys(),
            key=lambda c: (c[0], c[1], c[2]),
            reverse=True,
        )
        for coord in sorted_coords:
            x1, y1, x2, y2 = self.coord_to_box(coord)
            if x1 <= event_x <= x2 and y1 <= event_y <= y2:
                return coord
        return None

    def on_canvas_click(self, event: tk.Event) -> None:
        """Trateaza selectia pieselor si eliminarea perechilor valide."""
        clicked = self.find_clicked_coord(event.x, event.y)
        if clicked is None:
            return

        self.hinted_coords.clear()

        # Piesele blocate nu pot fi selectate
        if not self.board.is_removable(clicked):
            self.status_var.set("Piesa este blocata (acoperita sau prinsa lateral).")
            return

        # Daca nu avem nicio piesa selectata, o alegem pe aceasta
        if self.selected_coord is None:
            self.selected_coord = clicked
            # Mesaj actualizat pentru perechi compatibile
            self.status_var.set("Piesa selectata. Alege o pereche libera compatibila.")
            self.redraw()
            return

        # Daca dam click pe aceeasi piesa, o deselectam
        if self.selected_coord == clicked:
            self.selected_coord = None
            self.status_var.set("Selectie anulata.")
            self.redraw()
            return

        # Verificam daca cele doua piese selectate formeaza o pereche valida
        first_coord = self.selected_coord
        if self.board.can_match_pair(first_coord, clicked):
            # Salvam starea tablei inaintea de eliminare pentru a putea face Undo
            self.history.append(copy.deepcopy(self.board.tiles_by_coord))

            del self.board.tiles_by_coord[first_coord]
            del self.board.tiles_by_coord[clicked]
            self.selected_coord = None

            # Actualizam starea jocului (victorie, blocaj fara mutari sau piese ramase)
            self._update_stalemate_status("Pereche eliminata!")
        else:
            # Mutam selectia pe noua piesa libera apasata
            self.selected_coord = clicked
            self.status_var.set(
                "Nu formeaza o pereche valida. Am selectat noua piesa."
            )

        self.redraw()
        self.canvas.update_idletasks()

    def _draw_exposed_bevel(
        self,
        coord: Coord,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
        is_removable: bool,
    ) -> None:
        """Deseneaza marginea ingrosata pe laturile libere (jos / stanga), unite in colt."""
        layer, row, col = coord
        has_bottom_neighbor = (layer, row + 1, col) in self.board.tiles_by_coord
        has_left_neighbor = (layer, row, col - 1) in self.board.tiles_by_coord

        show_bottom = not has_bottom_neighbor
        show_left = not has_left_neighbor
        if not show_bottom and not show_left:
            return

        bevel_fill = "#9aa89d" if is_removable else "#7d8580"
        bevel_outline = "#49544c" if is_removable else "#5d6460"
        # Grosimea muchiei 3D in pixeli
        thickness = 4

        # Cand ambele muchii (stanga si jos) sunt expuse, desenam un singur poligon continuu
        # ca sa fie legate fara intrerupere in coltul stanga-jos
        if show_bottom and show_left:
            points = [
                x1 - thickness,
                y1,
                x1,
                y1,
                x1,
                y2,
                x2,
                y2,
                x2,
                y2 + thickness,
                x1 - thickness,
                y2 + thickness,
            ]
            self.canvas.create_polygon(
                points,
                fill=bevel_fill,
                outline=bevel_outline,
                width=1,
            )
            return

        # Margine ingrosata doar jos 
        if show_bottom:
            self.canvas.create_rectangle(
                x1,
                y2,
                x2,
                y2 + thickness,
                fill=bevel_fill,
                outline=bevel_outline,
                width=1,
            )

        # Margine ingrosata doar in stanga 
        if show_left:
            self.canvas.create_rectangle(
                x1 - thickness,
                y1,
                x1,
                y2,
                fill=bevel_fill,
                outline=bevel_outline,
                width=1,
            )

    def redraw(self) -> None:
        """Sterge si redeseneaza toate piesele de pe tabla in ordinea straturilor."""
        # Sincronizam starea butonului Undo cu disponibilitatea istoricului de perechi
        if hasattr(self, "undo_btn"):
            self.undo_btn.config(
                state=tk.NORMAL if self.history else tk.DISABLED
            )

        # Activam Shuffle doar cand raman >= 2 piese si nu mai exista nicio mutare valida
        if hasattr(self, "shuffle_btn"):
            is_stalled = (
                len(self.board.tiles_by_coord) >= 2
                and not self._has_any_valid_move()
            )
            self.shuffle_btn.config(
                state=tk.NORMAL if is_stalled else tk.DISABLED
            )
        
        self.canvas.delete("all")
        removable_set = set(self.board.get_removable_coords())

        # Desenam de la stratul 0 spre straturile superioare 
        # (si de la dreapta la stanga pe acelasi rand, ca muchia stanga expusa sa ramana vizibila)
        ordered_coords = sorted(
            self.board.tiles_by_coord.keys(),
            key=lambda c: (c[0], c[1], -c[2]),
        )

        for coord in ordered_coords:
            tile = self.board.tiles_by_coord[coord]
            x1, y1, x2, y2 = self.coord_to_box(coord)

            is_selected = coord == self.selected_coord
            is_removable = coord in removable_set

            fill_color = "#fffdf7" if is_removable else "#d8d4c8"
            if is_selected:
                outline_color = "#e67e22"
                outline_width = 3
            elif coord in self.hinted_coords:
                outline_color = "#2980b9"
                outline_width = 3
                fill_color = "#eef7fc"
            elif is_removable:
                outline_color = "#1e8449"
                outline_width = 2
            else:
                outline_color = "#7f8c8d"
                outline_width = 1

            # Margine ingrosata doar pe laturile libere (jos / stanga)
            self._draw_exposed_bevel(coord, x1, y1, x2, y2, is_removable)

            self.canvas.create_rectangle(
                x1,
                y1,
                x2,
                y2,
                fill=fill_color,
                outline=outline_color,
                width=outline_width,
            )

            # Eticheta mica cu numarul stratului (L0, L1, L2) in coltul din stanga-sus
            self.canvas.create_text(
                x1 + 12,
                y1 + 10,
                text=f"L{coord[0]}",
                font=("Segoe UI", 8),
                fill="#666666",
            )

            # Folosim valoarea formatata si dimensiuni de font potrivite piesei
            short_suit = self.SUIT_SHORT.get(tile.suit, tile.suit[:3].upper())
            suit_color = self.SUIT_COLORS.get(tile.suit, "#2c3e50")
            center_x = (x1 + x2) // 2

            # Desenam categoria piesei deasupra centrului
            self.canvas.create_text(
                center_x,
                y1 + 21,
                text=short_suit,
                font=("Segoe UI", 8, "bold"),
                fill=suit_color,
            )

            # Desenam marcajul discret si valoarea piesei
            self._draw_tile_artwork(tile, x1, y1, x2, y2, suit_color)

    def undo_move(self) -> None:
        """Revine cu o mutare inapoi, daca exista istoric."""
        if not self.history:
            self.status_var.set("Nu exista mutari de anulat")
            return

        self.board.tiles_by_coord = self.history.pop()
        self.selected_coord = None
        self.hinted_coords.clear()
        self._update_stalemate_status("Mutare anulata.")
        self.redraw()
        self.canvas.update_idletasks()

    def restart_game(self) -> None:
        """Reseteaza tabla la o configuratie noua de 144 de piese."""
        self.board = Board.create_default()
        self.initial_layer_bounds = {
            layer: self._layer_bounds(layer)
            for layer in {c[0] for c in self.board.tiles_by_coord}
        }
        self.selected_coord = None
        self.hinted_coords.clear()
        self.history.clear()
        self.status_var.set("Joc repornit. Selecteaza doua piese libere compatibile")
        self.redraw()
        self.canvas.update_idletasks()

    def _update_stalemate_status(self, prefix: str = "") -> None:
        """Actualizam mesajul de stare in functie de piesele ramase si mutarile posibile."""
        remaining = len(self.board.tiles_by_coord)
        if remaining == 0:
            self.status_var.set(
                "Victorie! Ai eliminat toate cele 144 de piese de pe tabla"
            )
            return

        if not self._has_any_valid_move():
            # Semnalizam explicit blocajul cand mai exista piese, dar nicio pereche libera compatibila
            msg = f"Blocaj! Piese ramase: {remaining} - nu mai sunt mutari valide. Foloseste Shuffle, Undo sau Restart"
            self.status_var.set(f"{prefix} {msg}".strip())
            return

        if prefix:
            self.status_var.set(f"{prefix} Piese ramase: {remaining}")

    def shuffle_tiles(self) -> None:
        """Amesteca piesele ramase pe coordonatele ocupate in prezent."""
        coords = list(self.board.tiles_by_coord.keys())
        if len(coords) < 2:
            self.status_var.set("Nu sunt suficiente piese pentru Shuffle")
            return

        self.history.clear()

        original_tiles = list(self.board.tiles_by_coord.values())
        shuffled_tiles = original_tiles[:]

        for _ in range(25):
            random.shuffle(shuffled_tiles)
            self.board.tiles_by_coord = dict(zip(coords, shuffled_tiles))
            if self._has_any_valid_move():
                break

        self.selected_coord = None
        self.hinted_coords.clear()
        self._update_stalemate_status("Piese amestacate!")
        self.redraw()
        self.canvas.update_idletasks()

    def _load_button_icon(
            self, filename: str, fallback_text: str
    ) -> tuple[tk.PhotoImage | None, str]:
        """Incarca o iconita PNG din mahjong/assets/icons, cu fallback la text."""
        icon_path = Path(__file__).resolve().parent / "assets" / "icons" / filename
        if icon_path.exists():
            try:
                return tk.PhotoImage(file=str(icon_path)), fallback_text
            except tk.TclError:
                pass
        return None, fallback_text

    def _draw_tile_artwork(
        self,
        tile: Tile,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
        suit_color: str,
    ) -> None:
        """Deseneaza un marcaj discret in colt si valoarea clara in centrul piesei."""
        display_value = self._format_tile_value(tile)
        center_x = (x1 + x2) // 2
        center_y = (y1 + y2) // 2 + 8

        # Bulina mica discreta in coltul din dreapta-sus pentru recunoastere rapida
        self.canvas.create_oval(
            x2 - 12,
            y1 + 7,
            x2 - 6,
            y1 + 13,
            fill=suit_color,
            outline="",
        )

        # Valoarea principala, libera si usor de citit
        self.canvas.create_text(
            center_x,
            center_y,
            text=display_value,
            font=("Segoe UI", 12, "bold"),
            fill="#111111",
        )

    def show_hint(self) -> None:
        """Evidentiaza prima pereche libera compatibila gasita pe tabla."""
        removable = self.board.get_removable_coords()
        for i, coord_a in enumerate(removable):
            for coord_b in removable[i + 1 :]:
                if self.board.can_match_pair(coord_a, coord_b):
                    self.hinted_coords = {coord_a, coord_b}
                    self.status_var.set(
                        "Indiciu: perechea compatibila este evidentiata cu albastru"
                    )
                    self.redraw()
                    return

        self.hinted_coords.clear()
        self._update_stalemate_status("")
        self.redraw()