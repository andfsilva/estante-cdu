"""Testes do parser de entrada (todos os formatos aceitos) e notações malformadas."""

from __future__ import annotations

import unittest

from estante_cdu.core import compare_call_numbers, parse_call_number


class TestParserAndMalformed(unittest.TestCase):
    def test_standard_full_call_number(self) -> None:
        p = parse_call_number("869.0(81)-31 R175v 84.ed. v.1 ex.2")
        self.assertEqual(p.cdu_raw, "869.0(81)-31")
        self.assertIsNotNone(p.author)
        self.assertEqual(p.author.letter, "R")
        self.assertEqual(p.author.digits, "175")
        self.assertEqual(p.author.work, "v")
        self.assertEqual(p.edition, 84)
        self.assertEqual(p.volume, 1)
        self.assertEqual(p.exemplar, 2)
        self.assertFalse(p.has_warnings)

    def test_marc_dollar_format(self) -> None:
        p = parse_call_number("869.0(81)-31$bR175v$c84.ed.")
        self.assertEqual(p.cdu_raw, "869.0(81)-31")
        self.assertIsNotNone(p.author)
        self.assertEqual(p.author.raw, "R175v")
        self.assertEqual(p.edition, 84)
        # Equivalente ao formato com espaços!
        p2 = parse_call_number("869.0(81)-31 R175v 84.ed.")
        self.assertEqual(compare_call_numbers(p, p2).order, 0)
        self.assertEqual(p.sort_key, p2.sort_key)

    def test_collection_slash_r(self) -> None:
        p = parse_call_number("025.3 B582b /R")
        self.assertEqual(p.collection, "R")
        self.assertEqual(p.cdu_raw, "025.3")
        self.assertIsNotNone(p.author)
        self.assertEqual(p.author.raw, "B582b")
        self.assertFalse(p.has_warnings)

    def test_api_space_inside_cdu(self) -> None:
        p = parse_call_number("869.0(81) 2 G633h")
        self.assertEqual(p.cdu_raw, "869.0(81) 2")
        self.assertIsNotNone(p.author)
        self.assertEqual(p.author.raw, "G633h")
        self.assertEqual(p.author.letter, "G")
        self.assertEqual(p.author.digits, "633")
        self.assertEqual(p.author.work, "h")

    def test_old_udc_notations(self) -> None:
        p1 = parse_call_number("37.011.31FREIRE")
        self.assertEqual(p1.cdu_raw, "37.011.31FREIRE")
        self.assertIsNone(p1.author)
        self.assertFalse(p1.has_warnings)

        p2 = parse_call_number("92FREIRE")
        self.assertEqual(p2.cdu_raw, "92FREIRE")
        self.assertFalse(p2.has_warnings)

        p3 = parse_call_number("92D'OUTRE-TOMBE")
        self.assertEqual(len(p3.tokens), 3)  # '9', '2', ALPHA("D'OUTRE-TOMBE")

    def test_edition_variants(self) -> None:
        for text, expected_ed in [
            ("517.1 S849c 6.ed.", 6),
            ("869.0(81)-31 R175v 84. ed.", 84),
            ("34 S586d 2.ed.rev.a.", 2),
            ("34 S586d 3ed.r.a.", 3),
        ]:
            p = parse_call_number(text)
            self.assertEqual(p.edition, expected_ed, f"Falha em {text}")

    def test_malformed_notations_marked_with_warnings_not_hidden(self) -> None:
        # Casos reais da BU/UFSC mencionados na especificação
        p1 = parse_call_number("869.0((81)-821 B238i")
        self.assertTrue(p1.has_warnings)
        self.assertTrue(any("Parêntese" in w for w in p1.warnings))
        self.assertTrue(len(p1.sort_key) > 0)

        p2 = parse_call_number('981"1889/ B446h')
        self.assertTrue(p2.has_warnings)
        self.assertTrue(any("Aspas" in w for w in p2.warnings))

        p3 = parse_call_number('352(816.402.04)""1967" S439r')
        self.assertTrue(p3.has_warnings)

        p4 = parse_call_number("869.0(0)81)-2 A553s")
        self.assertTrue(p4.has_warnings)

        # Ainda podem ser comparados com segurança entre si sem lançar exceções
        r = compare_call_numbers(p1, p2)
        self.assertIn(r.order, (-1, 0, 1))


if __name__ == "__main__":
    unittest.main()
