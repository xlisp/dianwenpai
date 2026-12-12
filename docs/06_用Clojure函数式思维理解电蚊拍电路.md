# 06. 用 Clojure / Lisp 函数式思维理解电蚊拍电路

> **给软件工程师的阅读指南**：如果你熟悉 Clojure / Lisp（`->>`、`comp`、`iterate`、`reduce`、不可变状态机、SICP 惰性流与 EDN 数据建模），却对模拟电路图感到“一团乱麻、极其烧脑”，这篇文档会把整把 **3.7V → 3.5kV 电蚊拍**（尤其是最难懂的自激反激振荡级）完全翻译成你最熟悉的函数式代码。
>
> 本文所有代码均可直接运行：执行 `clojure -M scripts/dianwenpai_model.clj` 即可查看全链路仿真输出（源码见 [dianwenpai_model.clj](../scripts/dianwenpai_model.clj)）。

---

## 1. 为什么程序员看电路图会觉得“烧脑”？

程序员平时写的代码大多是**单线程、顺序执行、单向调用**的：`f1` 算完传给 `f2`，`f2` 算完传给 `f3`。
而物理电路图让人头晕，本质上只有两个原因：

1. **所有元件在同一时刻并行运行**：电阻、电容、电感、三极管不是“排队执行”，而是每时每刻同时满足各自的数学关系（类似 SICP 第 3.3 节的**约束传播网络**或持续运行的 **Reactive Dataflow**）。
2. **振荡电路里存在“环”（Cyclic Feedback）**：前级输出变成后级输入，后级输出又瞬间反过来改写前级输入——这在软件里就是**互递归（Mutual Recursion）**或**闭环状态机**。

好消息是：在整把电蚊拍里，**80% 的模块其实都是完全无环的单向 `->>` 数据管道**，只有核心振荡级（模块 3）有一个环！把这两个部分拆开来看，整张原理图瞬间就会变得像 Clojure 代码一样清爽。

---

## 2. 电路元件 ↔ Clojure / Lisp 原语映射表

先把物理世界里的“玄学符号”翻译成你每天都在写的函数式原语：

| 硬件概念 / 元件 | Clojure / Lisp 等价原语 | 核心直觉 |
| --- | --- | --- |
| **导线 / 节点（Net）** | **`let` 局部绑定** | 连在同一根导线上的所有引脚共享同一个值（电压） |
| **整机单向模块链** | **`->>` 线程宏管道** | 上一级的输出电压/电流，直接作为下一级函数的输入参数 |
| **电阻 `R`** | 无状态纯函数 `(fn [v] (/ v R))` | 欧姆定律就是线性比例函数，没有内部记忆 |
| **二极管 `D6 (1N4148)`** | 钳位纯函数 `(fn [v] (max v -0.7))` | 单向门控/下限截断，防止电压跌破 `-0.7V` 击穿三极管 |
| **双开关 `SW1 + SW2`** | 布尔守卫 `(and sw1-on? sw2-pressed?)` | 两个条件同时为 `true` 才把 `3.7V` 放行给下一级 |
| **电容 `C`** | **带 1 个状态槽的积分器 (`reductions`)** | 电容记住**电压**：`v' = (+ v (* (/ i C) dt))`，像“电压蓄水池” |
| **电感 `L`** | **带 1 个状态槽的积分器 (`reductions`)** | 电感记住**电流**：`i' = (+ i (* (/ v L) dt))`，像“电流飞轮” |
| **三极管 `Q1 (2SC2655)`** | **带天花板截断的非线性阀门 (`cond` + `min`)** | `v-be < 0.65V` 关门；开启后集电极电压**乘以负号**（`180°` 反相），电流受限于 `(* (hfe i-c) i-b)` |
| **双耦合电感 `Lp + Lf`** | **闭环反馈组合 `(comp tf-fn q1-fn)`** | `Lp` 负责储能，`Lf` 把输出电压再乘一次负号喂回基极（负负得正 = `360°` 正反馈） |
| **完整电路原理图** | **EDN 图数据结构 (`Code-is-Data`)** | 原理图不是过程代码，而是 `{:nets [...] :components [...]}` 的声明式连接表 |

