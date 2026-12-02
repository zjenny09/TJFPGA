# Directory Structure

```
k4n4_dpram128_mixed/
├── arch/                                    # Architecture description files
│   ├── k4_N4_6x6_mem64_frame_40nm_mixed.xml      # VPR architecture (L2+L4 mixed)
│   └── k4_N4_6x6_mem64_frame_openfpga_mixed.xml  # OpenFPGA architecture
│
├── benchmarks/                              # Design source files
│   ├── alu8_mem256_top.v                          # Top module
│   ├── alu8.v                                      # 8-bit ALU
│   └── mem256.v                                    # 256-bit memory wrapper
│
├── bitstream/                               # Generated bitstream
│   ├── fabric_bitstream.bit                       # Binary bitstream
│   └── fabric_independent_bitstream.xml           # XML format bitstream
│
├── cell_library/                            # Custom cell library
│   └── dpram128.v                                 # Dual-port RAM 16x8
│
├── docs/                                    # Documentation
│   └── README.md                                  # This file
│
├── intermediate/                            # Build intermediate files
│   ├── alu8_mem256_top.blif                       # BLIF netlist
│   ├── alu8_mem256_top.net                        # Packed netlist
│   ├── alu8_mem256_top.place                      # Placement
│   ├── alu8_mem256_top.route                      # Routing
│   ├── vpr_stat.result                            # VPR statistics
│   ├── logs/                                      # Build logs
│   │   ├── openfpgashell.log
│   │   ├── vpr_stdout.log
│   │   └── yosys_output.log
│   └── reports/                                   # Analysis reports
│       ├── report_timing.*.rpt
│       └── fabric_hierarchy.txt
│
├── scripts/                                 # Scripts and configuration
│   ├── task.conf                                  # Task configuration
│   ├── fix_heterogeneous_device_example_script.openfpga
│   └── fixed_sim_openfpga.xml
│
├── SDC/                                     # Timing constraints
│   ├── alu8_mem256_top_fpga_top_analysis.sdc
│   ├── sb_*.sdc                                   # Switch box constraints
│   ├── cbx_*.sdc                                  # Connection box X constraints
│   └── cby_*.sdc                                  # Connection box Y constraints
│
├── SRC/                                     # Generated Verilog source
│   ├── fpga_top.v                                 # Top-level FPGA
│   ├── fabric_netlists.v                          # Fabric netlist include
│   ├── alu8_mem256_top_top_formal_verification.v
│   ├── lb/                                        # Logic block modules
│   │   ├── grid_clb.v
│   │   ├── grid_io_*.v
│   │   ├── grid_memory.v
│   │   └── logical_tile_*.v
│   ├── routing/                                   # Routing modules
│   │   ├── sb_*.v                                 # Switch boxes
│   │   ├── cbx_*.v                                # Connection boxes X
│   │   └── cby_*.v                                # Connection boxes Y
│   └── sub_module/                                # Sub modules
│       ├── muxes.v
│       ├── memories.v
│       ├── arch_encoder.v
│       └── wires.v
│
└── yosys_techlib/                          # Yosys technology library
    ├── k4n4_mem64_bram.txt                       # BRAM mapping rules
    ├── k4n4_mem64_bram_map.v                     # BRAM mapping Verilog
    ├── k4n4_mem64_cell_sim.v                     # Cell simulation
    └── k4n4_dff_map.v                            # DFF mapping
```

## File Descriptions

### Architecture Files
- **k4_N4_6x6_mem64_frame_40nm_mixed.xml**: VPR architecture with mixed L2(30%)+L4(70%) segments
- **k4_N4_6x6_mem64_frame_openfpga_mixed.xml**: OpenFPGA circuit model annotations for both segment types

### Key Configuration
- Segments:
  - L2: length=2, freq=0.30 (30%)
  - L4: length=4, freq=0.70 (70%)
- Fc_in: 0.18, Fc_out: 0.12
- Layout: 6x6 CLB array
- Memory: 2x 16x8 dual-port RAM tiles

### Mixed Segment Support
OpenFPGA requires both segment types to be defined in the architecture:
```xml
<!-- VPR architecture -->
<segment name="L2" freq="0.30" length="2" .../>
<segment name="L4" freq="0.70" length="4" .../>

<!-- OpenFPGA architecture -->
<routing_segment>
  <segment name="L2" circuit_model_name="chan_segment"/>
  <segment name="L4" circuit_model_name="chan_segment"/>
</routing_segment>
```