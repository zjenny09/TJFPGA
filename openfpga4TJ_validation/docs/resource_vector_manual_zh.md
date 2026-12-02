# k4n4_dpram128 固定 FPGA 资源测试向量设计与使用说明书

| 文档属性 | 内容 |
|---|---|
| 文档版本 | v2.0（重构测试意图、针对性机理与精简工程手册） |
| 资源向量版本 | v1.0（24 套正式配置、激励、期望与全片验收证据不变） |
| 目标器件 | 固定 `k4n4_dpram128`（6×6 核心阵列，W=36，18,784 帧配置） |
| 测试覆盖范围 | LUT4（8 套）、双 LUT3（8 套）、FF（4 套）、原生 RAM（4 套），共 24 套 |
| 验收结论 | **24/24 全片仿真 PASS，0 不匹配位，物理覆盖与完整性全部通过** |
| 交付形式 | `docs/resource_vector_manual_zh.{md,docx,pdf}`（同源内容） |

> 本文档可独立阅读。文中相对路径均以验证工程根目录 `openfpga4TJ_validation/` 为基准（Windows 示例：`D:/openFPGA/openfpga4TJ_validation`，WSL 示例：`/mnt/d/openFPGA/openfpga4TJ_validation`）。

---

## 1. 总体测试架构与设计意图

### 1.1 器件资源与约束条件

本工程面向既有固定结构 FPGA `k4n4_dpram128`（原工程 `D:/openFPGA/openfpga4TJ` 为只读参考），在不改动阵列规模、路由通道宽度（W=36）、原生单元模型及配置接口的前提下，完全利用样片自身的可编程资源构造 24 套测试配置，并通过真实配置端口与外部 GPIO 完成全片功能验证。

| 硬件资源 | 固定规模 | 结构说明与映射关系 |
|---|---:|---|
| 核心阵列（device） | 6×6 | 含外圈 IO 后完整网格坐标为 `0..7 × 0..7`（8×8） |
| CLB 逻辑块 | 30 | 分布在 6×6 核心区非存储列上，每块含 4 个 FLE |
| FLE / LUT4 | 120 | 30 CLB × 4 FLE；单 4 输入模式（`mode=0`）共 1,920 位 LUT SRAM |
| 双 LUT3 半通道 | 240 | 同一批 120 个 FLE 切入劈分模式（`mode=1`），共享上述 1,920 位 SRAM |
| 触发器（DFFSRQ） | 240 | 每 FLE 2 个实际带异步置位/复位寄存器（`RST > SET`） |
| 原生双口 RAM | 3×16×8 | 位于 `(2,1)`、`(2,3)`、`(2,5)` 的 `dpram_16x8` 硬宏，共 384 位（48 字节） |
| 外部 GPIO | 192 | 四边各 48 路（每 IO tile 8 个 subtile），外加专用全局 `clk`、`set`、`reset` |
| 配置帧（frame） | 18,784 | 每条含 21 位地址 `address[0:20]` + 1 位数据 `data_in` |

> 注：LUT4 与双 LUT3 共用物理 SRAM；FF 测试链中的 XOR 数据逻辑也复用同一套 LUT 资源。因此 120 个 LUT4、240 个 LUT3 半通道和 240 个 FF 属于同一物理阵列的不同工作模式，而非叠加容量。

### 1.2 四组 24 套向量测试意图总览

测试向量的核心设计目标是**在固定 GPIO 引脚约束下实现全资源可控、可传播、可精确定位**。每组向量均针对对应硬件资源的典型缺陷模式构造：

| 资源组 | 用例数 | 目标物理资源 | 核心测试意图与针对缺陷 | 电路构造与激励策略 | 观测与覆盖目标 |
|---|---:|---|---|---|---|
| **LUT4** | 8 | 120 个 LUT4（30 CLB），1,920 位 SRAM | 检出真值表位固定 0/1、4 路输入端退化/悬空、地址译码混淆、综合误合并 | 120 路显式 `$lut(WIDTH=4)` 并行直出 GPIO；4 对互补 INIT，兼具全 4 输入真依赖与 16 地址唯一响应签名 | 16 行/套，120 路直出比对（15,360 位次）；全组覆盖 120 LUT4 × 16 输入及 1,920 SRAM 位 0/1 双值 |
| **双 LUT3** | 8 | 120 个 FLE 的 240 个 `ble3` 半通道（mode=1） | 检出劈分模式切换失败、同 FLE 两半通道串扰/互换/合并、3 输入译码或真值错误 | 棋盘 A/B 两区分置 15 CLB（各 120 输出）；先 discovery 打包取真实半通道，再同 FLE 两半赋不同 INIT（`B2/D4/E8/71` 轮换） | 8 行/套，120 路直出比对（7,680 位次）；全组并集覆盖 240 半通道 × 8 输入及 1,920 SRAM 位双值 |
| **FF** | 4 | 240 个物理 `DFFSRQ` 与输出注册多路器 | 检出时钟捕获失效、透明锁存退化、下降沿/低电平误采样、异步置位/复位及优先级错误、输出旁路 | 240 级移位链 + 逐级 2 输入 XOR；11 行异步前缀 + 1,282 周期（Flush/Walking/Toggle/PRBS）；5 阶段周期在保持期翻转 `D` 制造反事实；4 种链序与引脚轮换 | 6,421 行/套，外部串行 GPIO（25,684 位次）+ 内部 240 位只读状态比对（6,164,160 位次）；每 FF 满足 12 项时序判据 |
| **RAM** | 4 | 3 块原生 `dpram_16x8` 硬宏（384 位） | 检出位固定/跳变故障、地址译码混淆、同址 read-first 碰撞错误、`wen/ren` 抑制失效、非上升沿误读写、跨 bank 串扰 | 3 块并行 54 输入/24 输出；显式写建初态 + March C- + 55/AA/Walking + 地址签名 + 全 16×16 读写地址对 + 禁止写/读 + 有向 bank 隔离；5 阶段含诱饵刺激 | 6,480 行/套，step 81 起外部全位比对（614,304 位次）+ 已知存储位比对（9,894,144 位次）；4 套轮换 bank 坐标与签名盐值 |

### 1.3 三层验证闭环与适用边界

每套用例均通过三层独立证据形成完整验证闭环：
1. **独立参考模型（Oracle）**：期望 CSV 完全由逻辑真值表或 Python 状态机独立推演（`expected.csv`），与 DUT 实际输出严格分离。
2. **物理实现与只读探针**：综合网表、打包拓扑、VPR 布局布线、`frame_map.xml` 与仿真只读观测（`observed_*.csv`）互相印证，确保物理资源真正按目标模式落位，排除逻辑等效替代或组合旁路假阳性。
3. **受控负向对照**：在隔离副本中精确定点修改配置位，确认执行器能够准确拒绝错误并输出非零退出码。

**工程适用边界：**
1. 本交付结论基于冻结网表（`baseline/SRC/`）与冻结单元模型（`baseline/models/`）的全片数字功能仿真。
2. 当前交付聚焦于可编程逻辑、触发器与存储资源测试，不包含任意互连开关专项测试向量。
3. `case.json` 中的 `timing_ns`（如 5 ns、10 ns、100 ns）为数字仿真事件间隔，不代表硅上电气建立/保持时间或最高工作频率。
4. 封装 ball map 映射、IO 电气规格、ATE 机台测试程序转换（STIL/WGL）、以及带后端延迟的 SDF/PVT 与制造故障率（ATPG）签核属于芯片测试导入阶段工作。

---

## 2. LUT4 测试向量设计（`lut4_001` ~ `lut4_008`）

### 2.1 测试意图与针对性

