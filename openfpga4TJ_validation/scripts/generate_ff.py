#!/usr/bin/env python3
"""Generate four complete 240-FF/XOR serial cases on the unchanged frozen fabric."""
from __future__ import annotations

import argparse
import shutil
import xml.etree.ElementTree as ET

from common import ROOT, load_manifest, run_logged, sha256, tool_path, verify_baseline, write_json
from coverage_ff import MAP_FIELDS, REQUIREMENTS, logical_nets, resource_rows, validate_frames
from fabric_support import csv_file, quoted, require, source_inventory, source_modules
from ff_spec import CASE_IDS, EXPECTED_FIELDS, case_spec, render_tb, scenario

MAX_ROUTER_ITERATIONS = 200


def synthesize(case, synthesis, spec, timeout):
    """Preserve explicitly instantiated cells; never invoke synthesis optimization/ABC."""
    lines = ["module ff_test(input clk, input seed, input toggle, output observed);",
             "  wire [239:0] q;", "  wire [239:0] d;"]
    for stage, index in enumerate(spec["chain_order"]):
        source = "seed" if stage == 0 else f"q[{spec['chain_order'][stage - 1]}]"
        lines.append(f"  (* keep = 1 *) \\$lut #(.WIDTH(2), .LUT(4'h6)) data_{index:03d} (.A({{toggle, {source}}}), .Y(d[{index}]));")
        lines.append(f"  (* keep = 1 *) \\$_DFF_P_ ff_{index:03d} (.C(clk), .D(d[{index}]), .Q(q[{index}]));")
    lines.extend([f"  assign observed = q[{spec['chain_order'][-1]}];", "endmodule", ""])
    (case / "design.v").write_text("\n".join(lines), encoding="utf-8")
    commands = [f"read_verilog -icells {quoted(case / 'design.v')}", "hierarchy -check -top ff_test", "check", "stat",
                f"write_blif {quoted(synthesis / 'design.blif')}", f"write_json {quoted(synthesis / 'design.json')}", ""]
    (case / "synthesis.ys").write_text("\n".join(commands), encoding="utf-8")
    for name in ("design.blif", "design.json"):
        (synthesis / name).unlink(missing_ok=True)
    result = run_logged([tool_path("yosys"), "-s", str(case / "synthesis.ys")], synthesis, synthesis / "yosys.log", timeout=timeout)
    logical_nets(synthesis / "design.json", spec)
    return result


