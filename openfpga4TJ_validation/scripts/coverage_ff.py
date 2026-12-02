"""Fail-closed, vector-based FF coverage from actual packed/placed/source evidence."""
from __future__ import annotations

import csv
import itertools
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from common import ROOT, sha256
from coverage_lut3 import half_binding
from fabric_support import descend, physical_bits, placements, require, source_inventory, source_modules
from ff_spec import (ACTUAL_FIELDS, CASE_IDS, EXPECTED_FIELDS, FF_COUNT, MASK, OBS_FIELDS,
                     case_spec, next_data, scenario)

MAP_FIELDS = RESOURCE_FIELDS = "logical_ff chain_stage logical_net clb_x clb_y fle half physical_path lut_path mode output_mux_path_id".split()
LIMITS = ["No timing signoff", "No ATPG fault coverage", "No exhaustive sequential-state coverage",
          "No transition-delay or coupling-fault coverage"]
REQUIREMENTS = {"cases": 4, "physical_ffs": 240, "physical_sites": 120, "clb_tiles": 30,
                "logical_ffs_per_case": 240, "xor_luts_per_case": 240, "chain_length": 240,
                "normal_capture_transitions": ["00", "01", "10", "11"],
                "per_ff": ["level_0", "level_1", "capture_00", "capture_01", "capture_10", "capture_11",
                           "meaningful_hold_low", "meaningful_hold_high", "falling_hold",
                           "async_set_low", "async_reset_low", "reset_set_priority_low"],
                "serial_oracle": "independent 240-bit stage-ordered state machine", "mode": 1,
                "output_mux_path_id": 0}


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


def logical_nets(json_path, spec):
    module = json.loads(Path(json_path).read_text(encoding="utf-8"))["modules"]["ff_test"]
    cells, ports = module["cells"], module["ports"]
    require(set(cells) == {f"ff_{index:03d}" for index in range(240)} | {f"data_{index:03d}" for index in range(240)},
            "Synthesis must preserve exactly 240 FF and 240 XOR LUT cells")
    q, d = module["netnames"]["q"]["bits"], module["netnames"]["d"]["bits"]
    require(len(q) == len(d) == 240 and len(set(q + d)) == 480, "FF data/state wires must be distinct")
    require(ports["observed"]["bits"] == [q[spec["chain_order"][-1]]], "Tail output alias differs")
    for stage, index in enumerate(spec["chain_order"]):
        ff, lut = cells[f"ff_{index:03d}"], cells[f"data_{index:03d}"]
        require(ff["type"] == "$_DFF_P_" and ff["connections"] == {"C": ports["clk"]["bits"], "D": [d[index]], "Q": [q[index]]},
                "Explicit positive-edge FF connectivity changed")
        previous = ports["seed"]["bits"] if stage == 0 else [q[spec["chain_order"][stage - 1]]]
        require(lut["type"] == "$lut" and int(lut["parameters"]["WIDTH"], 2) == 2
                and int(lut["parameters"]["LUT"], 2) == 6
                and lut["connections"] == {"A": previous + ports["toggle"]["bits"], "Y": [d[index]]},
                "Explicit XOR data LUT connectivity changed")
    # BLIF may retain q[tail] plus a .names alias to observed, or use the port alias.
    return {**{f"q[{index}]": index for index in range(240)}, "observed": spec["chain_order"][-1]}


def packed_clusters(path):
    clusters = [node for node in ET.parse(path).getroot().findall("block") if re.fullmatch(r"clb\[\d+\]", node.get("instance", ""))]
    require(len(clusters) == 30 and len({node.get("name") for node in clusters}) == 30, "Exactly 30 packed CLBs required")
    return clusters