> **关键顿悟**：为什么电路里只有**电容 `C`** 和**电感 `L`** 需要用微分方程？
> 因为在 Clojure 的状态机模型 `(fn [state] state')` 里，电阻、二极管、三极管都是**无状态纯函数**，**唯有电容电压 `v-c` 和电感电流 `i-L` 是 `state` Map 里的状态字段！** 有几个独立的 `L` 和 `C`，你的状态 Map 里就只需要存几个状态变量。

---

## 3. 整机宏观视角：80% 就是一条单向 `->>` 数据管道

先把最复杂的“振荡器”当成一个黑盒函数 `(flyback-oscillator)`，你会发现整把电蚊拍从 USB Type-C 充电口到三层高压拍面，根本就是一条标准的 Clojure `->>` 管道：

```mermaid
flowchart LR
    A["(usb-c-5v)\n{:v 5.0}"] -->|"->>"| B["(tp4056-charger 2400)\n{:v-bat 3.7 :i-chg 0.5A}"]
    B -->|"->>"| C["(dw01a-protector)\n守卫: 2.4V ≤ V ≤ 4.28V"]
    C -->|"->>"| D["(dual-switch-gate)\n(and sw1-on? sw2-pressed?)"]
    D -->|"->>"| E["(flyback-oscillator)\n★ 唯一带闭环的状态机\n28kHz / Vpp≈1.82kV"]
    E -->|"->>"| F["(cw-multiplier-2stage)\n四倍压 -> 3.51kV DC"]
    F -->|"->>"| G["(energy-tank-and-bleed)\n储能 67mJ / 1s 残压 13.2V"]
```

对应的真实 Clojure 代码（节选自 [dianwenpai_model.clj](../scripts/dianwenpai_model.clj)）：

```clojure
(->> (usb-c-5v)                                                    ; 1. 5V Type-C 输入 (CC1/CC2 各 5.1kΩ)
     (tp4056-charger 2400.0)                                       ; 2. 恒流 500mA 充电 -> 18650 锂电 (3.7~4.2V)
     (dw01a-protector)                                             ; 3. 硬件守卫函数：过充/过放/过流就断开
     (dual-switch-gate {:sw1 :standby :sw2 :pressed})              ; 4. 双开关防误触联锁 -> V_OSC (+3.7V)
     (flyback-oscillator default-osc-cfg)                          ; 5. ★ 核心振荡升压级 -> 1.8kVpp 高频脉冲
     (cw-multiplier-2stage {:stages 2 :v-f-diode 6.0
                            :c-stage 2.2e-9 :r-bleed 15.6e6})      ; 6. 2 级四倍压整流 -> ~3.5kV 直流高压
     (energy-tank-and-bleed {:c-out 11e-9 :c-parasitic 0.5e-9
                             :r-bleed 15.6e6}))                    ; 7. 储能 66mJ + 松手 1 秒自动泄放到 13.2V
```

你看，除了第 5 步 `flyback-oscillator`，其他每一级都是纯输入 → 纯输出：
- **DW01A + FS8205A** = 一个 `if (<= 2.40 v 4.28)` 守卫函数；
- **SW1 + SW2** = 一个 `(and sw1-on? sw2-pressed?)` 逻辑门；
- **2 级 CW 倍压整流** = 把交流峰峰值 `v-s-pp` 乘以 `2` 再扣掉二极管压降与内阻压降的算术函数；
- **储能 + 泄放网络** = 套用 `(* v (Math/exp (/ -1.0 (* R C))))` 检查断电 1 秒后是否 `<= 34V` 的纯函数。

---

## 4. 核心攻坚：用 Clojure 彻底拆穿“振荡电路”

现在打开第 5 步这个唯一的黑盒——为什么把 `3.7V` 直流变成 `28kHz` 交流高压脉冲的振荡级最烧脑？因为这里有 **3 个函数式程序员一眼就能懂的机制**。

### 4.1 巴克豪森起振条件 = `(iterate (comp tf-fn q1-fn) 0.001)`

