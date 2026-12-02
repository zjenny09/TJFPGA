# K4N4 DPRAM128 FPGA开发工具包

基于OpenFPGA的完整FPGA开发工具包，包含固定架构的实现流程。

## 目录结构

```
k4n4_dpram128/
├── arch/                    # 架构文件
│   ├── vpr_arch.xml        # VPR物理架构
│   ├── openfpga_arch.xml   # OpenFPGA电路架构
│   ├── simulation.xml      # 仿真设置
│   └── fabric_key.xml      # 固定Fabric Key（确保bitstream一致）
│
├── SRC/                     # FPGA Fabric Verilog网表
│   ├── fpga_top.v          # 顶层模块
│   ├── lb/                 # 逻辑块模块
│   ├── routing/            # 路由模块
│   └── sub_module/         # 子模块
│
├── SDC/                     # 时序约束文件
│
├── scripts/                 # OpenFPGA/Yosys脚本模板
│   ├── example_script.openfpga
│   ├── generate_bitstream_example_script.openfpga
│   └── ys_tmpl_yosys_vpr_flow.ys
│
├── yosys_techlib/           # Yosys技术映射库
│   ├── k4n4_mem64_cell_sim.v
│   ├── k4n4_mem64_bram.txt
│   ├── k4n4_mem64_bram_map.v
│   └── k4n4_dff_map.v
│
├── cell_library/            # OpenFPGA底层电路单元
│   ├── verilog/            # Verilog单元库
│   └── spice/              # SPICE单元库
│
├── benchmarks/              # 测试设计
│   ├── alu8.v
│   ├── alu8_mem256_top.v
│   └── mem256.v
│
├── intermediate/            # 中间文件示例
│   ├── *.blif              # 综合输出
│   ├── *.net/*.place/*.route # VPR输出
│
├── bitstream/               # Bitstream示例
│   ├── fabric_bitstream.bit
│   └── fabric_independent_bitstream.xml
│
├── docs/                    # 文档
│   ├── README.md           # 原工具说明
│   ├── fabric_hierarchy.txt # Fabric层级结构
│
├── config/                  # 配置文件
│
└── software/                # 软件包
    ├── bin/                 # 可执行文件
    │   ├── io_constraint_tool
    │   ├── yosys
    │   ├── vpr
    │   └── openfpga
    ├── lib/                 # 依赖库
    ├── plugins/             # Qt插件
    ├── share/               # Yosys share文件
    └── run.sh               # 启动脚本
```

## 架构信息

- **器件**: k4n4_6x6 (K=4, N=4)
- **布局**: 6x6 CLB阵列 (8x8 grid)
- **GPIO**: 192个 (每边48个)
- **线长**: L2/L4混合 (30%/70%)
- **通道宽度**: 固定36
- **Memory**: 64bit dual-port RAM

## 使用方法

### 1. 运行GUI工具

```bash
cd software
./run.sh
```

### 2. 开发流程

1. 新建/打开项目
2. 选择器件 k4n4_6x6
3. 添加Verilog设计文件
4. 设置顶层模块
5. 综合 (Yosys)
6. IO约束 (可选)
7. 实现+Bitstream生成

### 3. 重要特性

- **固定架构**: 使用fabric_key.xml确保每次生成相同bitstream结构
- **通道宽度36**: 足够大容纳各种设计
- **无需重新生成SRC**: 架构固定，只需repack设计逻辑

## 文件来源

基于 `k4n4_dpram128_mixed` 参考项目，使用固定通道宽度36和预生成fabric_key。

---
版本: 1.0
日期: 2026-04-26

### Qt源码

software/qt_src/ 目录包含Qt5源码，用于重新编译工具：

```
qt_src/
├── include/qt5/    # Qt头文件
│   ├── QtCore/
│   ├── QtGui/
│   ├── QtWidgets/
│   └── ...
├── mkspecs/        # Qt编译配置
└── share/          # Qt资源文件
```

重新编译工具：
```bash
cd software
qmake ../src/io_constraint_tool.pro  # 需要根据实际源码位置调整
make
```
