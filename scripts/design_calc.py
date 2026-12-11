#!/usr/bin/env python3
"""
电蚊拍电子电路（3.7V 输入 -> 3.5kV DC 输出）参数核算与安规校核脚本

依据标准：GB 4706.76 / IEC 60335-2-59（家用杀虫器安全要求）
"""

import math
from dataclasses import dataclass


@dataclass
class DesignParams:
    # 供电与电池参数
    v_bat_nom: float = 3.7          # 锂电池标称电压 (V)
    v_bat_max: float = 4.2          # 锂电池满电电压 (V)
    v_bat_min: float = 3.2          # 锂电池欠压工作下限 (V)
    bat_capacity_mah: float = 1500  # 18650 电池容量 (mAh)
    r_prog_ohm: float = 2400.0      # TP4056 PROG 电阻 (Ohm)

    # 开关管与高频变压器 EE16 (PC40) 参数
    v_ce_sat: float = 0.35          # 2SC2655 饱和压降 (V)
    v_ceo_max: float = 50.0         # 2SC2655 额定耐压 (V)
    i_c_max: float = 2.0            # 2SC2655 额定集电极电流 (A)
    ae_m2: float = 19.2e-6          # EE16 磁芯有效截面积 (m^2)
    b_sat_t: float = 0.39           # PC40 @100°C 饱和磁通密度 (T)
    n_p: int = 14                   # 初级绕组匝数
    n_f: int = 6                    # 反馈绕组匝数
    n_s: int = 1050                 # 次级高压绕组匝数
    l_p_h: float = 36e-6            # 初级电感量 (H)
    f_osc_hz: float = 28000.0       # 自激振荡工作频率 (Hz)
    duty_on: float = 0.50           # 导通占空比
    eta_conv: float = 0.65          # 逆变 + 倍压综合转换效率

    # 2级4倍压整流与输出储能/泄放网络
    cw_stages: int = 2              # Cockcroft-Walton 级数 (2级 = 2*Vpp)
    v_d_drop: float = 6.0           # 2CL71A 高压硅堆正向压降 (V)
    v_d_rrm: float = 4000.0         # 2CL71A 反向重复峰值耐压 (V)
    c_stage_f: float = 2.2e-9       # 倍压瓷片电容 222/3kV (F)
    v_c_stage_max: float = 3000.0   # 倍压电容耐压 (V)
    c_out_each_f: float = 22e-9     # 单颗 CBB81 22nF/2kV (F)
    c_out_series_n: int = 2         # 串联数量 -> 等效 11nF / 4kV
    v_c_out_each_max: float = 2000.0
    c_parasitic_f: float = 0.5e-9   # 倍压级等效折算电容 + 拍面杂散电容 (F)
    r_bleed_each_ohm: float = 3.9e6 # 单颗 RI40 高压玻璃釉泄放电阻 (Ohm)
    r_bleed_series_n: int = 4       # 4颗串联 -> 15.6MΩ
    r_bleed_each_v_max: float = 1500.0
    r_bleed_each_p_max: float = 0.5 # 1/2W

    # 目标输出与安规限值
    v_out_target: float = 3500.0    # 目标输出直流高压 (V)
    mesh_gap_mm: float = 3.2        # 内外网面间距 (mm)
    air_breakdown_kv_mm: float = 2.2 # 非均匀金属网保守空气击穿场强 (kV/mm)


