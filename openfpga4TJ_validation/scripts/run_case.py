"""Compile and exercise the unchanged frozen fabric through its external pins."""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from common import ROOT, load_manifest, run_logged, sha256, tool_path, verify_baseline, write_json
import coverage_lut3
import coverage_lut4
import coverage_ff
import ff_run_support
import ff_spec
import coverage_ram
import ram_run_support
import ram_spec

FAMILIES = {"lut4": coverage_lut4, "lut3": coverage_lut3, "ff": coverage_ff, "ram": coverage_ram}
CASE_IDS = tuple(case_id for module in FAMILIES.values() for case_id in module.CASE_IDS)
EXPECTED_FIELDS = ["step", "input_hex", "expected_hex", "mask_hex"]
RESOURCE_FIELDS = ["logical_lut", "output_bit", "output_gpio", "clb_x", "clb_y", "fle", "physical_path", "truth_bits", "mode"]
ACTUAL_FIELDS = ["step", "input_hex", "actual_hex", "expected_hex", "mask_hex", "match"]
LIMITS = ["No transition, coupling, or ATPG fault coverage claim.", "Digital simulation delay settings are not chip speed measurements or timing signoff."]


def new_run_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")


def _relative(path: Path) -> str:
    return path.resolve().relative_to(ROOT.resolve()).as_posix()


def _csv(path: Path, fields: list[str]) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != fields:
            raise ValueError(f"Unexpected CSV header: {path}")
        rows = list(reader)
    if any(None in row or any(value is None for value in row.values()) for row in rows):
        raise ValueError(f"Malformed CSV rows: {path}")
    return rows


def _family(case_id: str) -> str:
    for name, module in FAMILIES.items():
        if case_id in module.CASE_IDS:
            return name
    raise ValueError(f"Unknown resource case: {case_id}")


def _clb_groups() -> dict[str, list[list[int]]]:
    text = (ROOT / "baseline/SRC/fpga_top.v").read_text(encoding="utf-8")
    coordinates = sorted({(int(x), int(y)) for x, y in re.findall(r"\bgrid_clb\s+grid_clb_(\d+)__(\d+)_\s*\(", text)})
    if len(coordinates) != 30:
        raise ValueError("Frozen top must contain exactly thirty CLB instances")
    groups = {name: [[x, y] for x, y in coordinates if (x + y) % 2 == parity] for name, parity in (("A", 0), ("B", 1))}
    if any(len(group) != 15 for group in groups.values()):
        raise ValueError("Frozen CLB parity groups must each contain fifteen tiles")
    return groups