LUT4 组验证全部 30 个 CLB 中 120 个物理 FLE 工作在单 4 输入模式（`mode=0`）时的完整功能，重点针对四类问题：
- **真值表配置位固定故障（Stuck-at 0/1）**：任何一位配置 SRAM 无法写 0 或写 1。
- **输入引脚退化或开路**：4 路地址线中某一路未接入译码树，导致函数退化为 3 输入或更低。
- **地址译码混淆**：部分地址线短路或译码错误，使不同逻辑地址返回相同输出响应。
- **综合/打包误合并**：多路相同逻辑被综合器优化为共用单个 LUT，导致资源覆盖不足。

### 2.2 电路构造与 8 套图样设计原理

每套 `design.v` 显式例化 120 个带 `(* keep = 1 *)` 属性的 `$lut #(.WIDTH(4))` 原语，采用**公共 4 位输入（`a[3:0]` → GPIO `0..3`）+ 120 路独立直出（`y[119:0]` → GPIO `48..167`）**的无压缩结构。放弃输出 XOR/MISR 压缩的原因在于：直出结构使任意一位外部比对失败都能沿 `resource_map.csv` 直接反查到唯一 `(clb_x, clb_y, fle)` 物理位置，零错误抵消风险。

8 套配置的真值表并非随机选取，而是由 **4 个基础函数及其逐位取反互补函数** 构成：

| 用例 | INIT (16-bit) | 互补配对 | 1 的个数 | 设计针对性 |
|---|---|---|---:|---|
| `lut4_001` / `lut4_002` | `659A` / `9A65` | 互为逐位取反 | 8 | 全 4 输入真依赖，基础响应对 1 |
| `lut4_003` / `lut4_004` | `A74C` / `58B3` | 互为逐位取反 | 8 | 全 4 输入真依赖，基础响应对 2 |
| `lut4_005` / `lut4_006` | `3687` / `C978` | 互为逐位取反 | 8 | 全 4 输入真依赖，基础响应对 3 |
| `lut4_007` / `lut4_008` | `0ED9` / `F126` | 互为逐位取反 | 8 | 全 4 输入真依赖，基础响应对 4 |

该图样集合在逻辑层面满足三项关键性质（已记录于 `design_rationale_checks.json`）：
1. **全四输入真依赖（All Inputs Essential）**：每个函数的 4 个输入均存在至少一组固定其余 3 位时翻转该输入即可改变输出的情况，避免出现退化函数掩盖输入通路问题。
2. **平衡与互补双值**：每套函数均含 8 个 `1` 和 8 个 `0`，且每对配置逐位取反，保证全部 16 个真值表项均可配置并读出 `0` 和 `1`。
3. **16 地址唯一响应签名**：4 个基础图样（`659A, A74C, 3687, 0ED9`）在 16 个逻辑输入地址 `0..15` 上输出的 4 位特征码依次为 `c, 5, 6, b, 9, 0, a, d, 3, e, f, 8, 4, 7, 1, 2`，**16 个地址互不相同**；8 套联合形成 16 个互异 8-bit 地址签名，显著提升地址译码混淆的检出概率。

### 2.3 执行、输入重映射与覆盖目标

- **逻辑期望计算**：对于逻辑输入整数 `a`（`0..15`），期望输出为 `(INIT >> a) & 1`。每套遍历 16 步，`mask_hex` 全为 `f`（30 个 `f`，共 120 位），每套产生 `16 × 120 = 1,920` 次外部输出位比较，整组 8 套总计 `15,360` 次。
- **物理输入重映射处理**：布局布线阶段 VPR/OpenFPGA 可能对 LUT 的 4 个物理输入引脚进行合法旋转。`resource_map.csv` 中的 `truth_bits` 记录按真实原语 `sram[0:15]` 顺序排列的配置位，`observed_luts.csv` 记录真实物理端口输入的 `input_bits`。
- **覆盖判据**：单套需满足 30 CLB、120 个不同 `physical_path`、`mode=0`，且每个物理 LUT 均观察到全部 16 种物理输入组合；整组取并集后，要求全片 `120 × 16 = 1,920` 个物理真值表 SRAM 位全部同时覆盖 `0` 与 `1`（共 `3,840` 个“位—状态”组合）。

---

## 3. 双 LUT3 测试向量设计（`lut3_001` ~ `lut3_008`）

### 3.1 测试意图与针对性

双 LUT3 组验证全部 120 个 FLE 切入双 3 输入劈分模式（`n2_lut3`，`mode=1`）下的 240 个 `ble3` 半通道（`half 0` 与 `half 1`），重点针对：
- **模式切换异常**：FLE 未能从 LUT4 模式正确配置为双 LUT3 模式（`mode` 位错误）。
- **半通道串扰与槽位互换**：同一 FLE 内两个半通道输出混淆、相互覆盖或共享控制位异常。
- **3 输入译码与共享 SRAM 位错误**：验证劈分模式下全部 240 个半通道独立可测、且共享的 1,920 位物理 SRAM 均可读写 0/1。

### 3.2 分区放置、异函数配对与 Discovery 打包机理

由于全片 240 路输出超过样片 192 个总 GPIO（还需保留 3 路输入），本组采用**棋盘分区 + 异函数配对 + 两阶段确定性打包**策略：

1. **A/B 棋盘分区与最小距离放置**
   按实际 CLB 坐标的奇偶性 `(x + y) % 2` 将 30 个 CLB 划分为互不重叠的 **A 区**（余数 0，15 个 CLB / 60 个 FLE / 120 路输出）和 **B 区**（余数 1，15 个 CLB / 60 个 FLE / 120 路输出），精准避开 `x=2` 的 RAM 列：
   - **A 区 15 个 CLB 坐标**：`(1,1), (1,3), (1,5), (3,1), (3,3), (3,5), (4,2), (4,4), (4,6), (5,1), (5,3), (5,5), (6,2), (6,4), (6,6)`。
   - **B 区 15 个 CLB 坐标**：其余 15 个 CLB 位置（完整清单见 `vectors/lut3/suite.json`）。
   为确保在固定 `W=36` 路由通道宽度下可靠布通，生成器采用位掩码动态规划求解 15 个打包 cluster 到分区内 15 个 CLB 位置的**最小输出 GPIO Manhattan 距离一一分配**（证明记录在 `placement_proof.json`），固定写入 `fix_clusters.place`。

2. **异函数配对与 Discovery 打包机理**
   若同一 FLE 内两半使用相同真值表，则无法区分两半是否接反或混用。因此本组要求同一 FLE 的 `half 0` 与 `half 1` 必须配置不同函数。然而在 VPR 打包过程中，逻辑输出 `y[i]` 并不按 `i` 的奇偶性固定落入 `ble3[0]` 或 `ble3[1]`（例如 `lut3_001` 的 `y[0..3]` 均落入 `half 1`）。为此，生成器采用两阶段流程：
   - **第一阶段（Discovery）**：先打包获取每个 `y[i]` 实际落入的 `ble3` 槽位；
   - **第二阶段（正式生成）**：按实测 `half` 分配对应 `INIT`，重新综合与打包，并校验 cluster / FLE / `ble3-to-output` 拓扑与第一阶段完全一致。
   各套权威映射保存在 `case.json` 的 `packed_half_by_output` 与 `init_by_output` 中。

3. **8 套配置轮换表**
   选取 4 个全 3 输入依赖且各含 4 个 `1`、4 个 `0` 的 8 位真值表 `B2`、`D4`、`E8`、`71`（单 half 跨 4 套对 8 个逻辑地址产生 `8, 1, 2, 4, b, d, e, 7` 8 个互异 4-bit 地址签名），在 A、B 两区分别轮换配对：

