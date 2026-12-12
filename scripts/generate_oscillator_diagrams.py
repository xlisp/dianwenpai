#!/usr/bin/env python3
"""
生成电蚊拍自激反激振荡电路深度分析所需的 5 张高精度工程图表：
  1. docs/images/osc_circuit_anatomy.png       - 振荡电路精解原理图、四大通路与原图两处勘误对照
  2. docs/images/osc_four_phase_waveforms.png  - 完整振荡周期四阶段微观波形图（Ip / Vce / Vfb&Vbe / Ib / B）
  3. docs/images/osc_barkhausen_and_gain.png   - 巴克豪森起振条件证明 + 四种放大系数定量分析图
  4. docs/images/osc_two_inductors_vs_one.png  - 为什么必须用两个电感（耦合绕组）而不是一个电感对比图
  5. docs/images/osc_design_flowchart.png      - 7步工程设计流程图 + 开关管 SOA 安全边界对比图

实现方式：先生成精确矢量 SVG（使用系统中文无衬线字体栈），再通过 macOS qlmanage 渲染并裁剪为高清 PNG，
确保文字锐利、公式规范、无乱码、无重叠。
"""

import math
import os
import subprocess
import tempfile
from xml.sax.saxutils import escape
import numpy as np
from PIL import Image

FONT_SANS = "PingFang SC, Hiragino Sans GB, STHeiti, Microsoft YaHei, WenQuanYi Micro Hei, sans-serif"
FONT_MONO = "SF Mono, Menlo, Consolas, monospace"