def _validate_case(case_dir: Path, case_id: str) -> tuple[dict, list[dict], list[dict]]:
    family = _family(case_id)
    module = FAMILIES[family]
    if family == "ff":
        return ff_run_support.validate_case(case_dir, case_id, module.REQUIREMENTS)
    if family == "ram":
        return ram_run_support.validate_case(case_dir, case_id, module.REQUIREMENTS)
    width = 3 if family == "lut3" else 4
    rows = 1 << width
    index = module.CASE_IDS.index(case_id)
    case = json.loads((case_dir / "case.json").read_text(encoding="utf-8"))
    metadata = {"schema_version": 1, "case_id": case_id, "resource_type": family, "top_module": f"{family}_test", "logical_lut_count": 120, "configuration_bits": 18784, "stimulus_rows": rows, "input_gpio": list(range(width)), "output_gpio": list(range(48, 168))}
    init = coverage_lut4.INITS[index] if family == "lut4" else coverage_lut3.PATTERNS[index % 4]
    metadata["init_hex"] = init
    if family == "lut3":
        group = "A" if index < 4 else "B"
        metadata.update({"physical_lut_count": 60, "group_id": group, "pattern_index": index % 4, "alternate_init_hex": module.PATTERNS[(index + 1) % 4], "group_clb_coordinates": _clb_groups()[group], "coverage_requirements": module.REQUIREMENTS})
    for field, value in metadata.items():
        if case.get(field) != value:
            raise ValueError(f"Invalid case metadata {field}: {case.get(field)!r}")
    if family == "lut3":
        halves = case.get("packed_half_by_output", [])
        inits = case.get("init_by_output", [])
        if len(halves) != 120 or any(type(half) is not int or half not in (0, 1) for half in halves):
            raise ValueError("LUT3 requires the actual packed half of every logical output")
        if halves.count(0) != 60 or halves.count(1) != 60:
            raise ValueError("LUT3 must use sixty complete pairs of packed halves")
        declared = [init if half == 0 else case["alternate_init_hex"] for half in halves]
        if inits != declared:
            raise ValueError("Per-output INITs do not match the declared packed-half functions")
    else:
        inits = [init] * 120
    artifacts = case.get("artifacts", {})
    required = {"design.v", "design.blif", "design.bit", "expected.csv", "resource_map.csv", "tb.v", "pin_constraints.xml", "fix_pins.place"}
    if family == "lut3":
        required.add("fix_clusters.place")
    if not required.issubset(artifacts):
        raise ValueError(f"Missing artifact hashes: {sorted(required - set(artifacts))}")
    actual_files = {p.relative_to(case_dir).as_posix() for p in case_dir.rglob("*") if p.is_file() and p.name != "case.json"}
    if actual_files != set(artifacts):
        raise ValueError("Case artifact manifest does not cover exactly its delivered files")
    for name, digest in artifacts.items():
        path = case_dir / name
        try:
            path.resolve().relative_to(case_dir.resolve())
        except ValueError as error:
            raise ValueError(f"Artifact escaped case directory: {name}") from error
        if sha256(path) != digest:
            raise ValueError(f"Case artifact changed: {name}")
    frames = (case_dir / "design.bit").read_text(encoding="ascii").splitlines()
    if len(frames) != 18784 or any(re.fullmatch(r"[01]{22}", line) is None for line in frames):
        raise ValueError("design.bit must contain exactly 18784 binary 21-address + 1-data frames")
    if len({line[:21] for line in frames}) != 18784:
        raise ValueError("design.bit contains duplicate frame addresses")
    expected = _csv(case_dir / "expected.csv", EXPECTED_FIELDS)
    if len(expected) != rows:
        raise ValueError(f"Oracle must contain exactly {rows} rows")
    for step, row in enumerate(expected):
        oracle = sum(((int(inits[bit], 16) >> step) & 1) << bit for bit in range(120))
        if int(row["step"]) != step or row["input_hex"].lower() != f"{step:x}" or row["expected_hex"].lower() != f"{oracle:030x}" or row["mask_hex"].lower() != "f" * 30:
            raise ValueError(f"Oracle row {step} differs from the independent INIT truth table")
    resources = _csv(case_dir / "resource_map.csv", RESOURCE_FIELDS + (["half"] if family == "lut3" else []))
    if len(resources) != 120 or {int(row["output_bit"]) for row in resources} != set(range(120)):
        raise ValueError("Resource map must cover all 120 logical outputs exactly once")
    sites = {}
    coordinates = {(int(row["clb_x"]), int(row["clb_y"])) for row in resources}
    if len({row["logical_lut"] for row in resources}) != 120 or {row["logical_lut"] for row in resources} != {f"lut_{i:03d}" for i in range(120)}:
        raise ValueError("Resource map contains missing/duplicate logical LUTs")
    required_coordinates = {tuple(pair) for group in _clb_groups().values() for pair in group}
    if family == "lut3":
        required_coordinates = {tuple(pair) for pair in case["group_clb_coordinates"]}
    if coordinates != required_coordinates:
        raise ValueError("Resource map does not occupy exactly the requested frozen CLBs")
    for row in resources:
        bit = int(row["output_bit"])
        if row["logical_lut"] != f"lut_{bit:03d}" or int(row["output_gpio"]) != 48 + bit or row["mode"] != str(int(family == "lut3")) or not re.fullmatch(r"[01]{16}", row["truth_bits"]):
            raise ValueError("Invalid logical/GPIO/truth bits/mode in resource map")
        if int(row["fle"]) not in range(4):
            raise ValueError("Invalid FLE index")
        sites.setdefault(row["physical_path"], []).append(row)
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_$]*(?:\.[A-Za-z_][A-Za-z0-9_$]*)+", row["physical_path"]):
            raise ValueError("Unsupported or unsafe physical hierarchy path")
        x, y, fle = int(row["clb_x"]), int(row["clb_y"]), int(row["fle"])
        if not row["physical_path"].startswith(f"grid_clb_{x}__{y}_.") or f".logical_tile_clb_mode_default__fle_{fle}." not in row["physical_path"] or not row["physical_path"].endswith(".frac_lut4_0_"):
            raise ValueError("Physical hierarchy does not match the declared CLB/FLE")
    if len(sites) != (60 if family == "lut3" else 120):
        raise ValueError("Wrong physical LUT count")
    locations = set()
    for physical, channels in sites.items():
        location = (int(channels[0]["clb_x"]), int(channels[0]["clb_y"]), int(channels[0]["fle"]))
        if location in locations or any((int(row["clb_x"]), int(row["clb_y"]), int(row["fle"])) != location for row in channels):
            raise ValueError("Physical path and CLB/FLE location are not one-to-one")
        locations.add(location)
        if family == "lut3":
            if len(channels) != 2 or {row["half"] for row in channels} != {"0", "1"} or len({row["truth_bits"] for row in channels}) != 1:
                raise ValueError("Each LUT3 FLE must map both distinct halves with identical full SRAM")
            bits = [int(row["output_bit"]) for row in channels]
            if {halves[bit] for bit in bits} != {0, 1} or len({inits[bit] for bit in bits}) != 2:
                raise ValueError("Both LUT3 halves must implement independent declared functions")
        elif len(channels) != 1:
            raise ValueError("Duplicate physical LUT4")
    if locations != {(x, y, fle) for x, y in required_coordinates for fle in range(4)}:
        raise ValueError("Every requested CLB must cover all four complete FLEs")
    timing = case["timing_ns"]
    for key in ("config_reset", "config_setup", "config_write", "config_hold", "settle"):
        if type(timing.get(key)) is not int or timing[key] <= 0:
            raise ValueError(f"Timing setting {key} must be a positive integer number of simulation ns")
    expected_tb = (ROOT / f"sim/{family}_tb_template.v").read_text(encoding="utf-8").replace("@@CASE_ID@@", case_id)
    if (case_dir / "tb.v").read_text(encoding="utf-8") != expected_tb:
        raise ValueError("Case tb.v is not the current unmodified GPIO testbench template")
    return case, expected, resources


