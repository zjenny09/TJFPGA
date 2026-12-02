"""Fixed 240-stage FF stimuli and independent serial-state oracle.

PRBS uses an eight-bit Fibonacci LFSR: output bit 0, then shift right,
with new bit 7 = old bits 0 XOR 2 XOR 3 XOR 4 (x^8+x^6+x^5+x^4+1).
The oracle's bit zero is the chain head, independent of logical FF numbering.
"""
from __future__ import annotations

CASE_IDS = tuple(f"ff_{index:03d}" for index in range(1, 5))
FF_COUNT = 240
MASK = (1 << FF_COUNT) - 1
EXPECTED_FIELDS = "step phase clk set reset seed toggle expected_hex mask_hex expected_state_hex".split()
ACTUAL_FIELDS = "step phase clk set reset seed toggle actual_hex expected_hex mask_hex match".split()
OBS_FIELDS = "step pre_q_hex pre_d_hex q_hex d_hex clk_hex set_hex reset_hex".split()


def case_spec(case_id):
    if case_id not in CASE_IDS:
        raise ValueError(f"Unknown FF case: {case_id}")
    orders = [list(range(240)), list(reversed(range(240))),
              list(range(0, 240, 2)) + list(range(1, 240, 2)),
              [value for index in range(120) for value in (index, 239 - index)]]
    pins = [(0, 1, 2, 48, 0xA5), (47, 46, 45, 144, 0x5B),
            (96, 97, 98, 0, 0xC3), (144, 145, 146, 96, 0x6D)]
    index = CASE_IDS.index(case_id)
    seed, toggle, clock, output, prbs = pins[index]
    return dict(chain_order=orders[index], seed_gpio=seed, toggle_gpio=toggle,
                clock_gpio=clock, output_gpio=output, prbs_seed=prbs)


def next_data(state, seed, toggle):
    return (((state << 1) | seed) ^ (MASK if toggle else 0)) & MASK


def scenario(case_id):
    spec = case_spec(case_id)
    rows, state = [], 0
    previous = dict(clk=0, set=0, reset=0, seed=0, toggle=0)

    def emit(phase, clk=0, set_=0, reset=0, seed=0, toggle=0):
        nonlocal state, previous
        current = dict(clk=clk, set=set_, reset=reset, seed=seed, toggle=toggle)
        event = (reset and not previous["reset"]) or (set_ and not previous["set"]) or (clk and not previous["clk"])
        if event:
            state = 0 if reset else MASK if set_ else next_data(state, seed, toggle)
        rows.append(dict(step=len(rows), phase=phase, **current, expected_hex=str((state >> 239) & 1),
                         mask_hex="1", expected_state_hex=f"{state:060x}"))
        previous = current

    def cycle(phase, seed, toggle=0):
        emit(phase + "_setup", seed=seed, toggle=toggle)
        emit(phase + "_capture", clk=1, seed=seed, toggle=toggle)
        emit(phase + "_hold_high", clk=1, seed=seed, toggle=toggle ^ 1)
        emit(phase + "_falling", seed=seed, toggle=toggle ^ 1)
        emit(phase + "_hold_low", seed=seed, toggle=toggle)

    emit("initial_reset_low", reset=1)
    emit("reset_release")
    emit("async_set_low", set_=1)
    emit("async_set_hold", set_=1, seed=1, toggle=1)
    emit("async_set_release")
    emit("async_reset_low", reset=1, seed=1)
    emit("async_reset_release", seed=1)
    emit("priority_low", set_=1, reset=1, seed=1, toggle=1)
    emit("priority_clock", clk=1, set_=1, reset=1, seed=1, toggle=1)
    emit("priority_falling", set_=1, reset=1, seed=1, toggle=1)
    emit("priority_release")
    for _ in range(240):
        cycle("flush_zero", 0)
    cycle("walking_one", 1)
    for _ in range(240):
        cycle("walking_one", 0)
    for _ in range(240):
        cycle("fill_one", 1)
    cycle("walking_zero", 0)
    for _ in range(240):
        cycle("walking_zero", 1)
    for index in range(64):
        cycle("xor_toggle", index & 1, 1)
    lfsr = spec["prbs_seed"]
    for _ in range(256):
        cycle("prbs", lfsr & 1, (lfsr >> 1) & 1)
        lfsr = (lfsr >> 1) | (((lfsr ^ (lfsr >> 2) ^ (lfsr >> 3) ^ (lfsr >> 4)) & 1) << 7)
    return rows


def render_tb(case_id, template_text):
    result = template_text.replace("@@CASE_ID@@", case_id)
    for name, value in case_spec(case_id).items():
        if name.endswith("_gpio"):
            result = result.replace("@@" + name.upper() + "@@", str(value))
    return result
