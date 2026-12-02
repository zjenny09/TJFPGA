"""FF-only schema, read-only vector probes and independent result comparison."""
from __future__ import annotations

import csv
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from common import ROOT, sha256
import ff_spec

RESOURCE_FIELDS = ["logical_ff", "chain_stage", "logical_net", "clb_x", "clb_y", "fle", "half", "physical_path", "lut_path", "mode", "output_mux_path_id"]
MISMATCH_FIELDS = ["step", "phase", "signal", "chain_stage", "gpio", "actual", "expected", "reason"]


def read_csv(path: Path, fields: list[str]) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != fields:
            raise ValueError(f"Unexpected CSV header: {path}")
        rows = list(reader)
    if any(None in row or any(value is None for value in row.values()) for row in rows):
        raise ValueError(f"Malformed CSV rows: {path}")
    return rows


def validate_case(case_dir: Path, case_id: str, requirements: dict) -> tuple[dict, list[dict], list[dict]]:
    spec = ff_spec.case_spec(case_id)
    oracle = [{field: str(row[field]) for field in ff_spec.EXPECTED_FIELDS} for row in ff_spec.scenario(case_id)]
    case = json.loads((case_dir / "case.json").read_text(encoding="utf-8"))
    pins = {key: spec[key] for key in ("seed_gpio", "toggle_gpio", "clock_gpio", "output_gpio")}
    required_metadata = {
        "schema_version": 1, "case_id": case_id, "resource_type": "ff", "top_module": "ff_test",
        "physical_ff_count": ff_spec.FF_COUNT, "logical_ff_count": ff_spec.FF_COUNT,
        "chain_length": ff_spec.FF_COUNT, "chain_order": spec["chain_order"], "pins": pins,
        "prbs_seed": spec["prbs_seed"], "configuration_bits": 18784,
        "stimulus_rows": len(oracle), "coverage_requirements": requirements,
    }
    for field, value in required_metadata.items():
        if json.dumps(case.get(field), sort_keys=True) != json.dumps(value, sort_keys=True):
            raise ValueError(f"Invalid FF metadata {field}: {case.get(field)!r}")
    artifacts = case.get("artifacts", {})
    required = {"design.v", "design.blif", "design.bit", "expected.csv", "resource_map.csv", "tb.v", "pin_constraints.xml", "fix_pins.place"}
    actual_files = {path.relative_to(case_dir).as_posix() for path in case_dir.rglob("*") if path.is_file() and path.name != "case.json"}
    if not isinstance(artifacts, dict) or not required.issubset(artifacts) or set(artifacts) != actual_files:
        raise ValueError("FF artifact manifest must cover exactly all delivered case files")
    for name, digest in artifacts.items():
        path = case_dir / name
        try:
            path.resolve().relative_to(case_dir.resolve())
        except ValueError as error:
            raise ValueError(f"Artifact escaped case directory: {name}") from error
        if sha256(path) != digest:
            raise ValueError(f"Case artifact changed: {name}")
    frames = (case_dir / "design.bit").read_text(encoding="ascii").splitlines()
    if len(frames) != 18784 or any(re.fullmatch(r"[01]{22}", line) is None for line in frames) or len({line[:21] for line in frames}) != 18784:
        raise ValueError("FF design.bit must contain exactly 18784 unique binary 21-address + 1-data frames")
    expected = read_csv(case_dir / "expected.csv", ff_spec.EXPECTED_FIELDS)
    if expected != oracle:
        raise ValueError("FF expected.csv differs from the complete independent state-machine scenario")
    resources = read_csv(case_dir / "resource_map.csv", RESOURCE_FIELDS)
    if len(resources) != ff_spec.FF_COUNT or {int(row["chain_stage"]) for row in resources} != set(range(ff_spec.FF_COUNT)):
        raise ValueError("FF resource map must contain every chain stage exactly once")
    paths = set()
    for row in resources:
        stage = int(row["chain_stage"])
        if row["logical_ff"] != f"ff_{spec['chain_order'][stage]:03d}" or row["mode"] != "1" or row["output_mux_path_id"] != "0":
            raise ValueError("FF logical identity, physical mode or registered-output selection is invalid")
        for field in ("physical_path", "lut_path"):
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_$]*(?:\.[A-Za-z_][A-Za-z0-9_$]*)+", row[field]) is None:
                raise ValueError(f"Unsupported or unsafe FF {field}")
        if row["physical_path"] in paths:
            raise ValueError("Duplicate physical FF probe")
        paths.add(row["physical_path"])
    timing = case.get("timing_ns", {})
    for key in ("config_reset", "config_setup", "config_write", "config_hold", "settle"):
        if type(timing.get(key)) is not int or timing[key] <= 0:
            raise ValueError(f"FF timing {key} must be a positive integer number of ns")
    if "data_setup" in timing and (type(timing["data_setup"]) is not int or timing["data_setup"] <= 0):
        raise ValueError("FF timing data_setup must be a positive integer number of ns")
    template = (ROOT / "sim/ff_tb_template.v").read_text(encoding="utf-8")
    if (case_dir / "tb.v").read_text(encoding="utf-8") != ff_spec.render_tb(case_id, template):
        raise ValueError("FF tb.v is not the current unmodified GPIO testbench template")
    implementation = case.get("implementation", {})
    work = ROOT / "work" / "ff" / case_id / "implementation"
    if implementation.get("work_dir") != work.relative_to(ROOT).as_posix() or not implementation.get("hashes"):
        raise ValueError("Missing or incorrect FF implementation provenance")
    suffixes = set()
    for name, digest in implementation["hashes"].items():
        path = ROOT / name
        try:
            relative = path.resolve().relative_to(work.parent.resolve())
            if len(relative.parts) < 2 or relative.parts[0] not in ("synthesis", "implementation"):
                raise ValueError("Evidence must belong to synthesis or implementation")
        except ValueError as error:
            raise ValueError(f"Implementation artifact escaped its work directory: {name}") from error
        if sha256(path) != digest:
            raise ValueError(f"Implementation artifact changed: {name}")
        suffixes.add(path.suffix)
    names = {Path(name).name for name in implementation["hashes"]}
    if not {"architecture_bitstream.xml", "frame_map.xml"}.issubset(names) or not {".net", ".place", ".route"}.issubset(suffixes):
        raise ValueError("FF implementation must retain packed, placed, routed and bitstream/address evidence")
    return case, expected, resources


