"""Coverage derived from settled physical LUT observations and checked GPIO rows."""
from __future__ import annotations
import csv
import json
import re
from pathlib import Path

from common import sha256

CASE_IDS = tuple(f"lut4_{i:03d}" for i in range(1, 9))
INITS = ("659A", "9A65", "A74C", "58B3", "3687", "C978", "0ED9", "F126")
LIMITS = ["No transition fault coverage", "No coupling fault coverage", "No ATPG fault coverage", "No timing signoff"]
REQUIREMENTS = {"cases": 8, "physical_sites": 120, "clb_tiles": 30,
                "truth_bits": 1920, "truth_bit_state_pairs": 3840,
                "input_combinations_per_site": 16, "mode": 0}


def _rows(path):
    with Path(path).open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _binary(value, width):
    return re.fullmatch(r"[01]{%d}" % width, value or "") is not None


def _inside(path, directory):
    try:
        path.resolve().relative_to(directory.resolve())
        return True
    except ValueError:
        return False


def case_coverage(case_dir: Path, result_dir: Path) -> dict:
    """Fail closed on missing/duplicate/unknown observations or incorrect GPIO data."""
    case_dir, result_dir = Path(case_dir), Path(result_dir)
    report = {"pass": False, "errors": [], "physical_sites": {}, "bit_states": [],
              "limits": LIMITS, "requirements": REQUIREMENTS}
    try:
        metadata = json.loads((case_dir / "case.json").read_text(encoding="utf-8"))
        case_id = metadata["case_id"]
        report["case_id"] = case_id
        _require(case_id in CASE_IDS, "Unexpected case id")
        _require(metadata["init_hex"].upper() == INITS[CASE_IDS.index(case_id)], "Wrong truth-table family member")
        for name, digest in metadata["artifacts"].items():
            _require(_inside(case_dir / name, case_dir), "Artifact outside case directory")
            _require(sha256(case_dir / name) == digest, f"Changed artifact: {name}")
        mapping = _rows(case_dir / "resource_map.csv")
        _require(len(mapping) == 120, "Resource map must have 120 rows")
        by_path = {row["physical_path"]: row for row in mapping}
        _require(len(by_path) == 120, "Duplicate physical site")
        _require({int(row["output_bit"]) for row in mapping} == set(range(120)), "Output mapping incomplete")
        _require({row["logical_lut"] for row in mapping} == {f"lut_{i:03d}" for i in range(120)}, "Logical mapping incomplete")
        _require(len({(row["clb_x"], row["clb_y"]) for row in mapping}) == 30, "Not all 30 CLBs mapped")
        for row in mapping:
            _require(int(row["output_gpio"]) == 48 + int(row["output_bit"]), "Incorrect GPIO binding")
            _require(_binary(row["truth_bits"], 16) and row["mode"] == "0", "Invalid mapped SRAM or mode")
        expected = _rows(case_dir / "expected.csv")
        actual = _rows(result_dir / "actual.csv")
        _require(len(expected) == len(actual) == 16, "Expected exactly 16 GPIO rows")
        actual_by_step = {}
        init = int(metadata["init_hex"], 16)
        mask = (1 << 120) - 1
        for step, (oracle, observed) in enumerate(zip(expected, actual)):
            value = mask if (init >> step) & 1 else 0
            for row in (oracle, observed):
                _require(int(row["step"]) == step and int(row["input_hex"], 16) == step, "Invalid GPIO step/input order")
                _require(re.fullmatch(r"[0-9a-fA-F]{30}", row["expected_hex"]) is not None, "Unknown oracle bits")
                _require(int(row["expected_hex"], 16) == value and int(row["mask_hex"], 16) == mask, "Oracle mismatch")
            _require(re.fullmatch(r"[0-9a-fA-F]{30}", observed["actual_hex"]) is not None, "Unknown GPIO output")
            _require(int(observed["actual_hex"], 16) == value and observed["match"].strip() == "1", "GPIO comparison failed")
            actual_by_step[step] = value
        observations = _rows(result_dir / "observed_luts.csv")
        _require(len(observations) == 1920, "Expected exactly 1920 physical observations")
        seen = set()
        physical = {path: {"truth_bits": None, "mode": None, "input_combinations": set(), "outputs": set()} for path in by_path}
        for row in observations:
            step, path = int(row["step"]), row["physical_path"]
            _require(step in actual_by_step and path in by_path, "Unexpected observation step/path")
            _require((step, path) not in seen, "Duplicate observation")
            seen.add((step, path))
            bits, inputs, mode, output = row["truth_bits"], row["input_bits"], row["mode"], row["lut_output"]
            _require(_binary(bits, 16) and _binary(inputs, 4) and _binary(output, 1), "Unknown physical LUT signal")
            _require(bits == by_path[path]["truth_bits"] and mode == by_path[path]["mode"] == "0", "Physical SRAM/mode differs from architecture bitstream")
            output_bit = int(by_path[path]["output_bit"])
            _require(int(output) == ((actual_by_step[step] >> output_bit) & 1), "Physical LUT output disagrees with passed GPIO comparison")
            site = physical[path]
            site["truth_bits"], site["mode"] = bits, mode
            site["input_combinations"].add(inputs)
            site["outputs"].add(output)
        all_inputs = {f"{i:04b}" for i in range(16)}
        for path, site in physical.items():
            _require(site["input_combinations"] == all_inputs, f"Incomplete input exercise at {path}")
            _require(site["outputs"] == {"0", "1"}, f"Output did not exercise both states at {path}")
            site["input_combinations"] = sorted(site["input_combinations"])
            site["outputs"] = sorted(site["outputs"])
        states = [[path, index, int(value)] for path, site in physical.items() for index, value in enumerate(site["truth_bits"])]
        report.update({"pass": True, "physical_sites": physical, "bit_states": states,
                       "physical_site_count": 120, "truth_bit_count": 1920,
                       "gpio_rows_passed": 16, "gpio_bit_comparisons_passed": 1920,
                       "observation_count": len(observations), "clb_tile_count": 30,
                       "observed_truth_zeros": sum(value == 0 for _, _, value in states),
                       "observed_truth_ones": sum(value == 1 for _, _, value in states)})
    except (OSError, ValueError, KeyError, TypeError) as error:
        report["errors"].append(str(error))
    return report


