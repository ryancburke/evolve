import unittest

from evolve.fixtures import HAND, development, negatives
from evolve.histogram import MAX_BYTES, counter, oracle, repeated_count, verdict


class HistogramTests(unittest.TestCase):
    def test_literal_answers(self):
        for name, data, sparse in HAND:
            expected = [sparse.get(i, 0) for i in range(256)]
            for method in (oracle, counter, repeated_count):
                with self.subTest(case=name, method=method.__name__):
                    self.assertEqual(method(data), expected)
                    self.assertEqual(verdict(data, method(data)), "pass")

    def test_singletons(self):
        for i in range(256):
            self.assertEqual(oracle(bytes([i])), [0] * i + [1] + [0] * (255 - i))

    def test_invalid_inputs(self):
        for method in (oracle, counter, repeated_count):
            for bad in (None, "x", bytearray(), memoryview(b"")):
                with self.assertRaises(TypeError):
                    method(bad)
            with self.assertRaises(ValueError):
                method(bytes(MAX_BYTES + 1))

    def test_maximum_and_fresh_results(self):
        for method in (oracle, counter, repeated_count):
            data = bytes(MAX_BYTES)
            result = method(data)
            self.assertEqual(result, [MAX_BYTES] + [0] * 255)
            result[0] = 0
            self.assertEqual(method(b"\0")[0], 1)

    def test_negative_diagnoses(self):
        for reason, output in negatives():
            self.assertEqual(verdict(b"\0", output), reason)

    def test_exact_types(self):
        class Count(int):
            pass

        good = oracle(b"\0")
        self.assertEqual(verdict(b"\0", tuple(good)), "type")
        for value in (1.0, Count(1), True):
            self.assertEqual(verdict(b"\0", [value] + good[1:]), "element")
        self.assertEqual(verdict(b"\0", good + [0]), "length")
        self.assertEqual(verdict(b"\0", [2] + good[1:]), "range")

    def test_additivity(self):
        left, right = b"\0\xffabc", bytes(range(256))
        for method in (oracle, counter, repeated_count):
            summed = [a + b for a, b in zip(method(left), method(right))]
            self.assertEqual(method(left + right), summed)

    def test_corpus(self):
        cases = dict(development(7))
        self.assertEqual(len(cases), 32)
        self.assertEqual(cases, dict(development(7)))
        self.assertNotEqual(cases["uniform-257"], dict(development(8))["uniform-257"])
        for name, data in cases.items():
            if "-" in name:
                self.assertEqual(len(data), int(name.split("-")[1]))