def generate_case(case_id, modules, pads, clbs, timeout):
    spec = case_spec(case_id)
    case = ROOT / "vectors" / "ff" / case_id
    work = ROOT / "work" / "ff" / case_id
    synthesis, implementation = work / "synthesis", work / "implementation"
    for directory in (case, synthesis, implementation):
        directory.mkdir(parents=True, exist_ok=True)
    # Fail closed: no failed command may leave an earlier case manifest/bitstream valid.
    for path in (case / "case.json", case / "design.bit", case / "resource_map.csv",
                 case / "frame_map.xml", case / "architecture_bitstream.xml"):
        path.unlink(missing_ok=True)
    for name in ("design.net", "packed.net", "design.place", "design.route", "architecture_bitstream.xml", "frame_map.xml", "fabric_bitstream.bit"):
        (implementation / name).unlink(missing_ok=True)
    synthesis_run = synthesize(case, synthesis, spec, timeout)
    bindings = [("seed", spec["seed_gpio"]), ("toggle", spec["toggle_gpio"]),
                ("clk", spec["clock_gpio"]), ("observed", spec["output_gpio"])]
    constraints, fixes = ET.Element("pin_constraints"), []
    for net, gpio in bindings:
        # clk's VPR pad is only a placement placeholder: actual hardware uses the dedicated global port.
        ET.SubElement(constraints, "set_io", pin="clk" if net == "clk" else f"gfpga_pad_GPIO_PAD[{gpio}]", net=net)
        fixes.append("{} {} {} {}".format("out:observed" if net == "observed" else net, *pads[gpio]))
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
    packing_run = run_logged([tool_path("openfpga"), "-f", str(case / "packing.openfpga")], implementation, implementation / "packing.log", timeout=timeout)
    shutil.copyfile(implementation / "design.net", implementation / "packed.net")
    commands = [vpr + f" --place --route --max_router_iterations {MAX_ROUTER_ITERATIONS} --fix_clusters {quoted(case / 'fix_pins.place')}",
                f"read_openfpga_arch -f {quoted(arch / 'openfpga_arch.xml')}",
                f"read_openfpga_simulation_setting -f {quoted(arch / 'simulation.xml')}",
                "link_openfpga_arch --sort_gsb_chan_node_in_edges", "check_netlist_naming_conflict --fix", "lut_truth_table_fixup",
                f"build_fabric --compress_routing --load_fabric_key {quoted(arch / 'fabric_key.xml')}", "repack",
                "build_architecture_bitstream --write_file architecture_bitstream.xml", "build_fabric_bitstream",
                "write_fabric_bitstream --file fabric_bitstream.bit --format plain_text",
                "write_fabric_bitstream --file frame_map.xml --format xml", "exit", ""]
    (case / "implementation.openfpga").write_text("\n".join(commands), encoding="utf-8")
    implementation_run = run_logged([tool_path("openfpga"), "-f", str(case / "implementation.openfpga")], implementation, implementation / "openfpga.log", timeout=timeout)
    require((implementation / "design.route").stat().st_size > 0, "Missing real routing evidence")
    mapping = resource_rows(implementation, modules, pads, clbs, spec)
    csv_file(case / "resource_map.csv", MAP_FIELDS, mapping)
    frames = validate_frames(implementation / "fabric_bitstream.bit", implementation / "frame_map.xml",
                             implementation / "architecture_bitstream.xml", modules)
    (case / "design.bit").write_text("\n".join(frames) + "\n", encoding="utf-8")
    for name in ("frame_map.xml", "architecture_bitstream.xml"):
        shutil.copyfile(implementation / name, case / name)
    rows = scenario(case_id)
    csv_file(case / "expected.csv", EXPECTED_FIELDS, ([row[field] for field in EXPECTED_FIELDS] for row in rows))
    template = (ROOT / "sim" / "ff_tb_template.v").read_text(encoding="utf-8")
    (case / "tb.v").write_text(render_tb(case_id, template), encoding="utf-8")
    hashes = {str(path.relative_to(ROOT)): sha256(path) for directory in (synthesis, implementation)
              for path in sorted(directory.iterdir()) if path.is_file()}
    artifacts = {str(path.relative_to(case)): sha256(path) for path in sorted(case.rglob("*"))
                 if path.is_file() and path != case / "case.json"}
    metadata = {"schema_version": 1, "case_id": case_id, "resource_type": "ff", "top_module": "ff_test",
                "physical_ff_count": 240, "logical_ff_count": 240, "logical_lut_count": 240, "physical_lut_count": 120,
                "chain_length": 240, "chain_order": spec["chain_order"], "prbs_seed": spec["prbs_seed"],
                "pins": {key: spec[key] for key in spec if key.endswith("_gpio")},
                "clock_source": "dedicated fpga_top.clk; clock_gpio is the VPR placement placeholder and TB mirror only",
                "configuration_bits": 18784, "stimulus_rows": len(rows),
                "timing_ns": {"config_reset": 100, "config_setup": 5, "config_write": 5, "config_hold": 5, "settle": 10, "data_setup": 10},
                "artifacts": artifacts, "coverage_requirements": REQUIREMENTS,
                "implementation": {"device": "6x6", "route_chan_width": 36, "max_router_iterations": MAX_ROUTER_ITERATIONS,
                                   "clb_count": 30, "fle_count": 120, "physical_ff_count": 240, "logical_lut_count": 240,
                                   "registered_output_mux_path_id": 0, "work_dir": str(implementation.relative_to(ROOT)),
                                   "hashes": hashes, "synthesis_run": synthesis_run, "packing_run": packing_run,
                                   "implementation_run": implementation_run}}
    write_json(case / "case.json", metadata)
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--case", choices=CASE_IDS)
    selection.add_argument("--all", action="store_true", help="Generate all four FF cases (the default)")
    parser.add_argument("--timeout", type=float, default=600.0)
    args = parser.parse_args()
    require(args.timeout > 0, "Timeout must be positive")
    verify_baseline()
    load_manifest()
    modules = source_modules()
    pads, clbs = source_inventory(modules)
    for case_id in ((args.case,) if args.case else CASE_IDS):
        generate_case(case_id, modules, pads, clbs, args.timeout)
    verify_baseline()
    cases = []
    for case_id in CASE_IDS:
        spec = case_spec(case_id)
        cases.append({"case_id": case_id, "chain_order": spec["chain_order"],
                      "pins": {key: spec[key] for key in spec if key.endswith("_gpio")},
                      "prbs_seed": spec["prbs_seed"], "path": case_id + "/case.json"})
    write_json(ROOT / "vectors" / "ff" / "suite.json", {"schema_version": 1, "resource_type": "ff",
               "requirements": REQUIREMENTS, "coverage_requirements": REQUIREMENTS, "cases": cases})


if __name__ == "__main__":
    main()
