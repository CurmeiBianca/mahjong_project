"""Punctul de intrare pentru aplicatia Mahjong Solitaire."""

from __future__ import annotations

import tkinter as tk

from mahjong.board import Board
from mahjong.gui import MahjongGUI


def main() -> None:
    """Porneste fereastra grafica si initializeaza tabla de joc."""
    root = tk.Tk()
    board = Board.create_default()
    MahjongGUI(root=root, board=board)
    root.mainloop()


if __name__ == "__main__":
    main()