模电教材讲起振条件常说“相位平衡 $2n\pi$、环路增益 $|A \cdot F| > 1$”，听起来很抽象。翻译成 Clojure 只有 **3 行代码**：

```clojure
(def q1-fn (fn [v] (* -25.0 v)))   ; Q1 共射极放大：负号 = 180° 反相
(def tf-fn (fn [v] (* -0.422 v)))  ; 变压器 Lf 互感：正确同名端再给一个负号 = 180° 反相

;; 信号沿闭环绕一圈 = (comp tf-fn q1-fn)，负负得正 => (* +10.55 v) !
(take 6 (iterate (comp tf-fn q1-fn) 0.001))
;; => (0.001  0.0106  0.1113  1.1742  12.3882  130.696)
```

看这个序列，三个经典问题瞬间秒懂：

1. **为什么一定会自己起振（不需要外部时钟）？**
   电路里只要存在哪怕 `1 mV`（`0.001 V`）的热噪声或上电阶跃，每绕闭环一圈就乘以 **`+10.55`**，短短 5 圈就从 `1 mV` 指数爆炸到 `130 V`！
2. **为什么同名端不能接反？**
   同名端接反 = 把 `tf-fn` 的 `-0.422` 改成了 `+0.422`，合起来一圈变成 **`-10.55`（负反馈）**。在连续时间里，负反馈会把初始扰动直接除以 `(1 + 10.55)`，压扁成 **`0.000087 V`**，电路彻底死寂。
3. **为什么不会真的爆炸到 `Infinity`？**
   因为三极管是一个带物理硬限幅的 `clamp` 函数：
   - 导通方向：集电极电压跌到 **`0.35 V`** 就撞地板（**深度饱和**，增益归零）；
   - 电流方向：初级电流撞到 **`(* (hfe-2sc2655 i-p) i-b)`** 就撞天花板（**退出饱和**，正反馈立刻反向引爆把管子拍死在截止区）。

### 4.2 为什么必须用“两个电感（`Lp + Lf`）”而不是一个电感？

用函数式调用关系一句话就能解释清楚：

- **只用 1 个电感（单绕组 Boost）**：
  相当于代码里只写了 `(q1-fn v-b)`，算出集电极电压 `v-c` 后就 `return` 结束了——**根本没有 `tf-fn` 把输出反相后传回 `v-b`！** 没有递归闭环，电路不可能自己循环，只能外接一颗 555 / PWM 芯片当外部 `while` 循环控制器；而且反激出的 `1800 V` 高压直接砸在 `Q1` 集电极上，瞬间把 `50 V` 的三极管击穿。
- **加第二个耦合电感 `Lf`（与 `Lp` 绕在同一个 EE16 磁芯上）**：
  1. 提供了 `(comp tf-fn q1-fn)` 的**反相递归闭环**（省掉整颗 PWM 芯片）；
  2. 把初级 `3.35 V` 按 `6 / 14 = 0.429` 降压成 `+1.44 V` 驱动基极，实现大电流功率侧与小电流控制侧解耦；
  3. 关断瞬间自动翻转为 `-8.83 V` 强负压，把三极管基区电荷抽干实现百纳秒级极速关断，并在磁芯退磁完毕前死死锁住 `Q1` 防止提前重开！
- **再加上第三个隔离绕组 `Ls`（1050 匝）**：
  以 `75:1` 匝比把初级安全的 `20.6 V` 反射电压升压为 `+1545 V` 隔离脉冲，既保护了低压 `50 V` 三极管，又实现了 `≥4 kV AC` 的国标安规隔离。

### 4.3 完整振荡周期 = 纯函数状态机 `(oscillator-step cfg state)` + `iterate`

把电路里所有会随时间变化的量，全部收进一个不可变 Clojure Map：

```clojure
{:t      0.0    ; 当前时间 (s)
 :phase  :startup ; 当前所处状态机阶段
 :i-p    0.0    ; 状态变量 1：初级电感 Lp 电流 (A)
 :b-flux 0.0    ; 磁芯磁通密度 (T)，反映磁能储存量
 :v-c6   0.0    ; 状态变量 2：串联电容 C6 两端电压 (V)
 :v-ce   3.7    ; 集电极电压 (V)
 :v-fb   0.0    ; 反馈绕组感应电压 (V)
 :v-be   0.0    ; 基极电压 (V)
 :v-s    0.0}   ; 次级高压输出脉冲 (V)
```

