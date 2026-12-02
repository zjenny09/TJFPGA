"""Run a complete resource family afresh and aggregate measured physical coverage."""
from __future__ import annotations

import argparse
import json
import math
import re
import time

from common import ROOT, sha256, verify_baseline, write_json
from run_case import FAMILIES, _clb_groups, new_run_id, run_case
import ff_spec
import ram_spec


def run_suite(*, resource_type: str = "lut4", timeout: float = 300.0, wave: bool = False, run_id: str | None = None) -> dict:
    if resource_type not in FAMILIES:
        raise ValueError(f"Unknown resource family: {resource_type}")
    module = FAMILIES[resource_type]
    case_ids, limits = module.CASE_IDS, module.LIMITS
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("Timeout must be finite and positive")
    run_id = run_id or new_run_id()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", run_id):
        raise ValueError("Unsafe suite run ID")
    result_dir = ROOT / "results" / resource_type / f"suite_{run_id}"
    result_dir.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    results, errors = {}, []
    manifest_path = ROOT / "vectors" / resource_type / "suite.json"
    manifest_hash = None
    try:
        verify_baseline()
        manifest_hash = sha256(manifest_path)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        declared = manifest.get("cases", [])
        if resource_type == "lut4":
            expected = [{"case_id": case_id, "init_hex": init, "path": f"{case_id}/case.json"} for case_id, init in zip(case_ids, module.INITS)]
        elif resource_type == "ff":
            expected = []
            for case_id in case_ids:
                spec = ff_spec.case_spec(case_id)
                expected.append({"case_id": case_id, "chain_order": spec["chain_order"],
                                 "pins": {key: spec[key] for key in ("seed_gpio", "toggle_gpio", "clock_gpio", "output_gpio")},
                                 "prbs_seed": spec["prbs_seed"], "path": f"{case_id}/case.json"})
            if manifest.get("coverage_requirements") != module.REQUIREMENTS or manifest.get("requirements") != module.REQUIREMENTS:
                raise ValueError("FF suite does not declare the complete physical coverage requirements")
        elif resource_type == "ram":
            expected = []
            for case_id in case_ids:
                spec = ram_spec.case_spec(case_id)
                expected.append({"case_id": case_id, "pins": spec["pins"],
                                 "bank_coordinates": spec["bank_coordinates"],
                                 "signature_xor": spec["signature_xor"], "path": f"{case_id}/case.json"})
            if manifest.get("coverage_requirements") != module.REQUIREMENTS:
                raise ValueError("RAM suite does not declare the complete physical coverage requirements")
        else:
            expected = [{"case_id": case_id, "init_hex": module.PATTERNS[index % 4], "alternate_init_hex": module.PATTERNS[(index + 1) % 4], "group_id": "A" if index < 4 else "B", "pattern_index": index % 4, "path": f"{case_id}/case.json"} for index, case_id in enumerate(case_ids)]
            if manifest.get("groups") != _clb_groups() or manifest.get("coverage_requirements") != module.REQUIREMENTS or manifest.get("requirements") != module.REQUIREMENTS:
                raise ValueError("LUT3 suite does not declare the exact frozen parity groups and coverage requirements")
        if manifest.get("schema_version") != 1 or manifest.get("resource_type") != resource_type or declared != expected:
            raise ValueError(f"Suite manifest does not declare exactly the {len(case_ids)} required {resource_type.upper()} cases")
    except Exception as error:
        errors.append(f"Suite preflight: {type(error).__name__}: {error}")
    # A failed case does not suppress later cases; never reuse prior run success.
    for case_id in case_ids:
        try:
            results[case_id] = run_case(case_id, timeout=timeout, wave=wave, run_id=run_id)
        except Exception as error:
            results[case_id] = {"schema_version": 1, "case_id": case_id, "run_id": run_id, "status": "fail", "pass": False, "errors": [f"{type(error).__name__}: {error}"], "result_dir": None}
        if not results[case_id].get("pass", False):
            errors.append(f"Case failed: {case_id}")
    try:
        coverage = module.suite_coverage(ROOT, results)
    except Exception as error:
        coverage = {"pass": False, "errors": [f"{type(error).__name__}: {error}"], "limits": limits}
    write_json(result_dir / "suite_coverage.json", coverage)
    try:
        verify_baseline()
        if manifest_hash is None or sha256(manifest_path) != manifest_hash:
            raise ValueError("Suite manifest missing or changed during execution")
        integrity_pass = True
    except Exception as error:
        integrity_pass = False
        errors.append(f"Suite post-run integrity: {error}")
    passed = not errors and integrity_pass and coverage.get("pass", False) and len(results) == len(case_ids) and all(result.get("pass", False) for result in results.values())
    result = {
        "schema_version": 1, "resource_type": resource_type, "run_id": run_id,
        "status": "pass" if passed else "fail", "pass": passed,
        "result_dir": result_dir.relative_to(ROOT).as_posix(),
        "cases_requested": len(case_ids), "cases_passed": sum(bool(item.get("pass", False)) for item in results.values()),
        "cases_failed": sum(not bool(item.get("pass", False)) for item in results.values()),
        "case_results": results, "coverage": coverage, "integrity_pass": integrity_pass,
        "suite_manifest_sha256": manifest_hash, "suite_coverage_sha256": sha256(result_dir / "suite_coverage.json"),
        "elapsed_seconds": time.monotonic() - started, "timeout_seconds_per_tool": timeout,
        "errors": errors, "limits": limits,
    }
    write_json(result_dir / "suite_result.json", result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resource", choices=tuple(FAMILIES), default="lut4", help="Vector resource family (default: lut4)")
    parser.add_argument("--timeout", type=float, default=300.0, help="Finite timeout in seconds for each compiler/simulator invocation")
    parser.add_argument("--wave", action="store_true", help="Write optional per-case VCD waveforms")
    parser.add_argument("--run-id")
    args = parser.parse_args()
    try:
        result = run_suite(resource_type=args.resource, timeout=args.timeout, wave=args.wave, run_id=args.run_id)
    except Exception as error:
        parser.exit(1, f"run_suite: {error}\n")
    summary = {key: result[key] for key in ("status", "result_dir", "cases_passed", "cases_failed", "elapsed_seconds", "errors")}
    fields = ("pass", "physical_ff_count", "physical_site_count", "clb_tile_count", "distinct_bitstreams", "gpio_bit_comparisons_passed", "state_bit_comparisons_passed", "errors") if args.resource == "ff" else ("pass", "physical_site_count", "truth_bits_observed_both_values", "truth_bit_state_pairs", "errors")
    if args.resource == "ram":
        fields = ("pass", "physical_ram_count", "memory_bit_count", "address_count", "address_pair_count", "distinct_bitstreams", "gpio_bit_comparisons_passed", "memory_bit_comparisons_passed", "errors")
    summary["coverage"] = {key: result["coverage"].get(key) for key in fields}
    print(json.dumps(summary, indent=2))
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
