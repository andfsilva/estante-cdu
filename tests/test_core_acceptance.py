"""Testes de aceitação do núcleo puro de ordenação CDU.

Cobre TODOS os conjuntos de aceitação especificados no projeto, além de:
- antissimetria estrita: compare(a, b) == -compare(b, a)
- transitividade sobre triplas
- equivalência matemática exata entre `compare_call_numbers` e `sort_key`
- destaques (spans) válidos dentro das strings originais
"""

from __future__ import annotations

import itertools
import random
import unittest

from estante_cdu.core import (
    compare_call_numbers,
    parse_call_number,
    sort_call_numbers,
    sort_with_comparator,
)


ACCEPTANCE_SEQUENCES = [
    # 1. Sequência 002 (sinais + / FIM : = (0) (1/9) "…" A/Z subdivisão)
    [
        "002+02",
        "002/005",
        "002",
        "002:63",
        "002=690",
        "002(05)",
        "002(81)",
        '002"19"',
        "002LIGHT",
        "002.6",
    ],
    # 2. Auxiliares comuns isolados + escada completa em 622 (BSI PD 1000:2003)
    [
        "=112.2",
        "(0.035.2)",
        "(430)",
        "(=1.410)",
        '"18"',
        "622+669",
        "622/669",
        "622",
        "622:669",
        "622=112.2",
        "622(0.035.2)",
        "622(430)",
        "622(=1.366)",
        '622"18"',
        "622*F",
        "622GOE",
        "622-057.2",
        "622-78",
        "622.03",
        "622'1",
        "622.3",
    ],
    # 3. Leitura decimal de números principais
    [
        "004",
        "1",
        "159.9",
        "16",
        "616.89",
        "62",
        "621.3",
        "7",
    ],
    # 4. Escada de sinais com exemplos reais da classe 37 (Educação)
    [
        "37",
        "37:321",
        "37::007",
        "37(091)",
        "37(81)",
        "37(816.4)",
        "37(=82)",
        "37MARX",
        "37-053.2",
        "37.01",
        "37.015.3",
        "378",
    ],
    # 5. Literatura em língua portuguesa (notação histórica BU/UFSC 869.0 vs 869.1)
    [
        "869.0",
        "869.0(81)",
        "869.0(81)-1",
        "869.0(81)-31",
        "869.0(81)-34",
        "869.0(81).09",
        "869.0-31",
        "869.0.09",
        "869.1",
    ],
    # 6. Notação de autor decimal (Cutter/PHA) e marca da obra
    [
        "82-93 A474",
        "82-93 A474f",
        "82-93 A48",
        "82-93 A5a",
        "82-93 B12",
    ],
    # 7. Edição numérica, volume e exemplar
    [
        "34 S586d",
        "34 S586d 2.ed. v.1",
        "34 S586d 2.ed. v.2",
        "34 S586d 2.ed. v.2 ex.2",
        "34 S586d 10.ed.",
    ],
    # 8. Literatura em língua inglesa: lugar < hífen < ponto-zero
    [
        "820(73)-34",
        "820-34",
        "820.09",
    ],
]


