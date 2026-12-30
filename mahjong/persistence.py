"""Sistem de salvare si incarcare a partidei (JSON) pentru Mahjong Solitaire."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from mahjong.board import Board, Coord
from mahjong.game_session import GameSession, STATE_IN_PROGRESS
from mahjong.models import Tile

# Calea implicita pentru fisierul de salvare rapida a partidei
DEFAULT_SAVE_PATH = Path("data") / "savegame.json"


def _serialize_board_map(tiles_by_coord: dict[Coord, Tile]) -> list[dict[str, Any]]:
    """Converteste dictionarul de coordonate si piese intr-o lista serializabila JSON."""
    serialized: list[dict[str, Any]] = []
    for (layer, row, col), tile in tiles_by_coord.items():
        serialized.append(
            {
                "coord": [layer, row, col],
                "tile_id": tile.tile_id,
                "suit": tile.suit,
                "value": tile.value,
                "match_key": tile.match_key,
            }
        )
    return serialized

def _infer_match_key(suit: str, value: str) -> str:
    """Deduce cheia de potrivire cand o salvare mai veche nu contine explicit match_key."""
    if suit in ("flower", "season"):
        return suit
    return f"{suit}:{value}"

def _deserialize_board_map(items: list[dict[str, Any]]) -> dict[Coord, Tile]:
    """Reconstruieste dictionarul de coordonate si piese din datele JSON."""
    tiles_by_coord: dict[Coord, Tile] = {}
    for idx, entry in enumerate(items):
        layer, row, col = entry["coord"]
        coord: Coord = (int(layer), int(row), int(col))
        suit = str(entry["suit"])
        value = str(entry["value"])
        tile_id = int(entry["tile_id"]) if entry.get("tile_id") is not None else idx
        match_key = str(entry.get("match_key") or _infer_match_key(suit, value))
        tiles_by_coord[coord] = Tile(
            tile_id=tile_id,
            suit=suit,
            value=value,
            match_key=match_key,
        )
    return tiles_by_coord

def save_game_session(
    session: GameSession,
    file_path: Path | str = DEFAULT_SAVE_PATH,
) -> Path:
    """Salveaza starea curenta a unei partide intr-un fisier JSON."""
    target_path = Path(file_path)
    # Cream automat folderul parinte (ex. data/) daca nu exista inca
    target_path.parent.mkdir(parents=True, exist_ok=True)

    payload: dict[str, Any] = {
        "version": 1,
        "board": _serialize_board_map(session.board.tiles_by_coord),
        "history": [
            _serialize_board_map(snapshot) for snapshot in session.history
        ],
        "max_shuffles": session.max_shuffles,
        "shuffles_remaining": session.shuffles_remaining,
        "max_hints": session.max_hints,
        "hints_remaining": session.hints_remaining,
        "score": session.score,
        "elapsed_seconds": session.elapsed_seconds,
        "game_state": session.game_state,
        "status_message": session.status_message,
    }

    with target_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)

    return target_path

def load_game_session(
    file_path: Path | str = DEFAULT_SAVE_PATH,
) -> GameSession:
    """Incarca o partida salvata din JSON si returneaza un obiect GameSession."""
    target_path = Path(file_path)
    with target_path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)

    board = Board(_deserialize_board_map(payload["board"]))
    session = GameSession(
        board=board,
        max_shuffles=int(
            payload.get("max_shuffles", GameSession.DEFAULT_MAX_SHUFFLES)
        ),
        max_hints=int(payload.get("max_hints", GameSession.DEFAULT_MAX_HINTS)),
    )

    # Restauram starea completa a rundei si istoricul de Undo
    session.shuffles_remaining = int(
        payload.get("shuffles_remaining", session.max_shuffles)
    )
    session.hints_remaining = int(
        payload.get("hints_remaining", session.max_hints)
    )
    session.score = int(payload.get("score", 0))
    session.elapsed_seconds = int(payload.get("elapsed_seconds", 0))
    session.game_state = str(payload.get("game_state", STATE_IN_PROGRESS))
    session.status_message = str(
        payload.get("status_message", "Partida incarcata")
    )
    session.history = [
        _deserialize_board_map(snapshot)
        for snapshot in payload.get("history", [])
    ]
    session.hinted_coords.clear()

    return session