| 用例 | 物理分区 | `half 0` INIT | `half 1` INIT | 覆盖范围 |
|---|---|---|---|---|
| `lut3_001` / `lut3_005` | A / B | `B2` | `D4` | 各 15 CLB / 60 FLE / 120 半通道 |
| `lut3_002` / `lut3_006` | A / B | `D4` | `E8` | 各 15 CLB / 60 FLE / 120 半通道 |
| `lut3_003` / `lut3_007` | A / B | `E8` | `71` | 各 15 CLB / 60 FLE / 120 半通道 |
| `lut3_004` / `lut3_008` | A / B | `71` | `B2` | 各 15 CLB / 60 FLE / 120 半通道 |

### 3.3 执行与覆盖目标

- **接口与期望**：3 路输入 `a[2:0]` 接 GPIO `0..2`，120 路输出 `y[119:0]` 接 GPIO `48..167`。每套遍历 `0..7` 共 8 行，执行 `8 × 120 = 960` 次外部输出位比较（整组 8 套总计 `7,680` 位次）。
- **覆盖口径**：`resource_map.csv` 按每个 `physical_path` 列出 `half=0` 和 `half=1` 两行；因两半共享同一 16 位物理 SRAM，覆盖统计按 `physical_path` 去重后，要求整组 A ∪ B 覆盖全部 30 CLB、120 FLE、240 个独立半通道（每半观察全部 8 种物理输入），且全片 1,920 个物理 SRAM 位均见 `0` 和 `1`（3,840 个位—状态组合）。

---

## 4. 触发器 FF 测试向量设计（`ff_001` ~ `ff_004`）

### 4.1 测试意图与针对性

FF 组验证全部 240 个物理 `DFFSRQ`（每 FLE 2 个）的完整时序与异步控制行为，重点针对：
- **同步捕获失效**：上升沿无法正确捕获 `0→0`、`0→1`、`1→0`、`1→1` 四种状态跳变。
- **保持与边沿敏感缺陷**：锁存器式透明穿透（高电平或低电平期间 `D` 变化引起 `Q` 误跟随）、或下降沿误触发。
- **异步控制与优先级错误**：异步置位（`set`）、异步复位（`reset`）在无时钟沿时失效，或 `set` 与 `reset` 同时有效时未遵循 `RST > SET` 优先级。
- **输出旁路伪装**：CLB 输出多路器误选组合直通路径而非注册 `FF.Q`（`path 0`）。

### 4.2 移位链、逐级 XOR 反事实与 4 套配置轮换

为在仅占少量 GPIO 的前提下驱动和观测全部 240 个物理 FF，每套 `design.v` 直接例化 240 个 `$_DFF_P_` 与 240 个 2 输入 XOR `$lut`（`WIDTH=2, INIT=6`）组成**240 级可编程移位链**：
- **串联传播 + 串行观测**：外部 `seed` 从链头（`chain_stage=0`）注入，经 240 级逐拍传递至链尾（`chain_stage=239`）输出 GPIO，从而用 1 根外部输出线观测全片状态。
- **逐级 XOR 反事实保持刺激**：各级 FF 的 `D` 端均由前级输出与全局 `toggle` 信号经 XOR 门生成。状态递推公式为（`MASK` 为 240 个 1，`state` bit 0 为链头、bit 239 为链尾）：
  `next_state = (((state << 1) | seed) XOR (toggle ? MASK : 0)) AND MASK`
  在时钟保持高/低或下降沿等非捕获阶段翻转 `toggle`，可使全片 240 个 FF 的 `D` 端同时跳变为相反值，从而严格检验“**D 已变化而 Q 必须保持不变**”的反事实保持能力，消除“静止空等误判为保持正常”的盲区。
- **4 套链序与接口轮换**：为打破单一布局布线和固定 IO 的局限，4 套用例轮换链级联次序、GPIO 引脚组及 PRBS 初值：

| 用例 | 逻辑链顺序 `chain_order` | `seed` / `toggle` GPIO | 输出 GPIO | 时钟占位 GPIO | PRBS 初值 |
|---|---|---|---:|---:|---|
| `ff_001` | 正序：`0, 1, …, 239` | `0` / `1` | `48` | `2` | `0xA5` |
| `ff_002` | 逆序：`239, 238, …, 0` | `47` / `46` | `144` | `45` | `0x5B` |
| `ff_003` | 偶后奇：`0, 2, …, 238, 1, 3, …, 239` | `96` / `97` | `0` | `98` | `0xC3` |
| `ff_004` | 两端交错：`0, 239, 1, 238, …, 119, 120` | `144` / `145` | `96` | `146` | `0x6D` |

> 注：实际功能时钟始终由专用全局引脚 `fpga_top.clk` 驱动，异步置位/复位由专用全局 `set`/`reset` 引脚驱动；`fix_pins.place` 中的时钟占位 GPIO 仅用于满足 VPR 的 IO 布局约束，测试台同步镜像时钟至该脚。

### 4.3 异步控制前缀、分层激励与 5 阶段周期

每套激励共 **6,421 行**，由 **11 行异步控制前缀** 和 **1,282 个功能周期（每周期 5 行）** 组成：

1. **11 行异步控制前缀（step 0..10）**
   | step | 阶段标签 `phase` | 核心动作与测试意图 |
   |---:|---|---|
   | 0..1 | `initial_reset_low` → `reset_release` | `clk=0` 时拉高 `reset` 产生真实复位沿将全链清零，随后撤除 `reset` 验证保持 `0`（不依赖初值假设） |
   | 2..4 | `async_set_low` → `async_set_hold` → `async_set_release` | `clk=0` 时置位全链为 `1`，期间翻转 `seed=1, toggle=1` 干扰 `D` 端验证异步置位优先保持，随后撤除 `set` |
   | 5..6 | `async_reset_low` → `async_reset_release` | `clk=0` 时施加 `reset` 将全 `1` 链异步清零并伴随 `seed=1` 干扰，再释放 |
   | 7..10 | `priority_low` → `priority_clock` → `priority_falling` → `priority_release` | `set=1` 与 `reset=1` 同时有效，含上升沿与下降沿打拍，验证 `RST > SET` 优先级及撤除后稳定保持 `0` |

2. **1,282 个功能周期分层设计**
   - `flush_zero`（240 周期，`seed=0, toggle=0`）：全 `0` 冲洗全链，建立确定背景并覆盖 `0→0` 捕获。
   - `walking_one`（241 周期：1 拍 `seed=1` + 240 拍 `seed=0`）：将单个 `1` 脉冲从链头移过全部 240 级并送出链尾，逐级覆盖 `0→1` 与 `1→0` 跳变。
   - `fill_one`（240 周期，`seed=1, toggle=0`）：全 `1` 填充全链，覆盖 `1→1` 捕获。
   - `walking_zero`（241 周期：1 拍 `seed=0` + 240 拍 `seed=1`）：单 `0` 脉冲走过全部 240 级，在全 `1` 背景下再次检验级联传递。
   - `xor_toggle`（64 周期，`toggle=1, seed=cycle&1`）：开启逐级反相，产生高密度连续翻转激励。
   - `prbs`（256 周期）：由 8 位右移 Fibonacci LFSR（`x^8 + x^6 + x^5 + x^4 + 1`，新 bit 7 = 旧 bit `0 ^ 2 ^ 3 ^ 4`，周期 255，运行 256 拍）生成伪随机 `(seed, toggle)` 序列，覆盖多样化数据历史组合。

