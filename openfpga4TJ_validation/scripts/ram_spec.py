"""Fixed native 3 x 16 x 8 RAM scenarios; no assumed power-up contents.

The frozen wrappers connect ascending pb_type vectors to descending primitive
ports: logical address/data bits are reversed at the real dpram_16x8 boundary.
Memory/output snapshots below are raw primitive bits, ordered by logical bank.
External output snapshots retain the logical application's normal bit order.
"""
from __future__ import annotations

CASE_IDS = tuple(f"ram_{index:03d}" for index in range(1, 5))
BANKS, DEPTH, WIDTH = 3, 16, 8
MEMORY_BITS = BANKS * DEPTH * WIDTH
EXPECTED_FIELDS = "step phase clk waddr_hex raddr_hex data_in_hex wen_hex ren_hex expected_hex mask_hex expected_memory_hex known_words_hex".split()
ACTUAL_FIELDS = "step phase clk waddr_hex raddr_hex data_in_hex wen_hex ren_hex actual_hex actual_bin expected_hex mask_hex match".split()
OBS_FIELDS = "step pre_memory_hex memory_hex pre_output_hex output_hex waddr_hex raddr_hex data_in_hex wen_hex ren_hex clk_hex".split()
RESOURCE_FIELDS = "logical_ram bank ram_x ram_y physical_path packed_cluster physical_address_bit_order physical_data_bit_order output_gpio".split()
LIMITS = ["Digital model-based verification, not physical ATE or timing signoff",
          "Read-first collision behavior follows the frozen dpram128.v model; no independent silicon macro specification is provided",
          "No quantified ATPG, coupling, retention-time, or transition-delay fault coverage"]
REQUIREMENTS = {
    "cases": 4, "physical_rams": 3, "depth": 16, "data_width": 8,
    "memory_bits": 384, "addresses": 48, "address_pairs": 768,
    "cell_conditions": ["write_0", "write_1", "read_0", "read_1", "write_01", "write_10", "write_disabled"],
    "address_conditions": ["written", "read", "read_first", "read_disabled"],
    "per_ram": ["hold_high", "hold_low", "falling_hold", "enable_00", "enable_01", "enable_10", "enable_11"],
    "bank_write_isolation_pairs": 6, "bank_read_isolation_pairs": 6,
    "clock_source": "dedicated fpga_top.clk", "initialization": "explicit writes; no reset, preload, force, or invented initial state",
}


def reverse_bits(value, width):
    return int(f"{value:0{width}b}"[::-1], 2)


def pack(values, width):
    return sum(value << (index * width) for index, value in enumerate(values))


def unpack(value, width):
    return [(value >> (bank * width)) & ((1 << width) - 1) for bank in range(BANKS)]


def case_spec(case_id):
    if case_id not in CASE_IDS:
        raise ValueError(f"Unknown RAM case: {case_id}")
    index = CASE_IDS.index(case_id)
    input_starts = (0, 96, 48, 138)
    output_starts = (144, 24, 168, 48)
    clocks = (54, 150, 102, 137)
    orders = ((1, 3, 5), (3, 5, 1), (5, 3, 1), (5, 1, 3))
    pins = {name: [] for name in ("waddr", "raddr", "data_in", "wen", "ren", "data_out")}
    for bank in range(BANKS):
        start = input_starts[index] + bank * 18
        for name, width, offset in (("waddr", 4, 0), ("raddr", 4, 4), ("data_in", 8, 8)):
            pins[name].extend(range(start + offset, start + offset + width))
        pins["wen"].append(start + 16)
        pins["ren"].append(start + 17)
        pins["data_out"].extend(range(output_starts[index] + bank * 8, output_starts[index] + bank * 8 + 8))
    pins["clock_gpio"] = clocks[index]
    return {"pins": pins, "bank_coordinates": [[2, y] for y in orders[index]],
            "signature_xor": (0x00, 0x5A, 0xA5, 0xC3)[index]}