def _mux_sites(xml_path, modules):
    sites = {}
    for block in ET.parse(xml_path).getroot().iter("bitstream_block"):
        match = re.fullmatch(r"mem_fabric_out_([01])", block.get("name", ""))
        if not match:
            continue
        hierarchy = [node.attrib["name"] for node in block.findall("hierarchy/instance")]
        require(hierarchy[0] == "fpga_top", "Missing mux root hierarchy")
        parent, half = hierarchy[1:-1], int(match[1])
        descend(modules, hierarchy[1:])
        parent_module = descend(modules, parent)
        instances = modules[parent_module]
        muxes = [(name, ports) for name, (kind, ports) in instances.items()
                 if kind == "mux_1level_tapbuf_size2" and re.search(r"\.out\s*\(\s*fabric_out\[" + str(half) + r"\]\s*\)", ports)]
        require(len(muxes) == 1, "Physical output mux ambiguous")
        binding = re.search(r"\.in\s*\(\s*\{\s*(\w+)_ff_Q\s*,", muxes[0][1])
        require(binding is not None, "Registered path is not actual source mux input zero")
        wrapper = binding[1]
        require(wrapper in instances, "Source FF wrapper missing")
        ff_module = instances[wrapper][0]
        leaves = [name for name, (kind, _) in modules[ff_module].items() if kind == "DFFSRQ"]
        require(len(leaves) == 1, "Physical FF primitive ambiguous")
        ff_path = ".".join(parent + [wrapper, leaves[0]])
        require(descend(modules, parent + [wrapper, leaves[0]]) == "DFFSRQ", "Missing actual FF primitive")
        tile = re.fullmatch(r"grid_clb_(\d+)__(\d+)_", parent[0])
        fles = [re.fullmatch(r"logical_tile_clb_mode_default__fle_(\d+)", part) for part in parent]
        fles = [entry for entry in fles if entry]
        require(tile is not None and len(fles) == 1, "Unrecognized physical FF site")
        key = tuple(map(int, tile.groups())) + (int(fles[0][1]), half)
        require(key not in sites, "Duplicate FF mux site")
        bits = block.find("bitstream")
        require(bits is not None and bits.get("path_id") == "0", "FF registered output path not selected")
        inputs = {node.get("id"): node.get("net_name") for node in block.findall("input_nets/path")}
        outputs = [node.get("net_name") for node in block.findall("output_nets/path")]
        require(inputs.get("0") not in (None, "unmapped", "open") and outputs == [inputs["0"]], "Registered mux net evidence missing")
        sites[key] = (ff_path, inputs["0"])
    require(len(sites) == 240, "Exactly 240 actual registered FF output muxes required")
    return sites


def resource_rows(implementation, modules, pads, clbs, spec):
    implementation = Path(implementation)
    names = logical_nets(implementation.parent / "synthesis" / "design.json", spec)
    stage_by_id = {index: stage for stage, index in enumerate(spec["chain_order"])}
    placed = placements(implementation / "design.place")
    for net, gpio in (("seed", spec["seed_gpio"]), ("toggle", spec["toggle_gpio"]),
                      ("clk", spec["clock_gpio"]), ("out:observed", spec["output_gpio"])):
        require(placed.get(net) == pads[gpio], "Final IO placement differs from source-derived constraint")
    require(sha256(implementation / "design.net") == sha256(implementation / "packed.net"), "Packed netlist changed during implementation")
    lut_sites = physical_bits(implementation / "architecture_bitstream.xml", modules)
    mux_sites = _mux_sites(implementation / "architecture_bitstream.xml", modules)
    require(set(lut_sites) == {(x, y, fle) for x, y in clbs for fle in range(4)}, "LUT inventory differs from source")
    arch = ET.parse(ROOT / "baseline" / "arch" / "openfpga_arch.xml").getroot()
    annotations = [node for node in arch.findall("pb_type_annotations/pb_type") if node.get("name") == "clb.fle[n2_lut3].lut3inter.ble3.ff"]
    require(len(annotations) == 1 and annotations[0].get("physical_pb_type_name") == "clb.fle[physical].fabric.ff"
            and not any(key.startswith("physical_pb_type_index") for key in annotations[0].attrib), "Unexpected FF physical-index binding")
    halves = half_binding()
    rows, occupied, logical, paths = [], set(), set(), set()
    for cluster in packed_clusters(implementation / "design.net"):
        x, y, subtile = placed[cluster.attrib["name"]]
        require((x, y) in clbs and subtile == 0 and (x, y) not in occupied, "Duplicate/outside CLB placement")
        occupied.add((x, y))
        fles = cluster.findall("block")
        require(len(fles) == 4 and {node.get("instance") for node in fles} == {f"fle[{i}]" for i in range(4)}, "Incomplete packed CLB")
        for fle in fles:
            require(fle.get("mode") == "n2_lut3", "All FLEs must use n2_lut3")
            fle_index = int(re.fullmatch(r"fle\[(\d+)\]", fle.attrib["instance"])[1])
            intermediates = fle.findall("block")
            require(len(intermediates) == 1 and intermediates[0].get("instance") == "lut3inter[0]", "Unexpected packed intermediate")
            bles = intermediates[0].findall("block")
            require(len(bles) == 2 and {node.get("instance") for node in bles} == {"ble3[0]", "ble3[1]"}, "Both FF halves required")
            for ble in bles:
                half = halves[int(re.fullmatch(r"ble3\[([01])\]", ble.attrib["instance"])[1])]
                ff = [node for node in ble.findall("block") if node.get("instance") == "ff[0]" and node.get("name") != "open"]
                luts = [node for node in ble.iter("block") if node.get("instance") == "lut[0]" and node.get("name") != "open"]
                require(len(ff) == len(luts) == 1, "Each ble3 must contain one real FF and one data LUT")
                net = (ff[0].findtext("outputs/port[@name='Q']") or "").strip()
                require(net in names, "Packed FF output not identifiable from Yosys alias evidence")
                index = names[net]
                require(index not in logical and (luts[0].findtext("outputs/port") or "").strip() == f"d[{index}]", "Packed FF/LUT pairing differs")
                require((ble.findtext("outputs/port") or "").strip() == "ff[0].Q[0]->mux1", "Packed output bypasses FF")
                path, mapped_net = mux_sites[(x, y, fle_index, half)]
                lut_path, _, mode = lut_sites[(x, y, fle_index)]
                require(mapped_net == net and mode == "1" and path not in paths, "Physical registered net/mode mismatch")
                logical.add(index)
                paths.add(path)
                rows.append((f"ff_{index:03d}", stage_by_id[index], net, x, y, fle_index, half, path, lut_path, mode, 0))
    require(occupied == clbs and logical == set(range(240)) and len(paths) == 240, "Incomplete FF physical coverage")
    return sorted(rows, key=lambda row: row[1])