3. **单周期 5 阶段采样机理（`_setup` → `_capture` → `_hold_high` → `_falling` → `_hold_low`）**
   - `_setup`（`clk=0`）：建立本周期 `seed` 与 `toggle`，`Q` 保持不变。
   - `_capture`（`clk=1`）：产生上升沿，全部 240 个 FF 同步采样 `pre-D`。
   - `_hold_high`（`clk=1`）：时钟保持高电平，**强制 `toggle ^= 1` 翻转全链 `D` 端**，检验无透明锁存。
   - `_falling`（`clk=0`）：产生时钟下降沿，检验不会误采样反转后的 `D`。
   - `_hold_low`（`clk=0`）：恢复 `toggle`，`D` 端再次跳变，检验低电平保持稳定。
   每行执行流程为：施加控制与数据 → 等待 `data_setup=10 ns` 采集 `pre-Q/pre-D` → 施加 `clk` → 等待 `settle=10 ns` 采样外部输出及全片 `Q/D`。

### 4.4 覆盖目标

每套用例必须使**全部 240 个物理 `DFFSRQ`** 同时满足 **12 项逐 FF 行为判据** 及 **1 项配置结构判据**：
- **静态电平（2 项）**：`level_0`、`level_1`；
- **同步捕获（4 项）**：`capture_00`、`capture_01`、`capture_10`、`capture_11`（要求 `Q` 捕获真实 `pre-D`）；
- **反事实保持（3 项）**：`meaningful_hold_low`、`meaningful_hold_high`、`falling_hold`（均要求 `D` 发生实际变化且 `Q` 不变）；
- **异步控制（3 项）**：`async_set_low`、`async_reset_low`、`reset_set_priority_low`；
- **结构要求**：全部 240 路输出多路器必须配置为注册输出 `output_mux_path_id = 0`（`FF.Q`）。

每套外部串行比对 `6,421` 位次（全组 `25,684` 位次），内部只读状态辅助比对 `6,421 × 240 = 1,541,040` 位次（全组 `6,164,160` 位次）。

---

## 5. 原生双口 RAM 测试向量设计（`ram_001` ~ `ram_004`）

### 5.1 测试意图与针对性

固定样片在 `x=2` 列集成 3 块 `dpram_16x8` 硬宏（1 个 4 位写口 + 1 个 4 位读口 + 共享专用上升沿时钟，共 `3 × 16 × 8 = 384` 位；无硬件复位、无字节使能、同步 **read-first** 碰撞语义）。RAM 组重点针对：
- **存储单元故障**：每 bit 的固定 0/1 故障及 `0→1` / `1→0` 跳变故障；同字内位间耦合干扰。
- **地址译码混淆**：单口读/写地址译码错误或不同 bank 间地址/内容混叠。
- **同步 Read-First 碰撞语义**：同一上升沿对同一地址同时使能读写（`wen=1, ren=1, waddr=raddr`）时，是否准确输出写入前的旧字并存入新字。
- **使能与时钟沿严格性**：`wen=0` 禁止写、`ren=0` 输出保持，以及在非上升沿阶段出现有效使能和诱饵地址/数据时不得发生误读写。
- **跨 Bank 选择性隔离**：仅对单一 bank 写或读时，其余两个 bank 的存储内容与读出输出必须严格保持不受干扰。

### 5.2 三块并行接口、4 套轮换与位序映射

3 块硬宏单块占用 18 路输入（4 位 `waddr` + 4 位 `raddr` + 8 位 `data_in` + `wen` + `ren`）与 8 路输出（`data_out`），总计 `54 输入 + 24 输出 = 78` 个 GPIO，可直接全部并行接入 192 个 GPIO 中而无需时间复用。4 套配置轮换逻辑 `bank 0/1/2` 到物理 `(2,1)/(2,3)/(2,5)` 的对应关系、外部 GPIO 区间及地址特征盐值：

| 用例 | `bank 0 / 1 / 2` 坐标 | 输入起点 `S` | 输出起点 `O` | 时钟占位 GPIO | `signature_xor` |
|---|---|---:|---:|---:|---|
| `ram_001` | `(2,1) / (2,3) / (2,5)` | `0`（0..53） | `144`（144..167） | `54` | `0x00` |
| `ram_002` | `(2,3) / (2,5) / (2,1)` | `96`（96..149） | `24`（24..47） | `150` | `0x5A` |
| `ram_003` | `(2,5) / (2,3) / (2,1)` | `48`（48..101） | `168`（168..191） | `102` | `0xA5` |
| `ram_004` | `(2,5) / (2,1) / (2,3)` | `138`（138..191） | `48`（48..71） | `137` | `0xC3` |

对任意 `bank b ∈ {0, 1, 2}`，设输入基址 `B = S + 18b`、输出基址 `C = O + 8b`，引脚分配为：`waddr[b][0..3] = B..B+3`、`raddr[b][0..3] = B+4..B+7`、`data_in[b][0..7] = B+8..B+15`、`wen[b] = B+16`、`ren[b] = B+17`、`data_out[b][0..7] = C..C+7`。

**封装位序反转规则**：冻结网表包装层采用升序端口 `[0:3]` / `[0:7]`，而底层 `dpram128.v` 原语采用降序端口 `[3:0]` / `[7:0]`。因此物理边界存在固定位序反转：`phys_addr = reverse4(addr)`，`phys_data = reverse8(data)`。外部驱动和 `expected.csv` 均保持正常逻辑位序；内部存储参考 `expected_memory_hex` 及覆盖统计（`bank*128 + physical_address*8 + bit`）则严格按原语物理地址与位号核对。

### 5.3 八段针对性测试程序与无复位初态边界

由于硬宏无硬件复位且上电状态未知，本组采用**显式写建立初态 + 分阶段精确解锁比较 mask**的策略：
- **外部输出 mask 解锁边界**：前 16 个周期对三块全部 16 个地址显式写入 `0x00`。在首个有效同步读沿（`step 81`，即 `march_initial_read0_capture`）之前，外部输出为未知，`step 0..80` 的 `mask_hex = 000000`；从 `step 81` 起输出确定为 `000000`，此后剩余全部 `6,399` 行（含 `ren=0` 保持期间）持续执行全 24 位外部比对（`6,399 × 24 = 153,576` 位/套）。
- **内部存储字比对边界**：一旦某地址被真实写沿写入，对应 `known_words_hex` 立即置 `1` 并纳入内部只读比对（`2,473,536` 位/套）。

每套包含 **1,296 个操作周期**，每周期同样展开为 `_setup / _capture / _hold_high / _falling / _hold_low` 5 行，共计 **6,480 行**。其中后 3 个非上升沿阶段故意施加**地址偏移（+1 / +1 / +2 mod 16）、取反诱饵数据且将 `wen=ren=7` 全部拉高**，用于严格验证无有效上升沿时既不会改写内存也不会更新读输出。

| 程序段 | 周期数 | 核心操作与数据构造 | 针对的缺陷类型 |
|---|---:|---|---|
| 1. `march_init_write0` + `initial_read0` | 16 + 16 | 全地址写 `0x00` 后同步读回 | 建立已知初态，解锁全外部比较基准 |
| 2. 四段 March C- 升降序读/写 | 128 | 升序读0写FF、升序读FF写0、降序读0写FF、降序读FF写0 | 存储单元固定故障、跳变故障、单向地址耦合 |
| 3. `march_final_read0` | 16 | 末轮全地址读 `0x00` | 核对 March 终态清零完整性 |
| 4. 棋盘格与 Walking-1/0 背景 | 576 | 18 种背景（`55, AA` + 8 位 Walking-1 + 8 位 Walking-0），每背景升序写 16 + 降序读 16 | 字内相邻位耦合与数据通道位错/粘连 |
| 5. `address_signature` | 32 | 写后读 `(addr*17) ^ salt ^ signature_xor`（bank salt 依次为 `3C, 96, 69`） | 地址线译码混淆与跨 bank 数据混叠 |
| 6. `address_pairs_read_first` | 256 | 遍历每 bank 完整 `16×16` 读写地址对（偏移 `bank*5` 与 `bank*3`），写入当前目标字逐位取反值 | 同址 read-first 碰撞（新旧值必不相等）及异址同时读写干扰 |
| 7. 禁止写 / 禁止读与空闲保持 | 16 + 48 | `write_disabled` 提供取反数据但 `wen=0`；`read_hold_prime` + `read_disabled_write`（`ren=0, wen=1`）+ `idle_hold`（`wen=ren=0`） | `wen/ren` 控制信号失效、写渗透输出或读使能旁路 |
| 8. 三 bank 有向选择性隔离 | 192 | 依次激活 `bank 0/1/2`：prime → 仅读 active bank → 仅写 active bank（取反数据）→ 全读回 | 跨 bank 写/读使能串扰（覆盖全部 `3×2=6` 个有向对） |

