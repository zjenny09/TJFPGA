#!/usr/bin/env python3
"""Generate eight fixed-group dual-LUT3 cases against the unchanged frozen fabric."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import xml.etree.ElementTree as ET

from common import ROOT, load_manifest, run_logged, sha256, tool_path, verify_baseline, write_json
from coverage_lut3 import (CASE_IDS, MAP_FIELDS, PATTERNS, REQUIREMENTS, coordinate_groups,
                           expected_word, half_binding, packed_clusters, packed_topology, resource_rows)
from fabric_support import csv_file, quoted, require, source_inventory, source_modules

PLACEMENT_ALGORITHM = "minimum_output_gpio_manhattan_bitmask_dp"
MAX_ROUTER_ITERATIONS = 200


def assign_clusters(net_path, coordinates, pads):
    """Minimum-cost one-to-one assignment of actual packed clusters to the fixed parity group.

    Cost is the sum of distances to each cluster's eight real output GPIO sites.
    Ascending coordinate and packed-cluster order break ties deterministically.
    """
    clusters = packed_clusters(net_path)
    coordinates = sorted(coordinates)
    require(len(coordinates) == 15 and len(set(coordinates)) == 15, "Placement group must have 15 distinct locations")
    outputs = []
    all_outputs = set()
    for cluster in clusters:
        bits = []
        for atom in cluster.iter("block"):
            if atom.get("instance") != "lut[0]":
                continue
            ports = atom.findall("outputs/port")
            require(len(ports) == 1, "Packed LUT output missing")
            match = re.fullmatch(r"y\[(\d+)\]", (ports[0].text or "").strip())
            require(match is not None, "Packed LUT must drive a named output")
            bit = int(match[1])
            require(bit in range(120) and bit not in all_outputs, "Duplicate/unexpected packed output")
            bits.append(bit)
            all_outputs.add(bit)
        require(len(bits) == 8, "Each of the 15 packed CLBs must contain eight logical LUT3 outputs")
        outputs.append(sorted(bits))
    require(all_outputs == set(range(120)), "Packed cluster output coverage incomplete")
    costs = [[sum(abs(x - pads[48 + bit][0]) + abs(y - pads[48 + bit][1]) for bit in bits)
              for x, y in coordinates] for bits in outputs]
    size = 1 << 15
    counts = [0] * size
    best, parent, chosen = [None] * size, [-1] * size, [-1] * size
    best[0] = 0
    for mask in range(1, size):
        counts[mask] = counts[mask >> 1] + (mask & 1)
    for mask in range(size - 1):
        cluster_index = counts[mask]
        for location in range(15):
            flag = 1 << location
            if mask & flag:
                continue
            following = mask | flag
            candidate = best[mask] + costs[cluster_index][location]
            if best[following] is None or candidate < best[following]:
                best[following], parent[following], chosen[following] = candidate, mask, location
    assignment = [-1] * 15
    mask = size - 1
    for cluster_index in range(14, -1, -1):
        assignment[cluster_index] = chosen[mask]
        mask = parent[mask]
    proof = {"algorithm": PLACEMENT_ALGORITHM, "total_cost": best[-1],
             "cost_definition": "sum of Manhattan CLB-to-source-output-GPIO tile distances",
             "clusters": [{"name": cluster.attrib["name"], "outputs": outputs[index],
                           "coordinate": list(coordinates[assignment[index]]), "subtile": 0,
                           "cost": costs[index][assignment[index]]}
                          for index, cluster in enumerate(clusters)]}
    return proof


def synthesize(case, synthesis, init_by_output, prefix, timeout):
    """Preserve every explicit WIDTH3 LUT and validate its declared function/connectivity."""
    design_path = case / (prefix + "design.v")
    script_path = case / (prefix + "synthesis.ys")
    design = ["module lut3_test(input [2:0] a, output [119:0] y);"]
    design.extend(f"  (* keep = 1 *) \\$lut #(.WIDTH(3), .LUT(8'h{init})) lut_{i:03d} (.A(a), .Y(y[{i}]));"
                  for i, init in enumerate(init_by_output))
    design_path.write_text("\n".join(design + ["endmodule", ""]), encoding="utf-8")
    for name in ("design.json", "design.blif"):
        (synthesis / name).unlink(missing_ok=True)
    yosys = [f"read_verilog -icells {quoted(design_path)}", "hierarchy -check -top lut3_test", "check", "stat",
             f"write_blif {quoted(synthesis / 'design.blif')}", f"write_json {quoted(synthesis / 'design.json')}", ""]
    script_path.write_text("\n".join(yosys), encoding="utf-8")
    run = run_logged([tool_path("yosys"), "-s", str(script_path)], synthesis, synthesis / (prefix + "yosys.log"), timeout=timeout)
    netlist = json.loads((synthesis / "design.json").read_text(encoding="utf-8"))["modules"]["lut3_test"]
    cells = netlist["cells"]
    require(set(cells) == {f"lut_{i:03d}" for i in range(120)} and all(cell["type"] == "$lut" for cell in cells.values()),
            "Yosys changed the 120 explicit LUT3 resources")
    for i, init in enumerate(init_by_output):
        cell = cells[f"lut_{i:03d}"]
        require(int(cell["parameters"]["WIDTH"], 2) == 3 and int(cell["parameters"]["LUT"], 2) == int(init, 16), "Yosys LUT3 parameters changed")
        require(cell["connections"]["A"] == netlist["ports"]["a"]["bits"]
                and cell["connections"]["Y"] == [netlist["ports"]["y"]["bits"][i]], "Yosys changed LUT3 connectivity")
    return run


def generate_case(case_id, modules, pads, clbs, timeout):
    number = CASE_IDS.index(case_id)
    group_id, pattern = ("A" if number < 4 else "B"), number % 4
    init_hex, alternate_init_hex = PATTERNS[pattern], PATTERNS[(pattern + 1) % 4]
    coordinates = coordinate_groups(clbs)[group_id]
    case = ROOT / "vectors" / "lut3" / case_id
    work = ROOT / "work" / "lut3" / case_id
    synthesis, implementation = work / "synthesis", work / "implementation"
    for directory in (case, synthesis, implementation):
        directory.mkdir(parents=True, exist_ok=True)
    # A failed generation must never reuse an earlier packed/routed design or bitstream.
    for name in ("design.net", "packed.net", "discovery.net", "design.place", "design.route", "architecture_bitstream.xml", "frame_map.xml", "fabric_bitstream.bit", "fix_clusters.place"):
        (implementation / name).unlink(missing_ok=True)
    (case / "case.json").unlink(missing_ok=True)
    arch = ROOT / "baseline" / "arch"
    discovery_inits = [init_hex if i % 2 == 0 else alternate_init_hex for i in range(120)]
    discovery_synthesis_run = synthesize(case, synthesis, discovery_inits, "discovery_", timeout)
    shutil.copyfile(synthesis / "design.blif", implementation / "discovery.blif")
    discovery_vpr = f"vpr {quoted(arch / 'vpr_arch.xml')} {quoted(implementation / 'discovery.blif')} --device 6x6 --constant_net_method route --route_chan_width 36"
    (case / "discovery_packing.openfpga").write_text(discovery_vpr + " --pack\nexit\n", encoding="utf-8")
    discovery_packing_run = run_logged([tool_path("openfpga"), "-f", str(case / "discovery_packing.openfpga")],
                                       implementation, implementation / "discovery_packing.log", timeout=timeout)
    topology = packed_topology(implementation / "discovery.net")
    bindings = half_binding()
    packed_half_by_output = [None] * 120
    for _, _, ble, bit in topology:
        packed_half_by_output[bit] = bindings[ble]
    init_by_output = [init_hex if half == 0 else alternate_init_hex for half in packed_half_by_output]
    synthesis_run = synthesize(case, synthesis, init_by_output, "", timeout)
    mask = (1 << 120) - 1
    csv_file(case / "expected.csv", ["step", "input_hex", "expected_hex", "mask_hex"],
             [(step, f"{step:x}", f"{expected_word(init_by_output, step):030x}", f"{mask:030x}") for step in range(8)])
    bindings = [(f"a[{i}]", i, False) for i in range(3)] + [(f"y[{i}]", 48 + i, True) for i in range(120)]
    constraints, fixes = ET.Element("pin_constraints"), []
    for net, gpio, output in bindings:
        ET.SubElement(constraints, "set_io", pin=f"gfpga_pad_GPIO_PAD[{gpio}]", net=net)
        fixes.append("{} {} {} {}".format("out:" + net if output else net, *pads[gpio]))
    ET.ElementTree(constraints).write(str(case / "pin_constraints.xml"), encoding="utf-8", xml_declaration=True)
    (case / "fix_pins.place").write_text("\n".join(fixes) + "\n", encoding="utf-8")
    shutil.copyfile(synthesis / "design.blif", implementation / "design.blif")
    shutil.copyfile(synthesis / "design.blif", case / "design.blif")
    vpr = f"vpr {quoted(arch / 'vpr_arch.xml')} {quoted(implementation / 'design.blif')} --device 6x6 --constant_net_method route --route_chan_width 36"
    (case / "packing.openfpga").write_text(vpr + " --pack\nexit\n", encoding="utf-8")
    packing_run = run_logged([tool_path("openfpga"), "-f", str(case / "packing.openfpga")], implementation, implementation / "packing.log", timeout=timeout)
    shutil.copyfile(implementation / "design.net", implementation / "packed.net")
    require(packed_topology(implementation / "packed.net") == topology,
            "Final packing changed discovery cluster/FLE/ble3-to-output topology; refusing a guessed mapping")
    proof = assign_clusters(implementation / "packed.net", coordinates, pads)
    proof["group_id"] = group_id
    proof["group_clb_coordinates"] = [list(pair) for pair in coordinates]
    write_json(case / "placement_proof.json", proof)
    cluster_fixes = fixes + ["{} {} {} {}".format(cluster["name"], *cluster["coordinate"], cluster["subtile"]) for cluster in proof["clusters"]]
    (case / "fix_clusters.place").write_text("\n".join(cluster_fixes) + "\n", encoding="utf-8")
    shutil.copyfile(case / "fix_clusters.place", implementation / "fix_clusters.place")
    commands = [vpr + f" --place --route --max_router_iterations {MAX_ROUTER_ITERATIONS} --fix_clusters {quoted(case / 'fix_clusters.place')}",
                f"read_openfpga_arch -f {quoted(arch / 'openfpga_arch.xml')}",
                f"read_openfpga_simulation_setting -f {quoted(arch / 'simulation.xml')}",
                "link_openfpga_arch --sort_gsb_chan_node_in_edges", "check_netlist_naming_conflict --fix", "lut_truth_table_fixup",
                f"build_fabric --compress_routing --load_fabric_key {quoted(arch / 'fabric_key.xml')}", "repack",
                "build_architecture_bitstream --write_file architecture_bitstream.xml", "build_fabric_bitstream",
                "write_fabric_bitstream --file fabric_bitstream.bit --format plain_text",
                "write_fabric_bitstream --file frame_map.xml --format xml", "exit", ""]
    (case / "implementation.openfpga").write_text("\n".join(commands), encoding="utf-8")
    implementation_run = run_logged([tool_path("openfpga"), "-f", str(case / "implementation.openfpga")], implementation, implementation / "openfpga.log", timeout=timeout)
    require((implementation / "design.route").stat().st_size > 0, "Missing real routed implementation")
    rows = resource_rows(implementation, modules, pads, clbs, coordinates)
    csv_file(case / "resource_map.csv", MAP_FIELDS, rows)
    require(all(row[-1] == packed_half_by_output[row[1]] for row in rows), "Final resource map differs from discovered physical half binding")
    by_site = {}
    for row in rows:
        by_site.setdefault(row[6], set()).add(init_by_output[row[1]])
    require(len(by_site) == 60 and all(len(inits) == 2 for inits in by_site.values()),
            "Every physical FLE must have two distinct declared LUT3 functions")
    raw = (implementation / "fabric_bitstream.bit").read_text(encoding="utf-8").splitlines()
    frames = [line.strip() for line in raw if line.strip() and not line.lstrip().startswith("//")]
    require(len(frames) == 18784 and all(re.fullmatch(r"[01]{22}", line) for line in frames), "Invalid frame bitstream length/format")
    require(len({line[:21] for line in frames}) == 18784, "Duplicate frame addresses")
    (case / "design.bit").write_text("\n".join(frames) + "\n", encoding="utf-8")
    (case / "tb.v").write_text((ROOT / "sim" / "lut3_tb_template.v").read_text(encoding="utf-8").replace("@@CASE_ID@@", case_id), encoding="utf-8")
    artifacts = {str(path.relative_to(case)): sha256(path) for path in sorted(case.rglob("*")) if path.is_file() and path != case / "case.json"}
    implementation_hashes = {str(path.relative_to(ROOT)): sha256(path) for path in sorted(implementation.iterdir()) if path.is_file()}
    metadata = {"schema_version": 1, "case_id": case_id, "resource_type": "lut3", "top_module": "lut3_test",
                "init_hex": init_hex, "alternate_init_hex": alternate_init_hex, "group_id": group_id, "pattern_index": pattern,
                "init_by_output": init_by_output, "packed_half_by_output": packed_half_by_output,
                "logical_lut_count": 120, "physical_lut_count": 60, "input_gpio": [0, 1, 2], "output_gpio": list(range(48, 168)),
                "group_clb_coordinates": [list(pair) for pair in coordinates], "configuration_bits": 18784, "stimulus_rows": 8,
                "timing_ns": {"config_reset": 100, "config_setup": 5, "config_write": 5, "config_hold": 5, "settle": 100},
                "artifacts": artifacts, "coverage_requirements": REQUIREMENTS,
                "implementation": {"device": "6x6", "route_chan_width": 36, "max_router_iterations": MAX_ROUTER_ITERATIONS,
                                   "clb_count": 15, "physical_lut_count": 60, "physical_half_count": 120,
                                   "placement_algorithm": PLACEMENT_ALGORITHM, "placement_cost": proof["total_cost"],
                                   "work_dir": str(implementation.relative_to(ROOT)), "hashes": implementation_hashes,
                                   "discovery_synthesis_run": discovery_synthesis_run, "discovery_packing_run": discovery_packing_run,
                                   "synthesis_run": synthesis_run, "packing_run": packing_run, "implementation_run": implementation_run}}
    write_json(case / "case.json", metadata)
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--case", choices=CASE_IDS)
    selection.add_argument("--all", action="store_true", help="Generate all eight LUT3 cases (also the default)")
    parser.add_argument("--timeout", type=float, default=300.0)
    args = parser.parse_args()
    require(args.timeout > 0, "Timeout must be positive")
    verify_baseline()
    load_manifest()
    modules = source_modules()
    pads, clbs = source_inventory(modules)
    groups = coordinate_groups(clbs)
    for case_id in ((args.case,) if args.case else CASE_IDS):
        generate_case(case_id, modules, pads, clbs, args.timeout)
    verify_baseline()
    write_json(ROOT / "vectors" / "lut3" / "suite.json", {
        "schema_version": 1, "resource_type": "lut3", "requirements": REQUIREMENTS, "coverage_requirements": REQUIREMENTS,
        "groups": {group: [list(pair) for pair in coordinates] for group, coordinates in groups.items()},
        "cases": [{"case_id": case_id, "init_hex": PATTERNS[index % 4], "alternate_init_hex": PATTERNS[(index + 1) % 4],
                   "group_id": "A" if index < 4 else "B", "pattern_index": index % 4, "path": case_id + "/case.json"}
                  for index, case_id in enumerate(CASE_IDS)]})


if __name__ == "__main__":
    main()
