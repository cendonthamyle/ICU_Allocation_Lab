from pathlib import Path
import unittest

from problog import get_evaluatable
from problog.program import PrologString

PROJECT_ROOT = Path(__file__).resolve().parents[1]

MODEL_FILES = [
    PROJECT_ROOT / "model" / "allocation.pl",
    PROJECT_ROOT / "model" / "policies.pl",
    PROJECT_ROOT / "model" / "evolucao_alocacao.pl",
    PROJECT_ROOT / "model" / "queries.pl",
]

SCENARIO_FILE = PROJECT_ROOT / "tests" / "reservation_scenario.pl"


def evaluate_policy(policy):
    """Evaluate the same scenario under one active policy."""

    files = [*MODEL_FILES, SCENARIO_FILE]

    for path in files:
        if not path.is_file():
            raise FileNotFoundError(f"Required file not found: {path}")

    directives = []

    for path in files:
        quoted_path = path.as_posix().replace("'", "''")
        directives.append(f":- consult('{quoted_path}').")

    program = "\n".join(
        [
            *directives,
            f"active_policy({policy}).",
        ]
    )

    results = get_evaluatable().create_from(
        PrologString(program)
    ).evaluate()

    return {
        str(query): float(probability)
        for query, probability in results.items()
    }


class TestReservation(unittest.TestCase):
    def check_policy(self, policy):
        results = evaluate_policy(policy)

        reserved = policy == "with_reservation"
        alice_admitted = 1.0 if reserved else 0.0
        bob_admitted = 0.0 if reserved else 1.0

        expected = {
            "config_evolucao_uti_invalida": 0.0,
            "bed_conflict": 0.0,
            "patient_conflict": 0.0,
            "transferred(bob,1,reservation)": alice_admitted,
            "transferred(alice,2,capacity)": bob_admitted,
        }

        for shift in (1, 2, 3):
            expected[f"occupies_icu(incumbent,icu1,{shift})"] = 1.0
            expected[f"occupies_icu(bob,icu2,{shift})"] = bob_admitted

            expected[
                f"compatible_high_priority_without_icu({shift})"
            ] = bob_admitted if shift == 2 else 0.0

            expected[
                f"icu_demand_exceeds_capacity({shift})"
            ] = bob_admitted if shift == 2 else 0.0

            expected[f"transfer_by_reason({shift},isolation)"] = 0.0

            expected[
                f"transfer_by_reason({shift},reservation)"
            ] = alice_admitted if shift == 1 else 0.0

            expected[
                f"transfer_by_reason({shift},capacity)"
            ] = bob_admitted if shift == 2 else 0.0

            expected[f"any_transfer({shift})"] = (
                alice_admitted if shift == 1
                else bob_admitted if shift == 2
                else 0.0
            )

        for shift in (2, 3):
            expected[f"occupies_icu(alice,icu2,{shift})"] = alice_admitted

        for query, probability in expected.items():
            with self.subTest(policy=policy, query=query):
                self.assertIn(query, results)
                self.assertAlmostEqual(
                    results[query],
                    probability,
                    places=10,
                )

        # Expected occupancy is the sum of bed occupation probabilities.
        for shift in (1, 2, 3):
            with self.subTest(policy=policy, occupancy_shift=shift):
                keys = [
                    f"icu_bed_occupied(icu1,{shift})",
                    f"icu_bed_occupied(icu2,{shift})",
                ]

                for key in keys:
                    self.assertIn(key, results)

                occupancy = sum(results[key] for key in keys)
                expected_occupancy = 1.0 if reserved and shift == 1 else 2.0

                self.assertAlmostEqual(
                    occupancy,
                    expected_occupancy,
                    places=10,
                )

    def test_without_reservation(self):
        self.check_policy("no_reservation")

    def test_with_reservation(self):
        self.check_policy("with_reservation")


if __name__ == "__main__":
    unittest.main()