### 5.4 覆盖目标

| 覆盖粒度 | 要求条件 | 每套达标指标 |
|---|---|---|
| 存储位级（7 项） | `write_0`, `write_1`, `read_0`, `read_1`, `write_01`, `write_10`, `write_disabled` | 每项 `384 / 384` 位 |
| 地址级（4 项） | `written`, `read`, `read_first`, `read_disabled` | 每项 `48 / 48` 地址 |
| 读写地址对 | 每 bank 完整 `16 × 16` 组合 | `768 / 768` 对 |
| 块级保持与使能（7 项） | `hold_high`, `hold_low`, `falling_hold` 及 `wen/ren` 4 种组合 (`00/01/10/11`) | 每项 `3 / 3` 块 |
| 块间有向隔离 | 单 bank 写隔离、单 bank 读隔离 | 各 `6 / 6` 有向对 |

---

## 6. 硬件接口、配置协议与文件格式速查

### 6.1 GPIO 物理网格坐标与驱动规则

192 个 GPIO 的权威索引由 `baseline/SRC/fpga_top.v` 实测绑定（`run_case.py` 会实时校验）。令 GPIO 编号为 `g ∈ [0, 191]`，边内 tile 序号 `q ∈ [0, 5]`，tile 内 subtile 序号 `s ∈ [0, 7]`：

| 芯片边 | GPIO 范围 | 编号公式 | VPR 网格坐标 `(x, y)` | 排布方向 |
|---|---|---|---|---|
| Top | `0..47` | `g = 8q + s` | `(q + 1, 7)` | 从左向右 |
| Right | `48..95` | `g = 48 + 8q + s` | `(7, 6 - q)` | 从上向下 |
| Bottom | `96..143` | `g = 96 + 8q + s` | `(6 - q, 0)` | 从右向左 |
| Left | `144..191` | `g = 144 + 8q + s` | `(0, q + 1)` | 从下向上 |

**接口安全规则**：配置复位（`pReset`）后器件所有 GPIO 默认方向为输出态（`DIR=0`）。因此 testbench 在整个配置加载期间将全部 192 路外部驱动释放为高阻 `Z`，仅在配置完成后才对当前用例声明的输入引脚开启驱动，输出引脚与未用引脚保持外部 `Z`。

### 6.2 真实配置加载协议

每套 `design.bit` 为 **18,784 行**纯文本，每行 22 个二进制字符：前 21 位直接对应端口 `address[0:20]`（按字符从左到右原始位序，不反转），末位为 `data_in`。所有 18,784 条记录（含数据为 `0` 的帧）均须完整写入，驱动由 `sim/fpga_config_driver.v` 执行：

| 步骤 | 端口操作 | 默认仿真间隔 |
|---:|---|---:|
| 1 | `pReset=1, enable=0`，全部外部 GPIO 释放为 `Z` | `100 ns` |
| 2 | `pReset=0, enable=0` | `5 ns` |
| 3 | `enable=0` 时更新当前帧 `address[0:20]` 与 `data_in` | `setup = 5 ns` |
| 4 | 拉高 `enable=1` 锁存写入配置存储 | `write = 5 ns` |
| 5 | 拉低 `enable=0` 保持地址与数据稳定 | `hold = 5 ns` |
| 6 | 顺序重复步骤 3~5 遍历全部 18,784 行，随后核对日志唯一输出 `FPGA_CONFIG_DONE rows=18784` | 功能阶段前完成 |

### 6.3 工程与交付目录层级说明

压缩包解压后得到唯一顶层目录 `openfpga4TJ_validation/`，内部按“冻结基线 / 向量输入 / 脚本模板 / 实现产物 / 验收证据”五层组织：

```text
openfpga4TJ_validation/
  manifest.json                  # 66 个冻结基线、原来源路径、工具及 Icarus 组件 SHA256
  delivery_manifest.json         # 归档打包工具生成的包内全量文件索引与校验清单
  README.md                      # 工程总览、测试意图速查与快速运行入口
  docs/                          # 本说明书同源交付件（.md / .docx / .pdf）
  baseline/                      # 只读 FPGA 器件基准快照
    SRC/                         # 顶层与子模块网表（含 lb/ 逻辑块、routing/ CB/SB、sub_module/ 单元）
    arch/                        # VPR 与 OpenFPGA 架构描述 (vpr_arch.xml / openfpga_arch.xml / fabric_key.xml / simulation.xml)
    models/                      # 冻结器件行为仿真模型（dff.v / latch.v / gpio.v / dpram128.v）
  scripts/                       # 向量生成、执行、独立校验、覆盖统计与归档打包脚本
  sim/                           # 公共仿真配置驱动、testbench 模板、原语仿真模型与编译配置
  vectors/<family>/              # 按 lut4 / lut3 / ff / ram 分组的正式向量与 suite.json
    <case>/                      # 单套用例目录（核心五件套 + 映射/元数据/构建脚本）
  work/<family>/<case>/          # 每套综合与实现的可追溯构建产物（保留用于核对物理映射）
    synthesis/                   # Yosys 综合产物（design.blif / design.json / yosys.log）
    implementation/              # OpenFPGA/VPR 打包、布局布线、位流及 frame_map/architecture_bitstream XML
    simulation/                  # 运行时生成的只读探针 include (observe.vh)、外部网表包装及局部 iverilog/vvp.conf
  results/<family>/              # 正式验收结果、负向自检与兼容性回归证据
    suite_acceptance/            # 整组汇总验收报告（suite_result.json / suite_coverage.json）
    <case>/acceptance/           # 单套正式验收结果（result.json / coverage.json / actual.csv / observed_*.csv / mismatch.csv / 日志）
    <case>/initial_smoke/        # 历史首轮冒烟记录（如 LUT4 超时排查、FF 初版复位排查、RAM 首套打通）
    <case>/*_compatibility/      # 跨阶段扩展时的代表用例回归记录（lut3 / ff / ram 阶段）
    negative_control/            # 受控单/双配置位注错自检定义 (definition.json / control_result.json / cli_rejection/)
```

**各子目录及关键文件详细职责：**