def suite_coverage(root: Path, case_results: dict[str, dict]) -> dict:
    """Re-read this run's evidence; never trust cached coverage or prior successes."""
    root = Path(root)
    errors, states, sites, combos = [], set(), set(), {}
    reports = {}
    if set(case_results) != set(CASE_IDS):
        errors.append("Suite requires exactly eight named case results")
    for case_id in CASE_IDS:
        result = case_results.get(case_id, {})
        if result.get("pass") is not True or result.get("status") != "pass":
            errors.append(f"{case_id}: run did not pass")
            continue
        try:
            result_dir = root / result["result_dir"]
            _require(_inside(result_dir, root / "results" / "lut4" / case_id), "Result path outside case run directory")
            report = case_coverage(root / "vectors" / "lut4" / case_id, result_dir)
            reports[case_id] = report
            _require(report["pass"], "; ".join(report["errors"]))
            current = set(report["physical_sites"])
            if sites and sites != current:
                errors.append(f"{case_id}: physical site set differs")
            sites.update(current)
            states.update(tuple(state) for state in report["bit_states"])
            for path, site in report["physical_sites"].items():
                combos.setdefault(path, set()).update(site["input_combinations"])
        except (OSError, ValueError, KeyError, TypeError) as error:
            errors.append(f"{case_id}: {error}")
    both = sum(all((path, bit, value) in states for value in (0, 1)) for path in sites for bit in range(16))
    if len(sites) != 120:
        errors.append("Physical site count is not 120")
    if both != 1920 or len(states) != 3840:
        errors.append("All 1920 physical SRAM bits must be observed as both 0 and 1")
    if any(len(combos.get(path, ())) != 16 for path in sites):
        errors.append("Missing physical input combinations")
    return {"pass": not errors, "errors": errors, "requirements": REQUIREMENTS,
            "passed_cases": sum(report["pass"] for report in reports.values()),
            "physical_site_count": len(sites), "truth_bits_observed_both_values": both,
            "truth_bit_state_pairs": len(states), "case_coverage": reports, "limits": LIMITS}
