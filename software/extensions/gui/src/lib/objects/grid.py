"""
Grid placement shared by everything that lays out children on a grid (pages, widget groups).

Cells are 1-based. A placement is any mapping with the keys 'row', 'column', 'width' and 'height' – the
`parent_config` of a placed widget has exactly this shape.
"""
from __future__ import annotations

from typing import Iterable, Mapping


def _occupancy(rows: int, columns: int, placements: Iterable[Mapping]) -> list[list[bool]]:
    occupied = [[False] * columns for _ in range(rows)]
    for placement in placements:
        for r in range(placement['row'] - 1, placement['row'] - 1 + placement['height']):
            for c in range(placement['column'] - 1, placement['column'] - 1 + placement['width']):
                if 0 <= r < rows and 0 <= c < columns:
                    occupied[r][c] = True
    return occupied


def _fits(occupied: list[list[bool]], rows: int, columns: int, row: int, column: int, width: int,
          height: int) -> bool:
    if row < 1 or column < 1 or row + height - 1 > rows or column + width - 1 > columns:
        return False
    for r in range(row - 1, row - 1 + height):
        for c in range(column - 1, column - 1 + width):
            if occupied[r][c]:
                return False
    return True


def check_space(rows: int, columns: int, placements: Iterable[Mapping], row: int, column: int, width: int,
                height: int, name: str = 'grid') -> None:
    """Raise a ValueError if the rectangle is outside the grid or overlaps an existing placement."""
    if row < 1 or column < 1 or row + height - 1 > rows or column + width - 1 > columns:
        raise ValueError(f"Object does not fit within {name} bounds")
    if not _fits(_occupancy(rows, columns, placements), rows, columns, row, column, width, height):
        raise ValueError("Grid cells already occupied")


def find_space(rows: int, columns: int, placements: Iterable[Mapping], row: int | None, column: int | None,
               width: int, height: int) -> tuple[int, int]:
    """
    Find the first free position for a rectangle of the given size.
    If one coordinate is given, only the other one is searched.
    """
    occupied = _occupancy(rows, columns, placements)

    if row is None and column is None:
        candidates = ((r, c) for r in range(1, rows - height + 2) for c in range(1, columns - width + 2))
    elif column is None:
        candidates = ((row, c) for c in range(1, columns - width + 2))
    elif row is None:
        candidates = ((r, column) for r in range(1, rows - height + 2))
    else:
        candidates = ((row, column),)

    for r, c in candidates:
        if _fits(occupied, rows, columns, r, c, width, height):
            return r, c
    raise ValueError("No available space to place object")
