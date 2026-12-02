"""Fail-closed dual-LUT3 coverage from real packing, SRAM, GPIO and leaf observations."""
from __future__ import annotations

import csv
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from common import ROOT, sha256
from fabric_support import physical_bits, placements, require, source_inventory, source_modules

CASE_IDS = tuple(f"lut3_{i:03d}" for i in range(1, 9))
PATTERNS = ("B2", "D4", "E8", "71")
LIMITS = ["No transition fault coverage", "No coupling fault coverage", "No ATPG fault coverage", "No timing signoff"]
REQUIREMENTS = {"cases": 8, "physical_sites": 120, "physical_halves": 240, "clb_tiles": 30,
                "truth_bits": 1920, "truth_bit_state_pairs": 3840,
                "input_combinations_per_half": 8, "mode": 1,
                "per_case": {"physical_sites": 60, "physical_halves": 120, "clb_tiles": 15,
                             "gpio_rows": 8, "gpio_bit_comparisons": 960}}
MAP_FIELDS = "logical_lut output_bit output_gpio clb_x clb_y fle physical_path truth_bits mode half".split()


def expected_word(init_by_output, step):
    require(len(init_by_output) == 120 and step in range(8), "Invalid LUT3 oracle declaration")
    return sum(((int(init, 16) >> step) & 1) << bit for bit, init in enumerate(init_by_output))


def coordinate_groups(clbs):
    groups = {group: sorted((x, y) for x, y in clbs if (x + y) % 2 == parity)
              for parity, group in enumerate(("A", "B"))}
    require(all(len(group) == 15 for group in groups.values()), "Frozen fabric must have two 15-CLB parity groups")
    require(set(groups["A"]).isdisjoint(groups["B"]) and set(groups["A"]) | set(groups["B"]) == clbs,
            "CLB parity groups must partition the frozen fabric")
    return groups


def half_binding():
    """Derive ble3-index to physical output index from the frozen binding, not output parity."""
    arch = ET.parse(ROOT / "baseline" / "arch" / "openfpga_arch.xml").getroot()
    entries = [node for node in arch.findall("pb_type_annotations/pb_type")
               if node.get("name") == "clb.fle[n2_lut3].lut3inter.ble3.lut3"]
    require(len(entries) == 1, "Missing/ambiguous LUT3 physical binding")
    entry = entries[0]
    require(entry.get("physical_pb_type_name") == "clb.fle[physical].fabric.frac_logic.frac_lut4"
            and entry.get("mode_bits") == "1" and entry.get("physical_pb_type_index_factor") == "0.5",
            "Unexpected LUT3 physical site/mode/index binding")
    ports = {port.get("name"): port for port in entry.findall("port")}
    require(ports["in"].get("physical_mode_port") == "in[0:2]", "Unexpected LUT3 physical input binding")
    output = ports["out"]
    match = re.fullmatch(r"lut3_out\[(\d+):(\d+)\]", output.get("physical_mode_port", ""))
    require(match is not None and match[1] == match[2], "LUT3 binding must select one physical output")
    base, rotate = int(match[1]), int(output.attrib["physical_mode_pin_rotate_offset"])
    halves = {index: base + index * rotate for index in range(2)}
    require(set(halves.values()) == {0, 1}, "LUT3 binding does not cover both physical halves")
    model = next(node for node in arch.findall("circuit_library/circuit_model") if node.get("name") == "frac_lut4")
    outputs = [node for node in model.findall("port") if node.get("prefix") == "lut3_out"]
    require(len(outputs) == 1 and outputs[0].get("size") == "2" and outputs[0].get("lut_frac_level") == "3"
            and outputs[0].get("lut_output_mask") == "0,1", "Unexpected physical LUT3 output layout")
    return halves


