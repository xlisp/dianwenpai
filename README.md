# 电蚊拍电子电路完整设计（3.7V 锂电输入 → 3.5kV DC 输出）

本项目提供一套完整、可验证、符合家用杀虫器国家安全标准（**GB 4706.76 / IEC 60335-2-59**）的 **3.7V 输入 → 3.5kV 直流输出电蚊拍**电子硬件设计方案，包含中文设计文档、矢量原理图、KiCad 原理图、SPICE 仿真网表、完整 BOM 以及 Python 参数校核与瞬态波形仿真脚本。

> [!WARNING]
> **高压安全警示**：本电路工作时拍面及高压区存在 **3.5kV 直流高压**。虽然电路严格按安规限制了放电电荷量与持续短路电流，但调试与维修阶段仍须遵守高压作业规范，切勿带电徒手触碰高压侧焊点及变压器次级。

---

## 1. 为什么采用 3.5kV 而非 20kV？

在常规电蚊拍结构中，三层金属网的层间间距通常为 **3.0~3.5 mm**。干燥空气在金属网非均匀电场下的击穿场强约为 **1.5~2.5 kV/mm**：
- 若输出 **20kV**，空气击穿距离可达 **10~20 mm**，普通网面尚未接触蚊虫即会持续拉弧短路、产生大量臭氧，同时存在严重的高压爬电与电击风险；
- 调整为 **3.5kV DC** 后，3.2 mm 网距对应的空气击穿阈值约为 **7.0 kV**（> 2× 防自击穿裕量），而蚊虫飞入后瞬间缩短空气隙并触发约 **67 mJ** 能量放电，既能干脆利落地灭蚊，又可安全通过国标残余电压与限流安规考核。

---

## 2. 核心电气与安规规格

| 参数项 | 设计指标 | 校核 / 仿真结果 | 依据标准 / 备注 |
| --- | --- | --- | --- |
| 供电电源 | 单节 18650 锂电池（3.7V 标称） | 3.2V ~ 4.2V 稳定工作 | 推荐 1500mAh，带 DW01A+FS8205A 保护 |
| 充电接口 | USB Type-C 5V（支持 C-to-C） | TP4056 恒流 500mA | 双 5.1kΩ CC 下拉，红充绿满指示 |
| 升压拓扑 | 2SC2655 自激反激 + EE16 + 2级 CW 倍压 | $f \approx 28\text{ kHz}$，$B_{max} = 0.256\text{ T}$ | 磁芯无饱和，三极管耐压裕量充足 |
| 拍面输出电压 | **3.5 kV DC** | 稳态仿真 **3.51 kV** | 约 **20 ms** 建压至 95% |
| 单次放电储能 / 电荷 | $C_{out} = 11\text{ nF}$ (2×22nF/2kV 串联) | $E = 67.4\text{ mJ}$，$Q = 38.5\text{ }\mu\text{C}$ | $Q < 45\text{ }\mu\text{C}$ 人体瞬时触碰安全限值 |
| 断电 1 秒残余电压 | 4×3.9MΩ RI40 串联泄放（15.6MΩ） | 标称 **13.3 V** / 最坏容差 **28.1 V** | **GB 4706.76 强制要求 $\le 34\text{ V}$** |
| 持续短路电流 | 变压器与倍压级固有阻抗限流 | **< 1.0 mA** | **GB 4706.76 强制要求 $< 10\text{ mA}$** |
| 防误触控制 | 三档总开关 + 点动高压按键 | 松手即停振并自动泄放 | 附带第 3 档 365nm 紫光诱蚊模式 |

---

## 3. 仓库目录结构

