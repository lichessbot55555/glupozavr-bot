"""Tests for the pruned opening book."""
import chess
import chess.polyglot


def najdorf_position() -> chess.Board:
    """The position after 1.e4 c5 2.Nf3 d6 3.d4 cxd4 4.Nxd4 Nf6 5.Nc3 a6 6.Bg5."""
    board = chess.Board()
    for uci in "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 a7a6 c1g5".split():
        board.push_uci(uci)
    return board


def test_najdorf_line_is_removed_from_the_book() -> None:
    """The bot must think for itself in the line that lost the 3+0 games."""
    reader = chess.polyglot.open_reader("engines/gm2001.bin")
    found = list(reader.find_all(najdorf_position()))
    reader.close()
    assert not found, "the Najdorf line is still in the book"


def test_book_still_covers_the_main_openings() -> None:
    """Pruning must not have emptied the book."""
    reader = chess.polyglot.open_reader("engines/gm2001.bin")
    root = [(e.move.uci(), e.weight) for e in reader.find_all(chess.Board())]
    rows = sum(1 for _ in reader)
    reader.close()
    assert rows > 25000, f"book shrank too much: {rows} rows"
    assert root, "book has no root moves"
    assert any(move == "e2e4" for move, _ in root)