def _validate_gpio_source() -> dict[int, tuple[int, int, int]]:
    text = (ROOT / "baseline/SRC/fpga_top.v").read_text(encoding="utf-8")
    pattern = re.compile(r"grid_io_(top|right|bottom|left)\s+grid_io_\1_(\d+)__(\d+)_\s*\(\s*\.pReset\(pReset\),\s*\.gfpga_pad_GPIO_PAD\(gfpga_pad_GPIO_PAD\[(\d+):(\d+)\]\)")
    result = {}
    for side, x, y, start, end in pattern.findall(text):
        x, y, start, end = map(int, (x, y, start, end))
        if end - start != 7:
            raise ValueError("Frozen top has unexpected GPIO tile width")
        for subblock, gpio in enumerate(range(start, end + 1)):
            if gpio in result:
                raise ValueError("Duplicate frozen GPIO index")
            result[gpio] = (x, y, subblock)
    tiles = [(x, 7) for x in range(1, 7)] + [(7, y) for y in range(6, 0, -1)] + [(x, 0) for x in range(6, 0, -1)] + [(0, y) for y in range(1, 7)]
    authoritative = {tile * 8 + sub: (x, y, sub) for tile, (x, y) in enumerate(tiles) for sub in range(8)}
    if result != authoritative:
        raise ValueError("Frozen top GPIO slices disagree with this suite's declared mapping")
    return result


