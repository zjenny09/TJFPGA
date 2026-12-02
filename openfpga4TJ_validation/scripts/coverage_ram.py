"""Fail-closed native RAM coverage from routed evidence and read-only primitive probes.

A covered cell is a (real primitive path, raw address, raw bit), never a logical
RAM declaration. Counters only advance after external and physical observations
have agreed with the independently regenerated, initially unknown-state oracle.
"""
from __future__ import annotations

import csv
import itertools
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from common import ROOT, sha256
from coverage_ff import validate_frames
from fabric_support import descend, placements, require, source_inventory, source_modules
from ram_spec import (ACTUAL_FIELDS, CASE_IDS, EXPECTED_FIELDS, LIMITS, OBS_FIELDS, REQUIREMENTS,
                      RESOURCE_FIELDS, case_spec, comparison_counts, physical_output, pin_bindings,
                      reverse_bits, scenario)


def _inside(path, directory):
    try:
        Path(path).resolve().relative_to(Path(directory).resolve())
        return True
    except ValueError:
        return False


def _rows(path, fields):
    with Path(path).open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        require(reader.fieldnames == fields, f"Unexpected CSV fields: {path}")
        for row in reader:
            require(None not in row and all(value is not None for value in row.values()), f"Malformed CSV: {path}")
            yield row


def _ports(text):
    pairs = re.findall(r"\.(\w+)\s*\(([^()]*)\)", text)
    require(len({name for name, _ in pairs}) == len(pairs), "Duplicate source port binding")
    return {name: re.sub(r"\s+", "", value) for name, value in pairs}


