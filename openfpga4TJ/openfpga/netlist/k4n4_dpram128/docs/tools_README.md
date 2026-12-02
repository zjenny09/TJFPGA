# OpenFPGA 最小化工具链

本目录包含从 Verilog RTL 到 Bitstream 生成的最小化工具链。

## 目录结构

```
tools/
├── bin/          # 可执行程序 (93MB)
├── scripts/      # 流程脚本模板
├── techlib/      # OpenFPGA技术映射库
├── arch/         # 架构定义文件
├── share/        # Yosys运行依赖
└── config/       # 配置文件
```

---

## 1. bin/ - 可执行程序

| 程序 | 大小 | 功能 |
|------|------|------|
| **yosys** | 13MB | RTL综合，生成BLIF网表 |
| **abc** | 18MB | LUT映射优化 |
| **vpr** | 25MB | 布局布线 (Pack/Place/Route) |
| **openfpga** | 38MB | Fabric构建与Bitstream生成 |

---

## 2. scripts/ - 流程脚本

| 文件 | 用途 |
|------|------|
| `ys_tmpl_yosys_vpr_flow.ys` | Yosys综合脚本模板 (LUT流程) |
| `generate_bitstream_example_script.openfpga` | OpenFPGA码流生成脚本 |
| `example_script.openfpga` | 完整流程参考脚本 (含testbench生成) |

---

## 3. arch/ - 架构文件

| 文件 | 用途 |
|------|------|
| `vpr_arch.xml` | VPR物理架构 (K4N4, tileable routing) |
| `openfpga_arch.xml` | OpenFPGA电路架构 (scan_chain配置) |
| `simulation.xml` | 仿真设置 (时钟频率等) |

**架构配置**:
- K=4 (4输入LUT)
- N=4 (每个CLB含4个BLE)
- 配置协议: scan_chain (扫描链)

---

## 4. techlib/ - 技术映射库

| 文件 | 用途 |
|------|------|
| `openfpga_dff_sim.v` | DFF仿真模型 |
| `openfpga_dff_map.v` | DFF技术映射 |
| `openfpga_brams.txt` | BRAM推断规则 |
| `openfpga_brams_map.v` | BRAM映射模板 |
| `openfpga_brams_sim.v` | BRAM仿真模型 |
| `openfpga_arith_map.v` | 算术单元映射 |
| `openfpga_adders_sim.v` | 加法器仿真模型 |

---

## 5. share/yosys/ - Yosys依赖

Yosys运行`techmap`命令所需的内置库文件：
- `techmap.v` - 通用技术映射
- `adff2dff.v` - 异步DFF转换
- `simcells.v`, `simlib.v` - 仿真库
- `abc9_*.v` - ABC优化接口

---

## 流程使用

### 阶段1: 综合 (Yosys)

```bash
bin/yosys -p "script scripts/ys_tmpl_yosys_vpr_flow.ys"
```

输入: Verilog RTL (`*.v`)
输出: BLIF网表 (`*.blif`)

### 阶段2: 实现 (VPR + OpenFPGA)

```bash
bin/openfpga -f scripts/generate_bitstream_example_script.openfpga
```

需要设置环境变量:
```bash
export VPR_ARCH_FILE=arch/vpr_arch.xml
export OPENFPGA_ARCH_FILE=arch/openfpga_arch.xml
export OPENFPGA_SIM_SETTING_FILE=arch/simulation.xml
```

### 输出文件

- `fabric_bitstream.bit` - 原始码流
- `fabric_bitstream.xml` - XML格式码流
- `fabric_independent_bitstream.xml` - 架构无关码流

---

## Qt集成说明

在`toolrunner.cpp`中设置工具路径：

```cpp
m_synthesisTool.executablePath = "tools/bin/yosys";
m_implementationTool.executablePath = "tools/bin/vpr";
m_bitstreamTool.executablePath = "tools/bin/openfpga";
```

---

生成日期: 2026-04-12