def pin_bindings(case_id):
    pins = case_spec(case_id)["pins"]
    result = []
    for name in ("waddr", "raddr", "data_in", "wen", "ren", "data_out"):
        for bit, gpio in enumerate(pins[name]):
            result.append((f"{name}[{bit}]", gpio, name == "data_out"))
    result.append(("clk", pins["clock_gpio"], False))
    return result


def physical_memory(memory):
    words = [None] * (BANKS * DEPTH)
    for bank in range(BANKS):
        for address, value in enumerate(memory[bank]):
            if value is not None:
                words[bank * DEPTH + reverse_bits(address, 4)] = reverse_bits(value, 8)
    text = "".join("xx" if value is None else f"{value:02x}" for value in reversed(words))
    known = sum(1 << index for index, value in enumerate(words) if value is not None)
    return text, f"{known:012x}"


def physical_output(logical_hex):
    return "".join("xx" if logical_hex[index:index + 2] == "xx" else f"{reverse_bits(int(logical_hex[index:index + 2], 16), 8):02x}"
                   for index in range(0, 6, 2))


def comparison_counts(rows):
    gpio = sum(bin(int(row["mask_hex"], 16)).count("1") for row in rows)
    memory = sum(8 * bin(int(row["known_words_hex"], 16)).count("1") for row in rows)
    return {"gpio": gpio, "memory": memory, "total": gpio + memory}


