"""Native RAM case validation, continuous physical probes and independent comparison."""
from __future__ import annotations

import csv
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from common import ROOT, sha256
from ff_run_support import read_csv
import ram_spec


def validate_case(case_dir: Path, case_id: str, requirements: dict) -> tuple[dict, list[dict], list[dict]]:
    spec = ram_spec.case_spec(case_id)
    rows = ram_spec.scenario(case_id)
    oracle = [{field: str(row[field]) for field in ram_spec.EXPECTED_FIELDS} for row in rows]
    case = json.loads((case_dir / "case.json").read_text(encoding="utf-8"))
    metadata = dict(schema_version=1, case_id=case_id, resource_type="ram", top_module="ram_test",
                    logical_ram_count=3, physical_ram_count=3, depth=16, data_width=8, memory_bits=384,
                    pins=spec["pins"], bank_coordinates=spec["bank_coordinates"], signature_xor=spec["signature_xor"],
                    configuration_bits=18784, stimulus_rows=len(rows), comparison_counts=ram_spec.comparison_counts(rows),
                    coverage_requirements=requirements)
    for field, value in metadata.items():
        if case.get(field) != value:
            raise ValueError(f"Invalid RAM metadata {field}: {case.get(field)!r}")
    required = set("design.v design.bit design.json design.blif synthesis.ys packing.openfpga implementation.openfpga fix_pins.place fix_clusters.place pin_constraints.xml tb.v expected.csv resource_map.csv architecture_bitstream.xml frame_map.xml".split())
    artifacts = case.get("artifacts", {})
    files = {p.relative_to(case_dir).as_posix() for p in case_dir.rglob("*") if p.is_file() and p.name != "case.json"}
    if not isinstance(artifacts, dict) or not required.issubset(artifacts) or set(artifacts) != files:
        raise ValueError("RAM artifact manifest must cover exactly all delivered case files")
    for name, digest in artifacts.items():
        path = case_dir / name
        path.resolve().relative_to(case_dir.resolve())
        if sha256(path) != digest:
            raise ValueError(f"Case artifact changed: {name}")
    frames = (case_dir / "design.bit").read_text(encoding="ascii").splitlines()
    if len(frames) != 18784 or any(re.fullmatch(r"[01]{22}", line) is None for line in frames) or len({line[:21] for line in frames}) != 18784:
        raise ValueError("RAM design.bit requires exactly 18784 unique binary configuration records")
    expected = read_csv(case_dir / "expected.csv", ram_spec.EXPECTED_FIELDS)
    if expected != oracle:
        raise ValueError("RAM expected.csv differs from independently regenerated scenario, including startup masks")
    resources = read_csv(case_dir / "resource_map.csv", ram_spec.RESOURCE_FIELDS)
    if len(resources) != 3 or {row["bank"] for row in resources} != {"0", "1", "2"}:
        raise ValueError("RAM resource map must cover exactly three logical banks")
    paths = set()
    for row in resources:
        bank = int(row["bank"])
        x, y = spec["bank_coordinates"][bank]
        physical = f"grid_memory_{x}__{y}_.logical_tile_memory_mode_memory__0.logical_tile_memory_mode_mem_16x8_dp__mem_16x8_dp_0.dpram_16x8_0_"
        wanted = {"logical_ram": f"ram_{bank}", "ram_x": str(x), "ram_y": str(y), "physical_path": physical,
                  "physical_address_bit_order": "3;2;1;0", "physical_data_bit_order": "7;6;5;4;3;2;1;0",
                  "output_gpio": ";".join(map(str, spec["pins"]["data_out"][bank*8:bank*8+8]))}
        if any(row[field] != value for field, value in wanted.items()) or not row["packed_cluster"] or physical in paths:
            raise ValueError("Invalid RAM physical bank binding or bit ordering")
        paths.add(physical)
    timing = dict(config_reset=100, config_setup=5, config_write=5, config_hold=5, settle=10, data_setup=10)
    if case.get("timing_ns") != timing:
        raise ValueError("RAM timing must match the frozen scenario contract")
    template = (ROOT / "sim/ram_tb_template.v").read_text(encoding="utf-8")
    if (case_dir / "tb.v").read_text(encoding="utf-8") != ram_spec.render_tb(case_id, template):
        raise ValueError("RAM tb.v differs from current unmodified template")
    implementation = case.get("implementation", {})
    work = ROOT / "work/ram" / case_id
    if any(implementation.get(key) != value for key, value in dict(work_dir=f"work/ram/{case_id}/implementation", device="6x6", route_chan_width=36, max_router_iterations=200).items()) or not implementation.get("hashes"):
        raise ValueError("Missing or incorrect RAM implementation provenance")
    for name, digest in implementation["hashes"].items():
        path = ROOT / name
        relative = path.resolve().relative_to(work.resolve())
        if len(relative.parts) < 2 or relative.parts[0] not in ("synthesis", "implementation"):
            raise ValueError(f"RAM evidence escaped allowed work directories: {name}")
        if sha256(path) != digest:
            raise ValueError(f"RAM implementation artifact changed: {name}")
    names = {Path(name).name for name in implementation["hashes"]}
    suffixes = {Path(name).suffix for name in implementation["hashes"]}
    if not {"architecture_bitstream.xml", "frame_map.xml", "design.json", "design.blif"}.issubset(names) or not {".net", ".place", ".route"}.issubset(suffixes):
        raise ValueError("RAM requires real synthesis, packing, placement, routing and frame evidence")
    return case, expected, resources


