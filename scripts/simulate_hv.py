#!/usr/bin/env python3
"""
电蚊拍（3.7V 输入 -> 3.5kV DC 输出）高压升压与泄放瞬态仿真脚本

仿真内容：
1. EE16 反激变压器稳态开关波形（初级电流 I_p、开关管 V_CE、次级高压脉冲 V_s）
2. 2 级 Cockcroft-Walton 四倍压整流建压曲线（0 -> 3.5kV）
3. 模拟蚊虫击穿放电瞬态（t = 0.25s）与快速恢复能力
4. 松开高压开关（t = 0.40s）后 1 秒内残余电压泄放曲线（对照 GB 4706.76 <= 34V 红线）
"""

import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def setup_chinese_font() -> None:
    plt.rcParams["font.sans-serif"] = ["WenQuanYi Micro Hei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False


def simulate_transformer_waveforms(out_path: str) -> None:
    """绘制 EE16 自激反激升压级稳态开关波形（2个完整周期）"""
    f_osc = 28000.0
    T = 1.0 / f_osc
    t_on = 0.50 * T
    v_bat = 3.7
    v_ce_sat = 0.35
    l_p = 36e-6
    n_ratio = 1050.0 / 14.0  # 75.0
    v_fly_reflected = 20.6   # 反射电压，对应 V_CE_fly ≈ 24.3V, V_s_fly ≈ +1545V

    t = np.linspace(0, 2.0 * T, 2000)
    phase = np.mod(t, T)

    i_p = np.zeros_like(t)
    v_ce = np.zeros_like(t)
    v_s = np.zeros_like(t)

    for idx, ph in enumerate(phase):
        if ph < t_on:
            # Q1 导通阶段：初级电流线性上升，次级呈负向电压 -n*(V_bat - V_ce_sat)
            i_p[idx] = (v_bat - v_ce_sat) * ph / l_p
            v_ce[idx] = v_ce_sat
            v_s[idx] = -n_ratio * (v_bat - v_ce_sat)
        else:
            # Q1 关断反激阶段：磁芯向次级倍压回路释放能量，伴有轻微漏感阻尼振铃
            dt_off = ph - t_on
            t_fly = 0.36 * T
            if dt_off < t_fly:
                ring = 5.5 * np.exp(-dt_off / 1.1e-6) * np.sin(2 * np.pi * 1.1e6 * dt_off)
                v_ce[idx] = v_bat + v_fly_reflected + ring
                v_s[idx] = n_ratio * v_fly_reflected * (1.0 - 0.08 * (dt_off / t_fly)) + 60.0 * np.exp(-dt_off / 1.5e-6) * np.sin(2 * np.pi * 0.9e6 * dt_off)
            else:
                # 磁能释放完毕进入死区阻尼振荡
                dt_dead = dt_off - t_fly
                damp = np.exp(-dt_dead / 2.2e-6) * np.cos(2 * np.pi * 320e3 * dt_dead)
                v_ce[idx] = v_bat + 4.5 * damp
                v_s[idx] = 280.0 * damp
            i_p[idx] = 0.0

    t_us = t * 1e6

    fig, axes = plt.subplots(3, 1, figsize=(10, 7.5), sharex=True, dpi=150)
    fig.suptitle("EE16 自激反激升压级稳态开关波形（f ≈ 28 kHz, V_bat = 3.7 V）", fontsize=13, fontweight="bold")

    axes[0].plot(t_us, i_p, color="#1f77b4", linewidth=2.0)
    axes[0].fill_between(t_us, 0, i_p, color="#1f77b4", alpha=0.15)
    axes[0].axhline(2.0, color="#d62728", linestyle="--", linewidth=1.2, label="2SC2655 额定 I_C = 2.0 A")
    axes[0].set_ylabel("初级电流 I_p (A)")
    axes[0].set_ylim(-0.1, 2.3)
    axes[0].grid(True, linestyle=":", alpha=0.6)
    axes[0].legend(loc="upper right")

    axes[1].plot(t_us, v_ce, color="#ff7f0e", linewidth=2.0)
    axes[1].axhline(50.0, color="#d62728", linestyle="--", linewidth=1.2, label="2SC2655 额定 V_CEO = 50 V")
    axes[1].set_ylabel("集电极电压 V_CE (V)")
    axes[1].set_ylim(-2, 55)
    axes[1].grid(True, linestyle=":", alpha=0.6)
    axes[1].legend(loc="upper right")

    axes[2].plot(t_us, v_s / 1000.0, color="#2ca02c", linewidth=2.0)
    axes[2].axhline(0, color="gray", linewidth=0.8)
    axes[2].set_ylabel("次级高压 V_s (kV)")
    axes[2].set_xlabel("时间 (μs)")
    axes[2].set_ylim(-0.5, 1.9)
    axes[2].annotate("反激高压脉冲 ≈ +1.55 kV\n(峰峰值 V_pp ≈ 1.80 kV)",
                     xy=(23.0, 1.54), xytext=(30.0, 1.35),
                     arrowprops=dict(arrowstyle="->", color="#2ca02c"),
                     fontsize=9, bbox=dict(boxstyle="round,pad=0.3", fc="#f0fff0", ec="#2ca02c"))
    axes[2].grid(True, linestyle=":", alpha=0.6)

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig(out_path)
    plt.close(fig)


def simulate_hv_transient(out_path: str) -> dict:
    """
    时域逐周期仿真 2 级 Cockcroft-Walton 四倍压整流建压、蚊虫击穿与自动泄放过程。

    每周期等效电荷泵模型：
    - 变压器次级驱动源等效峰峰值 V_s_pp = 1835 V，折算次级源内阻 R_src = 22 kΩ
    - 2 级 CW 电容 C7=C8=C9=C10=2.2 nF，二极管 2CL71A 正向压降 V_f = 6 V
    - 输出等效储能电容 C_out = 11 nF (2×22nF/2kV 串联)
    - 泄放电阻 R_bleed = 15.6 MΩ (4×3.9MΩ 串联)
    """
    f_osc = 28000.0
    dt_cycle = 1.0 / f_osc  # 35.714 μs

    t_total = 1.50  # 总仿真时间 1.5s
    n_cycles = int(t_total * f_osc)

    # 电路参数
    v_neg = 251.0   # 正向阶段负峰 (V)
    v_pos = 1585.0  # 反激阶段正峰 (V) -> V_pp = 1836 V
    v_f = 6.0       # 2CL71A 正向压降
    c_stage = 2.2e-9
    c_out = 11.0e-9
    r_bleed = 15.6e6
    r_eff = 26000.0  # 变压器漏感/绕组铜损折算至次级单脉冲限流等效内阻

    # 状态变量：4颗倍压电容及输出储能电容电压
    v_c7 = 0.0   # 钳位电容 1
    v_c8 = 0.0   # 第一级直流滤波电容 (V_N2)
    v_c9 = 0.0   # 耦合电容 2
    v_c10 = 0.0  # 第二级输出平滑电容 (V_N4 - V_N2)
    v_out = 0.0  # 总输出电压 (= V_N4, 经 C_out 储能)

    # 采样记录（降采样至每 20 周期记录 1 点）
    stride = 20
    n_rec = n_cycles // stride + 1
    t_rec = np.zeros(n_rec)
    v_out_rec = np.zeros(n_rec)
    v_mid_rec = np.zeros(n_rec)
    rec_idx = 0

    t_spark = 0.25       # 0.25s 发生蚊虫击穿放电
    t_release = 0.40     # 0.40s 松开高压按键 SW2
    spark_done = False

    v_peak_steady = 0.0
    t_reach_95 = None
    v_at_1s_after_release = None

    # 等效单半周期阻尼转移系数（近似 RC 充放电转移比例）
    alpha_stage = 1.0 - np.exp(-0.45 * dt_cycle / (r_eff * c_stage))

    for k in range(n_cycles):
        t_now = k * dt_cycle
        osc_on = t_now < t_release

        if osc_on:
            # --- 半周期 A: 次级处于 -V_neg（Q1 导通阶段） ---
            # D7 导通给 C7 充电至 V_neg - V_f
            dv7 = (v_neg - v_f) - v_c7
            if dv7 > 0:
                v_c7 += alpha_stage * dv7

            # D9 导通：N2 (v_c8) 向 N3 充电，C9 接于 N1(=0) 与 N3 之间 -> v_c9 趋向 v_c8 - V_f
            dv9 = (v_c8 - v_f) - v_c9
            if dv9 > 0:
                # 电荷守恒转移 (C8 -> C9)
                dq = (c_stage * c_stage / (c_stage + c_stage)) * dv9 * alpha_stage
                v_c8 -= dq / c_stage
                v_c9 += dq / c_stage

            # --- 半周期 B: 次级跳变至 +V_pos（Q1 关断反激阶段） ---
            # 节点 N1 跃升至 V_pos + v_c7
            v_n1 = v_pos + v_c7
            # D8 导通：N1 向 N2 (C8) 充电
            dv8 = (v_n1 - v_f) - v_c8
            if dv8 > 0:
                dq = (c_stage * c_stage / (c_stage + c_stage)) * dv8 * alpha_stage
                v_c7 -= dq / c_stage
                v_c8 += dq / c_stage

            # 节点 N3 跃升至 v_n1 + v_c9，经 D10 向输出级 C_out 充电
            v_n3 = (v_pos + v_c7) + v_c9
            dv_out = (v_n3 - v_f) - v_out
            if dv_out > 0:
                c_series = 1.0 / (1.0 / c_stage + 1.0 / c_stage + 1.0 / c_out)
                dq = c_series * dv_out * alpha_stage
                v_c7 -= dq / c_stage
                v_c9 -= dq / c_stage
                v_out += dq / c_out
                v_c10 = max(0.0, v_out - v_c8)

        # 蚊虫触网击穿放电事件（约 150 μs 内弧道电阻 ~5 kΩ 泄放约 75% 电荷）
        if (not spark_done) and t_now >= t_spark:
            v_out *= 0.22
            v_c10 = max(0.0, v_out - v_c8)
            spark_done = True

        # 泄放电阻 R_bleed 持续耗电（C_out + 折算等效寄生电容 C_eq ≈ 11.5 nF）
        c_eq_bleed = c_out + 0.5e-9
        decay = np.exp(-dt_cycle / (r_bleed * c_eq_bleed))
        v_out *= decay
        if not osc_on:
            v_c8 *= decay
            v_c10 = max(0.0, v_out - v_c8)

        # 指标提取
        if 0.20 <= t_now < 0.24:
            v_peak_steady = max(v_peak_steady, v_out)
        if t_reach_95 is None and v_out >= 3325.0:
            t_reach_95 = t_now
        if v_at_1s_after_release is None and t_now >= (t_release + 1.0):
            v_at_1s_after_release = v_out

        if k % stride == 0 and rec_idx < n_rec:
            t_rec[rec_idx] = t_now
            v_out_rec[rec_idx] = v_out
            v_mid_rec[rec_idx] = v_out / 2.0  # 均压中点 HV_MID 电压
            rec_idx += 1

    t_rec = t_rec[:rec_idx]
    v_out_rec = v_out_rec[:rec_idx]
    v_mid_rec = v_mid_rec[:rec_idx]

    # 绘图
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10.5, 7.6), dpi=150,
                                   gridspec_kw={"height_ratios": [2.2, 1.3]})
    fig.suptitle("3.7V → 3.5kV 电蚊拍高压建压、灭蚊放电与安全泄放瞬态仿真", fontsize=13, fontweight="bold")

    # 上图：全过程电压曲线
    ax1.plot(t_rec, v_out_rec / 1000.0, color="#d62728", linewidth=2.2, label="拍面输出高压 HV_OUT (kV)")
    ax1.plot(t_rec, v_mid_rec / 1000.0, color="#1f77b4", linestyle="--", linewidth=1.6, label="串联电容均压中点 HV_MID (kV)")
    ax1.axhline(3.5, color="#2ca02c", linestyle=":", linewidth=1.3, label="目标工作电压 3.5 kV")
    ax1.axvline(t_spark, color="#9467bd", linestyle="-.", linewidth=1.1, alpha=0.8)
    ax1.axvline(t_release, color="#555555", linestyle="--", linewidth=1.2)

    t95 = t_reach_95 if t_reach_95 is not None else 0.02
    ax1.annotate(f"按住 SW2 快速建压\n≈{t95*1000:.0f} ms 达 95%（稳态 {v_peak_steady/1000:.2f} kV）",
                 xy=(t95, 3.325), xytext=(0.06, 2.15),
                 arrowprops=dict(arrowstyle="->", color="#d62728"), fontsize=9,
                 bbox=dict(boxstyle="round,pad=0.3", fc="#fff5f5", ec="#d62728"))
    ax1.annotate("t=0.25s 蚊虫击穿放电\n(~67mJ 瞬间释放并自动回充)", xy=(0.25, 0.8), xytext=(0.28, 1.3),
                 arrowprops=dict(arrowstyle="->", color="#9467bd"), fontsize=9,
                 bbox=dict(boxstyle="round,pad=0.3", fc="#f8f0ff", ec="#9467bd"))
    ax1.annotate("t=0.40s 松开按键停振\n4×3.9MΩ 泄放电阻启动", xy=(0.40, 3.5), xytext=(0.52, 2.95),
                 arrowprops=dict(arrowstyle="->", color="#333333"), fontsize=9,
                 bbox=dict(boxstyle="round,pad=0.3", fc="#f5f5f5", ec="#555555"))

    ax1.set_ylabel("电压 (kV)")
    ax1.set_ylim(-0.15, 4.0)
    ax1.set_xlim(0, t_total)
    ax1.grid(True, linestyle=":", alpha=0.6)
    ax1.legend(loc="upper right", fontsize=9)

    # 下图：断电后泄放放大图（对数坐标更清晰呈现 34V 安规线）
    mask = t_rec >= t_release
    t_rel = t_rec[mask] - t_release
    v_rel = np.maximum(v_out_rec[mask], 1.0)
    ax2.semilogy(t_rel, v_rel, color="#d62728", linewidth=2.2, label="断电后拍面残余电压 (V)")
    ax2.axhline(34.0, color="#2ca02c", linestyle="--", linewidth=1.6, label="GB 4706.76 安规红线 (34 V)")
    ax2.axvline(1.0, color="#ff7f0e", linestyle=":", linewidth=1.5, label="断电 1.0 秒考核点")
    ax2.plot([1.0], [v_at_1s_after_release], "ko", markersize=6)
    ax2.annotate(f"t = 1.0 s 时残余电压 = {v_at_1s_after_release:.1f} V\n(远低于 34 V 国标限值，PASS)",
                 xy=(1.0, v_at_1s_after_release), xytext=(0.56, 120.0),
                 arrowprops=dict(arrowstyle="->", color="#2ca02c"), fontsize=9,
                 bbox=dict(boxstyle="round,pad=0.3", fc="#f0fff0", ec="#2ca02c"))

    ax2.set_xlabel("松开开关后的时间 Δt (s)")
    ax2.set_ylabel("残余电压 (V, 对数刻度)")
    ax2.set_xlim(0, 1.1)
    ax2.set_ylim(5, 5000)
    ax2.grid(True, which="both", linestyle=":", alpha=0.55)
    ax2.legend(loc="upper right", fontsize=9)

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig(out_path)
    plt.close(fig)

    return {
        "v_steady_v": v_peak_steady,
        "t_reach_95_ms": (t_reach_95 * 1000.0) if t_reach_95 is not None else -1.0,
        "v_1s_after_release_v": v_at_1s_after_release,
    }


def main() -> None:
    setup_chinese_font()
    img_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "images")
    os.makedirs(img_dir, exist_ok=True)

    wf_path = os.path.join(img_dir, "transformer_waveforms.png")
    hv_path = os.path.join(img_dir, "hv_charge_discharge_sim.png")

    simulate_transformer_waveforms(wf_path)
    metrics = simulate_hv_transient(hv_path)

    print("仿真完成，已生成图表：")
    print(f"  - {wf_path}")
    print(f"  - {hv_path}")
    print("关键仿真结果：")
    print(f"  - 稳态空载（带泄放电阻）输出电压：{metrics['v_steady_v']:.1f} V")
    print(f"  - 上电建压至 95% (3.325 kV) 时间：{metrics['t_reach_95_ms']:.1f} ms")
    print(f"  - 断电 1.0 s 残余电压：{metrics['v_1s_after_release_v']:.1f} V (限值 <= 34 V)")


if __name__ == "__main__":
    main()