def _source_text(module):
    path = ROOT / "baseline" / "SRC" / "lb" / (module + ".v")
    text = re.sub(r"//[^\n]*|/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
    require(re.search(r"\bmodule\s+" + re.escape(module) + r"\s*\(", text), "Wrong source wrapper module")
    return text


def _verify_source_order(modules):
    """Prove the ascending pb vectors and descending primitive reversal in source."""
    grid = "grid_memory"
    middle = "logical_tile_memory_mode_memory_"
    leaf = "logical_tile_memory_mode_mem_16x8_dp__mem_16x8_dp"
    middle_instance = middle + "_0"
    leaf_instance = leaf + "_0"
    require(modules[grid][middle_instance][0] == middle and modules[middle][leaf_instance][0] == leaf,
            "Unexpected memory wrapper hierarchy")
    grid_ports = _ports(modules[grid][middle_instance][1])
    middle_ports = _ports(modules[middle][leaf_instance][1])
    primitive_ports = _ports(modules[leaf]["dpram_16x8_0_"][1])
    require(modules[leaf]["dpram_16x8_0_"][0] == "dpram_16x8", "Not a native physical RAM")
    require(all(ports.get("clk") == "clk" for ports in (grid_ports, middle_ports, primitive_ports)),
            "RAM must use dedicated source clock, not the undriven pb clock placeholder")
    for port, width, start in (("waddr", 4, 8), ("raddr", 4, 12), ("d_in", 8, 16)):
        pins = [f"right_width_0_height_{int(bit >= width // 2)}_subtile_0__pin_{port}_{bit}_"
                for bit in range(width)]
        require(grid_ports.get("memory_" + port) == "{" + ",".join(pins) + "}", "Changed grid RAM bit order")
        nets = []
        for bit in range(width):
            kind, binding = modules[middle][f"direct_interc_{start + bit}_"]
            ports = _ports(binding)
            require(kind == "direct_interc" and ports == {"in": f"memory_{port}[{bit}]",
                    "out": f"direct_interc_{start + bit}_out"}, "Changed RAM direct input binding")
            nets.append(ports["out"])
        require(middle_ports.get("mem_16x8_dp_" + port) == "{" + ",".join(nets) + "}",
                "Changed RAM input wrapper bit order")
    output_net = leaf_instance + "_mem_16x8_dp_d_out"
    require(middle_ports.get("mem_16x8_dp_d_out") == output_net + "[0:7]", "Changed RAM output wrapper slice")
    for bit in range(8):
        kind, binding = modules[middle][f"direct_interc_{bit}_"]
        require(kind == "direct_interc" and _ports(binding) == {
            "in": f"{output_net}[{bit}]", "out": f"memory_d_out[{bit}]"}, "Changed RAM output bit mapping")
    output_pins = [f"right_width_0_height_{int(bit >= 4)}_subtile_0__pin_d_out_{bit}_" for bit in range(8)]
    require(grid_ports.get("memory_d_out") == "{" + ",".join(output_pins) + "}", "Changed grid RAM output order")
    for port, index, grid_pin in (("wen", 24, "right_width_0_height_0_subtile_0__pin_wen_0_"),
                                   ("ren", 25, "right_width_0_height_1_subtile_0__pin_ren_0_")):
        require(grid_ports.get("memory_" + port) == grid_pin and
                middle_ports.get("mem_16x8_dp_" + port) == f"direct_interc_{index}_out" and
                _ports(modules[middle][f"direct_interc_{index}_"][1]) == {
                    "in": "memory_" + port, "out": f"direct_interc_{index}_out"}, "Changed RAM enable path")
    model = (ROOT / "baseline" / "models" / "dpram128.v").read_text(encoding="utf-8")
    for port, width, direction in (("waddr", 4, "input"), ("raddr", 4, "input"),
                                   ("d_in", 8, "input"), ("d_out", 8, "output")):
        for module, prefix in ((middle, "memory_"), (leaf, "mem_16x8_dp_")):
            require(re.search(r"\b" + direction + r"\s*\[0\s*:\s*" + str(width - 1) + r"\]\s*" + prefix + port + r"\b",
                              _source_text(module)), "RAM wrapper vector direction changed")
        require(re.search(r"\b" + direction + r"\s+(?:reg\s+)?\[" + str(width - 1) + r"\s*:\s*0\]\s*" + port + r"\b", model),
                "RAM primitive vector direction changed")
        require(primitive_ports.get(port) == f"mem_16x8_dp_{port}[0:{width - 1}]", "Changed primitive vector binding")
    require(primitive_ports.get("wen") == "mem_16x8_dp_wen" and primitive_ports.get("ren") == "mem_16x8_dp_ren",
            "Changed primitive enables")
    arch = ET.parse(ROOT / "baseline" / "arch" / "openfpga_arch.xml").getroot()
    models = [node for node in arch.findall("circuit_library/circuit_model") if node.get("name") == "dpram_16x8"]
    require(len(models) == 1 and models[0].get("type") == "hard_logic", "RAM is not a hard_logic macro")
    annotations = [node for node in arch.findall("pb_type_annotations/pb_type")
                   if node.get("name") == "memory[mem_16x8_dp].mem_16x8_dp"]
    require(len(annotations) == 1 and annotations[0].get("circuit_model_name") == "dpram_16x8",
            "Logical RAM lacks the actual native primitive binding")


def ram_inventory(modules):
    """Return all three native leaf paths, derived from frozen top instances."""
    _verify_source_order(modules)
    inventory = {}
    suffix = ["logical_tile_memory_mode_memory__0",
              "logical_tile_memory_mode_mem_16x8_dp__mem_16x8_dp_0", "dpram_16x8_0_"]
    for name, (kind, ports) in modules["fpga_top"].items():
        if kind != "grid_memory":
            continue
        match = re.fullmatch(r"grid_memory_(\d+)__(\d+)_", name)
        require(match is not None and _ports(ports).get("clk") == "clk", "Unexpected RAM location/global clock")
        coordinate = tuple(map(int, match.groups()))
        path = [name] + suffix
        require(coordinate not in inventory and descend(modules, path) == "dpram_16x8", "Duplicate/non-native RAM site")
        inventory[coordinate] = ".".join(path)
    require(set(inventory) == {(2, 1), (2, 3), (2, 5)}, "Frozen fabric must contain exactly the three native RAMs")
    return inventory


def logical_rams(json_path):
    """Reject LUT/FF replacements and identify every bank by exact JSON pin nets."""
    modules = json.loads(Path(json_path).read_text(encoding="utf-8"))["modules"]
    require(set(modules) == {"ram_test", "dual_port_ram"}, "Unexpected synthesis modules/RAM substitute")
    macro = modules["dual_port_ram"]
    require(int(macro.get("attributes", {}).get("blackbox", "0"), 2) == 1 and
            not macro.get("cells") and not macro.get("memories"), "Native RAM must remain a synthesis blackbox")
    module = modules["ram_test"]
    widths = {"clk": 1, "waddr": 12, "raddr": 12, "data_in": 24, "wen": 3, "ren": 3, "data_out": 24}
    require(set(module["ports"]) == set(widths) and not module.get("memories") and
            set(module["cells"]) == {f"ram_{bank}" for bank in range(3)}, "Only three direct native RAM cells are permitted")
    bits = []
    for name, width in widths.items():
        port = module["ports"][name]
        require(len(port["bits"]) == width and port["direction"] == ("output" if name == "data_out" else "input"),
                "Wrong top RAM port width/direction")
        require(all(isinstance(bit, int) for bit in port["bits"]), "RAM ports may not use constant nets")
        bits.extend(port["bits"])
    require(len(set(bits)) == len(bits), "RAM top ports must not be shorted")
    result = {}
    for bank in range(3):
        cell = module["cells"][f"ram_{bank}"]
        expected, nets = {}, {}
        for port, top, width in (("clk", "clk", 1), ("waddr", "waddr", 4), ("raddr", "raddr", 4),
                                  ("d_in", "data_in", 8), ("wen", "wen", 1), ("ren", "ren", 1),
                                  ("d_out", "data_out", 8)):
            start = 0 if port == "clk" else bank * width
            expected[port] = module["ports"][top]["bits"][start:start + width]
            nets[port] = [top if top == "clk" else f"{top}[{start + bit}]" for bit in range(width)]
        require(cell["type"] == "dual_port_ram" and not cell["parameters"] and cell["connections"] == expected,
                "Native RAM cell bank/port wiring differs from source")
        require(cell["port_directions"] == {port: "output" if port == "d_out" else "input" for port in expected},
                "Wrong native RAM cell pin directions")
        result[bank] = nets
    return result


def _port(node, group, name):
    ports = node.findall(group + "/port[@name='" + name + "']")
    require(len(ports) == 1, "Missing/duplicate packed RAM port")
    return (ports[0].text or "").split()


def packed_rams(path, logical):
    """Identify logical banks from child outputs AND all root/child pin connectivity."""
    roots = ET.parse(path).getroot().findall("block")
    require(all(re.fullmatch(r"(?:memory|io)\[\d+\]", node.get("instance", "")) for node in roots),
            "Packed design contains CLB/LUT/FF or other replacement resources")
    clusters = [node for node in roots if node.get("instance", "").startswith("memory[")]
    require(len(clusters) == 3, "Exactly three packed memory clusters required")
    result = {}
    for cluster in clusters:
        children = cluster.findall("block")
        require(cluster.get("mode") == "mem_16x8_dp" and len(children) == 1 and
                children[0].get("instance") == "mem_16x8_dp[0]" and not children[0].findall("block"),
                "Wrong packed native memory mode/leaf")
        child = children[0]
        candidates = [bank for bank, nets in logical.items() if _port(child, "outputs", "d_out") == nets["d_out"]]
        require(len(candidates) == 1 and candidates[0] not in result, "Packed RAM output bank ambiguous/duplicated")
        bank = candidates[0]
        for port, edge in (("waddr", "waddress"), ("raddr", "raddress"), ("d_in", "data_input"),
                           ("wen", "writeen"), ("ren", "readen"), ("clk", "clk")):
            group = "clocks" if port == "clk" else "inputs"
            require(_port(cluster, group, port) == logical[bank][port], "Packed root input bank/pin mismatch")
            require(_port(child, group, port) == [f"memory.{port}[{bit}]->{edge}" for bit in range(len(logical[bank][port]))],
                    "Packed child input bit mapping changed")
        require(_port(cluster, "outputs", "d_out") == [f"mem_16x8_dp[0].d_out[{bit}]->dataout" for bit in range(8)],
                "Packed RAM output interconnect changed")
        require(cluster.get("name") and child.get("name") == cluster.get("name"), "Invalid packed RAM cluster name")
        result[bank] = cluster
    require(set(result) == set(range(3)), "Incomplete logical RAM bank inventory")
    return result


def resource_rows(implementation, modules, pads, spec):
    implementation = Path(implementation)
    logical = logical_rams(implementation.parent / "synthesis" / "design.json")
    banks = packed_rams(implementation / "design.net", logical)
    require(sha256(implementation / "design.net") == sha256(implementation / "packed.net"), "Packed netlist changed after packing")
    placed, inventory = placements(implementation / "design.place"), ram_inventory(modules)
    matches = [case_id for case_id in CASE_IDS if case_spec(case_id) == spec]
    require(len(matches) == 1, "Unknown RAM case specification")
    case_id = matches[0]
    io_blocks = {node.get("name"): node for node in ET.parse(implementation / "design.net").getroot().findall("block")
                 if node.get("instance", "").startswith("io[")}
    expected_names = set()
    for net, gpio, output in pin_bindings(case_id):
        name = "out:" + net if output else net
        expected_names.add(name)
        require(placed.get(name) == pads[gpio] and name in io_blocks, "Final RAM GPIO placement differs from actual pad constraints")
        node = io_blocks[name]
        require(node.get("mode") == ("outpad" if output else "inpad"), "Wrong packed GPIO direction")
        if output:
            require(_port(node, "inputs", "outpad") == [net], "Packed output GPIO net mismatch")
        else:
            children = node.findall("block")
            require(len(children) == 1 and children[0].get("instance") == "inpad[0]" and
                    _port(children[0], "outputs", "inpad") == [net], "Packed input GPIO net mismatch")
    require(set(io_blocks) == expected_names, "Unexpected/missing packed RAM GPIO")
    rows, occupied = [], set()
    for bank in range(3):
        cluster = banks[bank].attrib["name"]
        coordinate = tuple(spec["bank_coordinates"][bank])
        require(placed.get(cluster) == (*coordinate, 0) and coordinate in inventory and coordinate not in occupied,
                "RAM cluster did not occupy its required exact physical site")
        occupied.add(coordinate)
        rows.append((f"ram_{bank}", bank, *coordinate, inventory[coordinate], cluster, "3;2;1;0", "7;6;5;4;3;2;1;0",
                     ";".join(map(str, spec["pins"]["data_out"][bank * 8:bank * 8 + 8]))))
    require(occupied == set(inventory) and set(placed) == expected_names | {banks[bank].get("name") for bank in banks},
            "RAM implementation contains missing/extra placed resources")
    return rows


def _hex(text, digits, unknown=False):
    require(isinstance(text, str) and re.fullmatch(r"[0-9a-f" + ("xz" if unknown else "") + r"]{" + str(digits) + r"}", text),
            f"Unknown, noncanonical, or wrong-width RAM vector ({digits} digits): {text}")
    return text


def _words(text, count):
    _hex(text, count * 2, unknown=True)
    return [text[len(text) - 2 * (index + 1):len(text) - 2 * index] for index in range(count)]


def _known_word(text):
    return int(text, 16) if re.fullmatch(r"[0-9a-f]{2}", text) else None


def _check_words(actual, expected, label):
    require(len(actual) == len(expected), "Wrong observed RAM width")
    for index, (observed, golden) in enumerate(zip(actual, expected)):
        # Power-up words/output are unspecified until the oracle knows them.
        if golden != "xx":
            require(observed == golden, f"{label} raw word {index}: {observed} != {golden}")

def _masked_gpio(actual, expected, mask):
    _hex(actual, 6, unknown=True)
    for index, (observed, golden, selected) in enumerate(zip(actual, expected, mask)):
        selected = int(selected, 16)
        if selected:
            require(observed not in "xz" and (int(observed, 16) & selected) == (int(golden, 16) & selected),
                    f"External RAM GPIO mismatch at nibble {index}")


def _provenance(case_dir, metadata, case_id, modules, pads, spec):
    delivered = {str(path.relative_to(case_dir)) for path in case_dir.rglob("*") if path.is_file() and path.name != "case.json"}
    mandatory = {"design.v", "design.bit", "design.json", "design.blif", "synthesis.ys", "packing.openfpga",
                 "implementation.openfpga", "fix_pins.place", "fix_clusters.place", "pin_constraints.xml", "tb.v",
                 "expected.csv", "resource_map.csv", "architecture_bitstream.xml", "frame_map.xml"}
    require(mandatory <= delivered and set(metadata["artifacts"]) == delivered, "All required RAM artifacts must be delivered and hashed")
    for name, digest in metadata["artifacts"].items():
        require(_inside(case_dir / name, case_dir) and sha256(case_dir / name) == digest, f"Changed/outside case artifact: {name}")
    record = metadata["implementation"]
    require(record["device"] == "6x6" and record["route_chan_width"] == 36 and record["max_router_iterations"] == 200,
            "RAM implementation changed original device/router parameters")
    implementation = ROOT / record["work_dir"]
    require(implementation.resolve() == (ROOT / "work" / "ram" / case_id / "implementation").resolve(), "Wrong RAM implementation directory")
    synthesis = implementation.parent / "synthesis"
    evidence = {str(path.relative_to(ROOT)) for directory in (synthesis, implementation) for path in directory.iterdir() if path.is_file()}
    require(set(record["hashes"]) == evidence, "All synthesis/implementation evidence must be hashed")
    for name in ("design.net", "packed.net", "design.place", "design.route", "architecture_bitstream.xml", "frame_map.xml", "fabric_bitstream.bit",
                 "fix_pins.place", "fix_clusters.place", "design.blif", "packing.log", "openfpga.log"):
        require(str((implementation / name).relative_to(ROOT)) in evidence, "Missing real implementation evidence: " + name)
    for name in ("design.json", "design.blif", "yosys.log"):
        require(str((synthesis / name).relative_to(ROOT)) in evidence, "Missing real synthesis evidence: " + name)
    for name, digest in record["hashes"].items():
        path = ROOT / name
        require((_inside(path, synthesis) or _inside(path, implementation)) and path.parent.resolve() in
                (synthesis.resolve(), implementation.resolve()) and sha256(path) == digest, f"Changed/outside implementation evidence: {name}")
    require((implementation / "design.route").stat().st_size > 0, "Missing real routing evidence")
    for name in ("design.json", "design.blif"):
        require(sha256(case_dir / name) == sha256(synthesis / name), "Packaged synthesis evidence differs")
    require(sha256(implementation / "design.blif") == sha256(synthesis / "design.blif"), "Implemented BLIF differs from synthesis")
    for name in ("architecture_bitstream.xml", "frame_map.xml", "fix_pins.place", "fix_clusters.place"):
        require(sha256(case_dir / name) == sha256(implementation / name), "Packaged implementation evidence differs: " + name)
    mapping = list(_rows(case_dir / "resource_map.csv", RESOURCE_FIELDS))
    reconstructed = resource_rows(implementation, modules, pads, spec)
    require(mapping == [dict(zip(RESOURCE_FIELDS, map(str, row))) for row in reconstructed],
            "RAM resource map differs from actual JSON/packed/placed/source evidence")
    constraints = ET.parse(case_dir / "pin_constraints.xml").getroot()
    require(constraints.tag == "pin_constraints" and len(constraints) == len(pin_bindings(case_id)), "Invalid RAM pin constraints")
    expected_pins = {net: "clk" if net == "clk" else f"gfpga_pad_GPIO_PAD[{gpio}]" for net, gpio, _ in pin_bindings(case_id)}
    require(all(node.tag == "set_io" and set(node.attrib) == {"net", "pin"} for node in constraints) and
            {node.get("net"): node.get("pin") for node in constraints} == expected_pins, "RAM dedicated clock/GPIO constraint mismatch")
    fixes = {("out:" + net if output else net): pads[gpio] for net, gpio, output in pin_bindings(case_id)}
    require(placements(case_dir / "fix_pins.place") == fixes, "RAM fixed GPIO constraints differ")
    require(placements(case_dir / "fix_clusters.place") == {**fixes, **{
        row["packed_cluster"]: (int(row["ram_x"]), int(row["ram_y"]), 0) for row in mapping}}, "RAM fixed cluster constraints differ")
    frames = validate_frames(case_dir / "design.bit", case_dir / "frame_map.xml", case_dir / "architecture_bitstream.xml", modules)
    actual_frames = validate_frames(implementation / "fabric_bitstream.bit", implementation / "frame_map.xml",
                                    implementation / "architecture_bitstream.xml", modules)
    require(frames == actual_frames, "Exported RAM configuration changed original frame order/content")
    return mapping


def case_coverage(case_dir, result_dir):
    case_dir, result_dir = Path(case_dir), Path(result_dir)
    report = {"pass": False, "errors": [], "requirements": REQUIREMENTS, "limits": LIMITS, "physical_rams": {}}
    try:
        metadata = json.loads((case_dir / "case.json").read_text(encoding="utf-8"))
        case_id = metadata["case_id"]
        report["case_id"] = case_id
        spec, oracle = case_spec(case_id), scenario(case_id)
        require(metadata["schema_version"] == 1 and metadata["resource_type"] == "ram" and metadata["top_module"] == "ram_test",
                "Wrong RAM schema/family/top")
        require(metadata["pins"] == spec["pins"] and metadata["bank_coordinates"] == spec["bank_coordinates"] and
                metadata["signature_xor"] == spec["signature_xor"], "Wrong RAM case pins/bank placement/signature")
        require(all(metadata[key] == value for key, value in {"logical_ram_count": 3, "physical_ram_count": 3, "depth": 16,
                "data_width": 8, "memory_bits": 384, "configuration_bits": 18784, "stimulus_rows": len(oracle)}.items()) and
                metadata["coverage_requirements"] == REQUIREMENTS and metadata["comparison_counts"] == comparison_counts(oracle),
                "Wrong RAM resource/stimulus/comparison declarations")
        require(metadata["timing_ns"] == {"config_reset": 100, "config_setup": 5, "config_write": 5, "config_hold": 5,
                                          "settle": 10, "data_setup": 10}, "Wrong RAM configuration/stimulus timing")
        modules = source_modules()
        pads, _ = source_inventory(modules)
        mapping = _provenance(case_dir, metadata, case_id, modules, pads, spec)
        evidence = [{"cells": {key: [0] * 128 for key in REQUIREMENTS["cell_conditions"]},
                     "addresses": {key: [0] * 16 for key in REQUIREMENTS["address_conditions"]},
                     "address_pairs": [0] * 256, "events": {key: 0 for key in REQUIREMENTS["per_ram"]}}
                    for _ in range(3)]
        write_isolation, read_isolation = {}, {}
        previous_memory, previous_output, previous_clock = ["xx"] * 48, ["xx"] * 3, 0
        previous_controls = None
        sentinel = object()
        traces = itertools.zip_longest(oracle, _rows(case_dir / "expected.csv", EXPECTED_FIELDS),
                                      _rows(result_dir / "actual.csv", ACTUAL_FIELDS),
                                      _rows(result_dir / "observed_rams.csv", OBS_FIELDS), fillvalue=sentinel)
        count, gpio_checks, memory_checks = 0, 0, 0
        for expected, golden, actual, observed in traces:
            require(all(row is not sentinel for row in (expected, golden, actual, observed)), "Missing/excess RAM trace rows")
            require(golden == {key: str(expected[key]) for key in EXPECTED_FIELDS}, "Golden RAM trace differs from independent oracle")
            for key in ACTUAL_FIELDS:
                if key not in ("actual_hex", "actual_bin", "match"):
                    require(actual[key] == str(expected[key]), f"RAM command/oracle field mismatch at row {count}: {key}")
            _masked_gpio(actual["actual_hex"], expected["expected_hex"], expected["mask_hex"])
            require(actual["match"] == "1" and observed["step"] == str(count), "Failed external RAM comparison/observation order")
            pre_memory, memory = _words(observed["pre_memory_hex"], 48), _words(observed["memory_hex"], 48)
            pre_output, output = _words(observed["pre_output_hex"], 3), _words(observed["output_hex"], 3)
            expected_memory = _words(expected["expected_memory_hex"], 48)
            expected_output = _words(physical_output(expected["expected_hex"]), 3)
            _check_words(pre_memory, previous_memory, "Pre-edge RAM memory")
            _check_words(pre_output, previous_output, "Pre-edge RAM output")
            _check_words(memory, expected_memory, "Post-edge RAM memory")
            _check_words(output, expected_output, "Post-edge RAM output")
            known = int(_hex(expected["known_words_hex"], 12), 16)
            require(known == sum((word != "xx") << index for index, word in enumerate(expected_memory)), "Oracle known-word bitmap differs")
            gpio_checks += bin(int(expected["mask_hex"], 16)).count("1")
            memory_checks += 8 * bin(known).count("1")
            controls = {}
            for key, width, digits in (("waddr", 4, 3), ("raddr", 4, 3), ("data_in", 8, 6)):
                logical = int(expected[key + "_hex"], 16)
                physical = sum(reverse_bits((logical >> (bank * width)) & ((1 << width) - 1), width) << (bank * width)
                               for bank in range(3))
                require(int(_hex(observed[key + "_hex"], digits), 16) == physical, "Physical RAM reversed pin vector mismatch: " + key)
                controls[key] = [(physical >> (bank * width)) & ((1 << width) - 1) for bank in range(3)]
            for key in ("wen", "ren"):
                controls[key] = int(_hex(observed[key + "_hex"], 1), 16)
                require(controls[key] == int(expected[key + "_hex"], 16), "Physical RAM enable mismatch")
            clock = int(expected["clk"])
            require(int(_hex(observed["clk_hex"], 1), 16) == (7 if clock else 0), "Physical RAM dedicated clock mismatch")
            rising = clock == 1 and previous_clock == 0
            for bank in range(3):
                cell, addresses, events = evidence[bank]["cells"], evidence[bank]["addresses"], evidence[bank]["events"]
                wa, ra, data = (controls[key][bank] for key in ("waddr", "raddr", "data_in"))
                wen, ren = (bool(controls[key] & (1 << bank)) for key in ("wen", "ren"))
                before = [_known_word(word) if previous_memory[bank * 16 + address] != "xx" else None
                          for address, word in enumerate(pre_memory[bank * 16:bank * 16 + 16])]
                after = [_known_word(word) if expected_memory[bank * 16 + address] != "xx" else None
                         for address, word in enumerate(memory[bank * 16:bank * 16 + 16])]
                old_output = _known_word(pre_output[bank]) if previous_output[bank] != "xx" else None
                new_output = _known_word(output[bank]) if expected_output[bank] != "xx" else None
                if rising:
                    events[f"enable_{int(wen)}{int(ren)}"] += 1
                    if wen:
                        require(after[wa] == data, "Physical positive-edge write did not store D")
                        addresses["written"][wa] += 1
                        for bit in range(8):
                            value = (data >> bit) & 1
                            cell[f"write_{value}"][wa * 8 + bit] += 1
                            if before[wa] is not None and ((before[wa] >> bit) & 1) != value:
                                cell["write_01" if value else "write_10"][wa * 8 + bit] += 1
                    elif before[wa] is not None:
                        require(after[wa] == before[wa], "Disabled physical write changed storage")
                        for bit in range(8):
                            if ((before[wa] ^ data) >> bit) & 1:
                                cell["write_disabled"][wa * 8 + bit] += 1
                    if ren and before[ra] is not None:
                        require(new_output == before[ra], "Physical synchronous read did not return old addressed data")
                        addresses["read"][ra] += 1
                        for bit in range(8):
                            cell[f"read_{(new_output >> bit) & 1}"][ra * 8 + bit] += 1
                    elif not ren:
                        _check_words([output[bank]], [previous_output[bank]], "Disabled physical read")
                        if old_output is not None and before[ra] is not None and before[ra] != old_output:
                            addresses["read_disabled"][ra] += 1
                    if wen and ren:
                        evidence[bank]["address_pairs"][wa * 16 + ra] += 1
                        if wa == ra and before[ra] is not None and (before[ra] ^ data) == 255:
                            require(new_output == before[ra] and after[wa] == data, "Contrasting same-address read-first failed")
                            addresses["read_first"][wa] += 1
                else:
                    _check_words(memory[bank * 16:bank * 16 + 16], previous_memory[bank * 16:bank * 16 + 16],
                                 "Memory changed without a positive edge")
                    _check_words([output[bank]], [previous_output[bank]], "Output changed without a positive edge")
                    meaningful = ((wen and before[wa] is not None and data != before[wa]) or
                                  (ren and before[ra] is not None and old_output is not None and before[ra] != old_output))
                    changed_controls = previous_controls is not None and any(
                        controls[key][bank] != previous_controls[key][bank] for key in ("waddr", "raddr", "data_in"))
                    if meaningful and clock == previous_clock and changed_controls:
                        events["hold_high" if clock else "hold_low"] += 1
                    if meaningful and previous_clock and not clock:
                        events["falling_hold"] += 1
            if rising:
                # Isolation needs a contrasting attempted operation in each inactive bank.
                for key, pairs in (("wen", write_isolation), ("ren", read_isolation)):
                    enable = controls[key]
                    if enable and not (enable & (enable - 1)):
                        active = enable.bit_length() - 1
                        for inactive in range(3):
                            if inactive == active:
                                continue
                            if key == "wen":
                                aa, ia = controls["waddr"][active], controls["waddr"][inactive]
                                active_old = _known_word(pre_memory[active * 16 + aa])
                                inactive_old = _known_word(pre_memory[inactive * 16 + ia])
                                contrasted = (previous_memory[active * 16 + aa] != "xx" and
                                              previous_memory[inactive * 16 + ia] != "xx" and
                                              active_old is not None and inactive_old is not None and
                                              controls["data_in"][active] != active_old and controls["data_in"][inactive] != inactive_old)
                                unchanged = memory[inactive * 16:inactive * 16 + 16] == pre_memory[inactive * 16:inactive * 16 + 16]
                                changed = memory[active * 16 + aa] != pre_memory[active * 16 + aa]
                            else:
                                ia = controls["raddr"][inactive]
                                attempted = _known_word(pre_memory[inactive * 16 + ia])
                                old = _known_word(pre_output[inactive])
                                contrasted = (previous_memory[inactive * 16 + ia] != "xx" and previous_output[inactive] != "xx" and
                                              previous_output[active] != "xx" and attempted is not None and old is not None and attempted != old)
                                unchanged = output[inactive] == pre_output[inactive]
                                changed = output[active] != pre_output[active] and _known_word(output[active]) is not None and _known_word(pre_output[active]) is not None
                            if contrasted and changed and unchanged:
                                pair = (active, inactive)
                                pairs[pair] = pairs.get(pair, 0) + 1
            previous_memory, previous_output, previous_clock, previous_controls = expected_memory, expected_output, clock, controls
            count += 1
        require(count == len(oracle), "Incomplete RAM stimulus")
        counts = {}
        for key in REQUIREMENTS["cell_conditions"]:
            counts[key] = sum(value > 0 for bank in evidence for value in bank["cells"][key])
            require(counts[key] == 384, f"RAM cell coverage {key}: {counts[key]}/384")
        for key in REQUIREMENTS["address_conditions"]:
            counts[key] = sum(value > 0 for bank in evidence for value in bank["addresses"][key])
            require(counts[key] == 48, f"RAM address coverage {key}: {counts[key]}/48")
        for key in REQUIREMENTS["per_ram"]:
            counts[key] = sum(bank["events"][key] > 0 for bank in evidence)
            require(counts[key] == 3, f"RAM event coverage {key}: {counts[key]}/3")
        counts["address_pairs"] = sum(value > 0 for bank in evidence for value in bank["address_pairs"])
        counts["bank_write_isolation_pairs"], counts["bank_read_isolation_pairs"] = len(write_isolation), len(read_isolation)
        require(counts["address_pairs"] == 768 and len(write_isolation) == len(read_isolation) == 6,
                "Incomplete physical address-pair/bank-isolation coverage")
        require({"gpio": gpio_checks, "memory": memory_checks, "total": gpio_checks + memory_checks} == comparison_counts(oracle),
                "Measured RAM comparison counts differ from oracle masks")
        for bank, row in enumerate(mapping):
            measured = evidence[bank]
            report["physical_rams"][row["physical_path"]] = {
                "logical_ram": row["logical_ram"], "bank": bank, "ram_x": int(row["ram_x"]), "ram_y": int(row["ram_y"]),
                "physical_address_bit_order": [3, 2, 1, 0], "physical_data_bit_order": [7, 6, 5, 4, 3, 2, 1, 0],
                "cells": {str(address): {str(bit): {key: values[address * 8 + bit] for key, values in measured["cells"].items()}
                                           for bit in range(8)} for address in range(16)},
                "addresses": {str(address): {key: values[address] for key, values in measured["addresses"].items()}
                              for address in range(16)},
                "address_pairs": {str(wa): {str(ra): measured["address_pairs"][wa * 16 + ra] for ra in range(16)} for wa in range(16)},
                "events": measured["events"],
                "write_isolation_to": {mapping[other]["physical_path"]: events for (active, other), events in write_isolation.items() if active == bank},
                "read_isolation_to": {mapping[other]["physical_path"]: events for (active, other), events in read_isolation.items() if active == bank}}
        report.update({"pass": True, "physical_ram_count": 3, "memory_bit_count": 384, "address_count": 48,
                       "address_pair_count": counts["address_pairs"], "coverage_counts": counts,
                       "gpio_bit_comparisons_passed": gpio_checks, "memory_bit_comparisons_passed": memory_checks,
                       "stimulus_rows": count, "bitstream_sha256": sha256(case_dir / "design.bit")})
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, ET.ParseError) as error:
        report["errors"].append(str(error))
    return report


