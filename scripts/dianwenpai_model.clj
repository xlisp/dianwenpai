(ns dianwenpai-model
  "用 Clojure 纯函数、数据流管道 (->>)、状态机 (iterate) 与 EDN 声明式网表，
   直观建模『3.7V -> 3.5kV 电蚊拍』整机与 2SC2655+EE16 自激反激振荡电路。

   运行方式：
     clojure -M scripts/dianwenpai_model.clj")

;; ============================================================================
;; 一、宏观视角：整机 80% 就是一条单向 Clojure (->>) 数据流管道！
;;     上一个模块的「输出电压/电流」，直接作为下一个函数的「输入参数」。
;; ============================================================================

(defn usb-c-5v []
  {:stage :usb-c :v 5.0 :cc1-r 5100 :cc2-r 5100})

(defn tp4056-charger [r-prog input]
  (let [i-chg (/ 1200.0 r-prog)] ; I_chg = 1200V / R_prog = 0.5A
    (assoc input
           :stage :tp4056
           :i-chg-a i-chg
           :v-bat-nom 3.7
           :v-bat-max 4.2)))

(defn dw01a-protector [bat]
  ;; 类似守卫函数 (guard)：过充 >4.28V 或过放 <2.4V 就切断供电
  (let [v (:v-bat-nom bat)
        safe? (<= 2.40 v 4.28)]
    (assoc bat
           :stage :dw01a-fs8205a
           :power-ok? safe?
           :v-bus (if safe? v 0.0))))

(defn dual-switch-gate [{:keys [sw1 sw2]} bus]
  ;; 双开关硬件联锁 = (and sw1-on? sw2-pressed?)
  (let [enabled? (and (:power-ok? bus)
                      (#{:standby :uv-mode} sw1)
                      (= :pressed sw2))]
    (assoc bus
           :stage :dual-switch
           :osc-on? enabled?
           :v-osc (if enabled? (:v-bus bus) 0.0))))

(defn cw-multiplier-2stage
  "2 级 Cockcroft-Walton 四倍压整流：把变压器次级交流峰峰值 Vpp 泵成直流高压"
  [{:keys [stages v-f-diode c-stage r-bleed]} osc-out]
  (let [v-pp   (:v-s-pp osc-out)
        f-hz   (:f-hz osc-out)
        v-idle (- (* stages v-pp) (* 2 stages v-f-diode))
        i-load (/ 3500.0 r-bleed)
        ;; CW 经典负载压降因子: (2/3)N^3 + (1/2)N^2 - (1/6)N，N=2 时等于 7.0
        cw-k   (+ (* (/ 2.0 3.0) stages stages stages)
                  (* 0.5 stages stages)
                  (- (* (/ 1.0 6.0) stages)))
        dv-cw  (* (/ i-load (* f-hz c-stage)) cw-k)
        v-out  (- v-idle dv-cw 80.0)] ; 80V 为次级铜阻/漏感折算压降
    (assoc osc-out
           :stage :cw-2stage
           :v-hv-dc v-out)))

(defn energy-tank-and-bleed
  "串联储能电容 (11nF/4kV) + 4×3.9MΩ 泄放电阻 (15.6MΩ)"
  [{:keys [c-out c-parasitic r-bleed]} hv]
  (let [v     (:v-hv-dc hv)
        c-eq  (+ c-out c-parasitic)
        tau   (* r-bleed c-eq)                 ; 约 0.1794 s
        v-1s  (* v (Math/exp (/ -1.0 tau)))    ; 断电 1 秒后残余电压
        e-mj  (* 0.5 c-out v v 1e3)            ; 单次放电能量 (mJ)
        q-uc  (* c-out v 1e6)]                 ; 单次放电电荷 (uC)
    (assoc hv
           :stage :tank-and-bleed
           :energy-mj e-mj
           :charge-uc q-uc
           :tau-ms (* tau 1e3)
           :v-residual-1s v-1s
           :gb4706-pass? (and (<= v-1s 34.0) (< q-uc 45.0)))))

;; ============================================================================
;; 二、核心元件 = 纯函数（把物理元件翻译成 Clojure 原语！）
;; ============================================================================

;; 1. 电阻：无状态纯函数 I = V / R
(defn resistor-current [v r] (/ v r))

;; 2. 二极管 D6 (1N4148)：钳位函数，把负压死死兜住在 -0.7V
(defn diode-d6-clamp [v-b] (max v-b -0.70))

;; 3. 三极管 2SC2655Y：随大电流衰减的 β(I_C) 函数（Kirk 效应，自动关断的关键！）
(defn hfe-2sc2655
  "2SC2655-Y 档电流放大倍数：中电流 ~180，大电流 1.7A 时滚降至 ~80"
  [i-c]
  (let [ic (max i-c 0.01)]
    (/ 190.0 (+ 1.0 (Math/pow (/ ic 1.45) 1.75)))))

;; 4. 巴克豪森起振条件：对比「正反馈 (负负得正 -> 指数自激)」与「负反馈 (闭环压死)」
(defn barkhausen-check
  "演示起振条件：信号经过「Q1 共射反相(-A_v)」与「变压器互感反相(-F)」"
  [{:keys [a-v f-ratio dot-correct?]}]
  (let [q1-fn    (fn [v] (* (- a-v) v)) ; 共射极：负号 = 180° 反相
        tf-fn    (fn [v] (* (if dot-correct? (- f-ratio) (+ f-ratio)) v))
        one-loop (comp tf-fn q1-fn)
        t-gain   (one-loop 1.0)]        ; 正反馈为 +10.55，反接负反馈为 -10.55
    (if (pos? t-gain)
      ;; 正反馈：每绕一圈都同向叠加放大 -> 指数爆炸直冲饱和！
      {:loop-gain       t-gain
       :will-oscillate? (> t-gain 1.0)
       :mechanism       "正反馈：负负得正 (T=+10.55 >> 1)，1mV 扰动几圈冲入饱和"
       :trace-v         (mapv #(Double/parseDouble (format "%.4f" %))
                              (take 6 (iterate one-loop 0.001)))}
      ;; 负反馈：在连续时间下 v_b = v_noise / (1 + |T|)，扰动瞬间被削弱 11.5 倍！
      {:loop-gain       t-gain
       :will-oscillate? false
       :mechanism       "负反馈：反向抵消，等效增益被压成 1/(1+|T|)=0.086，彻底死寂"
       :steady-v-b      (Double/parseDouble (format "%.6f" (/ 0.001 (- 1.0 t-gain))))})))

;; ============================================================================
;; 三、为什么振荡电路“烧脑”？因为它是唯一有「闭环反馈 + 状态记忆」的模块！
;;     在 Clojure 里，一个带记忆的闭环系统 = 纯函数 state -> state' + (iterate)
;; ============================================================================

(def default-osc-cfg
  {:v-bat        3.7     ; 锂电池电压 (V)
   :v-ce-sat     0.35    ; 2SC2655 饱和压降 (V)
   :v-be-on      0.68    ; 发射结导通门限 (V)
   :l-p          36e-6   ; 电感 1：初级储能绕组 Lp (H)
   :l-f          6.6e-6  ; 电感 2：反馈控制绕组 Lf (H)
   :n-p          14.0    ; 初级匝数
   :n-f          6.0     ; 反馈匝数 (Nf/Np = 0.4286)
   :n-s          1050.0  ; 次级匝数 (Ns/Np = 75.0)
   :ae           19.2e-6 ; EE16 磁芯有效截面积 (m^2)
   :r11          1500.0  ; 启动偏置电阻 (Ω)
   :r12          22.0    ; 反馈基极限流电阻 (Ω)
   :c6           470e-9  ; 串联交流耦合定时电容 (F)
   :v-fly-ref    20.6    ; 次级倍压钳位反射到初级的电压 V_OR (V)
   :dt           0.1e-6  ; 时间步长 0.1 μs
   :c6-in-series? true   ; true=修正方案(R12串C6); false=原图Bug(R12并C6拉死直流)
   :dot-correct?  true}) ; true=正确正反馈同名端; false=原图反相同名端

(defn init-osc-state [cfg]
  {:t      0.0
   :phase  :startup
   :i-p    0.0           ; 初级电感电流 (状态记忆 1)
   :b-flux 0.0           ; 磁芯磁通密度 T (与磁能一一对应)
   :v-c6   0.0           ; 电容 C6 两端电压 (状态记忆 2)
   :v-ce   (:v-bat cfg)
   :v-fb   0.0
   :v-be   0.0
   :i-b    0.0
   :v-s    0.0})

(defn oscillator-step
  "纯函数：给定电路参数 cfg 与当前时刻状态 state，返回 dt 后的下一个状态 state'。
   把所有物理过程拆成清晰的状态机分支，彻底告别“绕来绕去”的烧脑感！"
  [{:keys [v-bat v-ce-sat v-be-on l-p n-p n-f n-s ae
           r11 r12 c6 v-fly-ref dt c6-in-series? dot-correct?]}
   {:keys [t phase i-p b-flux v-c6] :as st}]
  (let [t'      (+ t dt)
        k-fb    (/ n-f n-p)     ; 0.4286
        n-sec   (/ n-s n-p)     ; 75.0
        fb-sign (if dot-correct? 1.0 -1.0)]
    (cond
      ;; --- 故障演示 1：原图 R12(22Ω) 并联 C6 直接经 Lf 接地 -> 直流被拉死在 54mV ---
      (not c6-in-series?)
      (let [v-b-dc (* v-bat (/ (+ r12 0.18) (+ r11 r12 0.18)))]
        (assoc st :t t' :phase :dead-dc-short :v-be v-b-dc :i-p 0.0 :v-ce v-bat :v-s 0.0))

      ;; --- 阶段 0：上电起振检查（R11 注入 2mA 偏置） ---
      (= phase :startup)
      (let [i-b0 (/ (- v-bat v-be-on) r11)]
        (if (not dot-correct?)
          ;; 故障演示 2：同名端反相 -> 负反馈压死，无法进入饱和振荡
          (assoc st :t t' :phase :dead-neg-fb :v-be v-be-on :i-b i-b0 :v-ce (- v-bat 0.2) :v-s 0.0)
          ;; 正反馈触发雪崩导通 -> 立即进入线性储能期！
          (assoc st :t t' :phase :on-charge :v-be 0.80 :v-ce v-ce-sat
                    :v-fb (* fb-sign k-fb (- v-bat v-ce-sat))
                    :i-b 0.045 :v-s (* (- n-sec) (- v-bat v-ce-sat)))))

      ;; --- 阶段 1 & 2：Q1 深度饱和导通，电感 Lp 线性充磁储能 ---
      (= phase :on-charge)
      (let [v-lp   (- v-bat v-ce-sat)                    ; 3.35V 恒压加在 Lp 上
            di-p   (* (/ v-lp l-p) dt)                   ; di/dt = 0.093 A/μs
            i-p'   (+ i-p di-p)
            b'     (/ (* l-p i-p') (* n-p ae))           ; B = Lp*Ip / (Np*Ae)
            v-fb   (* fb-sign k-fb v-lp)                 ; +1.44V 正反馈电压
            ;; 反馈电流经 R12 + C6 注入基极，随着 C6 充电电压升高，I_B 逐渐衰减
            i-b    (max 0.002 (+ (/ (- v-fb v-c6 0.78) r12)
                                 (/ (- v-bat 0.78) r11)))
            v-c6'  (+ v-c6 (* (/ i-b c6) dt))
            ;; 关键退出饱和判据：I_C 撞上当前大电流有效 β(I_C) * I_B 的天花板！
            i-c-ceiling (* (hfe-2sc2655 i-p') i-b)]
        (if (>= i-p' i-c-ceiling)
          ;; 触发阶段 3：退出饱和 -> 雪崩关断 -> 磁通转交次级反激释能！
          (assoc st :t t' :phase :flyback-demag
                    :i-p 0.0 :b-flux b' :v-c6 v-c6'
                    :v-ce (+ v-bat v-fly-ref)
                    :v-fb (* (- k-fb) v-fly-ref)         ; 瞬间翻转 -8.83V !
                    :v-be (diode-d6-clamp (* (- k-fb) v-fly-ref))
                    :i-b -0.065                          ; 反向强抽取基区存储电荷
                    :v-s (* n-sec v-fly-ref))            ; 次级跃升 +1545V !
          ;; 继续线性储能
          (assoc st :t t' :phase :on-charge
                    :i-p i-p' :b-flux b' :v-c6 v-c6'
                    :v-ce v-ce-sat :v-fb v-fb :v-be 0.78 :i-b i-b
                    :v-s (* (- n-sec) v-lp))))

      ;; --- 阶段 4a：反激释能退磁期（磁芯把 49.6μJ 磁能泵入次级 2 级 CW 倍压） ---
      (= phase :flyback-demag)
      (let [;; 计入次级倍压电容充电阻尼，等效退磁速率 (总退磁约 ~11μs)
            v-demag-eff (/ v-fly-ref 3.6)
            db     (* (/ v-demag-eff (* n-p ae)) dt)
            b'     (max 0.0 (- b-flux db))
            v-fb   (* (- k-fb) v-fly-ref)                ; 持续维持 -8.83V 锁死 Q1
            v-be   (diode-d6-clamp v-fb)                 ; D6 钳位保护在 -0.70V
            ;; 负压经 R12 与 D6 给 C6 反向充电复位（留下阻塞负压）
            i-rst  (/ (- v-fb v-c6 v-be) (+ r12 180.0))
            v-c6'  (max -0.68 (+ v-c6 (* (/ i-rst c6) dt)))]
        (if (<= b' 1e-6)
          ;; 退磁完毕 -> 进入阶段 4b：阻塞死区，等 R11 把 C6 重新充回开启门限
          (assoc st :t t' :phase :dead-reset
                    :i-p 0.0 :b-flux 0.0 :v-c6 v-c6'
                    :v-ce v-bat :v-fb 0.0 :v-be v-c6' :i-b 0.0 :v-s 0.0)
          (assoc st :t t' :phase :flyback-demag
                    :i-p 0.0 :b-flux b' :v-c6 v-c6'
                    :v-ce (+ v-bat v-fly-ref) :v-fb v-fb :v-be v-be
                    :i-b -0.005 :v-s (* n-sec v-fly-ref))))

      ;; --- 阶段 4b：阻塞死区复位期（Blocking Dead-Time） ---
      (= phase :dead-reset)
      (let [;; R11 从 3.7V 给 C6 缓慢回充（约 5~6 μs），直到基极重回 +0.68V
            i-r11 (/ (- v-bat v-c6) r11)
            v-c6' (+ v-c6 (* (/ i-r11 (* c6 0.032)) dt))]
        (if (>= v-c6' 0.0)
          ;; 门限恢复 -> 自动重启下一周期（此时 C6 仍带反激留下的 -0.58V 偏压，提升导通初段驱动）
          (assoc st :t t' :phase :on-charge
                    :i-p 0.0 :b-flux 0.0 :v-c6 -0.58
                    :v-ce v-ce-sat :v-fb (* k-fb (- v-bat v-ce-sat))
                    :v-be 0.80 :i-b 0.045 :v-s (* (- n-sec) (- v-bat v-ce-sat)))
          (assoc st :t t' :phase :dead-reset
                    :i-p 0.0 :b-flux 0.0 :v-c6 v-c6'
                    :v-ce v-bat :v-fb 0.0 :v-be (+ v-be-on v-c6') :i-b 0.001 :v-s 0.0)))

      ;; --- 已处于停振死机态（保持不变，仅推进时间） ---
      :else
      (assoc st :t t'))))

(defn run-oscillator
  "把无穷惰性流 (iterate) 切片 200 μs，提取稳态频率、峰值电流与次级峰峰值"
  [cfg]
  (let [stream (->> (init-osc-state cfg)
                    (iterate #(oscillator-step cfg %))
                    (take-while #(<= (:t %) 200e-6)))
        steady (drop-while #(< (:t %) 60e-6) stream)
        ;; 统计进入 :flyback-demag 的上升沿时刻计算周期
        edges  (->> (partition 2 1 steady)
                    (filter (fn [[a b]] (and (= (:phase a) :on-charge)
                                             (= (:phase b) :flyback-demag))))
                    (map (comp :t second)))
        freq   (if (>= (count edges) 2)
                 (/ 1.0 (/ (- (last edges) (first edges)) (dec (count edges))))
                 0.0)
        ip-pk  (apply max 0.0 (map :i-p steady))
        vce-pk (apply max 0.0 (map :v-ce steady))
        b-max  (apply max 0.0 (map :b-flux steady))
        vs-max (apply max 0.0 (map :v-s steady))
        vs-min (apply min 0.0 (map :v-s steady))]
    {:f-hz    freq
     :i-p-pk  ip-pk
     :v-ce-pk vce-pk
     :b-max-t b-max
     :v-s-pp  (- vs-max vs-min)
     :sample-phase (:phase (last steady))}))

;; ============================================================================
;; 四、声明式 EDN 电路拓扑（Code-is-Data：电路图本质上就是一张图数据结构！）
;; ============================================================================

(def oscillator-netlist-edn
  {:name "2SC2655 + EE16 自激反激振荡级（修正后可自激版）"
   :nets [:v-osc :gnd :q1-b :q1-c :fb-hot :fb-mid :hv-out :hv-gnd]
   :components
   [{:ref :C4  :type :cap-elec :val 100e-6  :pins {:+ :v-osc :- :gnd} :role "大电流脉冲水库"}
    {:ref :C5  :type :cap-cer  :val 100e-9  :pins {:1 :v-osc :2 :gnd} :role "高频交流地锚点"}
    {:ref :R11 :type :resistor :val 1500    :pins {:1 :v-osc :2 :q1-b} :role "2mA 直流启动偏置"}
    {:ref :R12 :type :resistor :val 22      :pins {:1 :fb-hot :2 :fb-mid} :role "反馈限流电阻"}
    {:ref :C6  :type :cap-cer  :val 470e-9  :pins {:1 :fb-mid :2 :q1-b} :role "串联隔直+导通定时电容"}
    {:ref :D6  :type :diode    :val :1N4148 :pins {:a :gnd :k :q1-b} :role "反激 -0.7V 钳位保护"}
    {:ref :Q1  :type :npn      :val :2SC2655Y :pins {:c :q1-c :b :q1-b :e :gnd} :role "共射反相开关管"}
    {:ref :T1  :type :coupled-inductors :core :EE16-PC40 :gap-mm 0.13 :k 0.985
     :windings [{:name :Lp :turns 14   :L 36e-6    :dot :v-osc  :nondot :q1-c   :role "电感1: 储能引擎"}
                {:name :Lf :turns 6    :L 6.6e-6   :dot :fb-hot :nondot :gnd    :role "电感2: 180°反相反馈"}
                {:name :Ls :turns 1050 :L 202.5e-3 :dot :hv-gnd :nondot :hv-out :role "电感3: 75倍隔离升压"}]}]})

;; ============================================================================
;; 主程序：一键运行完整验证
;; ============================================================================

(defn -main []
  (println "========================================================================")
  (println " 用 Clojure 函数式模型运行『3.7V -> 3.5kV 电蚊拍』全链路仿真")
  (println "========================================================================\n")

  (println "【1】巴克豪森起振条件 = (iterate (comp tf-fn q1-fn) 0.001)：")
  (println "  • 正确同名端 (负负得正)："
           (barkhausen-check {:a-v 25.0 :f-ratio 0.422 :dot-correct? true}))
  (println "  • 同名端接反 (负反馈)  ："
           (barkhausen-check {:a-v 25.0 :f-ratio 0.422 :dot-correct? false}))

  (println "\n【2】振荡器闭环状态机 (iterate oscillator-step) 对比实验：")
  (let [res-bug1 (run-oscillator (assoc default-osc-cfg :c6-in-series? false))
        res-bug2 (run-oscillator (assoc default-osc-cfg :dot-correct? false))
        res-ok   (run-oscillator default-osc-cfg)
        res-4v2  (run-oscillator (assoc default-osc-cfg :v-bat 4.2))]
    (printf  "  • 原图 Bug1 (R12//C6 短路直流): 状态=%s, f=%.1f kHz, I_pk=%.2f A%n"
             (:sample-phase res-bug1) (/ (:f-hz res-bug1) 1e3) (:i-p-pk res-bug1))
    (printf  "  • 原图 Bug2 (同名端反相)      : 状态=%s, f=%.1f kHz, I_pk=%.2f A%n"
             (:sample-phase res-bug2) (/ (:f-hz res-bug2) 1e3) (:i-p-pk res-bug2))
    (printf  "  • 修正版 3.7V 标称运行        : f=%.2f kHz, I_pk=%.2f A, V_CE=%.1f V, B_max=%.3f T, V_s_pp=%.0f V%n"
             (/ (:f-hz res-ok) 1e3) (:i-p-pk res-ok) (:v-ce-pk res-ok) (:b-max-t res-ok) (:v-s-pp res-ok))
    (printf  "  • 修正版 4.2V 满电最坏校验    : f=%.2f kHz, I_pk=%.2f A (<2A), B_max=%.3f T (<0.30T)%n"
             (/ (:f-hz res-4v2) 1e3) (:i-p-pk res-4v2) (:b-max-t res-4v2))

    (println "\n【3】整机 Clojure (->>) 管道串联输出（5V USB-C -> 3.5kV 拍面）：")
    (let [final-system
          (->> (usb-c-5v)
               (tp4056-charger 2400.0)
               (dw01a-protector)
               (dual-switch-gate {:sw1 :standby :sw2 :pressed})
               (#(if (:osc-on? %) (merge % res-ok) (assoc % :v-s-pp 0.0 :f-hz 0.0)))
               (cw-multiplier-2stage {:stages 2 :v-f-diode 6.0 :c-stage 2.2e-9 :r-bleed 15.6e6})
               (energy-tank-and-bleed {:c-out 11e-9 :c-parasitic 0.5e-9 :r-bleed 15.6e6}))]
      (printf "  • 稳态拍面直流高压 : %.1f V (目标 3500 V)%n" (:v-hv-dc final-system))
      (printf "  • 单次击杀储能 / 电荷 : %.1f mJ / %.1f μC (安规 < 45 μC)%n"
              (:energy-mj final-system) (:charge-uc final-system))
      (printf "  • 松手 1 秒残余电压 : %.1f V (GB 4706.76 红线 <= 34 V, 达标=%s)%n"
              (:v-residual-1s final-system) (:gb4706-pass? final-system)))))

(-main)