| 目录 / 子目录 | 核心内容与作用 |
|---|---|
| `baseline/SRC/` | 冻结的 `fpga_top.v` 与各模块 Verilog：`lb/` 存放 CLB/IO/Memory tile，`routing/` 存放 CB/SB 开关盒，`sub_module/` 存放 LUT/MUX/配置解码等基础电路。 |
| `baseline/arch/` 与 `models/` | VPR/OpenFPGA 架构 XML、Fabric Key，以及 `dff.v`/`latch.v`/`gpio.v`/`dpram128.v` 行为模型，为全片仿真和覆盖核对提供不可变器件基准。 |
| `scripts/` | `generate_*.py`（向量生成）、`run_case.py` / `run_suite.py`（单套/整组执行与自检）、`coverage_*.py`（物理资源与行为覆盖核验）、`*_spec.py` & `*_run_support.py`（FF/RAM 独立 Oracle 与观测支撑）、`common.py` & `fabric_support.py`（公共校验工具）、`package_resources.py`（归档打包与校验）。 |
| `sim/` | `fpga_config_driver.v`（18,784 帧真实配置驱动）、4 组 `*_tb_template.v`（全片测试台模板）、3 个 `*_primitive_sim.v`（`design.v` 源码级原语模型）、`iverilog_vvp.conf`（禁用超时 `nodangle` 的独立编译配置）。 |
| `vectors/<family>/<case>/` | 含**核心五件套**（`design.v`、`design.bit`、`pin_constraints.xml`+`fix_pins.place`[+`fix_clusters.place`]、`tb.v`、`expected.csv`）及**追溯构建文件**（`resource_map.csv`、`case.json`、`design.blif`、`synthesis.ys`、`implementation.openfpga`，LUT3 另含 `discovery_*` 与 `placement_proof.json`）。 |
| `work/<family>/<case>/` | 保存 `case.json` 中 `implementation.hashes` 引用的全部综合（`synthesis/`）与布局布线/位流映射（`implementation/`）产物，支撑物理覆盖溯源；`simulation/` 存放只读观察探针和仿真包装文件（不含可再生成的 `.vvp`/`.vcd` 大缓存）。 |
| `results/<family>/` | 除 `suite_acceptance/`、`acceptance/` 与 `negative_control/` 外，还保留 `design_source_smoke.json`（源码级检查）、`model_smoke.json`（RAM 包装位序检查）、`*preservation.json`（前序版本字节保持性核对）、`integrity.json`（依赖完整性）及 `compatibility.json`（兼容性回归汇总）。 |

**外部交付目录（如 `manual_v2.0/`）配套文件说明：**

| 交付文件 / 目录 | 作用 |
|---|---|
| `openfpga4TJ_resource_vectors_v1.0.zip` 及 `.sha256` | 完整验证工程压缩包及整包 SHA256 校验文件 |
| `资源测试向量说明书_v2.0.{md,docx,pdf}` | 与包内 `docs/` 完全一致的三格式说明书 |
| `配套使用说明_README_v2.0.md` | 与包内 `README.md` 完全一致的快速入口说明 |
| `delivery_inventory.csv` | 24 套正式用例参数、比较计数、比特流哈希与结果路径的机器可读索引 |
| `archive_verification.json` / `document_render_check.json` / `delivery_check.json` | 归档 CRC/SHA256 校验报告、文档排版字形检测报告及与 v1.0 的载荷一致性核对报告 |
| `verification/document_pages/` 与 `SHA256SUMS.txt` | PDF 代表页视觉抽检渲染图，以及本交付目录全部文件的 SHA256 总索引 |

### 6.4 CSV 与观测文件字段速查

| 文件 | 适用组 | 关键字段与格式约定 |
|---|---|---|
| `expected.csv` | LUT4 / LUT3 | `step,input_hex,expected_hex,mask_hex`（输出为 30 个 hex 字符 / 120 位，bit `i` 对应 `y[i]`） |
| `expected.csv` | FF | `step,phase,clk,set,reset,seed,toggle,expected_hex,mask_hex,expected_state_hex`（`expected_hex` 为 1 位链尾，内部状态 60 hex 字符按 `chain_stage` 排列） |
| `expected.csv` | RAM | `step,phase,clk,waddr_hex,raddr_hex,data_in_hex,wen_hex,ren_hex,expected_hex,mask_hex,expected_memory_hex,known_words_hex`（3 bank 打包中 **bank 0 在最右 nibble/byte**，内部存储 96 hex 按原语位序） |
| `actual.csv` | 全部 | 在 `expected` 相应输入控制列后附 `actual_hex,expected_hex,mask_hex,match`；RAM 另含 24 位四态无损列 **`actual_bin`**（确保单比特 `Z/X` 精准定位而不被整 nibble 掩盖） |
| `observed_*.csv` | 全部 | 仿真只读原语观测：LUT 为 `input_bits,truth_bits,mode,lut_output`（LUT3 含 `half`）；FF 为 `pre_q_hex,pre_d_hex,q_hex,d_hex,clk_hex,set_hex,reset_hex`；RAM 为 `pre_memory_hex,memory_hex,pre_output_hex,output_hex,...` |
| `mismatch.csv` | 全部 | 逐位不匹配明细（通过时仅保留表头），含 `step`、位置/信号标识、`gpio`、`actual`、`expected`、`reason` |
| `resource_map.csv` | 全部 | 逻辑名称、GPIO/坐标/级次/bank 映射、`physical_path` 及物理配置模式/位序声明 |

---

## 7. 运行指南、验收判据与故障定位

### 7.1 运行环境与工具版本

执行脚本使用 Python 3 标准库，在固定 WSL `Ubuntu-20.04` 环境下调用经过 `manifest.json` 哈希校验的工具链：
- **Yosys**：`0.43+22`（`/mnt/d/openFPGA/openfpga4TJ/openfpga/io_constraint_tool_win/tools/bin/yosys`）
- **OpenFPGA**：`1.2.2520-dev+0d82682a7-dirty`（同目录 `openfpga`）
- **Icarus Verilog / vvp**：`10.3 (stable)`（`/usr/bin/iverilog`、`/usr/bin/vvp`）

全片网表编译通过 `-B` 参数指定工程自带的 `sim/iverilog_vvp.conf`（保留 `cprop` 并省略在全片网表上超时的 `nodangle` 优化），无需修改系统安装配置。

### 7.2 常用执行、打包与重生成命令

1. **Windows PowerShell 运行单套代表用例**（自动验证输入与基线指纹，生成全新 `--run-id` 目录，保留历史 `acceptance`）：
   ```powershell
   wsl.exe -d Ubuntu-20.04 --cd /mnt/d/openFPGA/openfpga4TJ_validation -- python3 scripts/run_case.py --case lut4_001 --run-id verify_lut4_01
   wsl.exe -d Ubuntu-20.04 --cd /mnt/d/openFPGA/openfpga4TJ_validation -- python3 scripts/run_case.py --case lut3_001 --run-id verify_lut3_01
   wsl.exe -d Ubuntu-20.04 --cd /mnt/d/openFPGA/openfpga4TJ_validation -- python3 scripts/run_case.py --case ff_001 --timeout 480 --run-id verify_ff_01
   wsl.exe -d Ubuntu-20.04 --cd /mnt/d/openFPGA/openfpga4TJ_validation -- python3 scripts/run_case.py --case ram_001 --timeout 480 --run-id verify_ram_01
   ```
2. **WSL 内整组执行与按需抓取波形**（`--timeout` 为单次外部工具调用超时秒数，默认 300；追加 `--wave` 生成 VCD 波形）：
   ```bash
   cd /mnt/d/openFPGA/openfpga4TJ_validation
   python3 scripts/run_suite.py --resource lut4 --run-id suite_lut4_01
   python3 scripts/run_suite.py --resource lut3 --run-id suite_lut3_01
   python3 scripts/run_suite.py --resource ff --timeout 480 --run-id suite_ff_01
   python3 scripts/run_suite.py --resource ram --timeout 480 --run-id suite_ram_01
   ```
3. **交付归档打包、完整性校验与异地解包复跑**：
   ```powershell
   python scripts/package_resources.py --output-dir D:/openFPGA/openfpga4TJ_resource_delivery/manual_v2.0
   python scripts/package_resources.py --verify D:/openFPGA/openfpga4TJ_resource_delivery/manual_v2.0/openfpga4TJ_resource_vectors_v1.0.zip
   python -m zipfile -e D:/openFPGA/openfpga4TJ_resource_delivery/manual_v2.0/openfpga4TJ_resource_vectors_v1.0.zip D:/openFPGA/openfpga4TJ_delivery_smoke
   ```