整个自激反激周期，就是下面这张清晰无比的 **4 状态循环转移图**：

```mermaid
stateDiagram-v2
    [*] --> startup : 按下 SW2 (V_OSC = 3.7V)
    startup --> dead_dc_short : 原图 Bug1 (R12//C6 拉死直流至 54mV)
    startup --> dead_neg_fb : 原图 Bug2 (同名端接反成负反馈)
    startup --> on_charge : R11 注入 2mA + 正反馈雪崩导通

    state "on_charge (饱和线性储能)" as on_charge
    state "flyback_demag (反激释能退磁)" as flyback_demag
    state "dead_reset (阻塞死区复位)" as dead_reset

    on_charge --> on_charge : i_p 线性累加 (+0.093 A/μs)\nC6 充电使 i_b 缓降
    on_charge --> flyback_demag : i_p >= hfe(i_p) * i_b\n撞上 β 天花板，雪崩关断！
    flyback_demag --> flyback_demag : 磁能释放至次级 (+1545V)\nLf=-8.8V 经 D6 钳位 -0.7V 并复位 C6
    flyback_demag --> dead_reset : 磁通 b_flux 归零 (退磁完毕)
    dead_reset --> dead_reset : R11 经几 μs 慢慢把 C6 充回 0V
    dead_reset --> on_charge : v_be 重回 +0.68V，自动重启下周期！
```

在 Clojure 里，只需要写一个无副作用的转移函数 `(oscillator-step cfg state)`，再交给 `(iterate ...)` 就能生成一条**无限延伸的时间波形惰性流**：

```clojure
;; 生成无限惰性时间序列，截取前 200 μs，跳过前 60 μs 启动过渡期，直接用 map/filter 算指标！
(let [stream (->> (init-osc-state default-osc-cfg)
                  (iterate #(oscillator-step default-osc-cfg %))
                  (take-while #(<= (:t %) 200e-6)))
      steady (drop-while #(< (:t %) 60e-6) stream)]
  {:i-p-pk  (apply max (map :i-p steady))      ; 峰值电流
   :v-ce-pk (apply max (map :v-ce steady))     ; 集电极反射电压峰值
   :b-max-t (apply max (map :b-flux steady))}) ; 磁芯最高磁通密度（校验 < 0.30T）
```

> **为什么大电流能自动关断？看这一行 Clojure 代码就秒懂**：
> ```clojure
> ;; 2SC2655-Y 的 hFE 在 0.5A 时约 180，但在 1.7A 大电流时会因 Kirk 效应跌落到 ~80
> (defn hfe-2sc2655 [i-c]
>   (/ 190.0 (+ 1.0 (Math/pow (/ (max i-c 0.01) 1.45) 1.75))))
>
> ;; 在 :on-charge 分支里，每个 dt 都在检查是否撞上天花板：
> (if (>= i-p' (* (hfe-2sc2655 i-p') i-b))
>   (assoc st :phase :flyback-demag ...)  ; 撞天花板 -> 立刻退饱和雪崩关断！
>   (assoc st :phase :on-charge ...))     ; 未撞天花板 -> 继续充磁储能
> ```
> 不需要比较器芯片、不需要采样电阻——**三极管自身大电流 $\beta$ 跌落特性，就是天然的 `if` 退出条件！**

### 4.4 用 Clojure 一眼揪出原原理图的两个致命 Bug

在 [05_自激反激振荡电路深度解析与设计指南.md](./05_自激反激振荡电路深度解析与设计指南.md) 中我们发现了原 `schematic.svg` 和 `dianwenpai_3k5v.cir` 的两处笔误。放到 Clojure 状态机里，这两个 Bug 直观得就像 `NullPointerException`：

