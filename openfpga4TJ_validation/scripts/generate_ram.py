#!/usr/bin/env python3
"""Generate four fully routed native 3 x 16 x 8 RAM cases on the frozen fabric."""
from __future__ import annotations

import argparse
import shutil
import xml.etree.ElementTree as ET

from common import ROOT, load_manifest, run_logged, sha256, tool_path, verify_baseline, write_json
from coverage_ff import validate_frames
from coverage_ram import logical_rams, packed_rams, ram_inventory, resource_rows
from fabric_support import csv_file, quoted, require, source_inventory, source_modules
from ram_spec import (CASE_IDS, EXPECTED_FIELDS, REQUIREMENTS, RESOURCE_FIELDS, case_spec,
                      comparison_counts, pin_bindings, render_tb, scenario)

MAX_ROUTER_ITERATIONS = 200


def synthesize(case, synthesis, timeout):
    """Keep three native blackboxes; never synthesize RAM into LUTs or flip-flops."""
    lines = ["module ram_test(input clk, input [11:0] waddr, input [11:0] raddr,",
             "                input [23:0] data_in, input [2:0] wen, input [2:0] ren,",
             "                output [23:0] data_out);"]
    for bank in range(3):
        lines.append(f"  (* keep = 1 *) dual_port_ram ram_{bank} (.clk(clk), "
                     f".waddr(waddr[{bank * 4} +: 4]), .raddr(raddr[{bank * 4} +: 4]), "
                     f".d_in(data_in[{bank * 8} +: 8]), .wen(wen[{bank}]), .ren(ren[{bank}]), "
                     f".d_out(data_out[{bank * 8} +: 8]));")
    lines.extend(["endmodule", ""])
    (case / "design.v").write_text("\n".join(lines), encoding="utf-8")
    commands = [f"read_verilog -lib {quoted(ROOT / 'sim' / 'ram_primitive_sim.v')}",
                f"read_verilog {quoted(case / 'design.v')}", "hierarchy -check -top ram_test", "check", "stat",
                f"write_blif {quoted(synthesis / 'design.blif')}",
                f"write_json {quoted(synthesis / 'design.json')}", ""]
    (case / "synthesis.ys").write_text("\n".join(commands), encoding="utf-8")
    for name in ("design.blif", "design.json"):
        (synthesis / name).unlink(missing_ok=True)
    result = run_logged([tool_path("yosys"), "-s", str(case / "synthesis.ys")],
                        synthesis, synthesis / "yosys.log", timeout=timeout)
    logical_rams(synthesis / "design.json")
    return result