def packed_clusters(net_path):
    clusters = [node for node in ET.parse(net_path).getroot().findall("block")
                if re.fullmatch(r"clb\[\d+\]", node.get("instance", ""))]
    require(len(clusters) == 15 and len({node.get("name") for node in clusters}) == 15,
            "Actual packing must contain exactly 15 distinct CLB clusters")
    return clusters


def packed_topology(net_path):
    """Return actual cluster/FLE/ble3-to-output identities, independent of truth values."""
    topology, outputs = [], set()
    for cluster in packed_clusters(net_path):
        fles = cluster.findall("block")
        require(len(fles) == 4 and {fle.get("instance") for fle in fles} == {f"fle[{i}]" for i in range(4)},
                "Each discovery/final cluster must have four complete FLEs")
        for fle in fles:
            require(fle.get("mode") == "n2_lut3", "Every packed FLE must use dual-LUT3 mode")
            index = int(re.fullmatch(r"fle\[(\d+)\]", fle.attrib["instance"])[1])
            inters = fle.findall("block")
            require(len(inters) == 1 and inters[0].get("instance") == "lut3inter[0]", "Unexpected LUT3 packing hierarchy")
            bles = inters[0].findall("block")
            require(len(bles) == 2 and {ble.get("instance") for ble in bles} == {"ble3[0]", "ble3[1]"},
                    "Every packed FLE must contain both ble3")
            for ble in bles:
                ble_index = int(re.fullmatch(r"ble3\[(\d+)\]", ble.attrib["instance"])[1])
                atoms = [node for node in ble.iter("block") if node.get("instance") == "lut[0]"]
                require(len(atoms) == 1, "Every packed half must have one LUT atom")
                ports = atoms[0].findall("outputs/port")
                require(len(ports) == 1, "Packed LUT atom output missing")
                match = re.fullmatch(r"y\[(\d+)\]", (ports[0].text or "").strip())
                require(match is not None, "Packed LUT must drive a direct named output")
                bit = int(match[1])
                require(bit in range(120) and bit not in outputs, "Duplicate/unexpected packed output")
                outputs.add(bit)
                topology.append((cluster.attrib["name"], index, ble_index, bit))
    require(outputs == set(range(120)) and len(topology) == 120, "Incomplete packed LUT3 topology")
    return sorted(topology)


