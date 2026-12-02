"""Remove specific opening lines from a polyglot book.

The book is a flat set of (position, move, weight) rows with no notion of a line, so the
lines to drop are given as UCI move sequences. Every position reachable along such a
sequence is removed, together with everything below it: once the bot leaves the book there,
it has to think for itself instead of following an opening it cannot handle.
"""
from __future__ import annotations
import argparse
import struct
import sys

import chess
import chess.polyglot


def read_book(path: str) -> dict[int, list[tuple[chess.Move, int]]]:
    """Return the book as position key -> [(move, weight)]."""
    book: dict[int, list[tuple[chess.Move, int]]] = {}
    with chess.polyglot.open_reader(path) as reader:
        for entry in reader:
            book.setdefault(entry.key, []).append((entry.move, entry.weight))
    return book


def write_book(path: str, book: dict[int, list[tuple[chess.Move, int]]]) -> int:
    """Write the book back, sorted, and return the number of rows."""
    rows = []
    for key, moves in book.items():
        for move, weight in moves:
            rows.append((key, move, weight))
    rows.sort(key=lambda r: (r[0], r[1].uci()))
    with open(path, "wb") as f:
        for key, move, weight in rows:
            packed = (move.from_square << 6) | move.to_square
            f.write(struct.pack(">QHHI", key, packed, weight, 0))
    return len(rows)


def positions_of(line: str) -> list[int]:
    """Return the position keys along a UCI move sequence, excluding the final one."""
    board = chess.Board()
    keys = [chess.polyglot.zobrist_hash(board)]
    for uci in line.split():
        board.push_uci(uci)
        keys.append(chess.polyglot.zobrist_hash(board))
    return keys[:-1]


def descendants(book: dict[int, list[tuple[chess.Move, int]]], roots: set[int]) -> set[int]:
    """Return every position reachable from `roots` through book moves."""
    seen: set[int] = set()
    stack = list(roots)
    while stack:
        key = stack.pop()
        if key in seen or key not in book:
            continue
        seen.add(key)
        board = position_by_key.get(key)
        if board is None:
            continue
        for move, _ in book[key]:
            child = board.copy(stack=False)
            try:
                child.push(move)
            except ValueError:
                continue
            stack.append(chess.polyglot.zobrist_hash(child))
    return seen


def rebuild_positions(book: dict[int, list[tuple[chess.Move, int]]]) -> dict[int, chess.Board]:
    """Reconstruct every position in the book by walking it from the start position."""
    found: dict[int, chess.Board] = {}
    start = chess.Board()
    stack = [start]
    while stack:
        board = stack.pop()
        key = chess.polyglot.zobrist_hash(board)
        if key in found or key not in book:
            continue
        found[key] = board
        for move, _ in book[key]:
            child = board.copy(stack=False)
            try:
                child.push(move)
            except ValueError:
                continue
            stack.append(child)
    return found


position_by_key: dict[int, chess.Board] = {}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--book", required=True)
    ap.add_argument("--remove", action="append", required=True,
                    help="UCI moves of the line to drop, e.g. 'e2e4 c7c5 g1f3 d7d6 d2d4 c5d4'")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    book = read_book(args.book)
    position_by_key = rebuild_positions(book)
    print(f"book: {sum(len(v) for v in book.values())} rows, {len(book)} positions")

    roots: set[int] = set()
    for line in args.remove:
        keys = positions_of(line)
        if keys[-1] not in position_by_key:
            print(f"  line not in the book: {line}")
            continue
        roots.add(keys[-1])
        print(f"  dropping from: {line}")

    doomed = descendants(book, roots)
    print(f"removing {len(doomed)} positions")

    kept = {k: v for k, v in book.items() if k not in doomed}
    total = write_book(args.out, kept)
    print(f"wrote {total} rows to {args.out}")