1. **Bug 1（`:c6-in-series? false`）**：原图把 `R12 (22Ω)` 与 `C6` **并联**且 `Lf` 接地，直流下 `v-be` 被 `1.5kΩ / 22Ω` 分压钉死在 `53.9 mV < 0.65V`，状态机直接掉进 `:dead-dc-short`，永远停在 `f = 0 kHz, I_p = 0 A`。
2. **Bug 2（`:dot-correct? false`）**：原图把 `Lf` 同名端画在了接地端，状态机在 `:startup` 检查到负反馈直接掉进 `:dead-neg-fb`，同样停振。

---

## 5. Code-is-Data：把原理图看成一张 EDN 图数据结构

如果你看传统的连线原理图还是眼花，可以把它直接看作一份 **EDN（Clojure 数据字面量）**——事实上，工业界用了 50 年的 SPICE 网表（如 [dianwenpai_3k5v.cir](../hardware/dianwenpai_3k5v.cir)），本质上就是 Lisp 的 S-表达式连接表！

```clojure
(def oscillator-netlist-edn
  {:name "2SC2655 + EE16 自激反激振荡级（修正可自激版）"
   :nets [:v-osc :gnd :q1-b :q1-c :fb-hot :fb-mid :hv-out :hv-gnd]
   :components
   [{:ref :C4  :type :cap-elec :val 100e-6    :pins {:+ :v-osc  :- :gnd}    :role "大电流脉冲水库"}
    {:ref :C5  :type :cap-cer  :val 100e-9    :pins {:1 :v-osc  :2 :gnd}    :role "高频交流地锚点"}
    {:ref :R11 :type :resistor :val 1500      :pins {:1 :v-osc  :2 :q1-b}   :role "2mA 直流启动偏置"}
    {:ref :R12 :type :resistor :val 22        :pins {:1 :fb-hot :2 :fb-mid} :role "反馈限流电阻"}
    {:ref :C6  :type :cap-cer  :val 470e-9    :pins {:1 :fb-mid :2 :q1-b}   :role "串联隔直+导通定时电容"}
    {:ref :D6  :type :diode    :val :1N4148   :pins {:a :gnd    :k :q1-b}   :role "反激 -0.7V 钳位保护"}
    {:ref :Q1  :type :npn      :val :2SC2655Y :pins {:c :q1-c   :b :q1-b :e :gnd} :role "共射反相开关管"}
    {:ref :T1  :type :coupled-inductors :core :EE16-PC40 :gap-mm 0.13 :k 0.985
     :windings [{:name :Lp :turns 14   :L 36e-6    :dot :v-osc  :nondot :q1-c   :role "电感1: 储能引擎"}
                {:name :Lf :turns 6    :L 6.6e-6   :dot :fb-hot :nondot :gnd    :role "电感2: 180°反相反馈"}
                {:name :Ls :turns 1050 :L 202.5e-3 :dot :hv-gnd :nondot :hv-out :role "电感3: 75倍隔离升压"}]}]})
```

把原理图变成 EDN 之后，甚至可以用一行 Clojure 对电路做**静态“代码审查”（ERC 检查）**——比如找出接在 `:q1-b`（三极管基极）上的所有器件：

```clojure
(->> (:components oscillator-netlist-edn)
     (filter #(some #{:q1-b} (vals (:pins %))))
     (map (juxt :ref :role)))
;; => ([:R11 "2mA 直流启动偏置"]
;;     [:C6  "串联隔直+导通定时电容"]
;;     [:D6  "反激 -0.7V 钳位保护"]
;;     [:Q1  "共射反相开关管"])
```
瞬间看清基极上只连了 4 个器件，各自职责一目了然！

---

## 6. 动手实验：在 Clojure REPL 里“拆装”这把电蚊拍

直接运行完整脚本：

```bash
clojure -M scripts/dianwenpai_model.clj
```

你会看到如下实测结果：