def scenario(case_id):
    spec = case_spec(case_id)
    rows, memory, output = [], [[None] * DEPTH for _ in range(BANKS)], [None] * BANKS
    previous_clock = 0

    def emit(phase, clock, wa, ra, data, wen, ren):
        nonlocal previous_clock
        if clock and not previous_clock:
            # Read all banks from the old contents, then perform writes (read first).
            for bank in range(BANKS):
                if (ren >> bank) & 1:
                    output[bank] = memory[bank][ra[bank]]
            for bank in range(BANKS):
                if (wen >> bank) & 1:
                    memory[bank][wa[bank]] = data[bank]
        mem_hex, known = physical_memory(memory)
        expected = "".join("xx" if value is None else f"{value:02x}" for value in reversed(output))
        mask = "".join("00" if value is None else "ff" for value in reversed(output))
        rows.append(dict(step=len(rows), phase=phase, clk=clock,
                         waddr_hex=f"{pack(wa, 4):03x}", raddr_hex=f"{pack(ra, 4):03x}",
                         data_in_hex=f"{pack(data, 8):06x}", wen_hex=f"{wen:x}", ren_hex=f"{ren:x}",
                         expected_hex=expected, mask_hex=mask, expected_memory_hex=mem_hex, known_words_hex=known))
        previous_clock = clock

    def cycle(phase, wa=None, ra=None, data=None, wen=0, ren=0):
        wa, ra, data = ([0] * BANKS if values is None else list(values) for values in (wa, ra, data))
        emit(phase + "_setup", 0, wa, ra, data, wen, ren)
        emit(phase + "_capture", 1, wa, ra, data, wen, ren)
        for suffix, clock, offset in (("hold_high", 1, 1), ("falling", 0, 1), ("hold_low", 0, 2)):
            decoy_wa = [(address + offset) % DEPTH for address in wa]
            decoy_ra = [(address + offset) % DEPTH for address in ra]
            decoy_data = [(memory[bank][decoy_wa[bank]] ^ 0xFF) if memory[bank][decoy_wa[bank]] is not None else 0xA5
                          for bank in range(BANKS)]
            emit(phase + "_" + suffix, clock, decoy_wa, decoy_ra, decoy_data, 7, 7)

    for address in range(DEPTH):
        cycle("march_init_write0", wa=[address] * BANKS, data=[0] * BANKS, wen=7)
    for address in range(DEPTH):
        cycle("march_initial_read0", ra=[address] * BANKS, ren=7)
    for label, addresses, value in (("march_up_0_to_1", range(DEPTH), 0xFF),
                                     ("march_up_1_to_0", range(DEPTH), 0),
                                     ("march_down_0_to_1", reversed(range(DEPTH)), 0xFF),
                                     ("march_down_1_to_0", reversed(range(DEPTH)), 0)):
        for address in addresses:
            cycle(label + "_read", ra=[address] * BANKS, ren=7)
            cycle(label + "_write", wa=[address] * BANKS, data=[value] * BANKS, wen=7)
    for address in range(DEPTH):
        cycle("march_final_read0", ra=[address] * BANKS, ren=7)
    backgrounds = [("checkerboard", 0x55), ("checkerboard", 0xAA)]
    backgrounds += [("walking_one", 1 << bit) for bit in range(WIDTH)]
    backgrounds += [("walking_zero", 0xFF ^ (1 << bit)) for bit in range(WIDTH)]
    for label, value in backgrounds:
        for address in range(DEPTH):
            cycle(label + "_write", wa=[address] * BANKS, data=[value] * BANKS, wen=7)
        for address in reversed(range(DEPTH)):
            cycle(label + "_read", ra=[address] * BANKS, ren=7)
    for address in range(DEPTH):
        values = [(address * 17) ^ salt ^ spec["signature_xor"] for salt in (0x3C, 0x96, 0x69)]
        cycle("address_signature_write", wa=[address] * BANKS, data=values, wen=7)
    for address in range(DEPTH):
        cycle("address_signature_read", ra=[address] * BANKS, ren=7)
    for write_address in range(DEPTH):
        for read_address in range(DEPTH):
            wa = [(write_address + bank * 5) % DEPTH for bank in range(BANKS)]
            ra = [(read_address + bank * 3) % DEPTH for bank in range(BANKS)]
            values = [memory[bank][wa[bank]] ^ 0xFF for bank in range(BANKS)]
            cycle("address_pairs_read_first", wa=wa, ra=ra, data=values, wen=7, ren=7)
    for address in range(DEPTH):
        values = [memory[bank][address] ^ 0xFF for bank in range(BANKS)]
        cycle("write_disabled", wa=[address] * BANKS, ra=[address] * BANKS, data=values, ren=7)
    for address in range(DEPTH):
        cycle("read_hold_prime", ra=[address ^ 1] * BANKS, ren=7)
        values = [memory[bank][address] ^ 0xFF for bank in range(BANKS)]
        cycle("read_disabled_write", wa=[address] * BANKS, ra=[address] * BANKS, data=values, wen=7)
        cycle("idle_hold", wa=[address] * BANKS, ra=[address] * BANKS,
              data=[memory[bank][address] ^ 0xFF for bank in range(BANKS)])
    for active in range(BANKS):
        for address in range(DEPTH):
            cycle(f"bank_{active}_isolation_prime", ra=[address ^ 1] * BANKS, ren=7)
            cycle(f"bank_{active}_selective_read", ra=[address] * BANKS, ren=1 << active)
            values = [memory[bank][address] ^ 0xFF for bank in range(BANKS)]
            cycle(f"bank_{active}_selective_write", wa=[address] * BANKS, ra=[address] * BANKS,
                  data=values, wen=1 << active, ren=7)
            cycle(f"bank_{active}_isolation_readback", ra=[address] * BANKS, ren=7)
    return rows


def render_tb(case_id, template_text):
    inputs = {gpio: net for net, gpio, output in pin_bindings(case_id) if not output}
    drivers = "\n".join(
        f"    assign gfpga_pad_GPIO_PAD[{gpio}] = input_drive ? {inputs[gpio]} : 1'bz;"
        if gpio in inputs else f"    assign gfpga_pad_GPIO_PAD[{gpio}] = 1'bz;"
        for gpio in range(192))
    return template_text.replace("@@CASE_ID@@", case_id).replace("@@GPIO_DRIVERS@@", drivers)