def resource_rows(implementation, modules, pads, clbs, group_coordinates):
    """Reconstruct all 120 logical channels through actual packed ble3 and physical SRAM XML."""
    implementation = Path(implementation)
    placed = placements(implementation / "design.place")
    fixes = placements(implementation / "fix_clusters.place")
    for index in range(3):
        require(placed.get(f"a[{index}]") == fixes.get(f"a[{index}]") == pads[index], "Final input pin violates source-derived constraint")
    for index in range(120):
        require(placed.get(f"out:y[{index}]") == fixes.get(f"out:y[{index}]") == pads[48 + index], "Final output pin violates source-derived constraint")
    require(sha256(implementation / "design.net") == sha256(implementation / "packed.net"), "Place/route changed the packed cluster netlist")
    sites = physical_bits(implementation / "architecture_bitstream.xml", modules)
    require(set(sites) == {(x, y, fle) for x, y in clbs for fle in range(4)}, "SRAM sites differ from frozen source inventory")
    halves = half_binding()
    rows, channels, outputs, occupied, names = [], set(), set(), set(), set()
    for cluster in packed_clusters(implementation / "design.net"):
        name = cluster.attrib["name"]
        names.add(name)
        require(name in placed and placed[name] == fixes.get(name), "Packed CLB violates exact fixed-group placement")
        x, y, subtile = placed[name]
        require((x, y) in group_coordinates and subtile == 0 and (x, y) not in occupied, "CLB outside requested group or duplicate location")
        occupied.add((x, y))
        fles = cluster.findall("block")
        require({fle.get("instance") for fle in fles} == {f"fle[{i}]" for i in range(4)} and len(fles) == 4,
                "Each packed CLB must contain exactly four occupied FLEs")
        for fle in fles:
            require(fle.get("mode") == "n2_lut3", "Every used FLE must be in n2_lut3 mode")
            fle_index = int(re.fullmatch(r"fle\[(\d+)\]", fle.attrib["instance"])[1])
            key = (x, y, fle_index)
            path, truth, mode = sites[key]
            require(mode == "1", "Physical FLE is not in LUT3 mode")
            inters = fle.findall("block")
            require(len(inters) == 1 and inters[0].get("instance") == "lut3inter[0]", "Unexpected packed LUT3 intermediate hierarchy")
            bles = inters[0].findall("block")
            require(len(bles) == 2 and {ble.get("instance") for ble in bles} == {"ble3[0]", "ble3[1]"}, "Both ble3 halves must be occupied")
            for ble in bles:
                ble_index = int(re.fullmatch(r"ble3\[(\d+)\]", ble.attrib["instance"])[1])
                half = halves[ble_index]
                require((key, half) not in channels, "Duplicate packed physical half")
                luts = [node for node in ble.iter("block") if node.get("instance") == "lut[0]"]
                require(len(luts) == 1, "Each ble3 must contain one real logical LUT atom")
                require(all(node.get("name") == "open" for node in ble.findall("block") if node.get("instance") == "ff[0]"),
                        "Registered LUT3 outputs are not allowed")
                ports = luts[0].findall("outputs/port")
                require(len(ports) == 1, "Missing packed logical LUT output")
                match = re.fullmatch(r"y\[(\d+)\]", (ports[0].text or "").strip())
                require(match is not None, "LUT3 must directly drive a named output")
                bit = int(match[1])
                require(bit in range(120) and bit not in outputs, "Duplicate/unexpected logical output")
                channels.add((key, half))
                outputs.add(bit)
                rows.append((f"lut_{bit:03d}", bit, 48 + bit, x, y, fle_index, path, truth, mode, half))
    require(occupied == set(group_coordinates) and outputs == set(range(120)) and len(channels) == 120,
            "Incomplete fixed-group packing/placement coverage")
    require(set(fixes) == names | {f"a[{i}]" for i in range(3)} | {f"out:y[{i}]" for i in range(120)},
            "Combined placement constraints contain missing or extraneous clusters")
    return sorted(rows, key=lambda row: row[1])


def _rows(path, fields=None):
    with Path(path).open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        if fields is not None:
            require(reader.fieldnames == fields, f"Unexpected CSV columns: {path}")
        rows = list(reader)
        require(all(None not in row and all(value is not None for value in row.values()) for row in rows), f"Malformed CSV rows: {path}")
        return rows


def _inside(path, directory):
    try:
        Path(path).resolve().relative_to(Path(directory).resolve())
        return True
    except ValueError:
        return False


def _binary(value, width):
    return re.fullmatch(r"[01]{%d}" % width, value or "") is not None


