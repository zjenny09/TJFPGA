# k4n4_dpram128 固定 FPGA 资源测试向量工程

本工程为固定结构 FPGA `k4n4_dpram128`（6×6 核心阵列、W=36、18,784 帧配置）提供 **24 套全片资源测试向量**，完全使用样片既有可编程资源与真实接口构建，**全片数字仿真验收 24/24 PASS（0 失配位）**。

## 详细说明书

设计意图、缺陷针对性、引脚位序、协议格式与故障定位请阅读同源交付手册（v2.0 精简重构版）：

- [PDF 说明书](docs/resource_vector_manual_zh.pdf)
- [Word 说明书](docs/resource_vector_manual_zh.docx)
- [Markdown 说明书](docs/resource_vector_manual_zh.md)

## 测试意图与 24 套向量速览

| 资源组 | 用例 | 测试意图与核心针对性 | 激励规模 | 物理覆盖目标 |
|---|---|---|---:|---|
| **LUT4** | `lut4_001` ~ `lut4_008` | 测全片 120 个 LUT4（`mode=0`）真值表位固定故障、4 输入退化、地址译码混淆；4 对互补平衡 INIT，公共输入 + 120 路无压缩直出 | 16 行/套（1,920 位/套） | 30 CLB、120 LUT4 × 16 物理输入、1,920 SRAM 位 0/1 双值 |
| **双 LUT3** | `lut3_001` ~ `lut3_008` | 测劈分模式（`mode=1`）240 个半通道独立性与串扰；A/B 棋盘分区（各 15 CLB）+ 先 discovery 定槽位再赋异函数（`B2/D4/E8/71`） | 8 行/套（960 位/套） | 30 CLB、120 FLE、240 半通道 × 8 输入、1,920 SRAM 位双值 |
| **FF** | `ff_001` ~ `ff_004` | 测 240 个 `DFFSRQ` 捕获、保持（反事实翻转 `D`）、下降沿、异步置位/复位及 `RST>SET` 优先级、注册输出选通；4 种链序与引脚轮换 | 6,421 行/套（11 异步 + 1,282×5） | 240/240 FF 覆盖全部 12 项判据、输出 mux 全为 `path 0` |
| **原生 RAM** | `ram_001` ~ `ram_004` | 测 3 块 `dpram_16x8`（384 位）位故障、地址译码、同址 read-first 碰撞、使能抑制、非上升沿保持及跨 bank 有向隔离；4 套坐标与盐值轮换 | 6,480 行/套（1,296×5） | 384 位 × 7 项、48 地址 × 4 项、768 地址对、6+6 有向隔离对 |

## 工程目录层级与单套文件

解压归档后得到顶层目录 `openfpga4TJ_validation/`，各层级目录与核心文件职责如下：

```text
openfpga4TJ_validation/
  manifest.json                  # 66 个冻结基线、原来源路径、工具及 Icarus 组件 SHA256
  delivery_manifest.json         # 归档内全部 1,346 个文件的路径、大小与 SHA256 清单
  README.md                      # 本快速入口说明
  docs/                          # 详细说明书（resource_vector_manual_zh.{md,docx,pdf}）
  baseline/                      # 只读器件基准快照
    SRC/                         #   冻结 FPGA 网表（含 lb/ 逻辑块、routing/ CB/SB、sub_module/ 单元）
    arch/                        #   VPR/OpenFPGA 架构、Fabric Key 与默认仿真配置 XML
    models/                      #   冻结单元仿真模型（dff.v / latch.v / gpio.v / dpram128.v）
  scripts/                       # 工程自动化脚本
                                 #   generate_*.py（生成）、run_case.py / run_suite.py（执行）、
                                 #   coverage_*.py（覆盖）、*_spec.py（Oracle）、package_resources.py（打包）
  sim/                           # 仿真公共支撑：fpga_config_driver.v、4 组 *_tb_template.v、
                                 #   3 个 *_primitive_sim.v 及独立编译配置 iverilog_vvp.conf
  vectors/<family>/              # 按 lut4 / lut3 / ff / ram 分类的正式向量与整组清单 suite.json
    <case>/                      #   单套用例目录（核心五件套 + 映射/元数据/构建脚本）
  work/<family>/<case>/          # 可追溯的综合与实现原始产物（供物理覆盖与哈希审计）
    synthesis/                   #   Yosys 综合产物（design.blif / design.json / yosys.log）
    implementation/              #   OpenFPGA/VPR 打包、布局布线、位流及 frame_map/architecture_bitstream XML
    simulation/                  #   只读探针 include (observe.vh)、外部网表包装及局部 iverilog/vvp.conf
  results/<family>/              # 验证结果与证据（按组存放）
    suite_acceptance/            #   正式整组汇总（suite_result.json / suite_coverage.json）
    <case>/acceptance/           #   正式单套验收（result.json / coverage.json / actual.csv / observed_*.csv / mismatch.csv）
    <case>/initial_smoke/        #   历史首轮冒烟调试记录
    <case>/*_compatibility/      #   跨阶段功能扩展时的代表用例回归记录
    negative_control/            #   单/双配置位定点注错自检证据（definition.json / control_result.json / cli_rejection/）
```