```text
【1】巴克豪森起振条件 = (iterate (comp tf-fn q1-fn) 0.001)：
  • 正确同名端 (负负得正)： {:loop-gain 10.55, :will-oscillate? true, :trace-v [0.001 0.0106 0.1113 1.1742 12.3882 130.696]}
  • 同名端接反 (负反馈)  ： {:loop-gain -10.55, :will-oscillate? false, :steady-v-b 8.7E-5}

【2】振荡器闭环状态机 (iterate oscillator-step) 对比实验：
  • 原图 Bug1 (R12//C6 短路直流): 状态=:dead-dc-short, f=0.0 kHz, I_pk=0.00 A
  • 原图 Bug2 (同名端反相)      : 状态=:dead-neg-fb, f=0.0 kHz, I_pk=0.00 A
  • 修正版 3.7V 标称运行        : f=38.76 kHz, I_pk=1.38 A, V_CE=24.3 V, B_max=0.186 T, V_s_pp=1796 V
  • 修正版 4.2V 满电最坏校验    : f=38.91 kHz, I_pk=1.53 A (<2A), B_max=0.206 T (<0.30T)

【3】整机 Clojure (->>) 管道串联输出（5V USB-C -> 3.5kV 拍面）：
  • 稳态拍面直流高压 : 3470.1 V (目标 3500 V)
  • 单次击杀储能 / 电荷 : 66.2 mJ / 38.2 μC (安规 < 45 μC)
  • 松手 1 秒残余电压 : 13.2 V (GB 4706.76 红线 <= 34 V, 达标=true)
```

你还可以启动 `clj` 进入 REPL，加载 `(load-file "scripts/dianwenpai_model.clj")` 后做下面 5 个零成本“不炸管实验”：

```clojure
(in-ns 'dianwenpai-model)

;; 实验 1：把 C6 从 470nF 换小成 47nF，观察频率暴涨、峰值电流腰斩
(run-oscillator (assoc default-osc-cfg :c6 47e-9))

;; 实验 2：把电感 Lp 改小一半 (18μH，模拟气隙垫太厚)，观察电流和磁通怎么逼近危险线
(run-oscillator (assoc default-osc-cfg :l-p 18e-6))

;; 实验 3：把 R12 调大到 47Ω 限流，观察 I_pk 如何下降保护三极管
(run-oscillator (assoc default-osc-cfg :r12 47.0))

;; 实验 4：打印第一个完整周期的 4 阶段状态切换轨迹，像单步 Debug 一样看电路！
(->> (init-osc-state default-osc-cfg)
     (iterate #(oscillator-step default-osc-cfg %))
     (take-while #(<= (:t %) 60e-6))
     (partition-by :phase)
     (map (fn [seg]
            (let [s (last seg)]
              {:phase (:phase s)
               :end-us (Double/parseDouble (format "%.1f" (* 1e6 (:t s))))
               :max-ip (Double/parseDouble (format "%.2f" (apply max (map :i-p seg))))
               :v-ce   (:v-ce s)
               :v-s    (Math/round (double (:v-s s)))}))))

;; 实验 5：模拟把泄放电阻剪断（R_bleed = 100MΩ），看 GB 4706.76 安规红线立刻亮红灯！
(energy-tank-and-bleed {:c-out 11e-9 :c-parasitic 0.5e-9 :r-bleed 100e6} {:v-hv-dc 3500.0})
;; => :v-residual-1s 1466.7 V, :gb4706-pass? false !
```

---

## 7. 总结：以后再看任何电路图，只需问 3 个 Clojure 问题

1. **哪些部分是无环的 `->>` 管道？**（先把它当成单向数据流框成几个纯函数黑盒，80% 的复杂度立刻消失）
2. **哪些元件带状态（`L` 和 `C`）？**（找出它们，你就找到了整个系统的 `state` Map）
3. **哪里出现了闭环反馈（`comp` / `iterate`）？**（追踪一圈有几个负号：偶数个负号且增益 `> 1` 就是**自激振荡器**；奇数个负号就是**稳压/稳流负反馈控制器**！）

> 回到传统工程视角进一步查阅公式、波形图与手绕工艺，请参阅 [05_自激反激振荡电路深度解析与设计指南.md](./05_自激反激振荡电路深度解析与设计指南.md) 与 [02_高频变压器绕制与倍压计算.md](./02_高频变压器绕制与倍压计算.md)。