def case_coverage(case_dir: Path, result_dir: Path) -> dict:
    case_dir, result_dir = Path(case_dir), Path(result_dir)
    report = {"pass": False, "errors": [], "physical_sites": {}, "physical_halves": {}, "bit_states": [],
              "limits": LIMITS, "requirements": REQUIREMENTS}
    try:
        metadata = json.loads((case_dir / "case.json").read_text(encoding="utf-8"))
        case_id = metadata["case_id"]
        report["case_id"] = case_id
        require(case_id in CASE_IDS and metadata["resource_type"] == "lut3", "Unexpected LUT3 case/family")
        number = CASE_IDS.index(case_id)
        group_id, pattern = ("A" if number < 4 else "B"), number % 4
        require(metadata["group_id"] == group_id and metadata["pattern_index"] == pattern
                and metadata["init_hex"] == PATTERNS[pattern] and metadata["alternate_init_hex"] == PATTERNS[(pattern + 1) % 4],
                "Wrong LUT3 group/pattern family member")
        require(metadata["top_module"] == "lut3_test" and metadata["logical_lut_count"] == 120 and metadata["physical_lut_count"] == 60
                and metadata["input_gpio"] == [0, 1, 2] and metadata["output_gpio"] == list(range(48, 168))
                and metadata["stimulus_rows"] == 8 and metadata["configuration_bits"] == 18784
                and metadata["coverage_requirements"] == REQUIREMENTS, "LUT3 metadata requirements differ")
        init_by_output, packed_half_by_output = metadata["init_by_output"], metadata["packed_half_by_output"]
        require(isinstance(init_by_output, list) and isinstance(packed_half_by_output, list)
                and len(init_by_output) == len(packed_half_by_output) == 120, "Per-output INIT/packed-half declarations must have 120 entries")
        require(all(type(half) is int and half in (0, 1) for half in packed_half_by_output)
                and all(packed_half_by_output.count(half) == 60 for half in (0, 1))
                and all(init_by_output[bit] == PATTERNS[(pattern + half) % 4] for bit, half in enumerate(packed_half_by_output)),
                "Declared INITs must alternate by actual packed half, with 60 channels per half")
        delivered = {str(path.relative_to(case_dir)) for path in case_dir.rglob("*") if path.is_file() and path != case_dir / "case.json"}
        require(set(metadata["artifacts"]) == delivered, "Every delivered case artifact must be hashed")
        for name, digest in metadata["artifacts"].items():
            require(_inside(case_dir / name, case_dir) and sha256(case_dir / name) == digest, f"Changed/outside artifact: {name}")
        modules = source_modules()
        pads, clbs = source_inventory(modules)
        group = coordinate_groups(clbs)[group_id]
        require(metadata["group_clb_coordinates"] == [list(pair) for pair in group], "Group coordinates differ from source-derived parity group")
        implementation = ROOT / metadata["implementation"]["work_dir"]
        require(implementation.resolve() == (ROOT / "work" / "lut3" / case_id / "implementation").resolve(), "Unexpected implementation evidence path")
        hashes = metadata["implementation"]["hashes"]
        required_evidence = ["design.net", "packed.net", "discovery.net", "design.place", "architecture_bitstream.xml", "fix_clusters.place", "design.route"]
        require(all(str((implementation / name).relative_to(ROOT)) in hashes for name in required_evidence), "Missing implementation evidence hashes")
        for name, digest in hashes.items():
            require(_inside(ROOT / name, implementation) and sha256(ROOT / name) == digest, f"Changed implementation evidence: {name}")
        require(sha256(case_dir / "fix_clusters.place") == sha256(implementation / "fix_clusters.place"), "Delivered/implemented group constraints differ")
        topology = packed_topology(implementation / "design.net")
        require(topology == packed_topology(implementation / "discovery.net"), "Final packing changed discovery cluster/FLE/ble3-to-output topology")
        bindings = half_binding()
        require(all(packed_half_by_output[bit] == bindings[ble] for _, _, ble, bit in topology),
                "Declared per-output halves differ from actual packed/physical binding")
        mapping = _rows(case_dir / "resource_map.csv", MAP_FIELDS)
        reconstructed = resource_rows(implementation, modules, pads, clbs, group)
        require(mapping == [dict(zip(MAP_FIELDS, map(str, row))) for row in reconstructed], "Resource map differs from actual packed/placed/SRAM binding")
        by_channel = {(row["physical_path"], int(row["half"])): row for row in mapping}
        require(len(mapping) == len(by_channel) == 120 and len({path for path, _ in by_channel}) == 60, "Expected 120 channels at 60 complete FLEs")
        for row in mapping:
            require(int(row["half"]) == packed_half_by_output[int(row["output_bit"])], "Mapped half differs from declared packed half")
        for path, half in by_channel:
            if half == 0:
                first, second = (int(by_channel[(path, index)]["output_bit"]) for index in (0, 1))
                require(init_by_output[first] != init_by_output[second], "Both halves of every FLE must use distinguishable functions")
        expected = _rows(case_dir / "expected.csv", "step input_hex expected_hex mask_hex".split())
        actual = _rows(result_dir / "actual.csv", "step input_hex actual_hex expected_hex mask_hex match".split())
        require(len(expected) == len(actual) == 8, "Expected exactly eight GPIO rows")
        words, mask = {}, (1 << 120) - 1
        for step, (oracle, observed) in enumerate(zip(expected, actual)):
            value = expected_word(init_by_output, step)
            for row in (oracle, observed):
                require(int(row["step"]) == step and int(row["input_hex"], 16) == step, "Invalid GPIO step/input order")
                require(re.fullmatch(r"[0-9a-fA-F]{30}", row["expected_hex"]) is not None
                        and re.fullmatch(r"[0-9a-fA-F]{30}", row["mask_hex"]) is not None, "Unknown/incorrect-width oracle or mask")
                require(int(row["expected_hex"], 16) == value and int(row["mask_hex"], 16) == mask, "Oracle/full-output mask mismatch")
            require(re.fullmatch(r"[0-9a-fA-F]{30}", observed["actual_hex"]) is not None
                    and int(observed["actual_hex"], 16) == value and observed["match"].strip() == "1", "GPIO comparison failed")
            words[step] = value
        observations = _rows(result_dir / "observed_luts.csv", "step physical_path half input_bits truth_bits mode lut_output".split())
        require(len(observations) == 960, "Expected exactly 960 physical channel observations")
        seen = set()
        channels = {key: {"input_combinations": set(), "outputs": set(), "output_bit": int(row["output_bit"])}
                    for key, row in by_channel.items()}
        sites = {}
        for row in observations:
            step, key = int(row["step"]), (row["physical_path"], int(row["half"]))
            require(step in words and key in by_channel and (step, key) not in seen, "Unknown/duplicate observation step/path/half")
            seen.add((step, key))
            bits, inputs, mode, output = (row[name] for name in ("truth_bits", "input_bits", "mode", "lut_output"))
            require(_binary(bits, 16) and _binary(inputs, 3) and _binary(output, 1), "Unknown physical LUT3 signal")
            mapped = by_channel[key]
            require(bits == mapped["truth_bits"] and mode == mapped["mode"] == "1", "Physical SRAM/mode differs from actual architecture bitstream")
            require(int(output) == ((words[step] >> int(mapped["output_bit"])) & 1), "Physical half output disagrees with passed GPIO bit")
            channel = channels[key]
            channel["input_combinations"].add(inputs)
            channel["outputs"].add(output)
            site = sites.setdefault(key[0], {"truth_bits": bits, "mode": mode, "halves": set(),
                                            "clb": [int(mapped["clb_x"]), int(mapped["clb_y"])], "fle": int(mapped["fle"])})
            require(site["truth_bits"] == bits and site["mode"] == mode, "Inconsistent repeated FLE SRAM observation")
            site["halves"].add(key[1])
        all_inputs = {f"{i:03b}" for i in range(8)}
        half_report = {}
        for (path, half), channel in channels.items():
            require(channel["input_combinations"] == all_inputs and channel["outputs"] == {"0", "1"}, f"Incomplete input/output exercise at {path} half {half}")
            half_report.setdefault(path, {})[str(half)] = {"input_combinations": sorted(channel["input_combinations"]),
                                                        "outputs": sorted(channel["outputs"]), "output_bit": channel["output_bit"]}
        for site in sites.values():
            require(site["halves"] == {0, 1}, "Incomplete physical FLE half coverage")
            site["halves"] = sorted(site["halves"])
        states = [[path, bit, int(value)] for path, site in sites.items() for bit, value in enumerate(site["truth_bits"])]
        report.update({"pass": True, "group_id": group_id, "pattern_index": pattern, "group_clb_coordinates": [list(pair) for pair in group],
                       "physical_sites": sites, "physical_halves": half_report, "bit_states": states,
                       "physical_site_count": 60, "physical_half_count": 120, "truth_bit_count": 960,
                       "gpio_rows_passed": 8, "gpio_bit_comparisons_passed": 960, "observation_count": 960, "clb_tile_count": 15,
                       "observed_truth_zeros": sum(value == 0 for _, _, value in states),
                       "observed_truth_ones": sum(value == 1 for _, _, value in states)})
    except (OSError, ValueError, KeyError, TypeError, StopIteration, ET.ParseError) as error:
        report["errors"].append(str(error))
    return report