```text
dianwenpai/
├── README.md                              # 项目总览与快速指南
├── bom/
│   ├── BOM.csv                            # 完整元器件物料清单（CSV）
│   ├── BOM_说明.md                        # 关键高压器件选型、降额与替代方案
│   ├── 购买清单.md                        # 实做购买清单：料号与价格、变压器材料、外壳、耗材与工具
│   └── 购买清单.csv                       # 购买清单的可勾选表格版（CSV）
├── docs/
│   ├── 01_系统方案与电路原理.md            # 系统框图、五大模块电路原理与仿真波形
│   ├── 02_高频变压器绕制与倍压计算.md      # EE16 绕制工艺、气隙计算与 CW 倍压推导
│   ├── 03_PCB布局与高压安规设计.md         # 高低压隔离、爬电距离、开槽与国标测试项
│   ├── 04_装配调试与安全测试指南.md        # 分模块焊接调试、无高压探头安全测法与排障
│   ├── 05_自激反激振荡电路深度解析与设计指南.md # 起振条件、放大系数、双电感机理与 7 步设计法
│   ├── 06_用Clojure函数式思维理解电蚊拍电路.md # 用 ->> / iterate / EDN 代码思维拆解电路
│   └── images/
│       ├── transformer_waveforms.png      # EE16 反激开关波形仿真图
│       ├── hv_charge_discharge_sim.png    # 3.5kV 建压、灭蚊放电与 1s 泄放曲线图
│       ├── osc_circuit_anatomy.png        # 振荡电路四大通路精解与审图勘误对照图
│       ├── osc_four_phase_waveforms.png   # 单周期四阶段微观物理波形图
│       ├── osc_barkhausen_and_gain.png    # 巴克豪森起振条件与四种放大系数演化图
│       ├── osc_two_inductors_vs_one.png   # 初级双电感(耦合绕组) vs 单电感对比图
│       └── osc_design_flowchart.png       # 7 步工程设计流程与开关管 SOA 选型图
├── hardware/
│   ├── schematic.svg                      # 完整矢量电路原理图（浏览器直接查看）
│   ├── dianwenpai_3k5v.cir                # LTspice / ngspice 兼容 SPICE 仿真网表
│   └── kicad/
│       └── dianwenpai_3k5v.kicad_sch      # KiCad 8 原理图文件
└── scripts/
    ├── design_calc.py                     # 参数核算与 GB 4706.76 安规自动校核脚本
    ├── simulate_hv.py                     # 高压升压与自动泄放时域仿真绘图脚本
    ├── generate_schematic_svg.py          # 矢量原理图 SVG 生成脚本
    ├── generate_oscillator_diagrams.py    # 振荡电路深度解析 5 张原理/波形图生成脚本
    └── dianwenpai_model.clj               # 可直接运行的 Clojure 函数式电路与振荡器状态机模型
```

---

## 4. 快速开始与验证

### 4.1 运行工程参数校核与瞬态仿真（Python 3 + NumPy + Matplotlib）

```bash
# 1. 运行全套电气与 GB 4706.76 安规自动校核
python3 scripts/design_calc.py

# 2. 重新运行高压建压/灭蚊放电/1秒残余电压泄放仿真并生成波形图
python3 scripts/simulate_hv.py

# 3. 重新生成完整矢量原理图 hardware/schematic.svg
python3 scripts/generate_schematic_svg.py
```

### 4.2 打开硬件原理图与 SPICE 网表

- **直接浏览原理图**：用任意现代浏览器打开 [schematic.svg](file:///home/ubuntu/cppro/dianwenpai/hardware/schematic.svg)。
- **KiCad 编辑**：使用 KiCad 8 打开 [dianwenpai_3k5v.kicad_sch](file:///home/ubuntu/cppro/dianwenpai/hardware/kicad/dianwenpai_3k5v.kicad_sch)。
- **SPICE 仿真**：使用 LTspice 或 ngspice 运行 [dianwenpai_3k5v.cir](file:///home/ubuntu/cppro/dianwenpai/hardware/dianwenpai_3k5v.cir) 查看 `V(HV_MESH,HV_GND)` 建压与泄放波形。

---

## 5. 文档导航

1. [01_系统方案与电路原理.md](file:///home/ubuntu/cppro/dianwenpai/docs/01_系统方案与电路原理.md) — 整机拓扑与五大子模块电路深度解析
2. [02_高频变压器绕制与倍压计算.md](file:///home/ubuntu/cppro/dianwenpai/docs/02_高频变压器绕制与倍压计算.md) — EE16 变压器手绕/打样工艺与 2 级四倍压数学推导
3. [03_PCB布局与高压安规设计.md](file:///home/ubuntu/cppro/dianwenpai/docs/03_PCB布局与高压安规设计.md) — 爬电距离、隔离槽、三层网面结构与安规达标指南
4. [04_装配调试与安全测试指南.md](file:///home/ubuntu/cppro/dianwenpai/docs/04_装配调试与安全测试指南.md) — 焊接顺序、分段上电验证与故障排查清单
5. [05_自激反激振荡电路深度解析与设计指南.md](./docs/05_自激反激振荡电路深度解析与设计指南.md) — 巴克豪森起振条件、四种放大系数、2SC2655/LC/双电感选型机理与 7 步设计法（含原图两处审图勘误）
6. [06_用Clojure函数式思维理解电蚊拍电路.md](./docs/06_用Clojure函数式思维理解电蚊拍电路.md) — 给 Lisp/Clojure 程序员的电路翻译手册（`->>` 管道、`iterate` 状态机、EDN 网表与 REPL 调参实验）
7. [BOM_说明.md](file:///home/ubuntu/cppro/dianwenpai/bom/BOM_说明.md) — 关键高压料降额校验与物料成本估算
8. [购买清单.md](bom/购买清单.md) — 真正动手做一把要买什么：立创料号、变压器材料、外壳、耗材与工具