class TestCoreAcceptance(unittest.TestCase):
    def test_all_acceptance_sequences_sort_key_and_comparator(self) -> None:
        rng = random.Random(42)
        for seq_idx, expected in enumerate(ACCEPTANCE_SEQUENCES, start=1):
            shuffled = list(expected)
            rng.shuffle(shuffled)

            got_key = [p.raw for p in sort_call_numbers(shuffled)]
            got_cmp = [p.raw for p in sort_with_comparator(shuffled)]

            self.assertEqual(
                got_key, expected,
                f"Falha via sort_key na sequência #{seq_idx}",
            )
            self.assertEqual(
                got_cmp, expected,
                f"Falha via comparator na sequência #{seq_idx}",
            )

    def test_brackets_subgrouping_in_ladder(self) -> None:
        expected = [
            "622",
            "622:669",
            "622::669",
            "622[669]",
            "622=112.2",
            "622(05)",
        ]
        shuffled = list(reversed(expected))
        self.assertEqual([p.raw for p in sort_call_numbers(shuffled)], expected)
        self.assertEqual([p.raw for p in sort_with_comparator(shuffled)], expected)

    def test_collections_separate_shelves(self) -> None:
        items = [
            "025.3 B582b /R",
            "869.0(81)-31 A848m",
            "025.3 B582b",
            "004 S586a CE",
        ]
        ordered = [p.raw for p in sort_call_numbers(items)]
        # Acervo Geral inteiro vem antes de CE, que vem antes de /R
        self.assertEqual(
            ordered,
            [
                "025.3 B582b",
                "869.0(81)-31 A848m",
                "004 S586a CE",
                "025.3 B582b /R",
            ],
        )

    def test_editions_vidas_secas_numeric_order(self) -> None:
        editions = [
            "869.0(81)-31 R175v 130.ed.",
            "869.0(81)-31 R175v 84. ed.",
            "869.0(81)-31 R175v 106.ed.",
            "869.0(81)-31 R175v",
            "869.0(81)-31 R175v 89.ed.",
            "869.0(81)-31 R175v 107.ed.",
            "869.0(81)-31 R175v 110.ed.",
            "869.0(81)-31 R175v 113.ed.",
        ]
        ordered = [p.edition for p in sort_call_numbers(editions)]
        self.assertEqual(ordered, [1, 84, 89, 106, 107, 110, 113, 130])

    def test_ties_same_work(self) -> None:
        res = compare_call_numbers("869.0(81)-31 A848m", "869.0(81)-31 A848m")
        self.assertEqual(res.order, 0)
        self.assertEqual(res.rule, "empate")

        # Sem indicação = 1ª ed.
        res_ed1 = compare_call_numbers("869.0(81)-31 R175v", "869.0(81)-31 R175v 1.ed.")
        self.assertEqual(res_ed1.order, 0)

    def test_antisymmetry_transitivity_and_sort_key_equivalence(self) -> None:
        # União de todos os casos de aceitação + coleções + colchetes + tomos
        pool = list(dict.fromkeys(
            list(itertools.chain.from_iterable(ACCEPTANCE_SEQUENCES))
            + [
                "025.3 B582b /R",
                "025.3 B582b",
                "622[669]",
                "34 S586d 2.ed. t.1 v.2",
                "34 S586d 2.ed. t.2 v.1",
                "37.011.31FREIRE",
                "92FREIRE",
                "92 CHIVERS D163t",
                "869.0(81) 2 G633h",
            ]
        ))
        parsed = [parse_call_number(x) for x in pool]

        for a in parsed:
            # Reflexividade
            self.assertEqual(compare_call_numbers(a, a).order, 0)
            for b in parsed:
                r_ab = compare_call_numbers(a, b)
                r_ba = compare_call_numbers(b, a)
                # Antissimetria
                self.assertEqual(
                    r_ab.order, -r_ba.order,
                    f"Antissimetria violada: {a.raw} vs {b.raw}",
                )
                # Equivalência exata com sort_key
                key_cmp = -1 if a.sort_key < b.sort_key else (1 if a.sort_key > b.sort_key else 0)
                self.assertEqual(
                    r_ab.order, key_cmp,
                    f"Divergência comparator vs sort_key: {a.raw} ({a.sort_key}) vs {b.raw} ({b.sort_key})",
                )
                # Spans válidos dentro dos limites da string
                self.assertTrue(0 <= r_ab.highlight_a[0] <= r_ab.highlight_a[1] <= len(a.raw))
                self.assertTrue(0 <= r_ab.highlight_b[0] <= r_ab.highlight_b[1] <= len(b.raw))

        # Checar transitividade em uma amostra densa de triplas
        ordered = sort_call_numbers(parsed)
        for i in range(len(ordered)):
            for j in range(i + 1, len(ordered)):
                self.assertLessEqual(compare_call_numbers(ordered[i], ordered[j]).order, 0)

    def test_comparison_explanations_and_highlights(self) -> None:
        # Lugar (1/9) antes de hífen (-)
        r1 = compare_call_numbers("37(81)", "37-053.2")
        self.assertEqual(r1.order, -1)
        self.assertEqual(r1.rule, "sinais")
        self.assertIn("lugar", r1.short_reason)
        self.assertIn("hífen", r1.short_reason)
        self.assertEqual("37(81)"[r1.highlight_a[0]:r1.highlight_a[1]], "(81)")
        self.assertEqual("37-053.2"[r1.highlight_b[0]:r1.highlight_b[1]], "-053.2")

        # Decimal 616.89 < 62 -> destaca '1' vs '2'
        r2 = compare_call_numbers("616.89", "62")
        self.assertEqual(r2.order, -1)
        self.assertEqual(r2.rule, "decimal")
        self.assertEqual("616.89"[r2.highlight_a[0]:r2.highlight_a[1]], "1")
        self.assertEqual("62"[r2.highlight_b[0]:r2.highlight_b[1]], "2")

        # Autor decimal A474 < A48 -> destaca '7' vs '8'
        r3 = compare_call_numbers("82-93 A474", "82-93 A48")
        self.assertEqual(r3.order, -1)
        self.assertEqual(r3.rule, "autor")
        self.assertEqual("82-93 A474"[r3.highlight_a[0]:r3.highlight_a[1]], "7")
        self.assertEqual("82-93 A48"[r3.highlight_b[0]:r3.highlight_b[1]], "8")

        # Marca da obra vazia < 'f'
        r4 = compare_call_numbers("82-93 A474", "82-93 A474f")
        self.assertEqual(r4.order, -1)
        self.assertEqual(r4.rule, "obra")
        self.assertEqual("82-93 A474f"[r4.highlight_b[0]:r4.highlight_b[1]], "f")

        # Edição implícita 1ª < 2ª
        r5 = compare_call_numbers("34 S586d", "34 S586d 2.ed.")
        self.assertEqual(r5.order, -1)
        self.assertEqual(r5.rule, "edicao")


if __name__ == "__main__":
    unittest.main()