def expected_pins(case: dict, gpio_map: dict) -> dict:
    pins = case["pins"]
    return {"seed": gpio_map[pins["seed_gpio"]], "toggle": gpio_map[pins["toggle_gpio"]],
            "clk": gpio_map[pins["clock_gpio"]], "out:observed": gpio_map[pins["output_gpio"]]}


def validate_pin_constraints(case_dir: Path, case: dict) -> None:
    root = ET.parse(case_dir / "pin_constraints.xml").getroot()
    pins = case["pins"]
    expected = {"clk": "clk", **{name: f"gfpga_pad_GPIO_PAD[{pins[key]}]" for name, key in
                                              (("seed", "seed_gpio"), ("toggle", "toggle_gpio"), ("observed", "output_gpio"))}}
    actual = {}
    if root.tag != "pin_constraints" or root.attrib:
        raise ValueError("Invalid FF pin-constraint root")
    for child in root:
        if child.tag != "set_io" or set(child.attrib) != {"net", "pin"} or len(child) or child.get("net") in actual:
            raise ValueError("Malformed or duplicate FF pin constraint")
        actual[child.get("net")] = child.get("pin")
    if actual != expected:
        raise ValueError("FF pin constraints must use the dedicated global clk and the declared GPIOs")


def write_observer(resources: list[dict], path: Path) -> None:
    lines = ["// Read-only physical leaf ports, indexed by logical chain stage.",
             "wire [239:0] ff_q, ff_d, ff_clk, ff_set, ff_reset;"]
    for row in sorted(resources, key=lambda item: int(item["chain_stage"])):
        stage, probe = int(row["chain_stage"]), "dut." + row["physical_path"]
        for vector, port in (("q", "Q"), ("d", "D"), ("clk", "CK"), ("set", "SET"), ("reset", "RST")):
            lines.append(f"assign ff_{vector}[{stage}] = {probe}.{port};")
    lines += ["task record_ff_observations(input integer step);", "begin",
              '    $fdisplay(obs_fd, "%0d,%060h,%060h,%060h,%060h,%060h,%060h,%060h", step, pre_q, pre_d, ff_q, ff_d, ff_clk, ff_set, ff_reset);',
              "end", "endtask", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def compare_actual(expected: list[dict], result_dir: Path, row_count: int, output_gpio: int | None) -> dict:
    errors, mismatches = [], []
    indexed = {}
    for filename, fields, key in (("actual.csv", ff_spec.ACTUAL_FIELDS, "actual"), ("observed_ffs.csv", ff_spec.OBS_FIELDS, "observed")):
        indexed[key] = {}
        try:
            rows = read_csv(result_dir / filename, fields)
            if len(rows) != row_count:
                errors.append(f"Expected {row_count} {filename} rows, got {len(rows)}")
            for row in rows:
                step = int(row["step"])
                if step in indexed[key] or step not in range(row_count):
                    errors.append(f"Duplicate or invalid {filename} step: {step}")
                else:
                    indexed[key][step] = row
        except (OSError, ValueError, KeyError) as error:
            errors.append(f"{filename}: {error}")
    for step, oracle in enumerate(expected):
        row = indexed["actual"].get(step)
        observed = indexed["observed"].get(step)
        if row:
            for field in ("phase", "clk", "set", "reset", "seed", "toggle", "expected_hex", "mask_hex"):
                if row[field] != str(oracle[field]):
                    errors.append(f"Logged {field} disagrees with FF oracle at step {step}")
        row_mismatches = 0
        for signal, raw, golden, width in (
            ("observed", row["actual_hex"].lower() if row else "", str(oracle["expected_hex"]), 1),
            ("q", observed["q_hex"].lower() if observed else "", str(oracle["expected_state_hex"]), ff_spec.FF_COUNT),
        ):
            valid = re.fullmatch(r"[0-9a-fxz]{" + str((width + 3) // 4) + "}", raw) is not None
            if width == 1 and raw not in ("0", "1", "x", "z"):
                valid = False
            for bit in range(width):
                digit = raw[-1-bit//4] if valid else "?"
                actual_bit = str((int(digit, 16) >> (bit % 4)) & 1) if digit not in "xz?" else digit
                expected_bit = str((int(golden, 16) >> bit) & 1)
                if actual_bit != expected_bit:
                    row_mismatches += 1
                    mismatches.append({"step": step, "phase": oracle["phase"], "signal": signal,
                                       "chain_stage": bit if signal == "q" else "", "gpio": output_gpio if signal == "observed" else "",
                                       "actual": actual_bit, "expected": expected_bit,
                                       "reason": "missing_or_malformed" if not valid else "unknown_or_high_z" if digit in "xz" else "value_mismatch"})
        if row and row["match"] != str(int(row_mismatches == 0)):
            errors.append(f"Logged match flag disagrees with independent FF comparison at step {step}")
    with (result_dir / "mismatch.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=MISMATCH_FIELDS)
        writer.writeheader()
        writer.writerows(mismatches)
    return {"pass": not errors and not mismatches and len(expected) == row_count,
            "rows": len(indexed["actual"]), "state_rows": len(indexed["observed"]),
            "checks": (ff_spec.FF_COUNT + 1) * len(expected), "mismatch_bits": len(mismatches), "errors": errors}