def expected_pins(case: dict, gpio_map: dict) -> dict:
    return {("out:" if output else "") + net: gpio_map[gpio]
            for net, gpio, output in ram_spec.pin_bindings(case["case_id"])}


def validate_pin_constraints(case_dir: Path, case: dict) -> None:
    root = ET.parse(case_dir / "pin_constraints.xml").getroot()
    expected = {net: "clk" if net == "clk" else f"gfpga_pad_GPIO_PAD[{gpio}]"
                for net, gpio, _ in ram_spec.pin_bindings(case["case_id"])}
    actual = {}
    if root.tag != "pin_constraints" or root.attrib:
        raise ValueError("Invalid RAM pin-constraint root")
    for child in root:
        if child.tag != "set_io" or set(child.attrib) != {"net", "pin"} or len(child) or child.get("net") in actual:
            raise ValueError("Malformed or duplicate RAM pin constraint")
        actual[child.get("net")] = child.get("pin")
    if actual != expected:
        raise ValueError("RAM constraints must use dedicated clk and exact declared GPIOs")


def validate_clusters(case_dir: Path, resources: list[dict], pins: dict) -> None:
    fixed = {}
    for line in (case_dir / "fix_clusters.place").read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        fields = line.split()
        if len(fields) != 4 or fields[0] in fixed:
            raise ValueError("Malformed or duplicate RAM combined placement")
        fixed[fields[0]] = tuple(map(int, fields[1:]))
    expected = dict(pins)
    for row in resources:
        name = row["packed_cluster"]
        if name in expected:
            raise ValueError("RAM packed cluster conflicts with another fixed block")
        expected[name] = (int(row["ram_x"]), int(row["ram_y"]), 0)
    if fixed != expected:
        raise ValueError("RAM combined placement must fix all GPIOs and exactly the three actual packed clusters")