4. **按需重新生成向量**（仅在需要重建工作区产物时执行，生成后须重新跑通对应 `run_suite.py`）：
   ```bash
   python3 scripts/generate_lut4.py           # 或 --case lut4_001
   python3 scripts/generate_lut3.py --all     # 或 --case lut3_001
   python3 scripts/generate_ff.py --all       # 或 --case ff_001
   python3 scripts/generate_ram.py --all      # 或 --case ram_001
   ```

### 7.3 自动验收判据与常见故障速查

单套结果判定必须同时满足四项条件（`result.json` 中 `pass=true` 且 `integrity_pass=true`）：① 运行前后基线、工具及 case 哈希完全一致；② 独立 Oracle 重算与 `expected.csv` 一致；③ 日志包含唯一 `FPGA_CONFIG_DONE rows=18784` 与组 PASS 标记，且 Python 独立逐位四态比较（已使能位禁止 `X/Z`）零失配；④ 物理资源去重与全部行为覆盖达标。
> 注意：Icarus 10.3 在触发 `$fatal` 时仍可能向操作系统返回退出码 `0`，因此必须以 Python 执行器的最终退出码和 `result.json` 结论为准。

| 异常现象 | 常见根因 | 排查与处理方式 |
|---|---|---|
| 基线或工具哈希校验失败 | 移动环境后 `manifest.json` 中固定源路径/工具缺失或内容被修改 | 恢复 `Ubuntu-20.04` 原路径依赖；勿手动篡改哈希掩盖环境差异 |
| FF 不移位或 RAM 无读写响应 | 仅驱动了 `fix_pins.place` 时钟占位 GPIO，未驱动专用 `fpga_top.clk` | 检查 `tb.v` 与 `observed_*.csv` 中的原语时钟端口信号 |
| 已配置但输出全为 `X` 或 `Z` | 配置阶段未释放 GPIO 导致输出冲突，或引脚方向/位号映射错误 | 核对 `case.json` 引脚清单与 `resource_map.csv` 确认实际 GPIO |
| RAM 内部存储或地址对照出错 | 混淆了逻辑位序与底层原语 `[3:0]`/`[7:0]` 降序端口 | 对内部原语观测应用 `reverse4`/`reverse8` 转换后再比对 |
| 编译阶段卡住或超时 | 未使用工程独立的 `sim/iverilog_vvp.conf`（触发 `nodangle` 死信号清理超时） | 保持通过 `run_case.py` 调用仿真并设置合理正值 `--timeout` |
| CSV 格式或步号校验报错 | 用电子表格软件打开保存导致前导零丢失或表头变更 | 恢复受控原始 CSV 文件 |
| 报错 `run-id` 目录已存在 | 试图复用旧结果目录覆盖历史记录 | 更换唯一 `--run-id` 或省略该参数由系统自动分配时间戳 |
| 报错找不到 `work/` 实现证据 | 将 `work/<family>/<case>/` 当作普通缓存全部清空 | 从归档恢复 `work/` 下的 `synthesis/` 与 `implementation/` 声明文件 |

---

## 8. 验收结果、负向自检与芯片/ATE 交接

### 8.1 全片验收汇总

24 套正式用例已在固定 `k4n4_dpram128` 完整网表上全部通过全片数字功能与物理覆盖验收，每套均完成完整 18,784 条配置写入：

| 资源组 | 正式套数 | 外部 GPIO 比较位次 | 内部辅助比较位次 | 失配位 | 核心物理覆盖达标情况 | 正式报告路径 |
|---|---:|---:|---:|---:|---|---|
| **LUT4** | `8/8 PASS` | `15,360` | —（观测物理输入/SRAM） | `0` | 30 CLB / 120 LUT4 × 16 物理输入；1,920 SRAM 位全双值（3,840 位态） | `results/lut4/suite_acceptance/` |
| **双 LUT3** | `8/8 PASS` | `7,680` | —（观测物理输入/SRAM） | `0` | 30 CLB / 120 FLE / 240 半通道 × 8 物理输入；1,920 SRAM 位全双值 | `results/lut3/suite_acceptance/` |
| **FF** | `4/4 PASS` | `25,684` | `6,164,160` | `0` | 4 份不同码流；每套 240/240 FF 覆盖全部 12 项判据；注册 mux 全为 `path 0` | `results/ff/suite_acceptance/` |
| **原生 RAM** | `4/4 PASS` | `614,304` | `9,894,144` | `0` | 4 份不同码流；3/3 块、384/384 位、48/48 地址、768 地址对、6+6 有向隔离全达标 | `results/ram/suite_acceptance/` |

逐套验收证据（`result.json`、`coverage.json`、`actual.csv`、`observed_*.csv`、`mismatch.csv` 与日志）保留在 `results/<family>/<case>/acceptance/`。同目录还保留了源码级检查（`design_source_smoke.json`、`model_smoke.json`）、跨阶段回归（`compatibility.json`）及版本保持性核对（`*preservation.json`）证据。

### 8.2 受控负向自检证据

为验证检查链路真实具备拒错能力，工程在隔离副本中对四组分别实施定点单/双配置位注错（不改预期与模型，正式向量保持不变），执行器均精确捕获并给出 `CLI exit code = 1`：

| 资源组 | 受控注错方式（修改配置位数） | 外部检出失配 | 内部状态误差 | 证明的检验能力 | 证据路径 |
|---|---|---:|---:|---|---|
| **LUT4** | 翻转 `lut4_001` 首帧数据位（1 bit） | `8` 位次 | 见 LUT 观测 | 配置帧数据位篡改可被外部输出准确捕获 | `results/lut4/negative_control/` |
| **LUT3** | 按 `frame_map.xml` 翻转 `lut3_001` 第 613 帧真值位（1 bit） | `1` 位次 | 定位 GPIO 57 输入 7 | 精确至单物理半通道单真值位的误差定位能力 | `results/lut3/negative_control/` |
| **FF** | `ff_001` 链尾输出 mux 由 `100`（FF.Q）改为 `010`（组合旁路，2 bit） | `2,765` 位次 | `0` 失配 | 即使内部寄存器状态全对，链尾组合旁路仍会在 step 3 被外部串行口抓出 | `results/ff/negative_control/` |
| **RAM** | `ram_001` GPIO 144 方向由输出 `DIR=0` 改为输入 `DIR=1`（1 bit） | `6,399` 个 `Z` 位 | `0` 失配 | 前 81 行未知期零误报，step 81 起逐行精确抓出单 bit `Z` 且同 nibble 其余 3 位零误算 | `results/ram/negative_control/` |

### 8.3 芯片与 ATE 平台交接要点

本交付提供配置码流、真实 GPIO 逻辑映射、时序激励、期望与 mask、物理定位映射及全片仿真参考，可作为芯片测试工程输入。导入实体 ATE 平台前须补齐下述平台侧独立输入：

| 平台侧必需输入 | 说明 |
|---|---|
| 封装 Ball Map | 192 路 GPIO 及专用控制端口到芯片封装引脚/焊盘的映射表 |
| IO 电气规范 | 供电电压域、高低电平门限、驱动强度与负载保护限制 |
| 硅上 Timing Set | 实际芯片配置建立/保持时间、功能时钟周期与输出采样窗口 |
| 配置接口适配器 | 21 位地址 + 1 位数据 + 使能的测试机通道映射与码流驱动时序 |
| ATE Pattern 文件 | 将 `design.bit` 与 `expected.csv` 转换为机台格式（如 STIL / WGL / 厂商 Pattern） |