def validate_frames(bit_path, frame_path, architecture_path, modules):
    frames = [line.strip() for line in Path(bit_path).read_text(encoding="utf-8").splitlines()
              if line.strip() and not line.lstrip().startswith("//")]
    require(len(frames) == 18784 and all(re.fullmatch(r"[01]{22}", line) for line in frames), "Invalid frame bitstream")
    by_address = {line[:21]: line[21] for line in frames}
    require(len(by_address) == 18784, "Duplicate frame address")
    architecture = {}
    for block in ET.parse(architecture_path).getroot().iter("bitstream_block"):
        bits = block.findall("bitstream/bit")
        if not bits:
            continue
        hierarchy = [entry.attrib["name"] for entry in block.findall("hierarchy/instance")]
        require(hierarchy and hierarchy[0] == "fpga_top", "Invalid memory hierarchy")
        descend(modules, hierarchy[1:])
        for bit in bits:
            path = ".".join(hierarchy) + "." + bit.attrib["memory_port"]
            require(path not in architecture, "Duplicate architecture memory path")
            architecture[path] = bit.attrib["value"]
    seen_addresses, seen_paths = set(), set()
    for bit in ET.parse(frame_path).getroot().iter("bit"):
        frame = bit.find("frame")
        require(frame is not None, "Missing real frame address")
        address, path, value = frame.get("address"), bit.get("path"), bit.get("value")
        require(address in by_address and address not in seen_addresses and path not in seen_paths
                and by_address[address] == value == architecture.get(path), "Bit/frame/architecture memory disagreement")
        seen_addresses.add(address)
        seen_paths.add(path)
    require(len(seen_addresses) == len(seen_paths) == len(architecture) == 18784, "Incomplete real memory address map")
    return frames


def _vector(text):
    require(re.fullmatch(r"[0-9a-fA-F]{60}", text or "") is not None, "Unknown or wrong-width FF vector")
    return int(text, 16)


