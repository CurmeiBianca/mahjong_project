"""Interfata grafica de baza in Tkinter pentru Mahjong Solitaire."""

from __future__ import annotations

import json
from pathlib import Path
import tkinter as tk

from mahjong.board import Board, Coord
from mahjong.game_session import (
    GameSession,
    STATE_DEFEAT,
    STATE_IN_PROGRESS,
    STATE_VICTORY,
)
from mahjong.models import Tile
from mahjong.persistence import load_game_session, save_game_session


class MahjongGUI:
    """Gestioneaza fereastra jocului, desenarea tablei si selectia pieselor.

    Atribute:
        root: Fereastra principala Tkinter.
        session: Obiectul GameSession cu starea partidei si actiunile de control.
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

    # Centrare mai aerisita pe canvas-ul de 780 x 530 pornind de la baza L0 (10 x 8 piese)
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

    # Etichete lizibile pentru starile expuse de GameSession
    STATE_LABELS = {
        STATE_IN_PROGRESS: "In desfasurare",
        STATE_VICTORY: "Victorie",
        STATE_DEFEAT: "Infrangere",
    }

    def __init__(self, root: tk.Tk, board: Board) -> None:
        """Initializeaza interfata si deseneaza tabla initiala."""
        self.root = root
        self.session = GameSession(board)
        self.selected_coord: Coord | None = None

        self.root.title("Mahjong Solitaire")

        # Bara superioara cu mesaje de ghidare si stare pentru jucator
        self.status_var = tk.StringVar(value=self.session.status_message)
        status_label = tk.Label(
            self.root,
            textvariable=self.status_var,
            font=("Segoe UI", 11),
            pady=8,
        )
        status_label.pack()

        # Indicator vizibil pentru scorul curent al rundei
        self.score_var = tk.StringVar(value=f"Scor: {self.session.score}")
        score_label = tk.Label(
            self.root,
            textvariable=self.score_var,
            font=("Segoe UI", 10, "bold"),
            pady=2,
        )
        score_label.pack()

        # Cronometru vizibil al rundei (MM:SS), actualizat la fiecare secunda activa
        self.timer_var = tk.StringVar(
            value=f"Timp: {GameSession.format_time(self.session.elapsed_seconds)}"
        )
        timer_label = tk.Label(
            self.root,
            textvariable=self.timer_var,
            font=("Segoe UI", 10),
            pady=2,
        )
        timer_label.pack()

        # Indicator constant pentru hint-urile si shuffle-urile ramase in runda curenta
        self.resources_var = tk.StringVar(value=self._format_resources_text())
        resources_label = tk.Label(
            self.root,
            textvariable=self.resources_var,
            font=("Segoe UI", 9, "bold"),
            pady=1,
        )
        resources_label.pack()

        # Indicator discret cu punctele acordate si penalizarile aferente actiunilor 
        rules_text = (
            f"Pereche: +{GameSession.PAIR_POINTS}  |  "
            f"Hint: -{GameSession.HINT_PENALTY}  |  "
            f"Shuffle: -{GameSession.SHUFFLE_PENALTY}  |  "
            f"Undo: -{GameSession.PAIR_POINTS} (min. 0)"
        )
        rules_label = tk.Label(
            self.root,
            text=rules_text,
            font=("Segoe UI", 9),
            fg="#444444",
            pady=2,
        )
        rules_label.pack()

        self._timer_after_id: str | None = None

        # Bara de controale pentru actiunile de joc (Undo / Restart / Shuffle / Hint)
        controls_frame = tk.Frame(self.root)
        controls_frame.pack(pady=(0, 2))

        # Pastram referintele la PhotoImage pe instanta ca sa nu fie sterse de GC
        self.icons: dict[str, tk.PhotoImage | None] = {}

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

        # Rand dedicat pentru gestionarea sesiunii salvate pe disc (Save / Load)
        session_frame = tk.Frame(self.root)
        session_frame.pack(pady=(0, 4))

        self.save_btn = tk.Button(
            session_frame,
            text="Save",
            command=self.save_game,
            padx=8,
            pady=3,
        )
        self.save_btn.pack(side=tk.LEFT, padx=6)

        self.load_btn = tk.Button(
            session_frame,
            text="Load",
            command=self.load_game,
            padx=8,
            pady=3,
        )
        self.load_btn.pack(side=tk.LEFT, padx=6)

        # Canvas principal unde se deseneaza tabla pe straturi
        self.canvas = tk.Canvas(
            self.root,
            width=780,
            height=530,
            bg="#1f4e3d",
            highlightthickness=0,
        )
        self.canvas.pack(padx=12, pady=12)
        self.canvas.bind("<Button-1>", self.on_canvas_click)

        # Salvam limitele initiale ale straturilor ca piesele sa nu se mute la eliminare
        self.initial_layer_bounds: dict[int, tuple[int, int, int, int]] = {}
        self._capture_initial_layer_bounds()

        self.redraw()

        self._schedule_timer_tick()

        # Anulam timer-ul la distrugerea ferestrei pentru a evita apeluri post-inchidere
        self.root.bind("<Destroy>", self._on_root_destroy, add="+")

    @property
    def board(self) -> Board:
        """Acces comod la tabla activa din sesiunea curenta."""
        return self.session.board

    def _capture_initial_layer_bounds(self) -> None:
        """Memoreaza limitele initiale pe randuri si coloane pentru fiecare strat."""
        layers = {c[0] for c in self.board.tiles_by_coord}
        self.initial_layer_bounds = {
            layer: self._layer_bounds(layer) for layer in layers
        }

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

        # Centram straturile superioare fata de baza L0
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
        return (x1, y1, x1 + self.TILE_WIDTH, y1 + self.TILE_HEIGHT)

    def find_clicked_coord(self, event_x: int, event_y: int) -> Coord | None:
        """Gaseste piesa de sus aflata la pozitia (event_x, event_y) din canvas."""

        # Verificam de la stratul cel mai de sus spre baza pentru a prinde piesa vizibila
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

        # Blocam interactiunea cu tabla dupa finalizarea partidei
        if self.session.game_state != STATE_IN_PROGRESS:
            self.status_var.set(self.session.status_message)
            return

        clicked = self.find_clicked_coord(event.x, event.y)
        if clicked is None:
            return

        self.session.clear_hint()

        if not self.board.is_removable(clicked):
            self.status_var.set("Piesa este blocata (acoperita sau prinsa lateral)")
            self.redraw()
            return

        if self.selected_coord is None:
            self.selected_coord = clicked
            self.status_var.set("Piesa selectata. Alege o pereche libera compatibila")
            self.redraw()
            return

        if self.selected_coord == clicked:
            self.selected_coord = None
            self.status_var.set("Selectie anulata")
            self.redraw()
            return

        first_coord = self.selected_coord
        if self.session.remove_pair(first_coord, clicked):
            self.selected_coord = None
            self.status_var.set(self.session.status_message)
        else:
            self.selected_coord = clicked
            self.status_var.set(
                "Nu formeaza o pereche valida. Am selectat noua piesa"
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
        thickness = 4

        # Unim marginea de jos si cea din stanga intr-un singur poligon cand ambele sunt libere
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

        self.canvas.create_oval(
            x2 - 12,
            y1 + 7,
            x2 - 6,
            y1 + 13,
            fill=suit_color,
            outline="",
        )

        self.canvas.create_text(
            center_x,
            center_y,
            text=display_value,
            font=("Segoe UI", 12, "bold"),
            fill="#111111",
        )

    def _format_resources_text(self) -> str:
        """Formateaza numarul de hint-uri si shuffle-uri ramase din sesiunea curenta."""
        return (
            f"Hint-uri: {self.session.hints_remaining}/{self.session.max_hints}  |  "
            f"Shuffle-uri: {self.session.shuffles_remaining}/{self.session.max_shuffles}"
        )

    def _sync_resources_display(self) -> None:
        """Actualizeaza eticheta cu hint-urile si shuffle-urile ramase."""
        if hasattr(self, "resources_var"):
            self.resources_var.set(self._format_resources_text())

    def _sync_score_display(self) -> None:
        """Actualizeaza eticheta de scor din interfata."""
        if hasattr(self, "score_var"):
            self.score_var.set(f"Scor: {self.session.score}")

    def _sync_timer_display(self) -> None:
        """Actualizeaza eticheta cronometrului din interfata."""
        if hasattr(self, "timer_var"):
            formatted = GameSession.format_time(self.session.elapsed_seconds)
            self.timer_var.set(f"Timp: {formatted}")

    def _schedule_timer_tick(self) -> None:
        """Programeaza urmatoarea actualizare a cronometrului peste 1 secunda."""
        if self._timer_after_id is not None:
            try:
                self.root.after_cancel(self._timer_after_id)
            except tk.TclError:
                pass
            self._timer_after_id = None

        if self.session.game_state == STATE_IN_PROGRESS:
            self._timer_after_id = self.root.after(1000, self._on_timer_tick)

    def _on_root_destroy(self, event: tk.Event) -> None:
        """Opreste callback-ul periodic cand se distruge fereastra principala."""
        if event.widget is not self.root:
            return
        if self._timer_after_id is not None:
            try:
                self.root.after_cancel(self._timer_after_id)
            except tk.TclError:
                pass
            self._timer_after_id = None

    def _on_timer_tick(self) -> None:
        """Incrementeaza cronometrul la fiecare secunda activa si reprograma tick-ul."""
        self._timer_after_id = None
        try:
            if self.session.tick_timer(1):
                self._sync_timer_display()
                self._schedule_timer_tick()
        except tk.TclError:
            pass

    def _sync_controls_state(self) -> None:
        """Sincronizeaza starea butoanelor cu starea jocului si sesiunea curenta."""
        is_playing = self.session.game_state == STATE_IN_PROGRESS

        # Lasam Undo disponibil in runda activa daca exista istoric; lipsa scorului e tratata la apasare
        if hasattr(self, "undo_btn"):
            can_undo = is_playing and bool(self.session.history)
            self.undo_btn.config(state=tk.NORMAL if can_undo else tk.DISABLED)

        if hasattr(self, "shuffle_btn"):
            self.shuffle_btn.config(
                state=tk.NORMAL if self.session.can_shuffle() else tk.DISABLED
            )

        # Lasam Hint disponibil in runda activa daca mai exista indicii; lipsa scorului e tratata la apasare
        if hasattr(self, "hint_btn"):
            can_hint = is_playing and self.session.hints_remaining > 0
            self.hint_btn.config(state=tk.NORMAL if can_hint else tk.DISABLED)

    def redraw(self) -> None:
        """Sterge si redeseneaza toate piesele de pe tabla in ordinea straturilor."""
        self._sync_controls_state()
        self._sync_score_display()
        self._sync_timer_display()
        self._sync_resources_display()
        self.canvas.delete("all")

        removable_set = set(self.board.get_removable_coords())

        # Ordonam de jos in sus si de la dreapta la stanga pentru suprapunerea corecta a straturilor
        ordered_coords = sorted(
            self.board.tiles_by_coord.keys(),
            key=lambda c: (c[0], c[1], -c[2]),
        )

        for coord in ordered_coords:
            tile = self.board.tiles_by_coord[coord]
            x1, y1, x2, y2 = self.coord_to_box(coord)

            is_selected = coord == self.selected_coord
            is_removable = coord in removable_set

            # Prioritate vizuala: selectie > indiciu > piesa libera > piesa blocata
            fill_color = "#fffdf7" if is_removable else "#d8d4c8"
            if is_selected:
                outline_color = "#e67e22"
                outline_width = 3
            elif coord in self.session.hinted_coords:
                outline_color = "#2980b9"
                outline_width = 3
                fill_color = "#eef7fc"
            elif is_removable:
                outline_color = "#1e8449"
                outline_width = 2
            else:
                outline_color = "#7f8c8d"
                outline_width = 1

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

            self.canvas.create_text(
                x1 + 12,
                y1 + 10,
                text=f"L{coord[0]}",
                font=("Segoe UI", 8),
                fill="#666666",
            )

            short_suit = self.SUIT_SHORT.get(tile.suit, tile.suit[:3].upper())
            suit_color = self.SUIT_COLORS.get(tile.suit, "#2c3e50")
            center_x = (x1 + x2) // 2

            self.canvas.create_text(
                center_x,
                y1 + 21,
                text=short_suit,
                font=("Segoe UI", 8, "bold"),
                fill=suit_color,
            )

            self._draw_tile_artwork(tile, x1, y1, x2, y2, suit_color)

    def undo_move(self) -> None:
        """Revine cu o mutare inapoi, daca exista istoric."""
        self.session.undo()
        self.selected_coord = None
        self.status_var.set(self.session.status_message)
        self.redraw()
        self.canvas.update_idletasks()

    def restart_game(self) -> None:
        """Reseteaza tabla la o configuratie noua de 144 de piese."""
        self.session.reset_board(Board.create_default())
        self._capture_initial_layer_bounds()
        self.selected_coord = None
        self.status_var.set(self.session.status_message)
        self.redraw()

        # Repornim cronometrul pentru noua runda dupa resetarea starii
        self._schedule_timer_tick()

        self.canvas.update_idletasks()

    def shuffle_tiles(self) -> None:
        """Amesteca piesele ramase pe coordonatele ocupate in prezent."""
        self.session.shuffle()
        self.selected_coord = None
        self.status_var.set(self.session.status_message)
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

    def show_hint(self) -> None:
        """Evidentiaza prima pereche libera compatibila gasita pe tabla."""
        self.session.request_hint()
        self.status_var.set(self.session.status_message)
        self.redraw()

    def apply_session(self, session: GameSession) -> None:
        """Inlocuieste sesiunea activa si sincronizeaza limitele straturilor si interfata."""
        self.session = session
        self.selected_coord = None
        self._capture_initial_layer_bounds()
        self.status_var.set(self.session.status_message)
        self.redraw()
        self._schedule_timer_tick()
        self.canvas.update_idletasks()

    def save_game(self) -> None:
        """Salveaza starea sesiunii curente pe disc in format JSON."""
        try:
            saved_path = save_game_session(self.session)
        except OSError as exc:
            self.status_var.set(f"Eroare la salvare: {exc}")
            return

        self.status_var.set(f"Partida a fost salvata in {saved_path}")

    def load_game(self) -> None:
        """Incarca o partida salvata si actualizeaza tabla si interfata."""
        try:
            loaded_session = load_game_session()
        except FileNotFoundError:
            self.status_var.set("Nu exista nicio partida salvata")
            return
        except (OSError, json.JSONDecodeError, KeyError, ValueError) as exc:
            self.status_var.set(f"Nu am putut incarca salvarea: {exc}")
            return

        self.apply_session(loaded_session)
        self.status_var.set(f"Partida incarcata - {self.session.status_message}")