每套用例目录 `vectors/<family>/<case>/` 包含：
- **核心五件套**：`design.v`、`design.bit`（18,784 帧纯文本）、管脚/区域约束（`pin_constraints.xml` + `fix_pins.place`，LUT3/RAM 另附 `fix_clusters.place`）、`tb.v`、`expected.csv`。
- **追溯文件**：`resource_map.csv`、`case.json`、`design.blif`、`synthesis.ys`、`implementation.openfpga`（LUT3 另附 `discovery_*` 与 `placement_proof.json`）。

## 快速执行指南

运行环境为 WSL `Ubuntu-20.04`（Python 3 标准库 + manifest 固定的 Yosys `0.43+22`、OpenFPGA `1.2.2520-dev`、Icarus Verilog `10.3`）。

```powershell
# 1. Windows PowerShell 下运行代表单套（自动分配新 run-id 目录，不覆盖历史 acceptance）
wsl.exe -d Ubuntu-20.04 --cd /mnt/d/openFPGA/openfpga4TJ_validation -- python3 scripts/run_case.py --case lut4_001
wsl.exe -d Ubuntu-20.04 --cd /mnt/d/openFPGA/openfpga4TJ_validation -- python3 scripts/run_case.py --case lut3_001
wsl.exe -d Ubuntu-20.04 --cd /mnt/d/openFPGA/openfpga4TJ_validation -- python3 scripts/run_case.py --case ff_001 --timeout 480
wsl.exe -d Ubuntu-20.04 --cd /mnt/d/openFPGA/openfpga4TJ_validation -- python3 scripts/run_case.py --case ram_001 --timeout 480
```

```bash
# 2. WSL 内执行整组验收（支持 --wave 输出 VCD 波形，默认关闭以节省磁盘）
cd /mnt/d/openFPGA/openfpga4TJ_validation
python3 scripts/run_suite.py --resource lut4
python3 scripts/run_suite.py --resource lut3
python3 scripts/run_suite.py --resource ff --timeout 480
python3 scripts/run_suite.py --resource ram --timeout 480
```

```powershell
# 3. 交付归档生成与完整性校验（输出目录必须位于验证工程之外）
python scripts/package_resources.py --output-dir D:/openFPGA/openfpga4TJ_resource_delivery/manual_v2.0
python scripts/package_resources.py --verify D:/openFPGA/openfpga4TJ_resource_delivery/manual_v2.0/openfpga4TJ_resource_vectors_v1.0.zip
```

## 验收汇总与适用边界

- **正式验收**：`results/<family>/suite_acceptance/suite_result.json` 与 `suite_coverage.json` 记录四组全部通过（LUT4 8/8、双 LUT3 8/8、FF 4/4、RAM 4/4，总计 `0` 失配位）。
- **负向自检**：`results/<family>/negative_control/` 验证单/双配置位定点注错均可被精确捕获，执行器返回非零失败状态。
- **适用边界**：① 基于冻结网表与单元模型的全片数字功能仿真；② 聚焦资源测试，不含任意互连开关专项；③ 仿真间隔（ns）及硅上封装 ball map、电气/SDF/ATPG 签核与 ATE 格式转换需在芯片测试导入阶段另行对接。