def case_coverage(case_dir, result_dir):
    case_dir, result_dir = Path(case_dir), Path(result_dir)
    report = {"pass": False, "errors": [], "requirements": REQUIREMENTS, "limits": LIMITS, "physical_ffs": {}}
    try:
        metadata = json.loads((case_dir / "case.json").read_text(encoding="utf-8"))
        case_id = metadata["case_id"]
        report["case_id"] = case_id
        spec, oracle = case_spec(case_id), scenario(case_id)
        require(metadata["resource_type"] == "ff" and metadata["top_module"] == "ff_test", "Unexpected FF family/top")
        require(metadata["chain_order"] == spec["chain_order"] and metadata["pins"] == {key: spec[key] for key in spec if key.endswith("_gpio")}
                and metadata["prbs_seed"] == spec["prbs_seed"], "Wrong case permutation/pins/PRBS")
        require(all(metadata[key] == 240 for key in ("physical_ff_count", "logical_ff_count", "chain_length", "logical_lut_count"))
                and metadata["configuration_bits"] == 18784 and metadata["stimulus_rows"] == len(oracle)
                and metadata["coverage_requirements"] == REQUIREMENTS, "Wrong FF resource/stimulus declarations")
        delivered = {str(path.relative_to(case_dir)) for path in case_dir.rglob("*") if path.is_file() and path.name != "case.json"}
        require(set(metadata["artifacts"]) == delivered, "All case artifacts must be hashed")
        for name, digest in metadata["artifacts"].items():
            require(_inside(case_dir / name, case_dir) and sha256(case_dir / name) == digest, f"Changed/outside artifact: {name}")
        implementation = ROOT / metadata["implementation"]["work_dir"]
        require(implementation.resolve() == (ROOT / "work" / "ff" / case_id / "implementation").resolve(), "Unexpected implementation evidence location")
        hashes = metadata["implementation"]["hashes"]
        for name in ("design.net", "packed.net", "design.place", "design.route", "architecture_bitstream.xml", "frame_map.xml", "fabric_bitstream.bit"):
            require(str((implementation / name).relative_to(ROOT)) in hashes, "Missing required implementation hash")
        for name in ("design.json", "design.blif"):
            require(str((implementation.parent / "synthesis" / name).relative_to(ROOT)) in hashes, "Missing synthesis evidence hash")
        for name, digest in hashes.items():
            require(_inside(ROOT / name, implementation.parent) and sha256(ROOT / name) == digest, f"Changed implementation evidence: {name}")
        modules = source_modules()
        pads, clbs = source_inventory(modules)
        mapping = list(_rows(case_dir / "resource_map.csv", MAP_FIELDS))
        reconstructed = resource_rows(implementation, modules, pads, clbs, spec)
        require(mapping == [dict(zip(MAP_FIELDS, map(str, row))) for row in reconstructed], "Resource map differs from actual source/packed/placed/XML evidence")
        validate_frames(case_dir / "design.bit", implementation / "frame_map.xml", implementation / "architecture_bitstream.xml", modules)
        masks = {key: 0 for key in REQUIREMENTS["per_ff"]}
        event_masks = {key: {} for key in masks}

        def record(key, vector):
            masks[key] |= vector
            if vector:
                frequencies = event_masks[key]
                frequencies[vector] = frequencies.get(vector, 0) + 1

        previous_q, previous_d = 0, 0
        previous = dict(clk=0, set=0, reset=0)
        sentinel = object()
        rows = itertools.zip_longest(oracle, _rows(case_dir / "expected.csv", EXPECTED_FIELDS),
                                     _rows(result_dir / "actual.csv", ACTUAL_FIELDS),
                                     _rows(result_dir / "observed_ffs.csv", OBS_FIELDS), fillvalue=sentinel)
        count = 0
        for expected, delivered_row, actual, observed in rows:
            require(all(row is not sentinel for row in (expected, delivered_row, actual, observed)), "Missing/excess trace rows")
            require(delivered_row == {key: str(expected[key]) for key in EXPECTED_FIELDS}, "Golden CSV differs from independent oracle")
            for key in ACTUAL_FIELDS:
                if key not in ("actual_hex", "match"):
                    require(actual[key] == str(expected[key]), f"Actual stimulus/oracle field differs: {key}")
            require(actual["actual_hex"] == expected["expected_hex"] and actual["match"] == "1", "External serial oracle comparison failed")
            require(observed["step"] == str(count), "Observation order differs")
            vectors = {key: _vector(observed[key]) for key in OBS_FIELDS if key != "step"}
            q, d, pre_q, pre_d = (vectors[key] for key in ("q_hex", "d_hex", "pre_q_hex", "pre_d_hex"))
            require(q == int(expected["expected_state_hex"], 16), "Observed FF state differs from independent oracle")
            require(d == next_data(q, expected["seed"], expected["toggle"]), "Physical D differs from actual XOR-chain equation")
            for command, vector in (("clk", "clk_hex"), ("set", "set_hex"), ("reset", "reset_hex")):
                require(vectors[vector] == (MASK if expected[command] else 0), "Physical FF global control mismatch")
            assertion = (expected["set"] and not previous["set"]) or (expected["reset"] and not previous["reset"])
            rising = expected["clk"] and not previous["clk"]
            # Pre-probes occur after control/data settle, before applying this row's clock.
            settled_q = (0 if expected["reset"] else MASK) if assertion else previous_q
            require(pre_q == settled_q and pre_d == next_data(pre_q, expected["seed"], expected["toggle"]), "Pre-edge FF/D observations disagree with circuit semantics")
            record("level_0", MASK ^ q)
            record("level_1", q)
            if rising and not expected["set"] and not expected["reset"]:
                require(q == pre_d, "Normal positive edge did not capture physical D")
                for before, after in ((0, 0), (0, 1), (1, 0), (1, 1)):
                    record(f"capture_{before}{after}", (pre_q if before else MASK ^ pre_q) & (q if after else MASK ^ q))
            if not rising and not assertion and not expected["set"] and not expected["reset"]:
                require(q == previous_q, "FF changed without active edge/asynchronous assertion")
                if expected["clk"] == previous["clk"]:
                    record("meaningful_hold_high" if expected["clk"] else "meaningful_hold_low", d ^ previous_d)
                if previous["clk"] and not expected["clk"]:
                    record("falling_hold", MASK)
            if not expected["clk"] and assertion:
                if expected["reset"]:
                    require(q == 0, "Asynchronous reset/priority failed")
                    record("reset_set_priority_low" if expected["set"] else "async_reset_low", MASK)
                elif expected["set"]:
                    require(q == MASK, "Asynchronous set failed")
                    record("async_set_low", MASK)
            previous_q, previous_d, previous = q, d, expected
            count += 1
        require(count == len(oracle), "Incomplete FF stimulus")
        for key, value in masks.items():
            require(value == MASK, f"Coverage {key}: {bin(value).count('1')}/240 physical FFs")
        report["physical_ffs"] = {row["physical_path"]: {"chain_stage": int(row["chain_stage"]), "logical_ff": row["logical_ff"],
                                                              **{key: sum(frequency for vector, frequency in frequencies.items()
                                                                          if (vector >> int(row["chain_stage"])) & 1)
                                                                 for key, frequencies in event_masks.items()}}
                                  for row in mapping}
        report.update({"pass": True, "physical_ff_count": 240, "physical_site_count": 120, "clb_tile_count": 30,
                       "gpio_bit_comparisons_passed": count, "state_bit_comparisons_passed": count * 240,
                       "stimulus_rows": count, "coverage_counts": {key: bin(value).count("1") for key, value in masks.items()},
                       "bitstream_sha256": sha256(case_dir / "design.bit")})
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ET.ParseError) as error:
        report["errors"].append(str(error))
    return report