def suite_coverage(root: Path, case_results: dict[str, dict]) -> dict:
    """Re-read only this run's evidence; count physical SRAM once per FLE, not per half."""
    root = Path(root)
    errors, states, sites, halves, clbs = [], set(), set(), set(), set()
    reports, group_sites, group_coordinates, combos = {}, {}, {}, {}
    if set(case_results) != set(CASE_IDS):
        errors.append("Suite requires exactly eight named LUT3 case results")
    for case_id in CASE_IDS:
        result = case_results.get(case_id, {})
        if result.get("pass") is not True or result.get("status") != "pass":
            errors.append(f"{case_id}: run did not pass")
            continue
        try:
            result_dir = root / result["result_dir"]
            require(_inside(result_dir, root / "results" / "lut3" / case_id), "Result path outside case run directory")
            report = case_coverage(root / "vectors" / "lut3" / case_id, result_dir)
            reports[case_id] = report
            require(report["pass"], "; ".join(report["errors"]))
            group, current = report["group_id"], set(report["physical_sites"])
            require(group not in group_sites or group_sites[group] == current, "Physical FLE set changed within group")
            group_sites[group] = current
            coordinates = {tuple(pair) for pair in report["group_clb_coordinates"]}
            require(group not in group_coordinates or group_coordinates[group] == coordinates, "CLB coordinates changed within group")
            group_coordinates[group] = coordinates
            clbs.update(coordinates)
            sites.update(current)
            states.update(tuple(state) for state in report["bit_states"])
            for path, channels in report["physical_halves"].items():
                for half, channel in channels.items():
                    key = (path, int(half))
                    halves.add(key)
                    combos.setdefault(key, set()).update(channel["input_combinations"])
        except (OSError, ValueError, KeyError, TypeError) as error:
            errors.append(f"{case_id}: {error}")
    both = sum(all((path, bit, state) in states for state in (0, 1)) for path in sites for bit in range(16))
    if len(reports) != 8 or sum(report["pass"] for report in reports.values()) != 8:
        errors.append("All eight LUT3 cases must pass fresh coverage")
    if set(group_sites) != {"A", "B"} or not group_sites.get("A", set()).isdisjoint(group_sites.get("B", set())):
        errors.append("Both disjoint physical FLE groups are required")
    if len(sites) != 120 or len(halves) != 240 or len(clbs) != 30:
        errors.append("Suite must cover exactly 120 physical FLEs, 240 halves and 30 CLBs")
    if both != 1920 or len(states) != 3840:
        errors.append("All 1920 physical SRAM bits must be observed as both 0 and 1")
    if any(combos.get(key) != {f"{i:03b}" for i in range(8)} for key in halves):
        errors.append("Every physical half must exercise all eight input combinations")
    return {"pass": not errors, "errors": errors, "requirements": REQUIREMENTS,
            "passed_cases": sum(report["pass"] for report in reports.values()), "physical_site_count": len(sites),
            "physical_half_count": len(halves), "clb_tile_count": len(clbs), "gpio_bit_comparisons_passed": sum(report.get("gpio_bit_comparisons_passed", 0) for report in reports.values()),
            "truth_bits_observed_both_values": both, "truth_bit_state_pairs": len(states), "case_coverage": reports, "limits": LIMITS}
