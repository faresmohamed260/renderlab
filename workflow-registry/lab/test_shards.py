"""The shared source is generated once per group; groups can be resumed independently."""
import unittest
from shards import split_cases


class ShardTests(unittest.TestCase):
    def test_shared_reference_stays_with_dependents(self):
        cases = [{"id": "source", "values": {}},
                 {"id": "edit-a", "values": {"image": "@case:source"}},
                 {"id": "edit-b", "values": {"image": "@case:source"}},
                 {"id": "independent", "values": {}}]
        groups = split_cases(cases, {"edit-a", "edit-b", "independent"}, 3)
        self.assertEqual(len(groups), 2)
        names = [[c["id"] for c in group] for group in groups]
        shared = next(group for group in names if "edit-a" in group)
        self.assertEqual(shared, ["source", "edit-a", "edit-b"])
        self.assertEqual(sum("source" in group for group in names), 1)
        self.assertEqual(sum("independent" in group for group in names), 1)

    def test_invalid_selection_rejected(self):
        with self.assertRaises(ValueError):
            split_cases([{"id": "a"}], {"missing"}, 2)


if __name__ == "__main__":
    unittest.main()