def suite_coverage(root, case_results):
    root = Path(root)
    errors, reports, paths, bitstreams = [], {}, set(), set()
    if set(case_results) != set(CASE_IDS):
        errors.append("Suite requires exactly four FF case results")
    for case_id in CASE_IDS:
        try:
            result = case_results.get(case_id, {})
            require(result.get("pass") is True and result.get("status") == "pass", "Run did not pass")
            result_dir = root / result["result_dir"]
            require(_inside(result_dir, root / "results" / "ff" / case_id), "Result path outside named FF case")
            report = case_coverage(root / "vectors" / "ff" / case_id, result_dir)
            reports[case_id] = report
            require(report["pass"], "; ".join(report["errors"]))
            current = set(report["physical_ffs"])
            require(not paths or current == paths, "Cases do not cover the same full 240-FF fabric")
            paths.update(current)
            bitstreams.add(report["bitstream_sha256"])
        except (OSError, ValueError, KeyError, TypeError) as error:
            errors.append(f"{case_id}: {error}")
    if len(paths) != 240 or len(bitstreams) != 4:
        errors.append("All 240 physical FFs and four distinct real configurations are required")
    return {"pass": not errors, "errors": errors, "requirements": REQUIREMENTS, "limits": LIMITS,
            "passed_cases": sum(report["pass"] for report in reports.values()), "physical_ff_count": len(paths),
            "physical_site_count": 120 if len(paths) == 240 else 0, "clb_tile_count": 30 if len(paths) == 240 else 0,
            "distinct_bitstreams": len(bitstreams), "case_coverage": reports,
            "gpio_bit_comparisons_passed": sum(report.get("gpio_bit_comparisons_passed", 0) for report in reports.values()),
            "state_bit_comparisons_passed": sum(report.get("state_bit_comparisons_passed", 0) for report in reports.values())}