def run_calculations(p: DesignParams) -> bool:
    mu_0 = 4 * math.pi * 1e-7
    all_pass = True

    def check(name: str, passed: bool, detail: str) -> None:
        nonlocal all_pass
        if not passed:
            all_pass = False
        status = "PASS" if passed else "FAIL"
        print(f"  [{status}] {name}: {detail}")

    print("=" * 72)
    print("电蚊拍（3.7V 输入 -> 3.5kV DC 输出）工程参数与安规自动校核报告")
    print("=" * 72)

    # 1. 充电管理
    i_chg_ma = 1200.0 / (p.r_prog_ohm / 1000.0)
    t_chg_h = (p.bat_capacity_mah / i_chg_ma) * 1.25
    print("\n[1] USB Type-C 充电管理（TP4056）")
    print(f"  - 设定恒流充电电流 I_chg = {i_chg_ma:.0f} mA (R3 = {p.r_prog_ohm/1000:.1f} kΩ)")
    print(f"  - 预计充满时间 (1500mAh) ≈ {t_chg_h:.1f} 小时")
    check("充电电流合理性 (0.2C~0.5C)", 200 <= i_chg_ma <= 800, f"{i_chg_ma:.0f} mA")

    # 2. 反激变压器与磁芯防饱和校核
    t_period = 1.0 / p.f_osc_hz
    t_on = t_period * p.duty_on
    n_ratio = p.n_s / p.n_p
    i_pk_nom = (p.v_bat_nom - p.v_ce_sat) * t_on / p.l_p_h
    i_pk_max = (p.v_bat_max - p.v_ce_sat) * t_on / p.l_p_h
    b_max_nom = (p.l_p_h * i_pk_nom) / (p.n_p * p.ae_m2)
    b_max_worst = (p.l_p_h * i_pk_max) / (p.n_p * p.ae_m2)
    l_gap_mm = (mu_0 * (p.n_p ** 2) * p.ae_m2 / p.l_p_h) * 1000.0
    e_pulse = 0.5 * p.l_p_h * (i_pk_nom ** 2)
    p_in_nom = e_pulse * p.f_osc_hz
    p_out_avail = p_in_nom * p.eta_conv

    # 次级峰峰值及开关管反射电压核算
    # 2级 CW 输出 V_out ≈ 2 * V_s_pp - 4 * V_d - V_drop_load
    v_s_pp_req = (p.v_out_target + 4 * p.v_d_drop + 120.0) / p.cw_stages
    v_s_fwd_nom = n_ratio * (p.v_bat_nom - p.v_ce_sat)
    v_s_fly_nom = v_s_pp_req - v_s_fwd_nom
    v_ce_fly_nom = p.v_bat_nom + v_s_fly_nom / n_ratio
    v_ce_spike_est = v_ce_fly_nom * 1.25  # 计入 25% 漏感尖峰裕量

    print("\n[2] 自激反激升压级与 EE16 变压器校核")
    print(f"  - 绕组匝比 n = Ns/Np = {p.n_s}/{p.n_p} = {n_ratio:.2f}")
    print(f"  - 建议磁芯总气隙 l_g ≈ {l_gap_mm:.3f} mm (等效边柱垫 0.06mm 聚酰亚胺胶带)")
    print(f"  - 标称(3.7V) 初级峰值电流 I_pk = {i_pk_nom:.2f} A，满电(4.2V) I_pk = {i_pk_max:.2f} A")
    print(f"  - 磁芯最大磁通密度 B_max = {b_max_nom:.3f} T (满电最坏 {b_max_worst:.3f} T)")
    print(f"  - 次级所需峰峰值 V_s,pp ≈ {v_s_pp_req:.0f} V (正向 -{v_s_fwd_nom:.0f} V / 反激 +{v_s_fly_nom:.0f} V)")
    print(f"  - 开关管 Q1 反射电压 V_CE,fly ≈ {v_ce_fly_nom:.1f} V (含25%尖峰估计 {v_ce_spike_est:.1f} V)")
    print(f"  - 标称输入功率 P_in ≈ {p_in_nom:.2f} W，可用输出功率 P_out ≈ {p_out_avail:.2f} W")
    check("PC40 磁芯防饱和 (B_max < 0.30 T)", b_max_worst < 0.30, f"{b_max_worst:.3f} T < 0.30 T")
    check("开关管电流裕量 (I_pk < I_c_max)", i_pk_max < p.i_c_max, f"{i_pk_max:.2f} A < {p.i_c_max:.1f} A")
    check("开关管耐压裕量 (V_CE_spike < 0.8*V_CEO)", v_ce_spike_est < 0.8 * p.v_ceo_max,
          f"{v_ce_spike_est:.1f} V < {0.8 * p.v_ceo_max:.1f} V")

    # 3. 2级4倍压器件耐压校核
    c_out_eq = p.c_out_each_f / p.c_out_series_n
    c_total_eq = c_out_eq + p.c_parasitic_f
    v_c_out_each = p.v_out_target / p.c_out_series_n
    v_diode_piv = v_s_pp_req
    # CW 倍压负载压降估算: ΔV = (I_load / (f * C)) * (2/3 * N^3 + 1/2 * N^2 - 1/6 * N)
    r_bleed_total = p.r_bleed_each_ohm * p.r_bleed_series_n
    i_bleed = p.v_out_target / r_bleed_total
    cw_factor = (2 / 3) * (p.cw_stages ** 3) + 0.5 * (p.cw_stages ** 2) - (1 / 6) * p.cw_stages
    v_cw_drop = (i_bleed / (p.f_osc_hz * p.c_stage_f)) * cw_factor
    v_cw_ripple = (i_bleed / (p.f_osc_hz * c_out_eq))

    print("\n[3] 2 级 Cockcroft-Walton 倍压整流与储能电容校核")
    print(f"  - 等效储能电容 C_out = {c_out_eq*1e9:.1f} nF (2×22nF/2kV 串联，耐压 4kV)")
    print(f"  - 二极管承受最大反向峰值电压 V_RRM ≈ {v_diode_piv:.0f} V (选用 2CL71A 4kV)")
    print(f"  - 倍压级电容承受电压 ≈ {v_s_pp_req:.0f} V (选用 222/3kV)")
    print(f"  - 稳态泄放负载电流 I_bleed = {i_bleed*1e6:.1f} μA，倍压内阻压降 ≈ {v_cw_drop:.1f} V，纹波 ≈ {v_cw_ripple:.2f} Vpp")
    check("倍压二极管耐压裕量 (>1.8x)", p.v_d_rrm >= 1.8 * v_diode_piv,
          f"{p.v_d_rrm:.0f} V vs {v_diode_piv:.0f} V")
    check("倍压电容耐压裕量 (>1.5x)", p.v_c_stage_max >= 1.5 * v_s_pp_req,
          f"{p.v_c_stage_max:.0f} V vs {v_s_pp_req:.0f} V")
    check("输出电容均压后耐压裕量", v_c_out_each <= 0.9 * p.v_c_out_each_max,
          f"{v_c_out_each:.0f} V / 颗 <= {0.9 * p.v_c_out_each_max:.0f} V")

    # 4. 安规与自动泄放校核 (GB 4706.76 / IEC 60335-2-59)
    tau_nom = r_bleed_total * c_total_eq
    tau_worst = (r_bleed_total * 1.05) * (c_total_eq * 1.10)  # +5% 电阻容差, +10% 电容容差
    v_1s_nom = p.v_out_target * math.exp(-1.0 / tau_nom)
    v_1s_worst = p.v_out_target * math.exp(-1.0 / tau_worst)
    p_bleed_total = (p.v_out_target ** 2) / r_bleed_total
    p_bleed_each = p_bleed_total / p.r_bleed_series_n
    v_bleed_each = p.v_out_target / p.r_bleed_series_n
    e_stored_mj = 0.5 * c_out_eq * (p.v_out_target ** 2) * 1e3
    q_stored_uc = c_out_eq * p.v_out_target * 1e6
    v_mesh_breakdown = p.mesh_gap_mm * p.air_breakdown_kv_mm * 1000.0
    # 持续短路电流估算（受反激功率与倍压级电容电抗双重限制）
    i_sc_ma = (p_out_avail / (v_s_pp_req / 2.0)) * 1e3  # 保守上限估计

    print("\n[4] 安规核心指标校核（GB 4706.76 / IEC 60335-2-59）")
    print(f"  - 泄放网络：4 × {p.r_bleed_each_ohm/1e6:.1f} MΩ = {r_bleed_total/1e6:.1f} MΩ（兼作 C11/C12 串联均压）")
    print(f"  - 泄放时间常数 τ = {tau_nom*1000:.1f} ms（最坏容差 τ_worst = {tau_worst*1000:.1f} ms）")
    print(f"  - 断电 1 秒残余电压：标称 {v_1s_nom:.1f} V，最坏容差 {v_1s_worst:.1f} V（国标限值 <= 34 V）")
    print(f"  - 单颗泄放电阻电压 = {v_bleed_each:.0f} V / 功耗 = {p_bleed_each:.3f} W (额定 1500V / 0.5W)")
    print(f"  - 拍面单次放电储能 E = {e_stored_mj:.1f} mJ，储存电荷量 Q = {q_stored_uc:.1f} μC")
    print(f"  - 稳态泄放静态功耗 = {p_bleed_total:.2f} W（低于可用输出功率 {p_out_avail:.2f} W）")
    print(f"  - 网面间距 {p.mesh_gap_mm:.1f} mm 对应保守空气击穿电压 ≈ {v_mesh_breakdown:.0f} V")
    print(f"  - 网面持续短路电流估算 ≈ {i_sc_ma:.2f} mA（限值 < 10 mA）")
    check("断电1秒残余电压 (标称 <= 34V)", v_1s_nom <= 34.0, f"{v_1s_nom:.1f} V <= 34 V")
    check("断电1秒残余电压 (最坏容差 <= 34V)", v_1s_worst <= 34.0, f"{v_1s_worst:.1f} V <= 34 V")
    check("单颗泄放电阻耐压裕量", v_bleed_each <= 0.7 * p.r_bleed_each_v_max,
          f"{v_bleed_each:.0f} V <= {0.7 * p.r_bleed_each_v_max:.0f} V")
    check("单颗泄放电阻功耗裕量 (<50%)", p_bleed_each <= 0.5 * p.r_bleed_each_p_max,
          f"{p_bleed_each:.3f} W <= {0.5 * p.r_bleed_each_p_max:.3f} W")
    check("人体瞬时触碰放电电荷 (Q < 45 μC)", q_stored_uc < 45.0, f"{q_stored_uc:.1f} μC < 45 μC")
    check("网面防自发空气击穿裕量 (>1.8x)", v_mesh_breakdown >= 1.8 * p.v_out_target,
          f"{v_mesh_breakdown:.0f} V vs {p.v_out_target:.0f} V")
    check("持续短路电流安全限制 (<10 mA)", i_sc_ma < 10.0, f"{i_sc_ma:.2f} mA < 10 mA")
    check("驱动功率裕量 (P_out > P_bleed)", p_out_avail > p_bleed_total,
          f"{p_out_avail:.2f} W > {p_bleed_total:.2f} W")

    # 5. 续航估算
    i_bat_active_ma = (p_in_nom / p.v_bat_nom) * 1000.0
    t_continuous_h = p.bat_capacity_mah / i_bat_active_ma
    # 假设每天按压电击 30 次、每次 3 秒（共 90 秒/天）
    days_normal = (t_continuous_h * 3600.0) / 90.0
    print("\n[5] 电池功耗与续航估算（18650 / 1500mAh）")
    print(f"  - 按住高压按键工作平均电流 ≈ {i_bat_active_ma:.0f} mA (@3.7V)")
    print(f"  - 持续按住高压续航 ≈ {t_continuous_h:.1f} 小时")
    print(f"  - 日常间歇灭蚊（90秒/天）理论续航 ≈ {days_normal:.0f} 天（未计电池自放电）")

    print("\n" + "=" * 72)
    print(f"总体校核结论：{'全部通过 (ALL PASS)' if all_pass else '存在未通过项 (FAILED)'}")
    print("=" * 72)
    return all_pass


if __name__ == "__main__":
    ok = run_calculations(DesignParams())
    raise SystemExit(0 if ok else 1)
