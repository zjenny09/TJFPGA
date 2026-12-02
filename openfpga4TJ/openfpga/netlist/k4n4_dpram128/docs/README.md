# k4n4 DPRAM128 - Mixed L2+L4 Architecture

## Overview
- **Architecture**: k4n4 with 64bit dual-port RAM, mixed L2+L4 routing
- **Optimization Target**: Balanced area and delay
- **Segment**: L2 (30%) + L4 (70%) - optimal mix

## Key Parameters
- **Fc_in**: 0.18
- **Fc_out**: 0.12
- **Segment Distribution**:
  - L2: 30% (short wires for local connections)
  - L4: 70% (long wires for global connections)
- **Channel Width**: 26 (minimum routable: 26)

## Performance Results

| Metric | Value |
|--------|-------|
| Routing Area | **82,890** |
| Logic Block Area | 2,227,770 |
| Wirelength (CLB units) | 1,467 |
| Physical Segments | 664 |
| CPD | **3.72 ns** |
| CLB Blocks | 21 |
| Memory Blocks | 2 |

## Directory Structure
```
k4n4_dpram128_mixed/
├── arch/                     # Architecture files
│   ├── k4_N4_6x6_mem64_frame_40nm_mixed.xml      # VPR architecture
│   └── k4_N4_6x6_mem64_frame_openfpga_mixed.xml  # OpenFPGA architecture
├── benchmarks/               # Design source files
├── bitstream/                # Generated bitstream
├── cell_library/             # Memory cell library
├── docs/                     # Documentation
├── intermediate/             # Build artifacts
│   ├── logs/                 # Build logs
│   └── reports/              # Timing reports
├── scripts/                  # Run scripts and config
├── SDC/                      # Timing constraints
├── SRC/                      # Generated Verilog
│   ├── lb/                   # Logic blocks
│   ├── routing/              # Routing modules
│   └── sub_module/           # Sub modules
└── yosys_techlib/            # Yosys technology library
```

## Comparison with Other Configurations

| Config | Segment | Routing Area | CPD | Best For |
|--------|---------|-------------|-----|----------|
| L4 | L4 (100%) | 83,874 | 4.10 ns | Area |
| L2 | L2 (100%) | 94,740 | 3.72 ns | Delay |
| **Mixed** | **L2(30%)+L4(70%)** | **82,890** | **3.72 ns** | **Balanced** |

## Key Advantages
- **Lowest routing area**: 82,890 (-1% vs L4, -13% vs L2)
- **Best CPD**: 3.72 ns (same as L2, -9% vs L4)
- **Optimal balance**: L4 for efficiency, L2 for local speed

## Usage
```bash
cd openfpga_flow
python3 scripts/run_fpga_task.py custom_design/k4n4_mixed_test
```

## Technical Notes
- OpenFPGA supports mixed segments via `freq` parameter in architecture
- Router automatically selects optimal segment type for each connection
- L4 handles global routing efficiently
- L2 provides fast local connections