def generate_case(case_id, modules, pads, timeout):
    spec = case_spec(case_id)
    case, work = ROOT / "vectors" / "ram" / case_id, ROOT / "work" / "ram" / case_id
    synthesis, implementation = work / "synthesis", work / "implementation"
    for directory in (case, synthesis, implementation):
        directory.mkdir(parents=True, exist_ok=True)
    # A failed generation must not leave an earlier success manifest/configuration usable.
    for name in ("case.json", "design.bit", "resource_map.csv", "frame_map.xml", "architecture_bitstream.xml"):
        (case / name).unlink(missing_ok=True)
    for name in ("design.net", "packed.net", "design.place", "design.route", "architecture_bitstream.xml",
                 "frame_map.xml", "fabric_bitstream.bit", "design.net.post_routing"):
        (implementation / name).unlink(missing_ok=True)
    synthesis_run = synthesize(case, synthesis, timeout)
    constraints, fixes = ET.Element("pin_constraints"), []
    for net, gpio, output in pin_bindings(case_id):
        ET.SubElement(constraints, "set_io", net=net,
                      pin="clk" if net == "clk" else f"gfpga_pad_GPIO_PAD[{gpio}]")
        fixes.append("{} {} {} {}".format("out:" + net if output else net, *pads[gpio]))
    ET.ElementTree(constraints).write(str(case / "pin_constraints.xml"), encoding="utf-8", xml_declaration=True)
    (case / "fix_pins.place").write_text("\n".join(fixes) + "\n", encoding="utf-8")
    shutil.copyfile(case / "fix_pins.place", implementation / "fix_pins.place")
    for destination in (case / "design.blif", implementation / "design.blif"):
        shutil.copyfile(synthesis / "design.blif", destination)
    shutil.copyfile(synthesis / "design.json", case / "design.json")
    arch = ROOT / "baseline" / "arch"
    vpr = (f"vpr {quoted(arch / 'vpr_arch.xml')} {quoted(implementation / 'design.blif')}"
           " --device 6x6 --constant_net_method route --route_chan_width 36")
    (case / "packing.openfpga").write_text(vpr + " --pack\nexit\n", encoding="utf-8")
    packing_run = run_logged([tool_path("openfpga"), "-f", str(case / "packing.openfpga")],
                             implementation, implementation / "packing.log", timeout=timeout)
    shutil.copyfile(implementation / "design.net", implementation / "packed.net")
    banks = packed_rams(implementation / "design.net", logical_rams(synthesis / "design.json"))
    clusters = fixes + ["{} {} {} 0".format(banks[bank].attrib["name"], *spec["bank_coordinates"][bank])
                        for bank in range(3)]
    (case / "fix_clusters.place").write_text("\n".join(clusters) + "\n", encoding="utf-8")
    shutil.copyfile(case / "fix_clusters.place", implementation / "fix_clusters.place")
    commands = [vpr + f" --place --route --max_router_iterations {MAX_ROUTER_ITERATIONS}"
                f" --fix_clusters {quoted(case / 'fix_clusters.place')}",
                f"read_openfpga_arch -f {quoted(arch / 'openfpga_arch.xml')}",
                f"read_openfpga_simulation_setting -f {quoted(arch / 'simulation.xml')}",
                "link_openfpga_arch --sort_gsb_chan_node_in_edges", "check_netlist_naming_conflict --fix",
                "lut_truth_table_fixup", f"build_fabric --compress_routing --load_fabric_key {quoted(arch / 'fabric_key.xml')}",
                "repack", "build_architecture_bitstream --write_file architecture_bitstream.xml",
                "build_fabric_bitstream", "write_fabric_bitstream --file fabric_bitstream.bit --format plain_text",
                "write_fabric_bitstream --file frame_map.xml --format xml", "exit", ""]
    (case / "implementation.openfpga").write_text("\n".join(commands), encoding="utf-8")
    implementation_run = run_logged([tool_path("openfpga"), "-f", str(case / "implementation.openfpga")],
                                    implementation, implementation / "openfpga.log", timeout=timeout)
    require((implementation / "design.route").stat().st_size > 0, "Missing real RAM routing evidence")
    csv_file(case / "resource_map.csv", RESOURCE_FIELDS, resource_rows(implementation, modules, pads, spec))
    frames = validate_frames(implementation / "fabric_bitstream.bit", implementation / "frame_map.xml",
                             implementation / "architecture_bitstream.xml", modules)
    (case / "design.bit").write_text("\n".join(frames) + "\n", encoding="utf-8")
    for name in ("frame_map.xml", "architecture_bitstream.xml"):
        shutil.copyfile(implementation / name, case / name)
    rows = scenario(case_id)
    csv_file(case / "expected.csv", EXPECTED_FIELDS, ([row[field] for field in EXPECTED_FIELDS] for row in rows))
    template = (ROOT / "sim" / "ram_tb_template.v").read_text(encoding="utf-8")
    (case / "tb.v").write_text(render_tb(case_id, template), encoding="utf-8")
    hashes = {str(path.relative_to(ROOT)): sha256(path) for directory in (synthesis, implementation)
              for path in sorted(directory.iterdir()) if path.is_file()}
    artifacts = {str(path.relative_to(case)): sha256(path) for path in sorted(case.rglob("*"))
                 if path.is_file() and path != case / "case.json"}
    metadata = {"schema_version": 1, "case_id": case_id, "resource_type": "ram", "top_module": "ram_test",
                "logical_ram_count": 3, "physical_ram_count": 3, "depth": 16, "data_width": 8, "memory_bits": 384,
                "pins": spec["pins"], "bank_coordinates": spec["bank_coordinates"], "signature_xor": spec["signature_xor"],
                "clock_source": "dedicated fpga_top.clk; clock_gpio is the VPR placement placeholder and TB mirror only",
                "configuration_bits": 18784, "stimulus_rows": len(rows), "comparison_counts": comparison_counts(rows),
                "timing_ns": {"config_reset": 100, "config_setup": 5, "config_write": 5, "config_hold": 5,
                              "settle": 10, "data_setup": 10},
                "artifacts": artifacts, "coverage_requirements": REQUIREMENTS,
                "implementation": {"device": "6x6", "route_chan_width": 36, "max_router_iterations": MAX_ROUTER_ITERATIONS,
                                   "work_dir": str(implementation.relative_to(ROOT)), "hashes": hashes,
                                   "synthesis_run": synthesis_run, "packing_run": packing_run,
                                   "implementation_run": implementation_run}}
    write_json(case / "case.json", metadata)
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--case", choices=CASE_IDS)
    selection.add_argument("--all", action="store_true", help="Generate all four RAM cases (the default)")
    parser.add_argument("--timeout", type=float, default=600.0)
    args = parser.parse_args()
    require(args.timeout > 0, "Timeout must be positive")
    verify_baseline()
    load_manifest()
    modules = source_modules()
    pads, _ = source_inventory(modules)
    ram_inventory(modules)
    suite = ROOT / "vectors" / "ram" / "suite.json"
    suite.unlink(missing_ok=True)
    for case_id in ((args.case,) if args.case else CASE_IDS):
        generate_case(case_id, modules, pads, args.timeout)
    verify_baseline()
    cases = [{"case_id": case_id, **case_spec(case_id), "path": case_id + "/case.json"} for case_id in CASE_IDS]
    write_json(suite, {"schema_version": 1, "resource_type": "ram", "coverage_requirements": REQUIREMENTS, "cases": cases})


if __name__ == "__main__":
    main()