**测试程序转换 5 条核心守则：**
1. **配置期高阻保护**：`pReset` 后 GPIO 默认处于输出态，机台在配置阶段必须将所有 GPIO 通道设为高阻，配置完成才切入驱动/采样。
2. **专用控制独立连接**：`fpga_top.clk`、专用 `set/reset` 与配置 `pReset` 分别独立接线，不可用 VPR 占位 GPIO 替代专用时钟，也不可用 `pReset` 代替 FF 功能异步复位。
3. **FF 时序语义保持**：完整保留首行 `reset` 断言沿与每周期 5 阶段（含高/低电平保持期间的 `toggle` 反事实翻转）。
4. **RAM 初态与 Mask 边界**：保留前 16 周期显式写 `0x00` 初始化序列；前 81 行外部对比使能（mask）关闭，自第 81 行首次同步读起全 24 位持续比对。
5. **观测边界对齐**：ATE 仅能观测外部 GPIO（如 FF 仅测 1 位链尾串行输出），不可将仿真内部 `observed_*` 探针直接当作硬件可测引脚；转换完成后应先用已知正向向量与上述负向错例在机台自检通过。

---

## 附录 A：24 套正式用例总表与 `design.bit` SHA256

下表所有用例均通过原始全片验收（`PASS`，`integrity_pass=True`，`mismatch_bits=0`，配置帧数均为 `18,784`），并与归档 `delivery_inventory.csv` 严格一致：

| 用例 ID | 关键配置特征 | 激励行数 | 外部位比较 | `design.bit` 字节级 SHA256 |
|---|---|---:|---:|---|
| `lut4_001` | INIT `659A` | 16 | 1,920 | `9316fed2294cc878d2be4ce2d6ade1b3ae9c15bb55ceb806c0983c56e44df948` |
| `lut4_002` | INIT `9A65`（互补） | 16 | 1,920 | `a6b6d363ff3b5eece5dd28ea025abff2fafcf1b980f2f1da1c54fb433e3dcde9` |
| `lut4_003` | INIT `A74C` | 16 | 1,920 | `83005eb369b30a8162d6fd33a9d2934e431cc352d7b2e1d47c3ef2934e13c138` |
| `lut4_004` | INIT `58B3`（互补） | 16 | 1,920 | `e7017eab381b5ea95ba24894ae5624070c079c3b2ecb788420a68d3634fe3a15` |
| `lut4_005` | INIT `3687` | 16 | 1,920 | `fd87a6e92035f86c65b1197c7a69ca7162e4a7765f1da551724d88e35329619d` |
| `lut4_006` | INIT `C978`（互补） | 16 | 1,920 | `29dba6509d26cbec5006befc9e8d94cba5646099a6f0b841b7d20d3fed61d44c` |
| `lut4_007` | INIT `0ED9` | 16 | 1,920 | `a762442459b5643b05e20731919d42ab574cb5316ea278620593f2fa4af21971` |
| `lut4_008` | INIT `F126`（互补） | 16 | 1,920 | `76aadb4c34351f152b6a5129f651416dbc70422324a1f42e30a48a403ef42625` |
| `lut3_001` | A 区，half 0/1: `B2/D4` | 8 | 960 | `4036d8cfd206d7e85a0bf2f0688a8e8a19a3c90614fe5860e1360a76f6afa3be` |
| `lut3_002` | A 区，half 0/1: `D4/E8` | 8 | 960 | `80d6652632c9788b23672e54e5465496d15317ea875f60eed6b93cabc0b83d7e` |
| `lut3_003` | A 区，half 0/1: `E8/71` | 8 | 960 | `e81316cfd5498423af74c40c7e1b9a9a6bc09d584bcd324d8e547590edbbe62d` |
| `lut3_004` | A 区，half 0/1: `71/B2` | 8 | 960 | `70e3f7f61f493f487500a36c8a3d47a9e829df73a452f244e3a1bd10471d2f4b` |
| `lut3_005` | B 区，half 0/1: `B2/D4` | 8 | 960 | `2d335edfdf552cd02c59afd7e9d879a71c28f59d75f8769279ebf2d11c2d6396` |
| `lut3_006` | B 区，half 0/1: `D4/E8` | 8 | 960 | `46c24291075e20bc49c47d5f51b2cec703646469c06ce68991fc624f05048396` |
| `lut3_007` | B 区，half 0/1: `E8/71` | 8 | 960 | `e30df241883083cf6f927a5fa4389e180556d816150d3bfd387d5491a3ff311d` |
| `lut3_008` | B 区，half 0/1: `71/B2` | 8 | 960 | `37a6fd3427016f7a983cb18842212b0102ed2d55562b0e2971529b12a83d7974` |
| `ff_001` | 正序链，PRBS `0xA5` | 6,421 | 6,421 | `4c29430a8eb53a01ef8c9b13abee0824a9c02d29a7fdd9712857eb76000d3c39` |
| `ff_002` | 逆序链，PRBS `0x5B` | 6,421 | 6,421 | `983e4b49d7f3b8d282736db8449ac3a467dd7ac65c4fb03727788990579986d8` |
| `ff_003` | 偶后奇链，PRBS `0xC3` | 6,421 | 6,421 | `da5766a4044fb6eeaac386bd2458317e518111c2e1a968f2aef086c414e8f58d` |
| `ff_004` | 两端交错链，PRBS `0x6D` | 6,421 | 6,421 | `373e7ea40d2ce6e753227fb6fb9441750d7912d4641f487319f63a11836eb6e9` |
| `ram_001` | `y=1/3/5`，XOR `0x00` | 6,480 | 153,576 | `46a7965e0e95b8a0b25796753557c3a18613dfa2929cf9a4fdd70da8ff675457` |
| `ram_002` | `y=3/5/1`，XOR `0x5A` | 6,480 | 153,576 | `144c1222eb214d4b43217e5afeaa649ed2542ee76b841ad43e36989918fe3d18` |
| `ram_003` | `y=5/3/1`，XOR `0xA5` | 6,480 | 153,576 | `f4ac2a8cb8c41a9f4f745be2bb5355e7fd20b49ced7ee5fa012fb9a580f1e674` |
| `ram_004` | `y=5/1/3`，XOR `0xC3` | 6,480 | 153,576 | `ee646b9bc800d6c312f54bb3b7f925b317cf440d3bb77d832f9ae84fc05a6569` |

---

## 附录 B：覆盖与比较计数公式速查

| 指标对象 | 计算公式 | 结果与口径说明 |
|---|---|---|
| FLE / LUT4 物理位置 | `30 CLB × 4 FLE` | `120` 个独立物理位置 |
| 双 LUT3 半通道 / FF 数量 | `120 FLE × 2` | `240` 个半通道（`mode=1`）或 `240` 个 `DFFSRQ` |
| 物理 LUT SRAM 容量与位态 | `120 × 16` / `1,920 × 2` | `1,920` 个真值表位，`3,840` 个 `0/1` 位—状态组合 |
| LUT4 外部比对位次 | 单套 `16 × 120` / 整组 `8 × 1,920` | `1,920` 位次/套，整组 `15,360` 位次 |
| 双 LUT3 外部比对位次 | 单套 `8 × 120` / 整组 `8 × 960` | `960` 位次/套，整组 `7,680` 位次 |
| FF 每套行数与比对位次 | 行数 `11 + 1,282 × 5 = 6,421` | 外部 `6,421` 位次 + 内部 `6,421 × 240 = 1,541,040` 位次 = `1,547,461` |
| RAM 容量与地址对 | `3 × 16 × 8` / `3 × 16 × 16` | `384` 存储位（`48` 字），`768` 对读写地址对，写/读有向隔离各 `6` 对 |
| RAM 每套行数与外部比对 | `1,296 × 5 = 6,480` 行 | 外部 `(6,480 - 81) × 24 = 153,576` 位次（扣除前 81 行未知输出） |
| RAM 每套内部存储比对 | 逐行 `∑ popcount(known_words) × 8` | `2,473,536` 位次/套（每字首次写入后即时纳入比对）；单套总计 `2,627,112` |