def _write_observer(resources: list[dict], path: Path, family: str) -> None:
    if family == "ff":
        ff_run_support.write_observer(resources, path)
        return
    if family == "ram":
        ram_run_support.write_observer(resources, path)
        return
    lines = ["// Read-only probes generated from this case's physical resource map.", "task record_lut_observations(input integer step);", "begin"]
    for row in sorted(resources, key=lambda item: int(item["output_bit"])):
        physical = row["physical_path"]
        probe = "dut." + physical
        if family == "lut3":
            half = row["half"]
            lines.append(f'    $fdisplay(obs_fd, "%0d,{physical},{half},%b,%b,%b,%b", step, {probe}.in[0:2], {probe}.sram[0:15], {probe}.mode, {probe}.lut3_out[{half}]);')
        else:
            lines.append(f'    $fdisplay(obs_fd, "%0d,{physical},%b,%b,%b,%b", step, {probe}.in[0:3], {probe}.sram[0:15], {probe}.mode, {probe}.lut4_out);')
    lines += ["end", "endtask", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def _write_compiler_profile(simulation_dir: Path) -> Path:
    """Retain unused signals instead of invoking 10.3's quadratic nodangle pass."""
    support = load_manifest()["iverilog_support"]
    installed = Path(support["base"])
    compiler_base = simulation_dir / "iverilog"
    compiler_base.mkdir(parents=True, exist_ok=True)
    for name in support["files"]:
        if name == "vvp.conf":
            continue
        target, source = compiler_base / name, installed / name
        if target.is_symlink():
            if target.resolve() != source.resolve():
                raise ValueError(f"Unexpected compiler component link: {target}")
        elif target.exists():
            raise ValueError(f"Unexpected compiler profile file: {target}")
        else:
            target.symlink_to(source)
    profile = compiler_base / "vvp.conf"
    if profile.is_symlink():
        raise ValueError("Compiler profile must not overwrite the installed configuration")
    profile.write_bytes((ROOT / "sim/iverilog_vvp.conf").read_bytes())
    return compiler_base


def _write_include_manifest(path: Path) -> list[Path]:
    source = ROOT / "baseline/SRC/fabric_netlists.v"
    text = source.read_text(encoding="utf-8")
    frozen = {entry["path"] for entry in load_manifest()["frozen_files"]}
    dependencies = []

    def replace(match: re.Match) -> str:
        name = match.group(1)
        if name.startswith("SRC/"):
            target = ROOT / "baseline" / name
        elif name.startswith("${OPENFPGA_PATH}/openfpga_flow/openfpga_cell_library/verilog/") and Path(name).name in {"dff.v", "latch.v", "gpio.v", "dpram128.v"}:
            target = ROOT / "baseline/models" / Path(name).name
        else:
            raise ValueError(f"Unrecognized frozen fabric include: {name}")
        if _relative(target) not in frozen or not target.is_file():
            raise ValueError(f"Fabric dependency is not present in frozen manifest: {target}")
        absolute = target.resolve().as_posix()
        if '"' in absolute or "\n" in absolute or "\\" in absolute:
            raise ValueError("Unsupported include path; run this script inside WSL")
        dependencies.append(target)
        return f'`include "{absolute}"'

    rewritten, count = re.subn(r'`include\s+"([^"\n]+)"', replace, text)
    if not count or not {"dff.v", "latch.v", "gpio.v", "dpram128.v", "fpga_top.v"}.issubset({p.name for p in dependencies}):
        raise ValueError("Frozen include manifest is incomplete, including real RAM dependencies")
    path.write_text(rewritten, encoding="utf-8")
    return dependencies


def _compare_actual(expected: list[dict], result_dir: Path, row_count: int) -> dict:
    errors, mismatches = [], []
    by_step = {}
    actual_path = result_dir / "actual.csv"
    if actual_path.is_file():
        try:
            actual = _csv(actual_path, ACTUAL_FIELDS)
            for row in actual:
                step = int(row["step"])
                if step in by_step or step not in range(row_count):
                    errors.append(f"Duplicate or invalid actual step: {step}")
                else:
                    by_step[step] = row
            if len(actual) != row_count:
                errors.append(f"Expected {row_count} actual rows, got {len(actual)}")
        except (ValueError, KeyError) as error:
            errors.append(str(error))
    else:
        errors.append("actual.csv was not produced")
    for step, oracle in enumerate(expected):
        row = by_step.get(step)
        raw = row["actual_hex"].lower() if row else ""
        valid_hex = re.fullmatch(r"[0-9a-fxz]{30}", raw) is not None
        if row:
            for field in ("input_hex", "expected_hex", "mask_hex"):
                if row[field].lower() != oracle[field].lower():
                    errors.append(f"Logged {field} disagrees with oracle at step {step}")
            if not valid_hex:
                errors.append(f"Malformed actual_hex at step {step}")
        row_mismatches = 0
        for bit in range(120):
            expected_bit = str((int(oracle["expected_hex"], 16) >> bit) & 1)
            digit = raw[-1-bit//4] if valid_hex else "?"
            actual_bit = str((int(digit, 16) >> (bit % 4)) & 1) if digit not in "xz?" else digit
            if actual_bit != expected_bit:
                row_mismatches += 1
                mismatches.append({"step": step, "input_hex": oracle["input_hex"], "output_bit": bit, "gpio": 48 + bit, "actual": actual_bit, "expected": expected_bit, "reason": "missing_or_malformed" if not valid_hex else "unknown_or_high_z" if digit in "xz" else "value_mismatch"})
        if row and row["match"] != str(int(row_mismatches == 0)):
            errors.append(f"Logged match flag disagrees with independent comparison at step {step}")
    with (result_dir / "mismatch.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["step", "input_hex", "output_bit", "gpio", "actual", "expected", "reason"])
        writer.writeheader()
        writer.writerows(mismatches)
    return {"pass": not errors and not mismatches and len(by_step) == row_count and len(expected) == row_count, "rows": len(by_step), "checks": 120 * len(expected), "mismatch_bits": len(mismatches), "errors": errors}


def run_case(case_id: str, *, timeout: float = 300.0, wave: bool = False, run_id: str | None = None) -> dict:
    family = _family(case_id)
    module = FAMILIES[family]
    row_count = len(ram_spec.scenario(case_id)) if family == "ram" else len(ff_spec.scenario(case_id)) if family == "ff" else 8 if family == "lut3" else 16
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("Timeout must be finite and positive")
    run_id = run_id or new_run_id()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", run_id):
        raise ValueError("Unsafe run ID")
    case_dir = ROOT / "vectors" / family / case_id
    result_dir = ROOT / "results" / family / case_id / run_id
    result_dir.mkdir(parents=True, exist_ok=False)
    simulation_dir = ROOT / "work" / family / case_id / "simulation"
    simulation_dir.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    result = {"schema_version": 1, "case_id": case_id, "run_id": run_id, "status": "fail", "pass": False, "result_dir": _relative(result_dir), "timeout_seconds": timeout, "wave": wave, "commands": [], "errors": [], "hashes": {}, "limits": LIMITS, "exit_code": None}
    result["resource_type"] = family
    result["limits"] = module.LIMITS
    expected = []
    case = {}
    try:
        verify_baseline()
        case, expected, resources = _validate_case(case_dir, case_id)
        gpio_map = _validate_gpio_source()
        # Validate VPR constraints against the actual top, not legacy GUI maps.
        pins = {}
        for line in (case_dir / "fix_pins.place").read_text(encoding="utf-8").splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            fields = line.split()
            if len(fields) != 4 or fields[0] in pins:
                raise ValueError("Malformed or duplicate fixed-pin placement")
            pins[fields[0]] = tuple(map(int, fields[1:]))
        if family == "ff":
            expected_pins = ff_run_support.expected_pins(case, gpio_map)
            ff_run_support.validate_pin_constraints(case_dir, case)
        elif family == "ram":
            expected_pins = ram_run_support.expected_pins(case, gpio_map)
            ram_run_support.validate_pin_constraints(case_dir, case)
        else:
            expected_pins = {f"a[{i}]": gpio_map[i] for i in range(3 if family == "lut3" else 4)}
            expected_pins.update({f"out:y[{i}]": gpio_map[48+i] for i in range(120)})
        if pins != expected_pins:
            raise ValueError("Fixed-pin placement does not match the authoritative frozen GPIO map")
        if family == "ram":
            ram_run_support.validate_clusters(case_dir, resources, expected_pins)
        if family == "lut3":
            fixed = {}
            for line in (case_dir / "fix_clusters.place").read_text(encoding="utf-8").splitlines():
                if not line.strip() or line.lstrip().startswith("#"):
                    continue
                fields = line.split()
                if len(fields) != 4 or fields[0] in fixed:
                    raise ValueError("Malformed or duplicate fixed-cluster placement")
                fixed[fields[0]] = tuple(map(int, fields[1:]))
            if any(fixed.get(name) != position for name, position in expected_pins.items()):
                raise ValueError("Combined placement changed or omitted fixed GPIO pins")
            clusters = {name: position for name, position in fixed.items() if name not in expected_pins}
            if len(clusters) != 15 or len(set(clusters.values())) != 15 or set(clusters.values()) != {(x, y, 0) for x, y in case["group_clb_coordinates"]}:
                raise ValueError("Combined placement must fix exactly fifteen distinct clusters to the requested group")
            implementation = case["implementation"]
            expected_work = f"work/{family}/{case_id}/implementation"
            if implementation.get("work_dir") != expected_work or not implementation.get("hashes"):
                raise ValueError("Missing or incorrect LUT3 implementation provenance")
            for name, digest in implementation["hashes"].items():
                path = ROOT / name
                try:
                    path.resolve().relative_to((ROOT / expected_work).resolve())
                except ValueError as error:
                    raise ValueError(f"Implementation artifact escaped its work directory: {name}") from error
                if sha256(path) != digest:
                    raise ValueError(f"Implementation artifact changed: {name}")
        observer = simulation_dir / "observe.vh"
        include_manifest = simulation_dir / "fabric_netlists_external.v"
        _write_observer(resources, observer, family)
        dependencies = _write_include_manifest(include_manifest)
        compiler_base = _write_compiler_profile(simulation_dir)
        executable = result_dir / "simulation.vvp"
        compile_command = [tool_path("iverilog"), "-B", str(compiler_base), "-g2012", "-s", "tb", "-I", str(simulation_dir), "-o", str(executable), str(include_manifest), str(ROOT / "sim/fpga_config_driver.v"), str(case_dir / "tb.v")]
        timing = case["timing_ns"]
        simulation_command = [tool_path("vvp"), str(executable), f"+CASE_DIR={case_dir}", f"+RESULT_DIR={result_dir}"]
        simulation_command += [f"+{key.upper()}_NS={timing[key]}" for key in ("config_reset", "config_setup", "config_write", "config_hold", "settle")]
        if family in ("ff", "ram"):
            simulation_command += [f"+STIMULUS_ROWS={row_count}", f"+DATA_SETUP_NS={timing.get('data_setup', 10)}"]
        if family == "ram":
            counts = ram_spec.comparison_counts(expected)
            simulation_command += [f"+GPIO_CHECKS={counts['gpio']}", f"+MEMORY_CHECKS={counts['memory']}"]
        if wave:
            simulation_command.append("+WAVE")
        inputs = [ROOT / "manifest.json", case_dir / "case.json", ROOT / "sim/fpga_config_driver.v", ROOT / f"sim/{family}_tb_template.v", Path(__file__), ROOT / "scripts/common.py", ROOT / "scripts/fabric_support.py", ROOT / "scripts/coverage_lut4.py", ROOT / "scripts/coverage_lut3.py", observer, include_manifest] + dependencies + [case_dir / name for name in case["artifacts"]]
        if family == "ff":
            inputs += [ROOT / "scripts/ff_spec.py", ROOT / "scripts/ff_run_support.py", ROOT / "scripts/coverage_ff.py", ROOT / "scripts/generate_ff.py", ROOT / "sim/ff_primitive_sim.v", ROOT / "sim/lut_primitive_sim.v", ROOT / "scripts/run_suite.py"]
        if family == "ram":
            inputs += [ROOT / f"scripts/{name}.py" for name in ("ram_spec", "ram_run_support", "coverage_ram", "generate_ram", "coverage_ff", "ff_run_support", "run_suite")]
            inputs += [ROOT / "sim/ram_primitive_sim.v"]
        if family in ("lut3", "ff", "ram"):
            inputs += [ROOT / name for name in case["implementation"]["hashes"]]
        inputs += [ROOT / "sim/iverilog_vvp.conf", compiler_base / "vvp.conf"]
        result["hashes"] = {_relative(path): sha256(path) for path in inputs}
        result["artifact_hashes"] = case["artifacts"]
        for phase, command in (("compile", compile_command), ("simulation", simulation_command)):
            log_path = result_dir / f"{phase}.log"
            command_result = {"phase": phase, "argv": command, "cwd": _relative(simulation_dir), "log": _relative(log_path), "returncode": None}
            result["commands"].append(command_result)
            phase_started = time.monotonic()
            try:
                command_result.update(run_logged(command, simulation_dir, log_path, timeout=timeout))
            except Exception:
                if log_path.exists():
                    log_text = log_path.read_text(encoding="utf-8", errors="replace")
                    codes = re.findall(r"^returncode: (-?\d+)$", log_text, re.MULTILINE)
                    if codes:
                        command_result["returncode"] = int(codes[-1])
                    command_result["timed_out"] = "TIMEOUT after" in log_text
                raise
            finally:
                command_result["elapsed_seconds"] = time.monotonic() - phase_started
                result["exit_code"] = command_result["returncode"]
        simulation_log = (result_dir / "simulation.log").read_text(encoding="utf-8", errors="replace")
        checks_per_row = 241 if family == "ff" else 120
        marker = f"{family.upper()}_PASS rows={row_count} checks={checks_per_row * row_count}"
        if family == "ram":
            counts = ram_spec.comparison_counts(expected)
            marker = f"RAM_PASS rows={row_count} checks={counts['total']} gpio_checks={counts['gpio']} memory_checks={counts['memory']}"
        if len(re.findall(r"^" + re.escape(marker) + r"\s*$", simulation_log, re.MULTILINE)) != 1:
            raise ValueError(f"Simulation did not emit exactly one complete {marker} marker")
        if len(re.findall(r"^FPGA_CONFIG_DONE rows=18784\s*$", simulation_log, re.MULTILINE)) != 1:
            raise ValueError("Simulation did not report exactly one complete external frame loading")
    except Exception as error:
        result["errors"].append(f"{type(error).__name__}: {error}")
    finally:
        try:
            if family == "ff":
                result["actual_comparisons"] = ff_run_support.compare_actual(expected, result_dir, row_count, case.get("pins", {}).get("output_gpio"))
            elif family == "ram":
                result["actual_comparisons"] = ram_run_support.compare_actual(expected, result_dir, row_count, case.get("pins", {}).get("data_out"))
            else:
                result["actual_comparisons"] = _compare_actual(expected, result_dir, row_count)
        except Exception as error:
            result["errors"].append(f"Actual comparison failed: {error}")
        try:
            result["coverage"] = module.case_coverage(case_dir, result_dir)
            write_json(result_dir / "coverage.json", result["coverage"])
        except Exception as error:
            result["coverage"] = {"pass": False, "errors": [str(error)]}
            write_json(result_dir / "coverage.json", result["coverage"])
        try:
            verify_baseline()
            for name, digest in result["hashes"].items():
                if sha256(ROOT / name) != digest:
                    raise ValueError(f"Run input changed while tools were executing: {name}")
            result["integrity_pass"] = True
        except Exception as error:
            result["integrity_pass"] = False
            result["errors"].append(f"Post-run integrity: {error}")
        result["pass"] = not result["errors"] and result.get("actual_comparisons", {}).get("pass", False) and result["coverage"].get("pass", False) and result["integrity_pass"]
        result["status"] = "pass" if result["pass"] else "fail"
        result["elapsed_seconds"] = time.monotonic() - started
        result["output_hashes"] = {path.name: sha256(path) for path in result_dir.iterdir() if path.is_file() and path.name != "result.json"}
        write_json(result_dir / "result.json", result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", required=True, choices=CASE_IDS)
    parser.add_argument("--timeout", type=float, default=300.0, help="Finite timeout in seconds for each tool")
    parser.add_argument("--wave", action="store_true", help="Write optional wave.vcd (potentially large)")
    parser.add_argument("--run-id")
    args = parser.parse_args()
    try:
        result = run_case(args.case, timeout=args.timeout, wave=args.wave, run_id=args.run_id)
    except Exception as error:
        parser.exit(1, f"run_case: {error}\n")
    print(json.dumps({key: result[key] for key in ("case_id", "status", "result_dir", "elapsed_seconds", "actual_comparisons", "errors")}, indent=2))
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
