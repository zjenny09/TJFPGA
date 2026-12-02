#!/usr/bin/env python3
"""Generate the fixed eight-case LUT4 family against the frozen physical fabric."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

from common import ROOT, load_manifest, run_logged, sha256, tool_path, verify_baseline, write_json
from coverage_lut4 import CASE_IDS, INITS, REQUIREMENTS
from fabric_support import csv_file, physical_bits, placements, quoted, require, source_inventory, source_modules

MAP_FIELDS = "logical_lut output_bit output_gpio clb_x clb_y fle physical_path truth_bits mode".split()


def resource_map(implementation, modules, pads, clbs):
    placed = placements(implementation / "design.place")
    for index in range(4):
        require(placed.get(f"a[{index}]") == pads[index], f"Final input pin a[{index}] violates constraint")
    for index in range(120):
        require(placed.get(f"out:y[{index}]") == pads[48 + index], f"Final output pin y[{index}] violates constraint")
    sites = physical_bits(implementation / "architecture_bitstream.xml", modules)
    require(set(sites) == {(x, y, fle) for x, y in clbs for fle in range(4)}, "Bitstream sites differ from fixed fabric inventory")
    packed = ET.parse(implementation / "design.net").getroot()
    rows, used, outputs, occupied_clbs = [], set(), set(), set()
    for cluster in packed.findall("block"):
        if not re.fullmatch(r"clb\[\d+\]", cluster.get("instance", "")):
            continue
        require(cluster.get("name") in placed, "Packed CLB missing final placement")
        x, y, subtile = placed[cluster.attrib["name"]]
        require((x, y) in clbs and subtile == 0, "CLB not at a fixed source site")
        occupied_clbs.add((x, y))
        for fle in cluster.findall("block"):
            match = re.fullmatch(r"fle\[(\d+)\]", fle.get("instance", ""))
            require(match is not None and fle.get("mode") == "n1_lut4", "Every FLE must be occupied in n1_lut4 mode")
            index = int(match.group(1))
            atoms = [node for node in fle.iter("block") if node.get("instance") == "lut[0]"]
            require(len(atoms) == 1, "FLE must contain one logical LUT atom")
            nets = atoms[0].findall("outputs/port")
            require(len(nets) == 1, "Logical LUT output missing")
            output = re.fullmatch(r"y\[(\d+)\]", (nets[0].text or "").strip())
            require(output is not None, "Logical LUT not connected directly to named output")
            bit = int(output.group(1))
            require(0 <= bit < 120 and bit not in outputs, "Duplicate/unexpected output LUT")
            key = (x, y, index)
            require(key in sites and key not in used, "Duplicate or missing physical site")
            path, truth, mode = sites[key]
            require(mode == "0", "Physical LUT is not LUT4 mode")
            used.add(key)
            outputs.add(bit)
            rows.append((f"lut_{bit:03d}", bit, bit + 48, x, y, index, path, truth, mode))
    require(used == set(sites) and outputs == set(range(120)) and occupied_clbs == clbs, "Final packed/placed resource coverage incomplete")
    return sorted(rows, key=lambda row: row[1])


def generate_case(case_id, modules, pads, clbs, timeout):
    init_hex = INITS[CASE_IDS.index(case_id)]
    case = ROOT / "vectors" / "lut4" / case_id
    work = ROOT / "work" / "lut4" / case_id
    synthesis, implementation = work / "synthesis", work / "implementation"
    for directory in (case, synthesis, implementation):
        directory.mkdir(parents=True, exist_ok=True)
    # Remove only this generator's prior outputs: a failed tool must not reuse stale implementation.
    for name in ("design.net", "design.place", "design.route", "architecture_bitstream.xml", "fabric_bitstream.bit"):
        (implementation / name).unlink(missing_ok=True)
    (case / "case.json").unlink(missing_ok=True)
    design = ["module lut4_test(input [3:0] a, output [119:0] y);"]
    design.extend(f"  (* keep = 1 *) \\$lut #(.WIDTH(4), .LUT(16'h{init_hex})) lut_{i:03d} (.A(a), .Y(y[{i}]));" for i in range(120))
    (case / "design.v").write_text("\n".join(design + ["endmodule", ""]), encoding="utf-8")
    mask = (1 << 120) - 1
    init = int(init_hex, 16)
    csv_file(case / "expected.csv", ["step", "input_hex", "expected_hex", "mask_hex"],
             [(i, f"{i:x}", f"{mask if (init >> i) & 1 else 0:030x}", f"{mask:030x}") for i in range(16)])
    bindings = [(f"a[{i}]", i, False) for i in range(4)] + [(f"y[{i}]", 48 + i, True) for i in range(120)]
    constraints = ET.Element("pin_constraints")
    fixes = []
    for net, gpio, output in bindings:
        ET.SubElement(constraints, "set_io", pin=f"gfpga_pad_GPIO_PAD[{gpio}]", net=net)
        fixes.append("{} {} {} {}".format("out:" + net if output else net, *pads[gpio]))
    ET.ElementTree(constraints).write(str(case / "pin_constraints.xml"), encoding="utf-8", xml_declaration=True)
    (case / "fix_pins.place").write_text("\n".join(fixes) + "\n", encoding="utf-8")
    yosys_script = "\n".join([f"read_verilog -icells {quoted(case / 'design.v')}", "hierarchy -check -top lut4_test", "check", "stat",
                                f"write_blif {quoted(synthesis / 'design.blif')}", f"write_json {quoted(synthesis / 'design.json')}", ""])
    (case / "synthesis.ys").write_text(yosys_script, encoding="utf-8")
    synthesis_run = run_logged([tool_path("yosys"), "-s", str(case / "synthesis.ys")], synthesis, synthesis / "yosys.log", timeout=timeout)
    netlist = json.loads((synthesis / "design.json").read_text(encoding="utf-8"))["modules"]["lut4_test"]
    cells = netlist["cells"]
    require(set(cells) == {f"lut_{i:03d}" for i in range(120)} and all(cell["type"] == "$lut" for cell in cells.values()), "Yosys changed the 120 explicit LUT resources")
    for i in range(120):
        cell = cells[f"lut_{i:03d}"]
        require(int(cell["parameters"]["WIDTH"], 2) == 4 and int(cell["parameters"]["LUT"], 2) == init, "Yosys LUT parameters changed")
        require(cell["connections"]["A"] == netlist["ports"]["a"]["bits"] and cell["connections"]["Y"] == [netlist["ports"]["y"]["bits"][i]], "Yosys changed LUT connectivity")
    shutil.copyfile(synthesis / "design.blif", implementation / "design.blif")
    shutil.copyfile(synthesis / "design.blif", case / "design.blif")
    arch = ROOT / "baseline" / "arch"
    commands = [f"vpr {quoted(arch / 'vpr_arch.xml')} {quoted(implementation / 'design.blif')} --device 6x6 --constant_net_method route --route_chan_width 36 --fix_clusters {quoted(case / 'fix_pins.place')}",
                f"read_openfpga_arch -f {quoted(arch / 'openfpga_arch.xml')}",
                f"read_openfpga_simulation_setting -f {quoted(arch / 'simulation.xml')}",
                "link_openfpga_arch --sort_gsb_chan_node_in_edges", "check_netlist_naming_conflict --fix", "lut_truth_table_fixup",
                f"build_fabric --compress_routing --load_fabric_key {quoted(arch / 'fabric_key.xml')}", "repack",
                "build_architecture_bitstream --write_file architecture_bitstream.xml", "build_fabric_bitstream",
                "write_fabric_bitstream --file fabric_bitstream.bit --format plain_text", "exit", ""]
    (case / "implementation.openfpga").write_text("\n".join(commands), encoding="utf-8")
    implementation_run = run_logged([tool_path("openfpga"), "-f", str(case / "implementation.openfpga")], implementation, implementation / "openfpga.log", timeout=timeout)
    require((implementation / "design.route").stat().st_size > 0, "Missing routed implementation")
    rows = resource_map(implementation, modules, pads, clbs)
    csv_file(case / "resource_map.csv", MAP_FIELDS, rows)
    raw = (implementation / "fabric_bitstream.bit").read_text(encoding="utf-8").splitlines()
    frames = [line.strip() for line in raw if line.strip() and not line.lstrip().startswith("//")]
    require(len(frames) == 18784 and all(re.fullmatch(r"[01]{22}", line) for line in frames), "Invalid frame bitstream length/format")
    require(len({line[:21] for line in frames}) == 18784, "Duplicate frame addresses")
    (case / "design.bit").write_text("\n".join(frames) + "\n", encoding="utf-8")
    template = ROOT / "sim" / "lut4_tb_template.v"
    (case / "tb.v").write_text(template.read_text(encoding="utf-8").replace("@@CASE_ID@@", case_id), encoding="utf-8")
    static_names = ["design.v", "design.blif", "design.bit", "expected.csv", "pin_constraints.xml", "fix_pins.place", "resource_map.csv", "synthesis.ys", "implementation.openfpga", "tb.v"]
    artifacts = {name: sha256(case / name) for name in static_names}
    implementation_hashes = {str(path.relative_to(ROOT)): sha256(path) for path in sorted(implementation.iterdir()) if path.is_file()}
    metadata = {"schema_version": 1, "case_id": case_id, "resource_type": "lut4", "top_module": "lut4_test", "init_hex": init_hex,
                "logical_lut_count": 120, "input_gpio": list(range(4)), "output_gpio": list(range(48, 168)),
                "configuration_bits": 18784, "stimulus_rows": 16,
                "timing_ns": {"config_reset": 100, "config_setup": 5, "config_write": 5, "config_hold": 5, "settle": 100},
                "artifacts": artifacts, "coverage_requirements": REQUIREMENTS,
                "implementation": {"device": "6x6", "route_chan_width": 36, "clb_count": 30, "physical_lut_count": 120,
                                   "work_dir": str(implementation.relative_to(ROOT)), "hashes": implementation_hashes,
                                   "synthesis_run": synthesis_run, "implementation_run": implementation_run}}
    write_json(case / "case.json", metadata)
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=CASE_IDS)
    parser.add_argument("--timeout", type=float, default=300.0)
    args = parser.parse_args()
    require(args.timeout > 0, "Timeout must be positive")
    verify_baseline()
    load_manifest()
    modules = source_modules()
    pads, clbs = source_inventory(modules)
    selected = (args.case,) if args.case else CASE_IDS
    for case_id in selected:
        generate_case(case_id, modules, pads, clbs, args.timeout)
    verify_baseline()
    write_json(ROOT / "vectors" / "lut4" / "suite.json", {
        "schema_version": 1, "resource_type": "lut4", "requirements": REQUIREMENTS,
        "cases": [{"case_id": case_id, "init_hex": init, "path": case_id + "/case.json"} for case_id, init in zip(CASE_IDS, INITS)]})


if __name__ == "__main__":
    main()
