"""Testes da conferência de estante (LNDS) e agrupamento do carrinho."""

from __future__ import annotations

import unittest

from estante_cdu.core import audit_shelf, group_cart_by_section


class TestShelfLNDS(unittest.TestCase):
    def test_already_ordered_with_ties(self) -> None:
        shelf = [
            "869.0(81)-31 A848d",
            "869.0(81)-31 A848m",
            "869.0(81)-31 A848m",  # empate permitido (não decrescente)
            "869.0(81)-31 R175v",
        ]
        res = audit_shelf(shelf)
        self.assertTrue(res.is_ordered)
        self.assertEqual(res.moved_indices, ())
        self.assertEqual(len(res.kept_indices), 4)

    def test_single_misplaced_book_minimum_move(self) -> None:
        # Apenas "621.3" está deslocado no início; LNDS tem tamanho 4 -> mover só 1 livro!
        shelf = [
            "621.3",
            "004",
            "159.9",
            "62",
            "7",
        ]
        res = audit_shelf(shelf)
        self.assertFalse(res.is_ordered)
        self.assertEqual(res.moved_indices, (0,))
        self.assertEqual(len(res.moves), 1)

        mv = res.moves[0]
        self.assertEqual(mv.item.raw, "621.3")
        self.assertEqual(mv.left_neighbor.raw, "62")
        self.assertEqual(mv.right_neighbor.raw, "7")
        self.assertIsNotNone(mv.reason_after_left)
        self.assertIsNotNone(mv.reason_before_right)
        self.assertEqual(mv.reason_after_left.order, -1)
        self.assertEqual(mv.reason_before_right.order, -1)

    def test_two_misplaced_books_exact_minimum(self) -> None:
        # 002, 004, [7], 16, 62, [1], 621.3 -> LNDS = [002, 004, 16, 62, 621.3] (len 5)
        # Mínimo de movimentações = 2 (índices 2 e 5)
        shelf = ["002", "004", "7", "16", "62", "1", "621.3"]
        res = audit_shelf(shelf)
        self.assertEqual(len(res.moves), 2)
        moved_raws = {m.item.raw for m in res.moves}
        self.assertEqual(moved_raws, {"7", "1"})

        by_raw = {m.item.raw: m for m in res.moves}
        self.assertEqual(by_raw["1"].left_neighbor.raw, "004")
        self.assertEqual(by_raw["1"].right_neighbor.raw, "16")
        self.assertEqual(by_raw["7"].left_neighbor.raw, "621.3")
        self.assertIsNone(by_raw["7"].right_neighbor)

    def test_cart_grouped_by_section(self) -> None:
        cart = [
            "025.3 B582b /R",
            "62",
            "004",
            "030 A123d /R",
            "37(81) C123e CE",
        ]
        sections = group_cart_by_section(cart)
        self.assertEqual([s["collection"] for s in sections], ["", "CE", "R"])
        self.assertEqual([it["raw"] for it in sections[0]["items"]], ["004", "62"])
        self.assertEqual([it["raw"] for it in sections[2]["items"]], ["025.3 B582b /R", "030 A123d /R"])


if __name__ == "__main__":
    unittest.main()
