import argparse
import csv
import tempfile
from pathlib import Path

from problog import get_evaluatable
from problog.errors import ProbLogError

from executar_integracao import Integracao

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "model"
SCENARIOS = ROOT / "scenarios"
PARAMETERS = ROOT / "data" / "processed" / "parametros.csv"
DEFAULT_OUTPUT = ROOT / "results" / "scenario_indicators.csv"

POLICIES = ("no_reservation", "with_reservation")
SCENARIO_NAMES = ("reference", "pressure", "isolation")
SHIFTS = (1, 2, 3)
REASONS = ("capacity", "reservation", "isolation")
ICU_BEDS = ("icu1", "icu2")

FIELDS = (
    "scenario",
    "policy",
    "shift",
    "icu_demand_exceeds_capacity",
    "high_priority_without_icu",
    "any_transfer",
    "transfer_capacity",
    "transfer_reservation",
    "transfer_isolation",
    "expected_icu_occupancy",
    "config_valid",
)


def read_parameters(path):
    facts = []
    requests = {}
    stays = {}

    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            event = row["evento"]
            group = row["grupo"]
            probability = float(row["probabilidade"])

            if not 0 <= probability <= 1:
                raise ValueError(
                    "Invalid probability for %s/%s: %s" % (event, group, probability)
                )

            if event == "solicitacao_uti_24h":
                if group in ("alta", "padrao"):
                    if group in requests:
                        raise ValueError("Duplicate ICU request estimate for %s" % group)
                    requests[group] = probability
                    facts.append("prob_solicitacao_uti(%s, %s)." % (group, probability))
            elif event == "permanencia_uti" and group == "total":
                start = int(row["horas_inicio"])
                end = int(row["horas_fim"])
                if end != start + 8:
                    raise ValueError("ICU stay interval is not eight hours: %s" % row)
                if start in stays:
                    raise ValueError("Duplicate ICU stay estimate for %s hours" % start)
                stays[start] = probability
                facts.append(
                    "prob_permanencia_uti(%s, %s, %s)." % (start, end, probability)
                )

    if set(requests) != {"alta", "padrao"}:
        raise ValueError("The CSV must contain request estimates for alta and padrao.")
    if not stays:
        raise ValueError("The CSV must contain ICU stay estimates.")
    return "\n".join(facts) + "\n"


def check_queries(path):
    text = path.read_text(encoding="utf-8")
    if "findall(Bed, icu_bed(Bed)" in text:
        raise SystemExit(
            "Update model/queries.pl: icu_demand_exceeds_capacity/1 still uses "
            "findall/3. Replace its body with the three-distinct-patient rule "
            "shown in the project instructions."
        )


def probability(result, name, *args):
    signature = "%s/%d" % (name, len(args))
    for atom, value in result.items():
        if atom.signature != signature:
            continue
        if all(str(actual) == str(expected) for actual, expected in zip(atom.args, args)):
            return float(value)
    return 0.0


def evaluate(scenario, policy, parameter_file):
    program = Integracao(
        MODELS / "allocation.pl",
        [
            MODELS / "policies.pl",
            MODELS / "queries.pl",
            parameter_file,
            SCENARIOS / (scenario + ".pl"),
        ],
        policy,
    )
    try:
        return get_evaluatable().create_from(program).evaluate()
    except ProbLogError as error:
        raise SystemExit("ProbLog failed in %s/%s: %s" % (scenario, policy, error))


def rows_for(result, scenario, policy):
    valid = probability(result, "config_evolucao_uti_invalida") == 0.0
    for shift in SHIFTS:
        occupancy = sum(
            probability(result, "icu_bed_occupied", bed, shift) for bed in ICU_BEDS
        )
        yield {
            "scenario": scenario,
            "policy": policy,
            "shift": shift,
            "icu_demand_exceeds_capacity": probability(
                result, "icu_demand_exceeds_capacity", shift
            ),
            "high_priority_without_icu": probability(
                result, "compatible_high_priority_without_icu", shift
            ),
            "any_transfer": probability(result, "any_transfer", shift),
            "transfer_capacity": probability(
                result, "transfer_by_reason", shift, "capacity"
            ),
            "transfer_reservation": probability(
                result, "transfer_by_reason", shift, "reservation"
            ),
            "transfer_isolation": probability(
                result, "transfer_by_reason", shift, "isolation"
            ),
            "expected_icu_occupancy": occupancy,
            "config_valid": int(valid),
        }


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    field: ("%.6f" % row[field]) if isinstance(row[field], float) else row[field]
                    for field in FIELDS
                }
            )


def print_summary(rows):
    print(
        "%-10s %-16s %5s %12s %12s %14s"
        % ("scenario", "policy", "shift", "high_no_icu", "any_transfer", "icu_occupancy")
    )
    for row in rows:
        print(
            "%-10s %-16s %5d %12.6f %12.6f %14.6f"
            % (
                row["scenario"],
                row["policy"],
                row["shift"],
                row["high_priority_without_icu"],
                row["any_transfer"],
                row["expected_icu_occupancy"],
            )
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--parametros",
        type=Path,
        default=PARAMETERS,
        help="Aggregated estimates CSV (default: data/processed/parametros.csv).",
    )
    parser.add_argument(
        "--saida",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output CSV (default: results/scenario_indicators.csv).",
    )
    args = parser.parse_args()

    check_queries(MODELS / "queries.pl")
    try:
        facts = read_parameters(args.parametros)
    except (OSError, ValueError) as error:
        parser.exit(1, "Error reading parameters: %s\n" % error)

    rows = []
    with tempfile.TemporaryDirectory(prefix="icu_scenarios_") as directory:
        parameter_file = Path(directory) / "parametros_uti.pl"
        parameter_file.write_text(facts, encoding="utf-8")

        for scenario in SCENARIO_NAMES:
            for policy in POLICIES:
                result = evaluate(scenario, policy, parameter_file)
                rows.extend(rows_for(result, scenario, policy))

    write_csv(args.saida, rows)
    print_summary(rows)
    print("\nCSV written to %s (%d rows)." % (args.saida, len(rows)))

    invalid = sorted({row["scenario"] for row in rows if not row["config_valid"]})
    if invalid:
        parser.exit(
            1,
            "Invalid evolution configuration in: %s. "
            "Inspect config_evolucao_uti_invalida before using the results.\n"
            % ", ".join(invalid),
        )


if __name__ == "__main__":
    main()