def suite_coverage(root, case_results):
    root = Path(root)
    errors, reports, paths, bitstreams = [], {}, set(), set()
    if set(case_results) != set(CASE_IDS):
        errors.append("Suite requires exactly four RAM case results")
    for case_id in CASE_IDS:
        try:
            result = case_results.get(case_id, {})
            require(result.get("pass") is True and result.get("status") == "pass", "RAM run did not pass")
            result_dir = root / result["result_dir"]
            require(_inside(result_dir, root / "results" / "ram" / case_id), "Result path outside named RAM case")
            report = case_coverage(root / "vectors" / "ram" / case_id, result_dir)
            reports[case_id] = report
            require(report["pass"], "; ".join(report["errors"]))
            current = set(report["physical_rams"])
            require(not paths or current == paths, "RAM cases do not cover the same complete physical fabric")
            paths.update(current)
            bitstreams.add(report["bitstream_sha256"])
        except (OSError, ValueError, KeyError, TypeError) as error:
            errors.append(f"{case_id}: {error}")
    if len(paths) != 3 or len(bitstreams) != 4:
        errors.append("All three native physical RAMs and four distinct full configurations are required")
    return {"pass": not errors, "errors": errors, "requirements": REQUIREMENTS, "limits": LIMITS,
            "passed_cases": sum(report["pass"] for report in reports.values()), "physical_ram_count": len(paths),
            "memory_bit_count": len(paths) * 128, "address_count": len(paths) * 16,
            "address_pair_count": len(paths) * 256, "distinct_bitstreams": len(bitstreams), "case_coverage": reports,
            "gpio_bit_comparisons_passed": sum(report.get("gpio_bit_comparisons_passed", 0) for report in reports.values()),
            "memory_bit_comparisons_passed": sum(report.get("memory_bit_comparisons_passed", 0) for report in reports.values())}