def write_observer(resources: list[dict], path: Path) -> None:
    lines = ["// Continuous read-only raw primitive ports, ordered by logical bank.",
             "wire [383:0] ram_memory;", "wire [23:0] ram_output, ram_data_in;",
             "wire [11:0] ram_waddr, ram_raddr;", "wire [2:0] ram_wen, ram_ren, ram_clk;"]
    for row in sorted(resources, key=lambda row: int(row["bank"])):
        bank, probe = int(row["bank"]), "dut." + row["physical_path"]
        for bit, gpio in enumerate(row["output_gpio"].split(";")):
            lines.append(f"assign output_value[{bank*8+bit}] = gfpga_pad_GPIO_PAD[{int(gpio)}];")
        for address in range(16):
            lines.append(f"assign ram_memory[{bank*128+address*8} +: 8] = {probe}.ram[{address}];")
        for vector, port, width in (("output", "d_out", 8), ("data_in", "d_in", 8), ("waddr", "waddr", 4), ("raddr", "raddr", 4), ("wen", "wen", 1), ("ren", "ren", 1), ("clk", "clk", 1)):
            lines.append(f"assign ram_{vector}[{bank*width} +: {width}] = {probe}.{port};")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _bit(raw: str, bit: int, width: int) -> str:
    if re.fullmatch(r"[0-9a-fxz]{" + str(width // 4) + "}", raw) is None:
        return "?"
    digit = raw[-1-bit//4]
    return digit if digit in "xz" else str((int(digit, 16) >> (bit % 4)) & 1)


def compare_actual(expected: list[dict], result_dir: Path, row_count: int, output_gpio: list[int] | None = None) -> dict:
    errors, mismatches, indexed = [], [], {}
    for filename, fields, key in (("actual.csv", ram_spec.ACTUAL_FIELDS, "actual"), ("observed_rams.csv", ram_spec.OBS_FIELDS, "observed")):
        indexed[key] = {}
        try:
            rows = read_csv(result_dir / filename, fields)
            if len(rows) != row_count:
                errors.append(f"Expected {row_count} {filename} rows, got {len(rows)}")
            for row in rows:
                step = int(row["step"])
                if step not in range(row_count) or step in indexed[key]:
                    errors.append(f"Duplicate or invalid {filename} step: {step}")
                else:
                    indexed[key][step] = row
        except (OSError, ValueError, KeyError) as error:
            errors.append(f"{filename}: {error}")
    gpio_checks = memory_checks = 0
    for step, oracle in enumerate(expected):
        row, observed = indexed["actual"].get(step), indexed["observed"].get(step)
        if row:
            for field in ("phase", "clk", "waddr_hex", "raddr_hex", "data_in_hex", "wen_hex", "ren_hex", "expected_hex", "mask_hex"):
                if row[field] != str(oracle[field]):
                    errors.append(f"Logged {field} disagrees with RAM oracle at step {step}")
            raw_hex, raw_binary = row["actual_hex"].lower(), row["actual_bin"]
            if re.fullmatch(r"[0-9a-fxz]{6}", raw_hex) and re.fullmatch(r"[01xz]{24}", raw_binary):
                for digit, start in zip(raw_hex, range(0, 24, 4)):
                    nibble = raw_binary[start:start + 4]
                    if ((all(bit in "01" for bit in nibble) and digit != f"{int(nibble, 2):x}")
                            or (any(bit in "xz" for bit in nibble) and digit not in "xz")):
                        errors.append(f"Hex/binary GPIO observations disagree at step {step}")
            else:
                errors.append(f"Malformed GPIO observation at step {step}")
        row_mismatches = 0
        if observed:
            # Raw leaf vectors reverse address/data bits inside each logical bank.
            def physical_vector(field: str, width: int) -> str:
                value = int(oracle[field], 16)
                raw = ram_spec.pack([ram_spec.reverse_bits(word, width) for word in ram_spec.unpack(value, width)], width)
                return f"{raw:0{(3 * width + 3) // 4}x}"

            previous = expected[step - 1] if step else None
            raw_expected = {
                "waddr_hex": physical_vector("waddr_hex", 4),
                "raddr_hex": physical_vector("raddr_hex", 4),
                "data_in_hex": physical_vector("data_in_hex", 8),
                "wen_hex": oracle["wen_hex"], "ren_hex": oracle["ren_hex"],
                "clk_hex": "7" if int(oracle["clk"]) else "0",
            }
            for field, golden in raw_expected.items():
                if observed[field] != golden:
                    errors.append(f"Physical RAM {field} disagrees with independent oracle at step {step}")
            for field, golden, width in (
                ("output_hex", ram_spec.physical_output(oracle["expected_hex"]), 24),
                ("pre_output_hex", ram_spec.physical_output(previous["expected_hex"]) if previous else "xxxxxx", 24),
                ("pre_memory_hex", previous["expected_memory_hex"] if previous else "x" * 96, 384),
            ):
                raw = observed[field]
                if re.fullmatch(r"[0-9a-fxz]{" + str(width // 4) + "}", raw) is None:
                    errors.append(f"Malformed physical RAM {field} at step {step}")
                    continue
                for bit in range(width):
                    golden_bit = _bit(golden, bit, width)
                    if golden_bit not in "xz" and _bit(raw, bit, width) != golden_bit:
                        errors.append(f"Physical RAM {field} bit {bit} disagrees with independent oracle at step {step}")
        for signal, raw, golden, width, mask in (
            ("gpio", row["actual_bin"] if row else "", oracle["expected_hex"], 24, int(oracle["mask_hex"], 16)),
            ("memory", observed["memory_hex"].lower() if observed else "", oracle["expected_memory_hex"], 384,
             sum(255 << (word*8) for word in range(48) if (int(oracle["known_words_hex"], 16) >> word) & 1)),
        ):
            pattern = r"[01xz]{24}" if signal == "gpio" else r"[0-9a-fxz]{" + str(width // 4) + "}"
            valid = re.fullmatch(pattern, raw) is not None
            if not valid:
                errors.append(f"Malformed or missing {signal} vector at step {step}")
            for bit in range(width):
                if not (mask >> bit) & 1:
                    continue
                if signal == "gpio":
                    gpio_checks += 1
                else:
                    memory_checks += 1
                actual_bit = (raw[-1-bit] if valid else "?") if signal == "gpio" else _bit(raw, bit, width)
                expected_bit = _bit(golden, bit, width)
                if actual_bit != expected_bit:
                    row_mismatches += 1
                    mismatches.append(dict(step=step, phase=oracle["phase"], signal=signal, bit=bit,
                                           gpio=output_gpio[bit] if signal == "gpio" and output_gpio else "",
                                           actual=actual_bit, expected=expected_bit,
                                           reason="missing_or_malformed" if actual_bit == "?" else "unknown_or_high_z" if actual_bit in "xz" else "value_mismatch"))
        if row and row["match"] != str(int(row_mismatches == 0)):
            errors.append(f"Logged match disagrees with independent RAM comparison at step {step}")
    with (result_dir / "mismatch.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames="step phase signal bit gpio actual expected reason".split())
        writer.writeheader()
        writer.writerows(mismatches)
    return {"pass": not errors and not mismatches and len(expected) == row_count,
            "rows": len(indexed["actual"]), "state_rows": len(indexed["observed"]),
            "checks": gpio_checks + memory_checks, "gpio_bit_comparisons": gpio_checks,
            "memory_bit_comparisons": memory_checks, "mismatch_bits": len(mismatches), "errors": errors}