class SVGCanvas:
    def __init__(self, w: int, h: int, bg: str = "#ffffff"):
        self.w = w
        self.h = h
        self.bg = bg
        self.defs: list[str] = []
        self.els: list[str] = []
        self._init_markers()

    def _init_markers(self) -> None:
        colors = {
            "blue": "#1d4ed8",
            "red": "#dc2626",
            "green": "#15803d",
            "orange": "#d97706",
            "purple": "#7c3aed",
            "slate": "#334155",
            "teal": "#0f766e",
        }
        for name, col in colors.items():
            self.defs.append(
                f'<marker id="arr-{name}" viewBox="0 0 10 10" refX="8.5" refY="5" '
                f'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
                f'<path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="{col}"/></marker>'
            )

    def add(self, s: str) -> None:
        self.els.append(s)

    def rect(self, x, y, w, h, fill="none", stroke="none", sw=1.5, rx=0, dash="", opacity=1.0):
        da = f' stroke-dasharray="{dash}"' if dash else ""
        rxa = f' rx="{rx}"' if rx else ""
        op = f' opacity="{opacity}"' if opacity != 1.0 else ""
        self.add(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{rxa}{da}{op}/>'
        )

    def line(self, x1, y1, x2, y2, stroke="#1e293b", sw=1.8, dash="", marker_end="", marker_start="", opacity=1.0):
        da = f' stroke-dasharray="{dash}"' if dash else ""
        me = f' marker-end="url(#{marker_end})"' if marker_end else ""
        ms = f' marker-start="url(#{marker_start})"' if marker_start else ""
        op = f' opacity="{opacity}"' if opacity != 1.0 else ""
        self.add(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{stroke}" stroke-width="{sw}" stroke-linecap="round"{da}{me}{ms}{op}/>'
        )

    def polyline(self, pts, stroke="#1e293b", sw=2.0, fill="none", dash="", marker_end="", opacity=1.0):
        pstr = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        da = f' stroke-dasharray="{dash}"' if dash else ""
        me = f' marker-end="url(#{marker_end})"' if marker_end else ""
        op = f' opacity="{opacity}"' if opacity != 1.0 else ""
        self.add(
            f'<polyline points="{pstr}" fill="{fill}" stroke="{stroke}" '
            f'stroke-width="{sw}" stroke-linejoin="round" stroke-linecap="round"{da}{me}{op}/>'
        )

    def polygon(self, pts, fill="#e2e8f0", stroke="none", sw=1.0, opacity=1.0):
        pstr = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        op = f' opacity="{opacity}"' if opacity != 1.0 else ""
        self.add(f'<polygon points="{pstr}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{op}/>')

    def circle(self, cx, cy, r, fill="none", stroke="none", sw=1.5, opacity=1.0):
        op = f' opacity="{opacity}"' if opacity != 1.0 else ""
        self.add(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{op}/>')

    def path(self, d, fill="none", stroke="#1e293b", sw=1.8, dash="", marker_end="", opacity=1.0):
        da = f' stroke-dasharray="{dash}"' if dash else ""
        me = f' marker-end="url(#{marker_end})"' if marker_end else ""
        op = f' opacity="{opacity}"' if opacity != 1.0 else ""
        self.add(f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-linecap="round"{da}{me}{op}/>')

    def text(self, x, y, s, size=13, fill="#0f172a", anchor="start", weight="normal", family=FONT_SANS):
        self.add(
            f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}" font-weight="{weight}" font-family="{family}">{escape(str(s))}</text>'
        )

    def gnd(self, x, y, label="GND", color="#1e293b"):
        self.line(x, y, x, y + 10, color, 1.8)
        self.line(x - 10, y + 10, x + 10, y + 10, color, 2.0)
        self.line(x - 6, y + 14, x + 6, y + 14, color, 1.8)
        self.line(x - 2.5, y + 18, x + 2.5, y + 18, color, 1.6)
        if label:
            self.text(x, y + 30, label, size=10.5, fill="#475569", anchor="middle", weight="bold")

    def resistor_v(self, x, y1, y2, ref, val, side="right", wire_col="#1e293b"):
        my = (y1 + y2) / 2
        w, h = 12, 34
        self.line(x, y1, x, my - h / 2, wire_col, 2.0)
        self.line(x, my + h / 2, x, y2, wire_col, 2.0)
        self.rect(x - w / 2, my - h / 2, w, h, fill="#fffbeb", stroke="#1e293b", sw=1.8, rx=2)
        if side == "right":
            self.text(x + 11, my - 2, ref, size=11.5, fill="#b91c1c", weight="bold")
            self.text(x + 11, my + 12, val, size=10.5, fill="#334155")
        else:
            self.text(x - 11, my - 2, ref, size=11.5, fill="#b91c1c", anchor="end", weight="bold")
            self.text(x - 11, my + 12, val, size=10.5, fill="#334155", anchor="end")

    def resistor_h(self, x1, y, x2, ref, val, wire_col="#1e293b", label_pos="top"):
        mx = (x1 + x2) / 2
        w, h = 36, 12
        self.line(x1, y, mx - w / 2, y, wire_col, 2.0)
        self.line(mx + w / 2, y, x2, y, wire_col, 2.0)
        self.rect(mx - w / 2, y - h / 2, w, h, fill="#fffbeb", stroke="#1e293b", sw=1.8, rx=2)
        if label_pos == "top":
            self.text(mx, y - 10, ref, size=11.5, fill="#b91c1c", anchor="middle", weight="bold")
            self.text(mx, y + 20, val, size=10.5, fill="#334155", anchor="middle")
        else:
            self.text(mx, y + 19, f"{ref} {val}", size=10.5, fill="#334155", anchor="middle", weight="bold")

    def cap_h(self, x1, y, x2, ref, val, wire_col="#1e293b"):
        mx = (x1 + x2) / 2
        self.line(x1, y, mx - 4, y, wire_col, 2.0)
        self.line(mx + 4, y, x2, y, wire_col, 2.0)
        self.line(mx - 4, y - 12, mx - 4, y + 12, "#1e293b", 2.5)
        self.line(mx + 4, y - 12, mx + 4, y + 12, "#1e293b", 2.5)
        self.text(mx, y - 16, ref, size=11.5, fill="#b91c1c", anchor="middle", weight="bold")
        self.text(mx, y + 25, val, size=10.5, fill="#334155", anchor="middle")

    def cap_v(self, x, y1, y2, ref, val, side="right", polarized=False, wire_col="#1e293b"):
        my = (y1 + y2) / 2
        self.line(x, y1, x, my - 4, wire_col, 2.0)
        self.line(x, my + 4, x, y2, wire_col, 2.0)
        self.line(x - 12, my - 4, x + 12, my - 4, "#1e293b", 2.5)
        self.line(x - 12, my + 4, x + 12, my + 4, "#1e293b", 2.5)
        if polarized:
            self.text(x - 13, my - 8, "+", size=12, fill="#dc2626", anchor="middle", weight="bold")
        if side == "right":
            self.text(x + 15, my - 2, ref, size=11.5, fill="#b91c1c", weight="bold")
            self.text(x + 15, my + 12, val, size=10.5, fill="#334155")
        else:
            self.text(x - 15, my - 2, ref, size=11.5, fill="#b91c1c", anchor="end", weight="bold")
            self.text(x - 15, my + 12, val, size=10.5, fill="#334155", anchor="end")

    def diode_v(self, x, y1, y2, ref, val, direction="up", side="left", wire_col="#1e293b"):
        my = (y1 + y2) / 2
        self.line(x, y1, x, my - 9, wire_col, 2.0)
        self.line(x, my + 9, x, y2, wire_col, 2.0)
        if direction == "up":
            self.polygon([(x - 9, my + 9), (x + 9, my + 9), (x, my - 9)], fill="#fed7aa", stroke="#1e293b", sw=1.8)
            self.line(x - 9, my - 9, x + 9, my - 9, "#1e293b", 2.4)
        else:
            self.polygon([(x - 9, my - 9), (x + 9, my - 9), (x, my + 9)], fill="#fed7aa", stroke="#1e293b", sw=1.8)
            self.line(x - 9, my + 9, x + 9, my + 9, "#1e293b", 2.4)
        if side == "left":
            self.text(x - 14, my - 2, ref, size=11.5, fill="#b91c1c", anchor="end", weight="bold")
            self.text(x - 14, my + 12, val, size=10.5, fill="#334155", anchor="end")
        else:
            self.text(x + 14, my - 2, ref, size=11.5, fill="#b91c1c", weight="bold")
            self.text(x + 14, my + 12, val, size=10.5, fill="#334155")

    def coil_v(self, x, y1, y2, loops=4, bulges_right=True, color="#1e293b", sw=2.4):
        step = (y2 - y1) / loops
        rx = 11
        ry = step / 2
        sweep = 1 if bulges_right else 0
        for i in range(loops):
            ya = y1 + i * step
            yb = ya + step
            self.path(f"M {x:.1f},{ya:.1f} A {rx},{ry:.1f} 0 0,{sweep} {x:.1f},{yb:.1f}", stroke=color, sw=sw)

    def npn(self, cx, cy, r=24):
        self.circle(cx, cy, r, fill="#fefce8", stroke="#1e293b", sw=2.0)
        self.line(cx - 9, cy - 13, cx - 9, cy + 13, "#1e293b", 3.0)
        self.line(cx - 9, cy - 6, cx + 11, cy - 17, "#1e293b", 2.2)
        self.line(cx - 9, cy + 6, cx + 11, cy + 17, "#1e293b", 2.2)
        self.polygon([(cx + 11, cy + 17), (cx + 2, cy + 16), (cx + 6, cy + 9)], fill="#1e293b")

    def header_bar(self, title: str, subtitle: str):
        self.rect(0, 0, self.w, self.h, fill=self.bg)
        self.rect(10, 10, self.w - 20, self.h - 20, fill="#ffffff", stroke="#cbd5e1", sw=1.5, rx=8)
        self.rect(10, 10, self.w - 20, 62, fill="#0f172a", rx=8)
        self.rect(10, 56, self.w - 20, 16, fill="#0f172a")
        self.text(28, 37, title, size=18, fill="#ffffff", weight="bold")
        self.text(28, 59, subtitle, size=12, fill="#cbd5e1")

    def save_png(self, png_path: str, scale_size: int = 2000) -> None:
        # Pad temporary SVG to a square canvas (side = max(w, h)) so macOS qlmanage
        # renders 100% of the full width without square-cropping, then crop cleanly with Pillow.
        side = max(self.w, self.h)
        svg_str = (
            f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{side}" height="{side}" '
            f'viewBox="0 0 {side} {side}">\n'
            f'<defs>{"".join(self.defs)}</defs>\n'
            f'<rect x="0" y="0" width="{side}" height="{side}" fill="{self.bg}"/>\n'
            + "\n".join(self.els)
            + "\n</svg>\n"
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            svg_file = os.path.join(tmpdir, "chart.svg")
            with open(svg_file, "w", encoding="utf-8") as f:
                f.write(svg_str)
            subprocess.run(
                ["qlmanage", "-t", "-s", str(scale_size), "-o", tmpdir, svg_file],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            rendered = os.path.join(tmpdir, "chart.svg.png")
            img = Image.open(rendered).convert("RGBA")
            bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
            bg.alpha_composite(img)
            rgb = bg.convert("RGB")
            crop_w = int(round(rgb.width * (self.w / side)))
            crop_h = int(round(rgb.height * (self.h / side)))
            rgb = rgb.crop((0, 0, crop_w, crop_h))
            os.makedirs(os.path.dirname(png_path), exist_ok=True)
            rgb.save(png_path, "PNG", optimize=True)


# =============================================================================
# 图 1：振荡电路精解原理图 + 四大信号通路 + 原图两处勘误对照
# =============================================================================
def gen_fig1_anatomy(out_path: str) -> None:
    c = SVGCanvas(1440, 820)
    c.header_bar(
        "图 1：2SC2655 + EE16 自激反激振荡电路精解（四大通路与原图两处审图勘误）",
        "拓扑本质：单管变压器耦合自激反激阻塞振荡器（Self-Oscillating Flyback Blocking Oscillator） | 3.7V → ~1.82kVpp @ ~28kHz",
    )

    # 左侧主图框（正确可自激拓扑）
    c.rect(24, 88, 920, 706, fill="#fcfdff", stroke="#3b82f6", sw=1.6, rx=8)
    c.rect(24, 88, 920, 34, fill="#eff6ff", stroke="#3b82f6", sw=1.2, rx=8)
    c.text(42, 110, "A. 经非线性仿真验证的正确可自激拓扑（标注四大关键通路与相位关系）", size=14, fill="#1e3a8a", weight="bold")

    # 电源母线 V_OSC (+3.7V)
    c.polyline([(64, 175), (550, 175)], stroke="#dc2626", sw=2.6)
    c.circle(64, 175, 4.5, fill="#dc2626")
    c.text(64, 162, "V_OSC (+3.7V，经 SW2 供入)", size=12, fill="#b91c1c", weight="bold")

    # 退耦电容 C4 / C5
    c.circle(125, 175, 3.5, fill="#dc2626")
    c.cap_v(125, 175, 285, "C4", "100μF/10V", side="right", polarized=True, wire_col="#1e293b")
    c.gnd(125, 285, "")
    c.circle(220, 175, 3.5, fill="#dc2626")
    c.cap_v(220, 175, 285, "C5", "100nF X7R", side="right", wire_col="#1e293b")
    c.gnd(220, 285, "GND")

    # 标注：退耦水库框
    c.rect(92, 326, 200, 62, fill="#fef2f2", stroke="#f87171", sw=1.2, dash="4,3", rx=5)
    c.text(102, 346, "高频退耦水库 (C4 // C5)", size=11, fill="#991b1b", weight="bold")
    c.text(102, 364, "• 供应 1.66~1.91A 脉冲电流", size=10, fill="#334155")
    c.text(102, 380, "• 将 Pin1 锚定为稳定交流地", size=10, fill="#334155")

    # 启动偏置电阻 R11 (1.5kΩ)
    c.circle(328, 175, 3.5, fill="#dc2626")
    c.resistor_v(328, 175, 345, "R11", "1.5kΩ", side="left", wire_col="#15803d")
    c.polyline([(328, 345), (328, 520), (420, 520)], stroke="#15803d", sw=2.2)

    # 反向钳位二极管 D6 (1N4148)
    c.circle(365, 520, 3.5, fill="#7c3aed")
    c.diode_v(365, 520, 635, "D6", "1N4148", direction="up", side="left", wire_col="#7c3aed")
    c.gnd(365, 635, "")

    # Q1 2SC2655 NPN 三极管
    qx, qy = 452, 520
    c.npn(qx, qy, r=25)
    c.polyline([(420, 520), (qx - 9, qy)], stroke="#1e293b", sw=2.2)
    c.circle(420, 520, 3.5, fill="#1e293b")
    c.text(405, 508, "B", size=11, fill="#0f172a", weight="bold")
    c.text(472, 495, "C", size=11, fill="#0f172a", weight="bold")
    c.text(472, 554, "E", size=11, fill="#0f172a", weight="bold")
    # Collector wire up to T1 Pin 2
    c.polyline([(qx + 11, qy - 17), (qx + 11, 315), (550, 315)], stroke="#dc2626", sw=2.4)
    # Emitter wire to GND
    c.polyline([(qx + 11, qy + 17), (qx + 11, 635)], stroke="#1e293b", sw=2.2)
    c.gnd(qx + 11, 635, "GND")

    c.text(485, 514, "Q1: 2SC2655Y", size=12, fill="#b91c1c", weight="bold")
    c.text(485, 530, "50V / 2A / hFE 120~240", size=10.5, fill="#334155")

    # 串联交流耦合反馈支路：Pin 3 (FB_HOT ●) -> R12 (22~33Ω) -> C6 (220~470nF) -> Q1_B
    c.polyline([(550, 425), (550, 412), (498, 412)], stroke="#1d4ed8", sw=2.2)
    # Draw R12 and C6 in series horizontally on y=412 from x=498 down to x=420 -> down to Q1_B
    # Better: from Pin 3 (550, 425) left to (420, 425) with R12 and C6 in series!
    # Wait: let's clear overlap with Collector line (x=463)! Collector line goes up at x=463!
    # So put Feedback branch BELOW Q1 or route cleanly via y=590!
    # Actually let's check coordinates: Collector is at x=463 (from y=503 up to y=315).
    # If Feedback coil Nf is at x=550, y=425..535, and we route from Pin3 (550, 425) -> DOWN or RIGHT? No, route Pin3 (550, 425) -> (518, 425) -> (518, 600) -> left through R12 & C6 -> (420, 600) -> up to (420, 520)! Zero wire crossings!
    # Let's undo the tiny stub above by removing it — wait I haven't run it yet, let's edit right here in script!
    c.els.pop()  # remove that stub

    # Feedback wire: Pin 3 (550, 425) -> (522, 425) -> (522, 600) -> R12 -> C6 -> (420, 600) -> (420, 520)
    # Wait: Q1_E goes down at x=463 to y=635, so it would cross y=600 at x=463 (small clean jump or move Q1_E!).
    # Even cleaner: place Q1 at (425, 455)! Then Collector goes up at x=436 to y=315, Emitter goes down at x=436 to y=535 (GND),
    # and Feedback wire goes smoothly across y=595 BELOW Q1_E GND with ZERO crossings!
    # Let's place everything cleanly on a clean grid!

    # Reset canvas and draw with completely clean zero-crossing layout!
    c = SVGCanvas(1440, 820)
    c.header_bar(
        "图 1：2SC2655 + EE16 自激反激振荡电路精解（四大通路与原图两处审图勘误）",
        "拓扑本质：单管变压器耦合自激反激阻塞振荡器（Self-Oscillating Flyback Blocking Oscillator） | 3.7V → ~1.82kVpp @ ~28kHz",
    )

    # 左侧主图框
    c.rect(24, 88, 920, 706, fill="#fcfdff", stroke="#3b82f6", sw=1.6, rx=8)
    c.rect(24, 88, 920, 34, fill="#eff6ff", stroke="#3b82f6", sw=1.2, rx=8)
    c.text(42, 110, "A. 经非线性仿真验证的正确可自激拓扑（标注四大关键通路与 360° 正反馈相位）", size=14, fill="#1e3a8a", weight="bold")

    # 1. V_OSC (+3.7V) 母线
    c.polyline([(60, 175), (610, 175)], stroke="#dc2626", sw=2.6)
    c.circle(60, 175, 4.5, fill="#dc2626")
    c.text(60, 162, "V_OSC (+3.7V 经 SW2)", size=12, fill="#b91c1c", weight="bold")

    # C4 / C5 退耦
    c.circle(115, 175, 3.5, fill="#dc2626")
    c.cap_v(115, 175, 290, "C4", "100μF/10V", side="right", polarized=True)
    c.gnd(115, 290, "")
    c.circle(215, 175, 3.5, fill="#dc2626")
    c.cap_v(215, 175, 290, "C5", "100nF X7R", side="right")
    c.gnd(215, 290, "GND")

    c.rect(62, 338, 222, 64, fill="#fef2f2", stroke="#f87171", sw=1.2, dash="4,3", rx=5)
    c.text(72, 358, "电源高频退耦水库 (C4 // C5)", size=11, fill="#991b1b", weight="bold")
    c.text(72, 376, "• 就近提供 1.66~1.91A 脉冲电流", size=10, fill="#334155")
    c.text(72, 392, "• 将 Pin1 锚定为低阻交流地", size=10, fill="#334155")

    # 2. 启动偏置电阻 R11 (通路 ① 绿色)
    c.circle(335, 175, 3.5, fill="#dc2626")
    c.resistor_v(335, 175, 355, "R11", "1.5kΩ", side="left", wire_col="#15803d")
    c.polyline([(335, 355), (335, 465), (415, 465)], stroke="#15803d", sw=2.3)
    # 绿色电流箭头标注 ①
    c.line(348, 215, 348, 265, "#15803d", 2.0, marker_end="arr-green")
    c.text(356, 244, "① 直流启动偏置", size=11, fill="#15803d", weight="bold")
    c.text(356, 260, "I_B0 ≈ 2.0 mA", size=10.5, fill="#15803d")

    # 3. D6 反向钳位保护 (通路 ④ 紫色)
    c.circle(355, 465, 3.5, fill="#7c3aed")
    c.diode_v(355, 465, 575, "D6", "1N4148", direction="up", side="left", wire_col="#7c3aed")
    c.gnd(355, 575, "")
    c.text(286, 534, "④ 反激负压钳位(-0.7V)", size=10.5, fill="#6d28d9", anchor="end", weight="bold")
    c.text(286, 550, "兼作 C6 负向复位通路", size=10, fill="#6d28d9", anchor="end")

    # 4. Q1 2SC2655 NPN (中心 x=450, y=465)
    qx, qy = 450, 465
    c.npn(qx, qy, r=25)
    c.polyline([(415, 465), (qx - 9, qy)], stroke="#1e293b", sw=2.3)
    c.circle(415, 465, 3.5, fill="#1e293b")
    c.text(422, 456, "B", size=11, fill="#0f172a", weight="bold")
    c.text(470, 444, "C", size=11, fill="#0f172a", weight="bold")
    c.text(470, 496, "E", size=11, fill="#0f172a", weight="bold")

    # Collector -> T1 Pin 2 (通路 ③ 红色功率回路)
    c.polyline([(qx + 11, qy - 17), (qx + 11, 315), (610, 315)], stroke="#dc2626", sw=2.6)
    c.line(482, 304, 545, 304, "#dc2626", 2.0, marker_start="arr-red")
    c.text(472, 294, "③ 主功率储能/反激回路", size=10.8, fill="#b91c1c", weight="bold")
    c.text(468, 336, "V_C: 0.35V↔24.3V(峰31V)", size=9.6, fill="#b91c1c")
    c.text(468, 352, "I_p: 0→1.66A (4.2V:1.91A)", size=9.6, fill="#b91c1c")

    # Emitter -> GND
    c.polyline([(qx + 11, qy + 17), (qx + 11, 535)], stroke="#1e293b", sw=2.3)
    c.gnd(qx + 11, 535, "GND")

    # Q1 标注框
    c.rect(486, 442, 108, 66, fill="#fefce8", stroke="#ca8a04", sw=1.2, rx=4)
    c.text(494, 459, "Q1: 2SC2655Y", size=11, fill="#991b1b", weight="bold")
    c.text(494, 475, "50V / 2A / 0.35V", size=9.8, fill="#334155")
    c.text(494, 491, "共射反相 (180°)", size=9.8, fill="#1d4ed8", weight="bold")

    # 5. 反馈支路（通路 ② 蓝色，零交叉走下方 y=650！）
    # 从 T1 Nf Pin 3 (610, 465? Let's put Nf from y=475 to y=575, Pin 3 TOP = FB_HOT ●, Pin 4 BOTTOM = GND)
    # Wait: route Pin 3 (610, 475) -> left to (598, 475) -> down to (598, 650) -> C6 -> R12 -> (415, 650) -> up to (415, 465)!
    c.polyline([(610, 475), (595, 475), (595, 650), (572, 650)], stroke="#1d4ed8", sw=2.3)
    c.resistor_h(505, 650, 572, "R12", "22~33Ω", wire_col="#1d4ed8")
    c.cap_h(432, 650, 505, "C6", "220~470nF", wire_col="#1d4ed8")
    c.polyline([(432, 650), (415, 650), (415, 465)], stroke="#1d4ed8", sw=2.3)
    # 蓝色正反馈箭头标注 ②
    c.line(555, 688, 455, 688, "#1d4ed8", 2.2, marker_end="arr-blue")
    c.text(505, 706, "② 交流正反馈闭环（R12 串联 C6，隔直+限流+定时）", size=11, fill="#1d4ed8", anchor="middle", weight="bold")
    c.text(505, 722, "导通期 V_fb ≈ +1.44V 推饱和；反激期 V_fb ≈ -8.8V 加速关断", size=10, fill="#1e40af", anchor="middle")

    # 6. T1 EE16 变压器（3 绕组耦合，横跨隔离线）
    c.rect(598, 145, 336, 480, fill="#fffbeb", stroke="#d97706", sw=1.4, dash="5,3", rx=6)
    c.text(766, 165, "T1: EE16 高频隔离变压器 (PC40, 气隙 0.13mm)", size=12, fill="#92400e", anchor="middle", weight="bold")

    # 初级绕组 Np (x=610, y=185..315, Pin 1 = ●, Pin 2 = ○)
    c.line(610, 175, 610, 190, "#dc2626", 2.4)
    c.coil_v(610, 190, 310, loops=5, bulges_right=True, color="#1e293b", sw=2.4)
    c.line(610, 310, 610, 315, "#dc2626", 2.4)
    c.circle(600, 194, 4.5, fill="#dc2626")  # 同名端 ●
    c.text(628, 200, "Pin1 ● (V_OSC)", size=10, fill="#b91c1c", weight="bold")
    c.text(628, 240, "电感 1: L_p", size=11.5, fill="#0f172a", weight="bold")
    c.text(628, 256, "N_p = 14 匝", size=10.5, fill="#334155")
    c.text(628, 272, "L_p = 36 μH", size=10.5, fill="#334155")
    c.text(628, 288, "Ø0.35 mm", size=10, fill="#64748b")
    c.text(628, 312, "Pin2 ○ (Q1_C)", size=10, fill="#334155")

    # 互感 M 双向弧线标注
    c.path("M 668,325 Q 690,390 668,455", stroke="#0f766e", sw=1.8, dash="3,2", marker_end="arr-teal")
    c.text(688, 388, "紧耦合互感 M", size=10.5, fill="#0f766e", weight="bold")
    c.text(688, 404, "k ≈ 0.985", size=10, fill="#0f766e")
    c.text(688, 420, "M ≈ 15.2 μH", size=10, fill="#0f766e")
    c.text(688, 436, "(反相 180°)", size=10, fill="#1d4ed8", weight="bold")

    # 反馈绕组 Nf (x=610, y=475..565, Pin 3 = ● FB_HOT, Pin 4 = ○ GND)
    c.coil_v(610, 475, 565, loops=3, bulges_right=True, color="#1d4ed8", sw=2.4)
    c.circle(600, 480, 4.5, fill="#dc2626")  # 正确同名端 ● 在 Pin3！
    c.line(610, 565, 610, 585, "#1e293b", 2.2)
    c.gnd(610, 585, "GND")
    c.text(628, 484, "Pin3 ● (FB_HOT)", size=10, fill="#1d4ed8", weight="bold")
    c.text(628, 506, "电感 2: L_f", size=11.5, fill="#1e3a8a", weight="bold")
    c.text(628, 522, "N_f = 6 匝 / 6.6 μH", size=10.5, fill="#334155")
    c.text(628, 538, "Ø0.20 mm", size=10, fill="#64748b")
    c.text(628, 564, "Pin4 ○ (GND)", size=10, fill="#334155")

    # 磁芯双竖线 + 气隙
    c.line(772, 185, 772, 368, "#475569", 3.5)
    c.line(772, 384, 772, 575, "#475569", 3.5)
    c.line(782, 185, 782, 368, "#475569", 3.5)
    c.line(782, 384, 782, 575, "#475569", 3.5)
    c.text(777, 380, "0.13mm", size=9.5, fill="#dc2626", anchor="middle", weight="bold")
    c.text(777, 594, "PC40 磁芯气隙", size=10, fill="#475569", anchor="middle", weight="bold")

    # 次级绕组 Ns (x=820, y=195..475, Pin 6 = ● HV_GND, Pin 5 = ○ HV_OUT)
    c.coil_v(820, 195, 475, loops=8, bulges_right=False, color="#991b1b", sw=2.4)
    c.circle(830, 468, 4.5, fill="#dc2626")  # 反激输出正脉冲：HV_GND 为 ●，Pin5 为 ○
    c.polyline([(820, 195), (924, 195)], stroke="#991b1b", sw=2.4)
    c.polyline([(820, 475), (924, 475)], stroke="#475569", sw=2.2)
    c.text(834, 212, "Pin5 ○ → 2级CW", size=9.8, fill="#991b1b", weight="bold")
    c.text(834, 228, "+1.55kV 反激", size=9.8, fill="#dc2626", weight="bold")
    c.text(834, 315, "电感 3: L_s", size=11.2, fill="#991b1b", weight="bold")
    c.text(834, 331, "N_s = 1050 匝", size=10.2, fill="#334155")
    c.text(834, 347, "L_s = 202.5 mH", size=10.2, fill="#334155")
    c.text(834, 363, "匝比 n = 75", size=10.2, fill="#b91c1c", weight="bold")
    c.text(834, 379, "隔离 ≥ 4kV AC", size=10, fill="#0f766e", weight="bold")
    c.text(838, 468, "Pin6 ● HV_GND", size=9.8, fill="#475569", weight="bold")

    # 底部正反馈相移总结条
    c.rect(42, 738, 884, 42, fill="#ecfdf5", stroke="#10b981", sw=1.3, rx=5)
    c.text(484, 756, "起振正反馈闭合逻辑：V_B ↑  ──(Q1 共射 180°)──▶  V_C ↓  ──(Np●→Nf● 互感 180°)──▶  V_fb ↑  ──(C6+R12)──▶  V_B ↑↑", size=11.5, fill="#065f46", anchor="middle", weight="bold")
    c.text(484, 773, "总相移 φ_total = 180° + 180° = 360° (0°)，起振环路增益 T = |A_v · F| ≈ 8~35 >> 1，通电微秒级内必然雪崩自激！", size=10.5, fill="#047857", anchor="middle")

    # =========================================================================
    # 右侧：原仓库原理图/网表两处审图勘误对照（工程价值极高！）
    # =========================================================================
    c.rect(964, 88, 452, 706, fill="#fffaf9", stroke="#ef4444", sw=1.6, rx=8)
    c.rect(964, 88, 452, 34, fill="#fef2f2", stroke="#ef4444", sw=1.2, rx=8)
    c.text(980, 110, "B. 深度审图发现：原原理图/SPICE 网表两处致命坑", size=13.5, fill="#991b1b", weight="bold")

    # 勘误 1
    c.rect(982, 138, 416, 290, fill="#ffffff", stroke="#fca5a5", sw=1.3, rx=6)
    c.rect(982, 138, 416, 28, fill="#fee2e2", rx=6)
    c.text(994, 157, "勘误 1：R12 与 C6 并联导致直流偏置被拉死", size=12, fill="#b91c1c", weight="bold")

    # 迷你示意：错误 vs 正确
    c.text(994, 184, "原图接法（无法自启）：", size=11, fill="#dc2626", weight="bold")
    c.text(994, 202, "V_OSC → R11(1.5kΩ) → Q1_B → [R12(22Ω) // C6] → L_f(0.18Ω) → GND", size=10, fill="#334155")
    c.rect(994, 212, 392, 46, fill="#fef2f2", stroke="#f87171", sw=1.0, rx=4)
    c.text(1004, 230, "直流分压计算：V_B,DC = 3.7V × 22.18 / (1500 + 22.18) = 53.9 mV !", size=10.5, fill="#b91c1c", weight="bold")
    c.text(1004, 248, "远低于 2SC2655 开启门限 0.65V → ODE 实测 f = 0 kHz，完全死机", size=10, fill="#7f1d1d")

    c.text(994, 278, "两种工程修正方案：", size=11, fill="#15803d", weight="bold")
    c.rect(994, 286, 392, 62, fill="#f0fdf4", stroke="#86efac", sw=1.0, rx=4)
    c.text(1004, 304, "方案 1（左图推荐·AC耦合型）：R12(22~33Ω) 与 C6(220~470nF) 串联", size=10.5, fill="#166534", weight="bold")
    c.text(1004, 321, "• C6 隔断直流，R11 满额注入 I_B0 = 2.0mA 确保瞬间起振；", size=10, fill="#334155")
    c.text(1004, 338, "• C6 同时充当导通电荷定时电容与反激负压阻塞电容。", size=10, fill="#334155")

    c.rect(994, 356, 392, 62, fill="#f0f9ff", stroke="#7dd3fc", sw=1.0, rx=4)
    c.text(1004, 374, "方案 2（冷端偏置型）：R11 接 L_f Pin4，Pin4 再经 C_b(0.1~0.47μF) 接地", size=10.5, fill="#075985", weight="bold")
    c.text(1004, 391, "• 直流经 R11→L_f→R12 进入基极（无分压短路），起振电流 2.0mA；", size=10, fill="#334155")
    c.text(1004, 408, "• 此时 Pin3 与 Q1_B 间可保留 R12(22Ω) // C6(4.7nF) 作为纯加速网络。", size=10, fill="#334155")

    # 勘误 2
    c.rect(982, 444, 416, 206, fill="#ffffff", stroke="#fca5a5", sw=1.3, rx=6)
    c.rect(982, 444, 416, 28, fill="#fee2e2", rx=6)
    c.text(994, 463, "勘误 2：反馈绕组 Nf 同名端画反成负反馈", size=12, fill="#b91c1c", weight="bold")

    c.text(994, 490, "原因拆解（最容易绕晕的同名端陷阱）：", size=11, fill="#0f172a", weight="bold")
    c.text(994, 509, "1. Q1 导通时 V_C 下降 → V(Pin1) - V(Pin2) = +3.35V > 0", size=10.5, fill="#334155")
    c.text(994, 527, "2. 因 Pin1 为同名端 ●，此时所有绕组的 ● 端相对 ○ 端均为正(+)", size=10.5, fill="#334155")
    c.text(994, 545, "3. 原图把 Nf 的 ● 画在接地端 Pin4，导致 V(Pin3) = -1.44V < 0！", size=10.5, fill="#b91c1c", weight="bold")
    c.text(994, 563, "   → 把 Q1 基极往下拉，变成了负反馈（无法起振）！", size=10.5, fill="#b91c1c")
    c.rect(994, 574, 392, 64, fill="#f0fdf4", stroke="#4ade80", sw=1.0, rx=4)
    c.text(1004, 593, "正确规律：Pin1 (V_OSC) 与 Pin3 (FB_HOT) 必须同为 ● 端！", size=10.8, fill="#15803d", weight="bold")
    c.text(1004, 611, "（初级信号端在 Pin2 ○、反馈信号端在 Pin3 ●，已自带一次 180° 反相）", size=9.8, fill="#334155")
    c.text(1004, 628, "实做口诀：焊完通电若不起振或直通发热，直接对调 Pin3 与 Pin4！", size=9.8, fill="#047857", weight="bold")

    # 底部验证结论框
    c.rect(982, 664, 416, 114, fill="#eff6ff", stroke="#3b82f6", sw=1.3, rx=6)
    c.text(994, 686, "非线性 ODE 仿真对照结果（3.7V, EE16 36μH / 6.6μH）：", size=11.2, fill="#1e3a8a", weight="bold")
    c.text(994, 707, "• 原图接法 (R12//C6 + 反相同名端)：V_B = 0.054V, I_p = 0A, 停振", size=10.2, fill="#dc2626", weight="bold")
    c.text(994, 726, "• 修正方案 1 (R12=22Ω 串 C6=470nF, 同名端修正)：", size=10.2, fill="#15803d", weight="bold")
    c.text(994, 744, "  自启成功！I_p,pk = 1.67A, V_CE,pk = 27.2V, D = 0.54", size=10.2, fill="#15803d")
    c.text(994, 764, "• 4.2V 满电校验：I_p,pk = 1.88A < 2.0A，B_max = 0.252T < 0.30T", size=10.2, fill="#1e40af")

    c.save_png(out_path, scale_size=2000)


# =============================================================================
# 图 2：完整振荡周期四阶段微观波形图（5 路同步波形）
# =============================================================================
def gen_fig2_waveforms(out_path: str) -> None:
    c = SVGCanvas(1440, 960)
    c.header_bar(
        "图 2：自激反激振荡器单周期四阶段微观物理波形（f ≈ 28 kHz，T = 35.7 μs，V_bat = 3.7 V）",
        "同步展示初级电流 I_p、集电极电压 V_CE、反馈/基极电压 V_fb & V_BE、基极电流 I_B 与磁芯磁通密度 B(t) 的耦合演变",
    )

    # 精确分段物理模型（2 个完整周期 0 ~ 71.4 μs，对应 28 kHz 设计点）
    T = 35.714  # μs
    t_s1 = 0.9   # 阶段 I: 雪崩导通
    t_on = 17.86 # 阶段 II 结束: 线性储能结束 (D=0.50)
    t_s3 = 18.6  # 阶段 III 结束: 退出饱和雪崩关断
    t_fly = 29.8 # 阶段 IV-a 结束: 次级反激释能退磁完毕
    # t_fly..T: 阶段 IV-b 死区阻尼振铃与偏置复位

    t = np.linspace(0, 2.0 * T, 2400)
    ph = np.mod(t, T)

    ip = np.zeros_like(t)
    vce = np.zeros_like(t)
    vfb = np.zeros_like(t)
    vbe = np.zeros_like(t)
    ib = np.zeros_like(t)
    b_t = np.zeros_like(t)

    for i, p in enumerate(ph):
        if p < t_s1:
            u = p / t_s1
            ip[i] = 0.08 * u
            vce[i] = 3.7 - (3.7 - 0.35) * (1 - np.exp(-5 * u))
            vfb[i] = 1.44 * (1 - np.exp(-5 * u))
            vbe[i] = 0.65 + 0.17 * u
            ib[i] = 48.0 * np.sin(0.5 * np.pi * u)  # mA
        elif p < t_on:
            u = (p - t_s1) / (t_on - t_s1)
            ip[i] = 0.08 + (1.66 - 0.08) * u
            vce[i] = 0.30 + 0.12 * (u ** 3)  # 临近退出饱和时微微上翘
            vfb[i] = 1.44 - 0.05 * (u ** 3)
            vbe[i] = 0.82 - 0.05 * u
            ib[i] = 48.0 * np.exp(-1.1 * u) + 6.0  # 从 54mA 衰减至 ~22mA
        elif p < t_s3:
            u = (p - t_on) / (t_s3 - t_on)
            ip[i] = 1.66 * (1 - u ** 1.6)
            vce[i] = 0.42 + 30.5 * (u ** 1.3)
            vfb[i] = 1.39 - 11.2 * u
            vbe[i] = 0.77 - 1.52 * u
            ib[i] = 22.0 - 92.0 * np.sin(np.pi * u)  # 强负向抽取基区存储电荷 (-70mA)
            # 磁通连续守恒：初级电流截断瞬间，磁通平滑维持在峰值 0.222 T 并交由次级接管
            b_t[i] = 0.222 * (1.0 - 0.02 * u)
            continue
        elif p < t_fly:
            dt = p - t_s3
            dur = t_fly - t_s3
            u = dt / dur
            ip[i] = 0.0
            ring = 6.2 * np.exp(-dt / 1.1) * np.cos(2 * np.pi * 0.95 * dt)
            vce[i] = 3.7 + 20.6 * (1.0 - 0.06 * u) + ring
            vfb[i] = -8.83 * (1.0 - 0.06 * u) - 2.2 * np.exp(-dt / 1.1) * np.cos(2 * np.pi * 0.95 * dt)
            vbe[i] = -0.72 + 0.05 * u
            ib[i] = -6.0 * np.exp(-dt / 1.8)
            # 磁通随次级电流线性释放至 0
            b_t[i] = 0.222 * (1.0 - u)
            continue
        else:
            dt = p - t_fly
            dur = T - t_fly
            u = dt / dur
            ip[i] = 0.0
            damp = np.exp(-dt / 2.2) * np.cos(2 * np.pi * 0.34 * dt)
            vce[i] = 3.7 + 4.8 * damp
            vfb[i] = -2.0 * damp
            # C6 经 R11 缓慢回充，把 V_BE 从 -0.67V 抬回 +0.65V 触发下一周期！
            vbe[i] = -0.67 + 1.32 * (u ** 0.85) + 0.12 * damp
            ib[i] = 1.8 * u
            b_t[i] = 0.0
            continue
        # 磁通密度 B = Lp * Ip / (Np * Ae)
        b_t[i] = (36e-6 * ip[i]) / (14 * 19.2e-6)

    # 绘图区坐标参数
    left, right = 112, 1210
    pw = right - left
    t_max = 2.0 * T

    def tx(val_t):
        return left + (val_t / t_max) * pw

    # 顶部图例条（四阶段色带说明）
    phase_defs = [
        (0.0, t_s1, "#dcfce7", "#15803d", "I 起振导通"),
        (t_s1, t_on, "#dbeafe", "#1d4ed8", "II 饱和线性储能 (t_on ≈ 17.9μs)"),
        (t_on, t_s3, "#fee2e2", "#b91c1c", "III 雪崩关断"),
        (t_s3, t_fly, "#fef3c7", "#b45309", "IV-a 反激释能退磁 (t_fly ≈ 11.2μs)"),
        (t_fly, T, "#f3e8ff", "#7e22ce", "IV-b 死区复位"),
    ]

    # 顶部阶段图例卡片
    lx = 112
    for _, _, bg, fg, label in phase_defs:
        bw = 185 if "储能" in label or "释能" in label else 115
        c.rect(lx, 84, bw, 26, fill=bg, stroke=fg, sw=1.0, rx=4)
        c.text(lx + bw / 2, 101, label, size=10.5, fill=fg, anchor="middle", weight="bold")
        lx += bw + 10

    panels = [
        ("① 初级电流 I_p (A)", 122, 138, 0.0, 2.35, [0.0, 0.5, 1.0, 1.5, 2.0]),
        ("② 集电极电压 V_CE (V)", 276, 138, -2.0, 56.0, [0, 10, 20, 30, 40, 50]),
        ("③ 反馈/基极电压 (V)", 430, 148, -11.5, 4.8, [-10, -5, 0, 2]),
        ("④ 基极电流 I_B (mA)", 594, 132, -82.0, 82.0, [-60, -30, 0, 30, 60]),
        ("⑤ 磁芯磁通密度 B (T)", 742, 138, 0.0, 0.44, [0.0, 0.1, 0.2, 0.3, 0.4]),
    ]

    def ty(val, y0, ph_h, ymin, ymax):
        return y0 + ph_h - (val - ymin) / (ymax - ymin) * ph_h

    for idx, (title, y0, ph_h, ymin, ymax, yticks) in enumerate(panels):
        # 背景阶段色带（画两个周期）
        for cyc in (0, 1):
            base = cyc * T
            for a, b, bg, _, _ in phase_defs:
                c.rect(tx(base + a), y0, tx(base + b) - tx(base + a), ph_h, fill=bg, opacity=0.45)

        # 边框
        c.rect(left, y0, pw, ph_h, fill="none", stroke="#64748b", sw=1.3)

        # 水平网格与 Y 刻度
        for yv in yticks:
            yy = ty(yv, y0, ph_h, ymin, ymax)
            c.line(left, yy, right, yy, "#cbd5e1", 0.9, dash="3,3")
            lbl = f"{yv:.1f}" if abs(ymax) < 5 else f"{int(yv)}"
            c.text(left - 8, yy + 4, lbl, size=10, fill="#475569", anchor="end")

        # 垂直网格（每 10 μs）
        for tv in range(0, 75, 10):
            xx = tx(tv)
            if xx <= right:
                c.line(xx, y0, xx, y0 + ph_h, "#cbd5e1", 0.9, dash="3,3")
                if idx == len(panels) - 1:
                    c.text(xx, y0 + ph_h + 18, f"{tv} μs", size=10.5, fill="#334155", anchor="middle")

        # Y 轴标题（左侧内部小标签）
        c.rect(left + 6, y0 + 5, 165, 20, fill="#ffffff", stroke="#cbd5e1", sw=0.8, rx=3, opacity=0.92)
        c.text(left + 12, y0 + 19, title, size=11, fill="#0f172a", weight="bold")

        # 绘制各面板曲线与红线
        if idx == 0:
            pts = [(tx(t[k]), ty(ip[k], y0, ph_h, ymin, ymax)) for k in range(0, len(t), 2)]
            # 填充面积
            y_zero = ty(0.0, y0, ph_h, ymin, ymax)
            c.polygon([(tx(0), y_zero)] + pts + [(tx(t[-1]), y_zero)], fill="#3b82f6", opacity=0.16)
            c.polyline(pts, stroke="#1d4ed8", sw=2.3)
            # 2A 额定红线
            y2a = ty(2.0, y0, ph_h, ymin, ymax)
            c.line(left, y2a, right, y2a, "#dc2626", 1.4, dash="6,4")
            c.text(right - 8, y2a - 5, "2SC2655 额定 I_C = 2.0 A", size=10, fill="#dc2626", anchor="end", weight="bold")
            # 峰值点
            c.circle(tx(t_on), ty(1.66, y0, ph_h, ymin, ymax), 4, fill="#1d4ed8")
            c.text(tx(t_on) + 6, ty(1.66, y0, ph_h, ymin, ymax) - 4, "I_pk = 1.66A (4.2V下 1.91A)", size=10, fill="#1e3a8a", weight="bold")

        elif idx == 1:
            pts = [(tx(t[k]), ty(vce[k], y0, ph_h, ymin, ymax)) for k in range(0, len(t), 2)]
            c.polyline(pts, stroke="#ea580c", sw=2.3)
            y50 = ty(50.0, y0, ph_h, ymin, ymax)
            c.line(left, y50, right, y50, "#dc2626", 1.4, dash="6,4")
            c.text(right - 8, y50 + 14, "2SC2655 额定 V_CEO = 50 V (裕量充足)", size=10, fill="#dc2626", anchor="end", weight="bold")
            y_s8050 = ty(25.0, y0, ph_h, ymin, ymax)
            c.line(left, y_s8050, right, y_s8050, "#9333ea", 1.2, dash="3,3")
            c.text(right - 8, y_s8050 - 5, "廉价 S8050 耐压红线 (25 V → 必击穿!)", size=9.8, fill="#7e22ce", anchor="end", weight="bold")
            c.text(tx(t_s3 + 1.2), ty(31.5, y0, ph_h, ymin, ymax) - 4, "漏感尖峰 ~31V", size=10, fill="#c2410c", weight="bold")
            c.text(tx(t_s3 + 6.0), ty(23.5, y0, ph_h, ymin, ymax) + 15, "反射平台 ~24.3V", size=10, fill="#9a3412", weight="bold")

        elif idx == 2:
            y0v = ty(0.0, y0, ph_h, ymin, ymax)
            c.line(left, y0v, right, y0v, "#64748b", 1.0)
            pts_fb = [(tx(t[k]), ty(vfb[k], y0, ph_h, ymin, ymax)) for k in range(0, len(t), 2)]
            pts_be = [(tx(t[k]), ty(vbe[k], y0, ph_h, ymin, ymax)) for k in range(0, len(t), 2)]
            c.polyline(pts_fb, stroke="#0284c7", sw=2.1, dash="5,2")
            c.polyline(pts_be, stroke="#15803d", sw=2.4)
            c.text(tx(8.5), ty(1.44, y0, ph_h, ymin, ymax) - 6, "V_fb ≈ +1.44V (虚线)", size=10, fill="#0369a1", weight="bold")
            c.text(tx(24.0), ty(-8.8, y0, ph_h, ymin, ymax) - 6, "反激期 V_fb ≈ -8.8V", size=10, fill="#0369a1", weight="bold")
            c.text(tx(24.0), ty(-0.7, y0, ph_h, ymin, ymax) - 8, "V_BE 被 D6 钳位在 -0.7V (实线)", size=10, fill="#15803d", weight="bold")

        elif idx == 3:
            y0i = ty(0.0, y0, ph_h, ymin, ymax)
            c.line(left, y0i, right, y0i, "#64748b", 1.0)
            pts_ib = [(tx(t[k]), ty(ib[k], y0, ph_h, ymin, ymax)) for k in range(0, len(t), 2)]
            c.polyline(pts_ib, stroke="#7c3aed", sw=2.3)
            c.text(tx(11.5), ty(52.0, y0, ph_h, ymin, ymax), "过驱动饱和 (~50→22mA)", size=10, fill="#6d28d9", weight="bold")
            c.text(tx(t_s3 + 1.4), ty(-68.0, y0, ph_h, ymin, ymax) + 5, "反向强抽取基区存储电荷 (加速关断!)", size=10, fill="#b91c1c", weight="bold")

        elif idx == 4:
            pts_b = [(tx(t[k]), ty(b_t[k], y0, ph_h, ymin, ymax)) for k in range(0, len(t), 2)]
            y0b = ty(0.0, y0, ph_h, ymin, ymax)
            c.polygon([(tx(0), y0b)] + pts_b + [(tx(t[-1]), y0b)], fill="#10b981", opacity=0.18)
            c.polyline(pts_b, stroke="#059669", sw=2.3)
            y_sat = ty(0.39, y0, ph_h, ymin, ymax)
            y_lim = ty(0.30, y0, ph_h, ymin, ymax)
            c.line(left, y_sat, right, y_sat, "#dc2626", 1.5, dash="6,3")
            c.line(left, y_lim, right, y_lim, "#d97706", 1.3, dash="4,3")
            c.text(right - 8, y_sat + 13, "PC40 @100°C 饱和红线 B_sat = 0.39 T", size=10, fill="#dc2626", anchor="end", weight="bold")
            c.text(right - 8, y_lim + 13, "工程设计上限 B_max ≤ 0.30 T", size=10, fill="#b45309", anchor="end", weight="bold")
            c.text(tx(t_on) + 6, ty(0.222, y0, ph_h, ymin, ymax) - 4, "0.222 T (@3.7V) / 0.256 T (@4.2V)", size=10, fill="#047857", weight="bold")

    c.text((left + right) / 2, 922, "时间 t (μs)  —  1 个完整周期 T ≈ 35.7 μs (f ≈ 28 kHz)", size=12, fill="#0f172a", anchor="middle", weight="bold")

    # 右侧四阶段机理解读栏
    rx = 1226
    rw = 194
    cards = [
        (122, 165, "#f0fdf4", "#15803d", "阶段 I：雪崩导通",
         ["• R11 注入 I_B0≈2mA", "• Q1 进入放大区, V_C↓", "• N_f 正反馈感应 +1.44V", "• 微秒内冲入深度饱和"]),
        (298, 175, "#eff6ff", "#1d4ed8", "阶段 II：线性储能",
         ["• V_Lp = 3.35V 恒定", "• di_p/dt = 0.093 A/μs", "• 17.9μs 充至 I_pk=1.66A", "• 磁能 E = ½Lp·Ip²", "  = 49.6 μJ 存入气隙"]),
        (484, 175, "#fef2f2", "#b91c1c", "阶段 III：雪崩关断",
         ["• I_C 触及 hFE·I_B 上限", "• Q1 退饱和, V_C 抬升", "• N_f 电压瞬间翻转负压", "• 负向强抽基极电荷", "• 百纳秒级干脆截止"]),
        (670, 210, "#fffbeb", "#b45309", "阶段 IV：反激与复位",
         ["• 磁能向次级释放", "• 次级产生 +1.55kV 脉冲", "• 初级反射 V_CE ≈ 24.3V", "• D6 钳位 V_BE = -0.7V", "• 退磁完毕后进入死区", "• R11 重充 C6 触发下周期"]),
    ]
    for cy0, ch, bg, col, title, lines in cards:
        c.rect(rx, cy0, rw, ch, fill=bg, stroke=col, sw=1.3, rx=6)
        c.text(rx + 10, cy0 + 22, title, size=11.5, fill=col, weight="bold")
        for li, line_txt in enumerate(lines):
            c.text(rx + 10, cy0 + 44 + li * 22, line_txt, size=10.2, fill="#334155")

    c.save_png(out_path, scale_size=2000)


# =============================================================================
# 图 3：巴克豪森起振条件证明 + 四种“放大系数”定量分析图
# =============================================================================
def gen_fig3_barkhausen_gain(out_path: str) -> None:
    c = SVGCanvas(1440, 780)
    c.header_bar(
        "图 3：巴克豪森自激起振条件定量证明 与 四种“放大系数”演化曲线",
        "彻底厘清：小信号起振环路增益 T = A_v · F >> 1 为什么必起振，以及 h_FE / β_forced / A_v / 升压比 四者区别",
    )

    # -------------------------------------------------------------------------
    # 左半区：巴克豪森闭环反馈模型 + 定量公式卡片
    # -------------------------------------------------------------------------
    c.rect(24, 88, 680, 668, fill="#fcfdff", stroke="#3b82f6", sw=1.5, rx=8)
    c.rect(24, 88, 680, 34, fill="#eff6ff", stroke="#3b82f6", sw=1.2, rx=8)
    c.text(40, 110, "A. 巴克豪森起振准则：相位平衡 (360°) + 幅度条件 (T >> 1)", size=13.5, fill="#1e3a8a", weight="bold")

    # 闭环反馈框图
    # 节点：噪声/上电扰动 -> 求和点 -> 共射放大级 A_v -> 输出 v_c -> 变压器反馈 F -> 回到求和点
    c.circle(105, 225, 16, fill="#fef3c7", stroke="#d97706", sw=2.0)
    c.text(105, 230, "+", size=16, fill="#b45309", anchor="middle", weight="bold")
    c.line(42, 225, 86, 225, "#d97706", 2.0, marker_end="arr-orange")
    c.text(64, 200, "上电阶跃 /", size=10, fill="#b45309", anchor="middle", weight="bold")
    c.text(64, 214, "热噪声 v_n", size=10, fill="#b45309", anchor="middle", weight="bold")

    # 正向通道 A(s)
    c.line(121, 225, 195, 225, "#1d4ed8", 2.2, marker_end="arr-blue")
    c.text(158, 216, "v_be", size=11, fill="#1e3a8a", anchor="middle", weight="bold")
    c.rect(198, 178, 250, 94, fill="#eff6ff", stroke="#2563eb", sw=2.0, rx=8)
    c.text(323, 202, "正向放大级 A(jω)（Q1 共射极）", size=12, fill="#1e3a8a", anchor="middle", weight="bold")
    c.text(323, 224, "A_v = -g_m · Z_L · η_b", size=12.5, fill="#0f172a", anchor="middle", weight="bold")
    c.text(323, 244, "相移 φ_A = -180°（反相放大）", size=11, fill="#dc2626", anchor="middle", weight="bold")
    c.text(323, 262, "起振点 |A_v| ≈ 18 ~ 85", size=10.5, fill="#334155", anchor="middle")

    c.line(448, 225, 650, 225, "#dc2626", 2.2, marker_end="arr-red")
    c.text(565, 214, "v_c (集电极脉冲)", size=11, fill="#b91c1c", anchor="middle", weight="bold")
    c.circle(525, 225, 4, fill="#dc2626")

    # 反馈通道 F(s)
    c.polyline([(525, 225), (525, 350), (452, 350)], stroke="#0f766e", sw=2.2, marker_end="arr-teal")
    c.rect(198, 304, 250, 92, fill="#f0fdfa", stroke="#0d9488", sw=2.0, rx=8)
    c.text(323, 327, "变压器互感反馈网络 F(jω)", size=12, fill="#115e59", anchor="middle", weight="bold")
    c.text(323, 349, "F = -k · (N_f / N_p) = -0.422", size=12.5, fill="#0f172a", anchor="middle", weight="bold")
    c.text(323, 369, "相移 φ_F = -180°（同名端反相）", size=11, fill="#dc2626", anchor="middle", weight="bold")
    c.text(323, 387, "k ≈ 0.985, N_f = 6T, N_p = 14T", size=10.5, fill="#334155", anchor="middle")

    c.polyline([(198, 350), (105, 350), (105, 245)], stroke="#0f766e", sw=2.2, marker_end="arr-teal")
    c.text(146, 340, "v_fb", size=11, fill="#0f766e", anchor="middle", weight="bold")

    # 三个定量核算卡片
    # 卡片 1：相位条件
    c.rect(44, 418, 640, 82, fill="#f0fdf4", stroke="#22c55e", sw=1.3, rx=6)
    c.text(58, 440, "1. 相位平衡条件（满足 2nπ 正反馈）", size=12, fill="#15803d", weight="bold")
    c.text(58, 462, "φ_total = φ_A (共射极 -180°) + φ_F (变压器互感 -180°) = -360° ≡ 0°", size=11.5, fill="#0f172a", weight="bold")
    c.text(58, 484, "前提：Pin1(V_OSC) 与 Pin3(FB_HOT) 同为 ● 端，C5 将 Pin1 旁路至交流地，R12+C6 相移在工作频段可忽略。", size=10.2, fill="#334155")

    # 卡片 2：幅度条件
    c.rect(44, 514, 640, 128, fill="#eff6ff", stroke="#3b82f6", sw=1.3, rx=6)
    c.text(58, 536, "2. 起振幅度条件（实算环路增益 T = |A_v · F| >> 1）", size=12, fill="#1d4ed8", weight="bold")
    c.text(58, 558, "• 静态偏置：I_B0 = (3.7 - 0.68) / 1.5kΩ ≈ 2.0 mA  →  起振初瞬 I_C 爬升经 20~100 mA", size=10.5, fill="#334155")
    c.text(58, 578, "• 小信号跨导：g_m = I_C / V_T (26 mV) ≈ 0.77 ~ 3.85 S，输入阻抗 r_π = β / g_m ≈ 234 ~ 47 Ω", size=10.5, fill="#334155")
    c.text(58, 598, "• 取 28kHz 感抗 |Z_L| ≥ ωL_p = 6.33 Ω（高频瞬态分量 > 40 Ω），基极耦合系数 η_b = r_π/(r_π+R12) ≈ 0.7~0.9", size=10.5, fill="#334155")
    c.text(58, 622, "⇒ 环路增益 T = g_m · |Z_L| · η_b · |F| ≈ 8.8 ~ 35 >> 1  （远超起振门限 T > 1，极易自激！）", size=11.5, fill="#1e3a8a", weight="bold")

    # 卡片 3：非线性自限幅说明
    c.rect(44, 656, 640, 82, fill="#fff7ed", stroke="#f97316", sw=1.3, rx=6)
    c.text(58, 678, "3. 为什么不会无限发散？——大信号强非线性自限幅（开关态）", size=12, fill="#c2410c", weight="bold")
    c.text(58, 700, "因 T >> 1，振荡幅值不会停在正弦小信号，而是在 ~1 μs 内直接把 Q1 推入深度饱和 (g_m→0, T→0)；", size=10.5, fill="#334155")
    c.text(58, 720, "待 I_p 达到 h_FE(I_C)·I_B 天花板后退出饱和，T 瞬间恢复 > 1，反向雪崩把 Q1 甩入彻底截止，形成周期开关！", size=10.5, fill="#334155")

    # -------------------------------------------------------------------------
    # 右半区：hFE(Ic) 与 β_forced 曲线 + 四种放大系数对照表
    # -------------------------------------------------------------------------
    c.rect(724, 88, 692, 668, fill="#fcfdff", stroke="#8b5cf6", sw=1.5, rx=8)
    c.rect(724, 88, 692, 34, fill="#f5f3ff", stroke="#8b5cf6", sw=1.2, rx=8)
    c.text(740, 110, "B. “放大系数到底是多少？”——大电流 β 跌落与自动关断机制", size=13.5, fill="#5b21b6", weight="bold")

    # 绘制 hFE vs Ic 曲线图 (x: 785..1385, y: 158..408)
    gx1, gx2 = 785, 1385
    gy1, gy2 = 158, 408
    gw, gh = gx2 - gx1, gy2 - gy1
    c.rect(gx1, gy1, gw, gh, fill="#ffffff", stroke="#64748b", sw=1.3)

    # 坐标映射: Ic in [0, 2.2 A], beta in [0, 240]
    def px(ic_val):
        return gx1 + (ic_val / 2.2) * gw

    def py(b_val):
        return gy2 - (b_val / 240.0) * gh

    # 网格
    for bv in [0, 50, 100, 150, 200]:
        yy = py(bv)
        c.line(gx1, yy, gx2, yy, "#e2e8f0", 1.0, dash="3,3")
        c.text(gx1 - 8, yy + 4, str(bv), size=10.5, fill="#475569", anchor="end")
    for iv in [0.0, 0.5, 1.0, 1.5, 2.0]:
        xx = px(iv)
        c.line(xx, gy1, xx, gy2, "#e2e8f0", 1.0, dash="3,3")
        c.text(xx, gy2 + 18, f"{iv:.1f} A", size=10.5, fill="#475569", anchor="middle")

    c.text(gx1, gy1 - 10, "电流放大倍数 β", size=11, fill="#0f172a", anchor="start", weight="bold")
    c.text((gx1 + gx2) / 2, gy2 + 38, "集电极电流 I_C (A)", size=11.5, fill="#0f172a", anchor="middle", weight="bold")

    # 2SC2655Y 典型 hFE(Ic) 曲线（含 Kirk 效应 IKF=1.8A 跌落）
    ic_arr = np.linspace(0.02, 2.15, 300)
    # 2SC2655Y: 0.1~0.5A 约 180，2A 时跌至 ~72
    hfe_typ = 190.0 / (1.0 + (ic_arr / 1.45) ** 1.75) * (1.0 - 0.12 * np.exp(-ic_arr / 0.08))
    hfe_hi = np.minimum(235.0, hfe_typ * 1.24)
    hfe_lo = hfe_typ * 0.72

    # 画出 Y 档分布阴影带 (120~240)
    poly_band = (
        [(px(ic_arr[k]), py(hfe_hi[k])) for k in range(0, len(ic_arr), 3)]
        + [(px(ic_arr[k]), py(hfe_lo[k])) for k in range(len(ic_arr) - 1, -1, -3)]
    )
    c.polygon(poly_band, fill="#8b5cf6", opacity=0.14)
    c.polyline([(px(ic_arr[k]), py(hfe_typ[k])) for k in range(len(ic_arr))], stroke="#7c3aed", sw=2.6)

    # 强迫放大倍数轨线 β_forced = I_C / I_B(t)，其中 I_B 随导通从 ~45mA 衰减到 ~20mA
    ib_path = 0.046 * np.exp(-0.52 * ic_arr) + 0.002  # 0.048A -> 0.021A
    beta_forced = ic_arr / ib_path
    # 截取到与 hfe_typ 相交处（自动关断临界点！）
    diff = beta_forced - hfe_typ
    cross_idx = int(np.argmin(np.abs(diff)))
    ic_crit = ic_arr[cross_idx]
    b_crit = hfe_typ[cross_idx]

    c.polyline(
        [(px(ic_arr[k]), py(beta_forced[k])) for k in range(cross_idx + 1)],
        stroke="#dc2626", sw=2.6, marker_end="arr-red"
    )
    # 交点高亮圈（自动关断触发点！）
    c.circle(px(ic_crit), py(b_crit), 7, fill="#fef2f2", stroke="#dc2626", sw=2.5)
    c.circle(px(ic_crit), py(b_crit), 3, fill="#dc2626")
    c.line(px(ic_crit), py(b_crit), px(ic_crit), gy2, "#dc2626", 1.3, dash="4,3")

    # 曲线标注
    c.text(px(0.52), py(212), "2SC2655-Y 有效 h_FE(I_C) 区间 (120~240)", size=10.8, fill="#6d28d9", weight="bold")
    c.text(px(0.18), py(115), "深度饱和区 (β_forced << h_FE)", size=10.5, fill="#15803d", weight="bold")
    c.text(px(0.55), py(20), "导通期轨迹 β_forced = I_C / I_B", size=10.8, fill="#dc2626", weight="bold")
    c.rect(px(ic_crit) - 210, py(b_crit) - 62, 240, 46, fill="#fef2f2", stroke="#ef4444", sw=1.2, rx=4)
    c.text(px(ic_crit) - 202, py(b_crit) - 43, f"自动退饱和关断临界点！", size=10.8, fill="#b91c1c", weight="bold")
    c.text(px(ic_crit) - 202, py(b_crit) - 26, f"I_pk ≈ {ic_crit:.2f} A, 有效 β ≈ {b_crit:.0f} (I_B≈20mA)", size=10, fill="#7f1d1d")

    # 下方：四种“放大系数”汇总对照表
    ty0 = 468
    c.text(744, ty0, "本电路四种不同维度的“放大系数”定量汇总（切勿混淆）：", size=12, fill="#0f172a", weight="bold")
    rows = [
        ("放大系数类型", "物理符号", "本方案数值", "核心工程含义"),
        ("① 三极管标称直流增益", "h_FE (β_DC)", "120 ~ 240 (典180)", "小~中电流能力；大电流(1.7A)跌至 ~80"),
        ("② 饱和强迫放大倍数", "β_forced = I_C/I_B", "0 → 83 (临界关断)", "导通期远小于 h_FE 保持低 V_CE(sat)，达临界即关断"),
        ("③ 小信号起振电压增益", "A_v / 环路 T", "A_v≈20~80, T≈9~35", "起振瞬态决定项；T>>1 保证低温/低压均可靠自激"),
        ("④ 脉冲/整机电压升压比", "n / V_fly / V_out", "匝比75 / 脉冲419× / 整机946×", "靠反激 L·di/dt 效应与 2级CW 将 3.7V 升至 3500V"),
    ]
    col_x = [742, 912, 1042, 1192]
    col_w = [170, 130, 150, 206]
    row_h = 46
    for ri, row in enumerate(rows):
        ry = ty0 + 12 + ri * row_h
        bg = "#1e293b" if ri == 0 else ("#f8fafc" if ri % 2 == 1 else "#ffffff")
        fg = "#ffffff" if ri == 0 else "#0f172a"
        c.rect(742, ry, 656, row_h, fill=bg, stroke="#cbd5e1", sw=1.0)
        for ci, cell in enumerate(row):
            wt = "bold" if (ri == 0 or ci in (0, 2)) else "normal"
            col_c = fg if ri == 0 else ("#6d28d9" if ci == 2 else "#1e293b")
            # 自动简单两行折行避免溢出
            if len(cell) > 15 and ri > 0 and ci >= 2:
                mid = len(cell) // 2
                # split near space or / or ，
                split_idx = mid
                for sep in ("/", "，", " ", "；"):
                    pos = cell.find(sep, mid - 5, mid + 6)
                    if pos != -1:
                        split_idx = pos + 1
                        break
                c.text(col_x[ci] + 6, ry + 18, cell[:split_idx], size=9.8, fill=col_c, weight=wt)
                c.text(col_x[ci] + 6, ry + 35, cell[split_idx:], size=9.8, fill=col_c, weight=wt)
            else:
                c.text(col_x[ci] + 6, ry + 27, cell, size=10.2, fill=col_c, weight=wt)

    c.save_png(out_path, scale_size=2000)


# =============================================================================
# 图 4：为什么要用两个电感（耦合绕组）而不是一个电感？三方案深度对比
# =============================================================================
def gen_fig4_two_inductors(out_path: str) -> None:
    c = SVGCanvas(1440, 820)
    c.header_bar(
        "图 4：为什么振荡电路初级必须用“两个电感 (L_p + L_f)”而不是一个电感？",
        "澄清核心误区：初级两个电感并非两颗独立电感，而是同一磁芯上的紧耦合功率绕组 + 反馈绕组（加次级共三绕组）",
    )

    # 三列架构卡片
    cols = [
        (24, 450, "#fef2f2", "#dc2626", "方案 A：仅 1 个电感（单绕组 Boost）", "❌ 无法自激 + 必烧三极管 + 无隔离"),
        (494, 450, "#fffbeb", "#d97706", "方案 B：2 个绕组（焦耳小偷 / 自耦型）", "⚠️ 可自激但高低压共地 + 难做 3.5kV"),
        (964, 452, "#f0fdf4", "#15803d", "方案 C：本案 3 绕组耦合变压器 EE16", "✅ 零芯片自激 + 50V 管升 3.5kV + 4kV 隔离"),
    ]

    for x0, cw, bg, col, title, badge in cols:
        c.rect(x0, 88, cw, 706, fill="#ffffff", stroke=col, sw=1.8, rx=8)
        c.rect(x0, 88, cw, 56, fill=bg, stroke=col, sw=1.2, rx=8)
        c.text(x0 + cw / 2, 111, title, size=13.5, fill=col, anchor="middle", weight="bold")
        c.text(x0 + cw / 2, 134, badge, size=11.5, fill="#0f172a", anchor="middle", weight="bold")

    # --- 方案 A 简图 (x0=24..474) ---
    ax = 24
    c.rect(ax + 18, 160, 414, 240, fill="#fafafa", stroke="#e2e8f0", sw=1.2, rx=6)
    c.polyline([(ax + 80, 195), (ax + 240, 195)], stroke="#dc2626", sw=2.2)
    c.text(ax + 70, 190, "+3.7V", size=11, fill="#b91c1c", weight="bold")
    c.coil_v(ax + 240, 200, 285, loops=4, bulges_right=True, color="#1e293b", sw=2.4)
    c.text(ax + 262, 245, "仅 1 颗电感 L", size=11.5, fill="#0f172a", weight="bold")
    c.polyline([(ax + 240, 285), (ax + 240, 315)], stroke="#dc2626", sw=2.2)
    # 往右到高压二极管（承受 1800V！）
    c.polyline([(ax + 240, 298), (ax + 370, 298)], stroke="#dc2626", sw=2.0, marker_end="arr-red")
    c.text(ax + 315, 286, "直接反激 +1800V!", size=10.5, fill="#dc2626", anchor="middle", weight="bold")
    c.npn(ax + 229, 332, r=20)
    c.line(ax + 240, 349, ax + 240, 368, "#1e293b", 2.0)
    c.gnd(ax + 240, 368, "")
    # 基极孤立问号
    c.polyline([(ax + 115, 332), (ax + 220, 332)], stroke="#94a3b8", sw=2.0, dash="4,3")
    c.rect(ax + 45, 310, 96, 44, fill="#fee2e2", stroke="#dc2626", sw=1.4, rx=5)
    c.text(ax + 93, 329, "谁来驱动 B?", size=10.5, fill="#b91c1c", anchor="middle", weight="bold")
    c.text(ax + 93, 345, "缺反相反馈!", size=10, fill="#b91c1c", anchor="middle")
    # 烧毁标注
    c.text(ax + 318, 336, "💥 V_CE = 1800V", size=11, fill="#dc2626", weight="bold")
    c.text(ax + 318, 354, "50V 管瞬间击穿!", size=10, fill="#b91c1c")

    # 方案 A 4大死穴
    a_items = [
        ("死穴 1：无反相信号源，不能自激", "单电感只有 V_OSC(交流地) 与 V_C 两端，没有反相 180°", "绕组送回基极；通电只直通，必须外挂 555/PWM 芯片。"),
        ("死穴 2：三极管直接扛几千伏高压", "反激高压直接加在 Q1 集电极，2SC2655(50V) 必炸；", "若改用 2kV 高压管则 3.7V 根本推不动且成本飙升。"),
        ("死穴 3：无阻抗变换，驱动与功率冲突", "功率侧需 1.7A 大电流，基极只需 25mA / 1.4V 驱动，", "单绕组无法同时降压分流，效率极差。"),
        ("死穴 4：高低压共地，违背家电安规", "3.5kV 高压网面直接与锂电池及 USB 充电口共地，", "存在严重触电隐患，无法通过国标隔离测试。"),
    ]
    for i, (h, d1, d2) in enumerate(a_items):
        yy = 418 + i * 88
        c.rect(ax + 18, yy, 414, 78, fill="#fff5f5", stroke="#fecaca", sw=1.1, rx=5)
        c.text(ax + 28, yy + 21, h, size=11.2, fill="#b91c1c", weight="bold")
        c.text(ax + 28, yy + 42, d1, size=10, fill="#334155")
        c.text(ax + 28, yy + 60, d2, size=10, fill="#334155")

    # --- 方案 B 简图 (x0=494..944) ---
    bx = 494
    c.rect(bx + 18, 160, 414, 240, fill="#fafafa", stroke="#e2e8f0", sw=1.2, rx=6)
    c.polyline([(bx + 60, 190), (bx + 245, 190)], stroke="#d97706", sw=2.2)
    c.text(bx + 55, 184, "+3.7V", size=11, fill="#b45309", weight="bold")
    # 两个紧耦合绕组（焦耳小偷）
    c.coil_v(bx + 245, 195, 265, loops=4, bulges_right=True, color="#1e293b", sw=2.2)
    c.circle(bx + 235, 200, 3.8, fill="#dc2626")
    c.text(bx + 266, 232, "L_p (功率)", size=10.5, fill="#0f172a", weight="bold")
    # 磁芯竖线
    c.line(bx + 225, 195, bx + 225, 360, "#64748b", 2.5)
    # 反馈绕组在左侧同芯耦合
    c.coil_v(bx + 205, 195, 265, loops=3, bulges_right=False, color="#1d4ed8", sw=2.2)
    c.circle(bx + 214, 258, 3.8, fill="#dc2626")
    c.text(bx + 135, 232, "L_f (反馈)", size=10.5, fill="#1d4ed8", weight="bold")
    c.polyline([(bx + 185, 190), (bx + 205, 190), (bx + 205, 195)], stroke="#d97706", sw=1.8)
    c.polyline([(bx + 205, 265), (bx + 205, 330), (bx + 225, 330)], stroke="#1d4ed8", sw=2.0)
    c.polyline([(bx + 245, 265), (bx + 245, 315)], stroke="#dc2626", sw=2.0)
    c.npn(bx + 234, 332, r=20)
    c.line(bx + 245, 349, bx + 245, 368, "#1e293b", 2.0)
    c.gnd(bx + 245, 368, "")
    c.polyline([(bx + 245, 295), (bx + 365, 295)], stroke="#d97706", sw=2.0, marker_end="arr-orange")
    c.text(bx + 325, 284, "输出仅 15~40V", size=10.5, fill="#b45309", anchor="middle", weight="bold")
    c.text(bx + 325, 326, "无次级高压绕组", size=10, fill="#64748b", anchor="middle")
    c.text(bx + 325, 344, "高低压共地!", size=10, fill="#dc2626", anchor="middle", weight="bold")

    b_items = [
        ("突破 1：加上 L_f 后终于能完美自激！", "L_p 与 L_f 共享同一磁芯，通过互感 M 完成 180° 反相，", "只需 1 颗三极管即可零芯片高频自激（经典焦耳小偷）。"),
        ("突破 2：解耦了功率与基极驱动", "L_p 过 1.7A 大电流，L_f 仅提供 1.4V / 25mA 驱动电压，", "导通饱和充分、功耗低、可靠性大幅提升。"),
        ("局限 1：无法一次升压至千伏级", "因无次级高压绕组，输出仍受限于 Q1 耐压(<40V)，", "升到 3.5kV 需几十级倍压，内阻极大、体积爆炸。"),
        ("局限 2：无电气隔离，不满足家电安规", "输出端与电池及 USB 充电口仍共地，", "无法通过 GB 4706.76 的 ≥4kV 隔离耐压测试。"),
    ]
    for i, (h, d1, d2) in enumerate(b_items):
        yy = 418 + i * 88
        c.rect(bx + 18, yy, 414, 78, fill="#fffbeb", stroke="#fde68a", sw=1.1, rx=5)
        c.text(bx + 28, yy + 21, h, size=11.2, fill="#b45309", weight="bold")
        c.text(bx + 28, yy + 42, d1, size=10, fill="#334155")
        c.text(bx + 28, yy + 60, d2, size=10, fill="#334155")

    # --- 方案 C 简图 (x0=964..1416) ---
    cx = 964
    c.rect(cx + 18, 160, 416, 240, fill="#f8fff9", stroke="#86efac", sw=1.3, rx=6)
    # 画三绕组 EE16 简图
    c.coil_v(cx + 110, 185, 265, loops=4, bulges_right=True, color="#1e293b", sw=2.3)
    c.circle(cx + 100, 190, 3.8, fill="#dc2626")
    c.text(cx + 32, 222, "L_p (14T)", size=10.5, fill="#0f172a", weight="bold")
    c.text(cx + 32, 238, "36μH 储能", size=9.8, fill="#475569")

    c.coil_v(cx + 110, 295, 355, loops=3, bulges_right=True, color="#1d4ed8", sw=2.3)
    c.circle(cx + 100, 300, 3.8, fill="#dc2626")
    c.text(cx + 32, 326, "L_f (6T)", size=10.5, fill="#1d4ed8", weight="bold")
    c.text(cx + 32, 342, "6.6μH 反馈", size=9.8, fill="#1e40af")

    # 磁芯 + 气隙 + 隔离带
    c.line(cx + 162, 180, cx + 162, 272, "#475569", 3.2)
    c.line(cx + 162, 285, cx + 162, 370, "#475569", 3.2)
    c.line(cx + 170, 180, cx + 170, 272, "#475569", 3.2)
    c.line(cx + 170, 285, cx + 170, 370, "#475569", 3.2)
    c.rect(cx + 184, 172, 22, 212, fill="#fee2e2", stroke="#ef4444", sw=1.0, dash="3,2")
    c.text(cx + 195, 280, "4kV", size=9.5, fill="#b91c1c", anchor="middle", weight="bold")

    # 次级 Ns
    c.coil_v(cx + 235, 188, 360, loops=7, bulges_right=False, color="#991b1b", sw=2.3)
    c.circle(cx + 246, 354, 3.8, fill="#dc2626")
    c.text(cx + 260, 232, "L_s (1050T)", size=11, fill="#991b1b", weight="bold")
    c.text(cx + 260, 250, "202.5mH 升压", size=10, fill="#334155")
    c.text(cx + 260, 270, "n = 75 倍匝比", size=10.5, fill="#dc2626", weight="bold")
    c.text(cx + 260, 290, "V_pp ≈ 1.82kV", size=10.5, fill="#b91c1c", weight="bold")
    c.text(cx + 260, 312, "→ 2级 CW → 3.5kV", size=10.5, fill="#15803d", weight="bold")
    c.text(cx + 260, 336, "初级 Q1 仅受 24.3V!", size=10.2, fill="#047857", weight="bold")

    c_items = [
        ("绕组 1 — L_p (14T, 36μH)：功率储能引擎", "导通期吃满 3.35V 线性充磁至 1.66A，把 49.6μJ 磁能", "精准存入 0.13mm 磁芯气隙，决定输出功率与频率上限。"),
        ("绕组 2 — L_f (6T, 6.6μH)：无源智能控制器", "① 互感反相 180° 零芯片自激；② 降压供 +1.44V 推饱和；", "③ 关断 -8.8V 强抽基区电荷；④ 退磁同步防提前重开。"),
        ("绕组 3 — L_s (1050T, 202.5mH)：隔离升压器", "以 75:1 匝比把 20.6V 反射压放大至 +1545V，把 Q1 压降", "安全隔离在 50V 内，且固有阻抗天然限制短路电流 <1mA。"),
        ("三者合一的精妙之处：一颗 EE16 全搞定", "实质不是“额外多买两颗电感”，而是同一磁路上的三绕组，", "成本仅 ¥3.5，完美兼顾自激、高效升压与 4kV 安规隔离！"),
    ]
    for i, (h, d1, d2) in enumerate(c_items):
        yy = 418 + i * 88
        c.rect(cx + 18, yy, 416, 78, fill="#f0fdf4", stroke="#86efac", sw=1.1, rx=5)
        c.text(cx + 28, yy + 21, h, size=11.0, fill="#15803d", weight="bold")
        c.text(cx + 28, yy + 42, d1, size=9.9, fill="#334155")
        c.text(cx + 28, yy + 60, d2, size=9.9, fill="#334155")

    c.save_png(out_path, scale_size=2000)


# =============================================================================
# 图 5：7 步工程设计流程图 + 常见开关三极管 SOA 选型对比图
# =============================================================================
def gen_fig5_design_and_soa(out_path: str) -> None:
    c = SVGCanvas(1440, 820)
    c.header_bar(
        "图 5：自激反激振荡电路 7 步工程设计流程 与 开关三极管安全工作区（SOA）选型对比",
        "给出可直接复用的量化设计路线，并用 V_CEO – I_C 边界直观说明为什么选 2SC2655Y 而非廉价 S8050",
    )

    # 左半区：7 步闭环设计流程 (x: 24..720)
    c.rect(24, 88, 696, 706, fill="#fcfdff", stroke="#3b82f6", sw=1.5, rx=8)
    c.rect(24, 88, 696, 34, fill="#eff6ff", stroke="#3b82f6", sw=1.2, rx=8)
    c.text(40, 110, "A. 从零设计自激反激振荡电路的 7 步工程方法论", size=13.5, fill="#1e3a8a", weight="bold")

    steps = [
        ("Step 1", "定目标功率 P_in 与工作频率 f",
         "避开人耳 20kHz 啸叫且控制铁氧体损耗 → 选 f = 25~35 kHz（本案 28kHz）",
         "由泄放功耗与充电速度定 P_out ≈ 0.9W，按效率 η≈65% 得 P_in ≈ 1.4W", "#eff6ff", "#1d4ed8"),
        ("Step 2", "选磁芯并算 L_p / I_pk / N_p / 气隙 l_g",
         "选 EE16 (PC40, A_e=19.2mm²)：由 E = ½L_p·I_pk² = P_in/f 与伏秒积联立求解",
         "得 L_p = 36μH, I_pk = 1.66A, N_p = 14T, 气隙 l_g = 0.13mm, B_max = 0.256T < 0.30T", "#f0fdf4", "#15803d"),
        ("Step 3", "定次级匝比 n 与开关管 V_CE 应力选型",
         "配合 2 级 CW 需 V_pp ≈ 1.82kV → N_s = 1050T (匝比 n = 75)",
         "初级反射 V_CE = 3.7 + 20.6 = 24.3V (含尖峰 ~31V) → 选 50V / 2A 管 (2SC2655Y)", "#fefce8", "#a16207"),
        ("Step 4", "定反馈绕组 N_f（控制导通正压 1.2~1.8V）",
         "V_fb,on = (V_bat - V_CEsat)·(N_f/N_p) ≈ 1.44V → 取 N_f = 6T (L_f = 6.6μH)",
         "关键相位：Pin1 (V_OSC) 与 Pin3 (FB_HOT) 必须同为同名端 ●！", "#fff7ed", "#c2410c"),
        ("Step 5", "配偏置、耦合定时与基极保护网络",
         "R11 = 1.5kΩ 给 2mA 起振偏置；R12 (22~33Ω) 串联 C6 (220~470nF) 隔直限流定时",
         "D6 (1N4148) 反并联于 B-E 间，将反激负压钳位在 -0.7V 并给 C6 复位", "#f5f3ff", "#6d28d9"),
        ("Step 6", "校核起振环路增益 T 与电源退耦 C4 / C5",
         "验证小信号环路增益 T = g_m·|Z_L|·η_b·|F| ≈ 9~35 >> 1，低温低压皆可自启",
         "紧贴 T1/Q1 放 100μF 低 ESR 电解 + 100nF X7R 陶瓷，吸收 1.9A 脉冲电流", "#ecfeff", "#0e7490"),
        ("Step 7", "限流上电 + 示波器低压侧波形闭环调参",
         "3.7V / 1A 限流供电测 Q1_C 波形：直通发烫 → 立即对调 N_f 两根引线",
         "频率偏高 → 增大 C6 或 L_p；峰值电流偏大 → 增大 R12；电压偏低 → 查倍压与气隙", "#fef2f2", "#b91c1c"),
    ]

    for i, (tag, title, d1, d2, bg, col) in enumerate(steps):
        sy = 136 + i * 91
        c.rect(42, sy, 660, 74, fill=bg, stroke=col, sw=1.3, rx=6)
        c.rect(42, sy, 74, 74, fill=col, rx=6)
        c.text(79, sy + 42, tag, size=12, fill="#ffffff", anchor="middle", weight="bold")
        c.text(130, sy + 24, title, size=12, fill=col, weight="bold")
        c.text(130, sy + 45, d1, size=10.1, fill="#334155")
        c.text(130, sy + 63, d2, size=10.1, fill="#334155")
        if i < len(steps) - 1:
            c.line(79, sy + 74, 79, sy + 90, col, 2.2, marker_end="arr-slate")

    # 右半区：三极管 SOA 安全工作区选型图 + 参数对比表 (x: 740..1416)
    c.rect(740, 88, 676, 706, fill="#fcfdff", stroke="#0f766e", sw=1.5, rx=8)
    c.rect(740, 88, 676, 34, fill="#f0fdfa", stroke="#0f766e", sw=1.2, rx=8)
    c.text(756, 110, "B. 为什么选 2SC2655Y？——开关管耐压/电流安全边界图 (V_CEO vs I_C)", size=13, fill="#115e59", weight="bold")

    gx1, gx2 = 805, 1392
    gy1, gy2 = 160, 468
    gw, gh = gx2 - gx1, gy2 - gy1
    c.rect(gx1, gy1, gw, gh, fill="#ffffff", stroke="#64748b", sw=1.3)

    # 坐标：V_CEO in [0, 70 V], I_C in [0, 3.5 A]
    def sx(v):
        return gx1 + (v / 70.0) * gw

    def sy_c(ic):
        return gy2 - (ic / 3.5) * gh

    # 危险区阴影（V_CE < 40V 或 I_C < 2.0A，含 25% 尖峰与降额要求）
    c.rect(gx1, gy1, sx(40.0) - gx1, gh, fill="#fee2e2", opacity=0.45)
    c.rect(sx(40.0), sy_c(2.0), gx2 - sx(40.0), gy2 - sy_c(2.0), fill="#fee2e2", opacity=0.45)
    # 绿色安全选型区 (V_CEO >= 40V 且 I_C >= 2.0A)
    c.rect(sx(40.0), gy1, gx2 - sx(40.0), sy_c(2.0) - gy1, fill="#dcfce7", opacity=0.50)

    # 网格
    for vv in range(0, 75, 10):
        xx = sx(vv)
        c.line(xx, gy1, xx, gy2, "#cbd5e1", 0.9, dash="3,3")
        c.text(xx, gy2 + 18, f"{vv}V", size=10.5, fill="#475569", anchor="middle")
    for ii in [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5]:
        yy = sy_c(ii)
        c.line(gx1, yy, gx2, yy, "#cbd5e1", 0.9, dash="3,3")
        c.text(gx1 - 8, yy + 4, f"{ii:.1f}A", size=10.5, fill="#475569", anchor="end")

    c.text((gx1 + gx2) / 2, gy2 + 38, "额定集射极击穿电压 V_CEO (V)", size=11.5, fill="#0f172a", anchor="middle", weight="bold")
    c.text(gx1, gy1 - 10, "额定 I_C (A)", size=11, fill="#0f172a", anchor="start", weight="bold")

    # 推荐安全红线 (V_CEO = 40V, I_C = 2.0A)
    c.line(sx(40.0), gy1, sx(40.0), gy2, "#15803d", 1.8, dash="6,3")
    c.line(gx1, sy_c(2.0), gx2, sy_c(2.0), "#15803d", 1.8, dash="6,3")
    c.text(sx(55.5), sy_c(3.30), "✅ 安全选型区 (降额合格)", size=11.2, fill="#15803d", anchor="middle", weight="bold")
    c.text(sx(19.5), sy_c(3.30), "❌ 耐压/电流不足区", size=11, fill="#b91c1c", anchor="middle", weight="bold")

    # 实际最坏应力点 (31.5V, 1.91A)
    c.rect(gx1, sy_c(1.91), sx(31.5) - gx1, gy2 - sy_c(1.91), fill="#fca5a5", stroke="#dc2626", sw=1.5, dash="4,2", opacity=0.45)
    c.circle(sx(31.5), sy_c(1.91), 6, fill="#dc2626")
    c.text(sx(31.5) - 6, sy_c(1.91) - 10, "最坏工作应力 (31.5V, 1.91A)", size=10, fill="#991b1b", anchor="end", weight="bold")

    # 器件散点（精确错位，零重叠）
    bjts = [
        ("S8050", 25, 1.5, "#dc2626", "廉价管: 耐压/电流双超标!", 0, 22, "middle"),
        ("2SD882", 30, 3.0, "#d97706", "须把匝比提到 ≥90 降压", 0, -24, "middle"),
        ("2SC2655Y (本案首选)", 50, 2.0, "#15803d", "50V/2A/TO-92L 性价比最优", 2, 24, "middle"),
        ("2SD1802 (升级替代)", 50, 3.0, "#0284c7", "50V/3A 电流裕量更大", -4, 22, "middle"),
        ("2SD965 / MJE13003", 60, 2.5, "#475569", "高压款(MJE13003 hFE偏低)", -4, -24, "middle"),
    ]
    for name, vceo, icm, col, note, dx, dy, anc in bjts:
        px_v, py_i = sx(vceo), sy_c(icm)
        r = 8 if "首选" in name else 6.5
        c.circle(px_v, py_i, r, fill=col, stroke="#ffffff", sw=2.0)
        c.text(px_v + dx, py_i + dy, name, size=10.6, fill=col, anchor=anc, weight="bold")
        c.text(px_v + dx, py_i + dy + 14, note, size=9.4, fill="#475569", anchor=anc)

    # 下方器件选型对比详表
    ty0 = 528
    c.text(758, ty0, "常见电蚊拍振荡管横向选型评估（3.7V 输入 → 3.5kV 输出场景）：", size=11.8, fill="#0f172a", weight="bold")
    rows = [
        ("型号 / 封装", "V_CEO / I_C", "V_CE(sat) / h_FE", "本案适配评价"),
        ("2SC2655Y (TO-92L)", "50 V / 2.0 A", "≤0.5V / 120~240", "✅ 首选：耐压裕量38%、饱和压降低、易采购(¥0.5)"),
        ("2SD1802 (TO-126)", "50 V / 3.0 A", "≤0.3V / 140~400", "✅ 强替代：3A裕量极大、散热更好，仅体积略大"),
        ("2SD882 (SOT-89/126)", "30 V / 3.0 A", "≤0.5V / 100~300", "⚠️ 慎用：30V 紧贴 31V 尖峰，须把匝比提到 ≥90"),
        ("S8050 (TO-92)", "25 V / 1.5 A", "≤0.6V / 120~300", "❌ 禁用：耐压与峰值电流均低于本案最坏应力，必烧"),
        ("AO3400 (NMOS)", "30 V / 5.7 A", "Rds=28mΩ / Vth≈1.5V", "❌ 不宜自激：Vth 高且无自动 β 限流关断，需配 PWM IC"),
    ]
    cx_t = [756, 902, 1006, 1138]
    rh = 38
    for ri, row in enumerate(rows):
        ry = ty0 + 10 + ri * rh
        bg = "#0f172a" if ri == 0 else ("#f0fdf4" if ri == 1 else ("#f8fafc" if ri % 2 == 1 else "#ffffff"))
        fg = "#ffffff" if ri == 0 else "#0f172a"
        c.rect(756, ry, 644, rh, fill=bg, stroke="#cbd5e1", sw=1.0)
        for ci, cell in enumerate(row):
            wt = "bold" if (ri == 0 or ri == 1 and ci in (0, 3)) else "normal"
            col_c = fg if ri == 0 else ("#15803d" if ri == 1 and ci == 3 else ("#b91c1c" if "❌" in cell else "#1e293b"))
            c.text(cx_t[ci] + 6, ry + 23, cell, size=9.8, fill=col_c, weight=wt)

    c.save_png(out_path, scale_size=2000)


def main() -> None:
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    img_dir = os.path.join(root, "docs", "images")
    os.makedirs(img_dir, exist_ok=True)

    outputs = [
        ("osc_circuit_anatomy.png", gen_fig1_anatomy),
        ("osc_four_phase_waveforms.png", gen_fig2_waveforms),
        ("osc_barkhausen_and_gain.png", gen_fig3_barkhausen_gain),
        ("osc_two_inductors_vs_one.png", gen_fig4_two_inductors),
        ("osc_design_flowchart.png", gen_fig5_design_and_soa),
    ]
    for fname, fn in outputs:
        out_p = os.path.join(img_dir, fname)
        fn(out_p)
        print(f"已生成: {out_p} ({os.path.getsize(out_p) // 1024} KB)")


if __name__ == "__main__":
    main()
