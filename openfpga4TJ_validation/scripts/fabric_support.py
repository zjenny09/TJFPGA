"""Source-derived utilities shared by frozen-fabric vector generators."""
from __future__ import annotations

import csv
import re
import xml.etree.ElementTree as ET

from common import ROOT


def require(condition, message):
    if not condition:
        raise ValueError(message)


def csv_file(path, fields, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        writer.writerows(rows)


def quoted(path):
    value = str(path.resolve())
    require('"' not in value and "\n" not in value, "Unsupported path character")
    return '"' + value + '"'


def source_modules():
    """Read actual frozen generated instances, not a hand-written hierarchy alias."""
    modules = {}
    for path in sorted((ROOT / "baseline" / "SRC").rglob("*.v")):
        text = re.sub(r"//[^\n]*|/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        for match in re.finditer(r"\bmodule\s+(\w+)\b(.*?)\bendmodule\b", text, re.S):
            module, body = match.groups()
            require(module not in modules, f"Duplicate frozen module {module}")
            instances = {}
            for instance in re.finditer(r"^\s*(\w+)\s+(\w+)\s*\((.*?)\);", body, re.M | re.S):
                kind, name, ports = instance.groups()
                instances[name] = (kind, ports)
            modules[module] = instances
    require("fpga_top" in modules, "Frozen fpga_top not found")
    return modules


def source_inventory(modules):
    pads, clbs = {}, set()
    for name, (kind, ports) in modules["fpga_top"].items():
        match = re.fullmatch(r"grid_io_(?:top|right|bottom|left)_(\d+)__(\d+)_", name)
        if match:
            binding = re.search(r"\.gfpga_pad_GPIO_PAD\s*\(\s*gfpga_pad_GPIO_PAD\[(\d+):(\d+)\]\s*\)", ports)
            require(binding is not None, f"Missing source GPIO binding at {name}")
            low, high = map(int, binding.groups())
            require(high - low == 7, f"Unexpected GPIO slice at {name}")
            x, y = map(int, match.groups())
            for index in range(8):
                require(low + index not in pads, "Duplicate GPIO source binding")
                pads[low + index] = (x, y, index)
        match = re.fullmatch(r"grid_clb_(\d+)__(\d+)_", name)
        if match and kind == "grid_clb":
            clbs.add(tuple(map(int, match.groups())))
    require(set(pads) == set(range(192)), "Source does not expose 192 distinct pads")
    require(len(clbs) == 30, "Source does not have exactly 30 CLB tiles")
    return pads, clbs


def descend(modules, path):
    module = "fpga_top"
    for name in path:
        require(name in modules.get(module, {}), f"Missing actual SRC instance {module}.{name}")
        module = modules[module][name][0]
    return module


def physical_bits(xml_path, modules):
    sites = {}
    for block in ET.parse(xml_path).getroot().iter("bitstream_block"):
        if block.get("name") != "frac_lut4_LATCHR_mem":
            continue
        hierarchy = [entry.attrib["name"] for entry in block.findall("hierarchy/instance")]
        require(hierarchy and hierarchy[0] == "fpga_top", "Missing XML physical hierarchy")
        parent = hierarchy[1:-1]
        require(descend(modules, hierarchy[1:]) == "frac_lut4_LATCHR_mem", "XML memory not present in frozen source")
        parent_module = descend(modules, parent)
        leaves = [name for name, (kind, _) in modules[parent_module].items() if kind == "frac_lut4"]
        require(len(leaves) == 1, "Physical LUT leaf ambiguous")
        values = {}
        for bit in block.findall("bitstream/bit"):
            match = re.fullmatch(r"mem_out\[(\d+)\]", bit.attrib["memory_port"])
            require(match is not None and bit.get("value") in ("0", "1"), "Invalid physical memory bit")
            index = int(match.group(1))
            require(index not in values, "Duplicate physical memory bit")
            values[index] = bit.attrib["value"]
        require(set(values) == set(range(17)), "Physical LUT must have 16 truth bits and one mode bit")
        tile = re.fullmatch(r"grid_clb_(\d+)__(\d+)_", parent[0])
        fle_matches = [re.fullmatch(r"logical_tile_clb_mode_default__fle_(\d+)", part) for part in parent]
        fle_matches = [match for match in fle_matches if match]
        require(tile is not None and len(fle_matches) == 1, "Unrecognized actual physical LUT site")
        key = tuple(map(int, tile.groups())) + (int(fle_matches[0].group(1)),)
        require(key not in sites, "Duplicate physical LUT XML site")
        sites[key] = (".".join(parent + leaves), "".join(values[i] for i in range(16)), values[16])
    require(len(sites) == 120, "Architecture bitstream must contain all 120 physical LUTs")
    return sites


def placements(path):
    result = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        fields = line.split()
        if len(fields) >= 4 and all(re.fullmatch(r"\d+", field) for field in fields[1:4]):
            require(fields[0] not in result, "Duplicate final placement block")
            result[fields[0]] = tuple(map(int, fields[1:4]))
    require(result, "Final placement is empty")
    return result
