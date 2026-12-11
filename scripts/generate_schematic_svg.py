#!/usr/bin/env python3
"""
生成电蚊拍（3.7V -> 3.5kV DC）完整工程原理图 SVG (hardware/schematic.svg)

布局分区（1600 x 980）：
  左上：模块 1 — USB Type-C 5V 输入 + TP4056 线性充电 + DW01A/FS8205A 锂电保护
  左下：模块 2 — 三档总开关 SW1 + 点动高压按键 SW2 + 指示灯/紫光诱蚊灯
  中右：模块 3 — 2SC2655 自激反激升压振荡级 + EE16 隔离高频变压器（含同名端与隔离带）
  右侧：模块 4 — 2 级 Cockcroft-Walton 四倍压整流 + C11/C12 串联储能 + R13~R16 均压泄放 + 三层安全网面
"""

import os
from xml.sax.saxutils import escape


class SchematicSVG:
    def __init__(self, width: int = 1660, height: int = 1000):
        self.w = width
        self.h = height
        self.els: list[str] = []

    def add(self, s: str) -> None:
        self.els.append(s)

    def rect(self, x, y, w, h, fill="none", stroke="#222", sw=1.5, dash="", rx=0):
        da = f' stroke-dasharray="{dash}"' if dash else ""
        rxa = f' rx="{rx}"' if rx else ""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{da}{rxa}/>')

    def line(self, x1, y1, x2, y2, stroke="#1b3a57", sw=1.8, dash=""):
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" stroke-width="{sw}" stroke-linecap="round"{da}/>')

    def wire(self, pts: list[tuple[float, float]], stroke="#0b5394", sw=2.0):
        pstr = " ".join(f"{x},{y}" for x, y in pts)
        self.add(f'<polyline points="{pstr}" fill="none" stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round" stroke-linecap="round"/>')

    def dot(self, x, y, r=3.2, fill="#0b5394"):
        self.add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}"/>')

    def text(self, x, y, s, size=12, fill="#111", anchor="start", weight="normal", family="WenQuanYi Micro Hei, sans-serif"):
        self.add(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}" font-family="{family}">{escape(str(s))}</text>')

    def gnd(self, x, y, label="GND", color="#0b5394"):
        self.line(x, y, x, y + 12, color, 1.8)
        self.line(x - 10, y + 12, x + 10, y + 12, color, 2.0)
        self.line(x - 6, y + 16, x + 6, y + 16, color, 1.8)
        self.line(x - 2.5, y + 20, x + 2.5, y + 20, color, 1.5)
        if label:
            self.text(x, y + 32, label, size=10, fill="#333", anchor="middle")

    def resistor_h(self, x1, y, x2, ref, val, color="#222"):
        mx = (x1 + x2) / 2
        w = 34
        h = 10
        self.line(x1, y, mx - w / 2, y, "#0b5394", 1.8)
        self.line(mx + w / 2, y, x2, y, "#0b5394", 1.8)
        self.rect(mx - w / 2, y - h / 2, w, h, fill="#fffdf5", stroke=color, sw=1.6)
        self.text(mx, y - 9, ref, size=10.5, fill="#990000", anchor="middle", weight="bold")
        self.text(mx, y + 17, val, size=10, fill="#333", anchor="middle")

    def resistor_v(self, x, y1, y2, ref, val, side="right", color="#222"):
        my = (y1 + y2) / 2
        w = 10
        h = 34
        self.line(x, y1, x, my - h / 2, "#0b5394", 1.8)
        self.line(x, my + h / 2, x, y2, "#0b5394", 1.8)
        self.rect(x - w / 2, my - h / 2, w, h, fill="#fffdf5", stroke=color, sw=1.6)
        if side == "right":
            self.text(x + 9, my - 2, ref, size=10.5, fill="#990000", anchor="start", weight="bold")
            self.text(x + 9, my + 11, val, size=10, fill="#333", anchor="start")
        else:
            self.text(x - 9, my - 2, ref, size=10.5, fill="#990000", anchor="end", weight="bold")
            self.text(x - 9, my + 11, val, size=10, fill="#333", anchor="end")

    def cap_v(self, x, y1, y2, ref, val, side="right", polarized=False, wire_color="#0b5394"):
        my = (y1 + y2) / 2
        self.line(x, y1, x, my - 4, wire_color, 1.8)
        self.line(x, my + 4, x, y2, wire_color, 1.8)
        self.line(x - 11, my - 4, x + 11, my - 4, "#222", 2.2)
        self.line(x - 11, my + 4, x + 11, my + 4, "#222", 2.2)
        if polarized:
            self.text(x - 12, my - 8, "+", size=11, fill="#c00", anchor="middle", weight="bold")
        if side == "right":
            self.text(x + 14, my - 2, ref, size=10.5, fill="#990000", anchor="start", weight="bold")
            self.text(x + 14, my + 11, val, size=10, fill="#333", anchor="start")
        else:
            self.text(x - 14, my - 2, ref, size=10.5, fill="#990000", anchor="end", weight="bold")
            self.text(x - 14, my + 11, val, size=10, fill="#333", anchor="end")

    def cap_h(self, x1, y, x2, ref, val, wire_color="#b30000"):
        mx = (x1 + x2) / 2
        self.line(x1, y, mx - 4, y, wire_color, 1.8)
        self.line(mx + 4, y, x2, y, wire_color, 1.8)
        self.line(mx - 4, y - 11, mx - 4, y + 11, "#222", 2.2)
        self.line(mx + 4, y - 11, mx + 4, y + 11, "#222", 2.2)
        self.text(mx, y - 15, ref, size=10.5, fill="#990000", anchor="middle", weight="bold")
        self.text(mx, y + 23, val, size=10, fill="#333", anchor="middle")

    def diode_h(self, x1, y, x2, ref, val, direction="right", wire_color="#b30000"):
        mx = (x1 + x2) / 2
        self.line(x1, y, mx - 8, y, wire_color, 1.8)
        self.line(mx + 8, y, x2, y, wire_color, 1.8)
        if direction == "right":
            pts = f"{mx-8},{y-8} {mx-8},{y+8} {mx+8},{y}"
            self.add(f'<polygon points="{pts}" fill="#ffe8cc" stroke="#222" stroke-width="1.6"/>')
            self.line(mx + 8, y - 8, mx + 8, y + 8, "#222", 2.2)
        else:
            pts = f"{mx+8},{y-8} {mx+8},{y+8} {mx-8},{y}"
            self.add(f'<polygon points="{pts}" fill="#ffe8cc" stroke="#222" stroke-width="1.6"/>')
            self.line(mx - 8, y - 8, mx - 8, y + 8, "#222", 2.2)
        self.text(mx, y - 12, ref, size=10.5, fill="#990000", anchor="middle", weight="bold")
        self.text(mx, y + 20, val, size=9.5, fill="#333", anchor="middle")

    def diode_v(self, x, y1, y2, ref, val, direction="up", side="right", wire_color="#b30000"):
        my = (y1 + y2) / 2
        self.line(x, y1, x, my - 8, wire_color, 1.8)
        self.line(x, my + 8, x, y2, wire_color, 1.8)
        if direction == "up":
            pts = f"{x-8},{my+8} {x+8},{my+8} {x},{my-8}"
            self.add(f'<polygon points="{pts}" fill="#ffe8cc" stroke="#222" stroke-width="1.6"/>')
            self.line(x - 8, my - 8, x + 8, my - 8, "#222", 2.2)
        else:
            pts = f"{x-8},{my-8} {x+8},{my-8} {x},{my+8}"
            self.add(f'<polygon points="{pts}" fill="#ffe8cc" stroke="#222" stroke-width="1.6"/>')
            self.line(x - 8, my + 8, x + 8, my + 8, "#222", 2.2)
        if side == "right":
            self.text(x + 12, my - 2, ref, size=10.5, fill="#990000", anchor="start", weight="bold")
            self.text(x + 12, my + 11, val, size=9.5, fill="#333", anchor="start")
        else:
            self.text(x - 12, my - 2, ref, size=10.5, fill="#990000", anchor="end", weight="bold")
            self.text(x - 12, my + 11, val, size=9.5, fill="#333", anchor="end")

    def led_v(self, x, y1, y2, ref, val, color="#d62728", side="right"):
        self.diode_v(x, y1, y2, ref, val, direction="down", side=side, wire_color="#0b5394")
        my = (y1 + y2) / 2
        # 小发光箭头
        self.line(x + 7, my - 2, x + 14, my - 9, color, 1.3)
        self.line(x + 9, my + 4, x + 16, my - 3, color, 1.3)

    def net_label(self, x, y, text, fill="#0b5394", anchor="start"):
        self.text(x, y - 4, text, size=10.5, fill=fill, anchor=anchor, weight="bold")

    def build(self) -> str:
        # 白色背景与外框
        self.rect(0, 0, self.w, self.h, fill="#ffffff", stroke="none")
        self.rect(12, 12, self.w - 24, self.h - 24, fill="#fcfdff", stroke="#334155", sw=2.0, rx=6)

        # 标题栏
        self.rect(12, 12, self.w - 24, 54, fill="#0f172a", stroke="#0f172a", sw=1, rx=4)
        self.text(32, 38, "电蚊拍完整电子电路原理图（3.7V 锂电输入 → 3.5kV DC 输出 | 符合 GB 4706.76 / IEC 60335-2-59）",
                  size=16, fill="#ffffff", weight="bold")
        self.text(32, 56, "架构：Type-C TP4056 充电 + DW01A 保护 + 双开关防误触 + 2SC2655/EE16 自激反激升压 + 2 级 CW 四倍压 + 4×3.9MΩ 均压泄放",
                  size=11.5, fill="#cbd5e1")
        self.text(self.w - 30, 44, "REV 1.0 | 单位: 国际标准", size=11, fill="#93c5fd", anchor="end")

        # 分区背景框
        # 1. 充电与锂电保护
        self.rect(28, 82, 595, 420, fill="#f8fbff", stroke="#60a5fa", sw=1.4, dash="6,4", rx=6)
        self.text(42, 104, "模块 1：USB Type-C 充电管理与 18650 锂电池保护电路（低压区 LV）", size=13, fill="#1d4ed8", weight="bold")

        # 2. 控制与指示
        self.rect(28, 520, 595, 415, fill="#f8fff9", stroke="#34d399", sw=1.4, dash="6,4", rx=6)
        self.text(42, 542, "模块 2：三档总开关、点动高压联锁开关与紫光诱蚊灯（低压区 LV）", size=13, fill="#047857", weight="bold")

        # 3. 振荡升压级
        self.rect(645, 82, 415, 853, fill="#fffdf5", stroke="#f59e0b", sw=1.4, dash="6,4", rx=6)
        self.text(658, 104, "模块 3：自激反激升压振荡器与 EE16 变压器", size=13, fill="#b45309", weight="bold")

        # 高低压隔离带（红白警示条）
        self.rect(1070, 82, 26, 853, fill="#fee2e2", stroke="#dc2626", sw=1.5, dash="5,3")
        self.add('<text x="1083" y="510" font-size="12" fill="#b91c1c" font-weight="bold" text-anchor="middle" '
                 'font-family="WenQuanYi Micro Hei, sans-serif" transform="rotate(-90 1083 510)">'
                 'PCB 高低压安全隔离带（开槽 ≥ 2 mm / 爬电距离 ≥ 10 mm）</text>')

        # 4. 倍压与安全泄放
        self.rect(1106, 82, 526, 853, fill="#fff5f5", stroke="#ef4444", sw=1.6, dash="6,4", rx=6)
        self.text(1120, 104, "模块 4：2 级 CW 四倍压整流、均压泄放与三层安全网面（高压区 HV 3.5kV）", size=12.5, fill="#b91c1c", weight="bold")

        # =====================================================================
        # 模块 1：Type-C + TP4056 + DW01A/FS8205A + 18650
        # =====================================================================
        # J1 Type-C
        self.rect(45, 138, 72, 118, fill="#e2e8f0", stroke="#334155", sw=1.8, rx=4)
        self.text(81, 158, "J1", size=12, fill="#990000", anchor="middle", weight="bold")
        self.text(81, 174, "USB", size=11, fill="#111", anchor="middle")
        self.text(81, 189, "Type-C", size=11, fill="#111", anchor="middle")
        self.text(112, 154, "VBUS", size=9, fill="#333", anchor="end")
        self.text(112, 196, "CC1", size=9, fill="#333", anchor="end")
        self.text(112, 218, "CC2", size=9, fill="#333", anchor="end")
        self.text(112, 244, "GND", size=9, fill="#333", anchor="end")

        # VBUS 总线
        self.wire([(117, 150), (260, 150)])
        self.net_label(145, 148, "+5V_VBUS")
        # CC1/CC2 5.1k 下拉
        self.wire([(117, 193), (150, 193), (150, 215)])
        self.resistor_v(150, 215, 278, "R1", "5.1kΩ", side="left")
        self.gnd(150, 278, "")
        self.wire([(117, 215), (195, 215)])
        self.resistor_v(195, 215, 278, "R2", "5.1kΩ", side="right")
        self.gnd(195, 278, "")
        self.wire([(117, 242), (132, 242), (132, 278)])
        self.gnd(132, 278, "GND")

        # C1 输入滤波
        self.dot(235, 150)
        self.cap_v(235, 150, 228, "C1", "10μF/16V", side="right")
        self.gnd(235, 228, "")

        # U1 TP4056
        self.rect(260, 132, 118, 146, fill="#fef9c3", stroke="#854d0e", sw=1.8, rx=4)
        self.text(319, 152, "U1", size=12, fill="#990000", anchor="middle", weight="bold")
        self.text(319, 169, "TP4056", size=12, fill="#111", anchor="middle", weight="bold")
        self.text(319, 185, "ESOP-8", size=10, fill="#555", anchor="middle")
        self.text(266, 154, "4 VCC", size=9.5, fill="#222")
        self.text(266, 206, "8 CE", size=9.5, fill="#222")
        self.text(266, 234, "2 PROG", size=9.5, fill="#222")
        self.text(266, 264, "3 GND", size=9.5, fill="#222")
        self.text(372, 154, "BAT 5", size=9.5, fill="#222", anchor="end")
        self.text(372, 206, "CHRG 7", size=9.5, fill="#222", anchor="end")
        self.text(372, 244, "STDBY 6", size=9.5, fill="#222", anchor="end")

        # CE 接 VCC
        self.wire([(248, 150), (248, 202), (260, 202)])
        self.dot(248, 150)
        # PROG 电阻 R3 = 2.4k (500mA)
        self.wire([(260, 230), (246, 230), (246, 290)])
        self.resistor_h(246, 290, 326, "R3", "2.4kΩ(500mA)")
        self.wire([(326, 290), (340, 290), (340, 310)])
        self.gnd(340, 310, "")
        self.wire([(260, 260), (235, 260), (235, 278)])

        # 充电指示 LED D1(红) D2(绿)
        self.wire([(378, 202), (412, 202)])
        self.resistor_h(412, 202, 466, "R4", "1kΩ")
        self.led_v(466, 150, 202, "D1", "红LED", color="#dc2626", side="right")
        self.wire([(378, 240), (412, 240)])
        self.resistor_h(412, 240, 520, "R5", "1kΩ")
        self.led_v(520, 150, 240, "D2", "绿LED", color="#16a34a", side="right")
        self.wire([(260, 150), (260, 122), (520, 122), (520, 150)])
        self.dot(466, 122)
        self.line(466, 122, 466, 150, "#0b5394", 1.8)

        # BAT 输出与 C2、18650 电池、DW01A 保护
        self.wire([(378, 150), (402, 150), (402, 330), (595, 330)])
        self.net_label(430, 327, "B+ (3.7V~4.2V)")
        self.dot(402, 330)
        self.cap_v(402, 330, 412, "C2", "10μF/16V", side="left")
        self.gnd(402, 412, "P- (GND)")

        # 18650 电池符号 BT1
        self.rect(520, 355, 86, 86, fill="#dcfce7", stroke="#15803d", sw=1.8, rx=4)
        self.text(563, 378, "BT1", size=12, fill="#990000", anchor="middle", weight="bold")
        self.text(563, 396, "18650 锂电", size=11, fill="#111", anchor="middle")
        self.text(563, 412, "3.7V 1500mAh", size=9.5, fill="#333", anchor="middle")
        self.text(563, 428, "B+ / B-", size=9.5, fill="#15803d", anchor="middle")
        self.wire([(563, 330), (563, 355)])
        self.dot(563, 330)
        self.wire([(563, 441), (563, 466), (470, 466)])
        self.net_label(500, 463, "B-")

        # U2 DW01A + Q2 FS8205A 简化集成框（清晰标明引脚与 R6/C3/R7）
        self.rect(200, 348, 165, 118, fill="#ede9fe", stroke="#6d28d9", sw=1.6, rx=4)
        self.text(282, 368, "U2: DW01A + Q2: FS8205A", size=10.5, fill="#4c1d95", anchor="middle", weight="bold")
        self.text(282, 386, "过充(4.28V)/过放(2.4V)/过流保护", size=9.5, fill="#333", anchor="middle")
        self.text(282, 404, "VCC经 R6(100Ω)+C3(100nF) 接 B+", size=9, fill="#555", anchor="middle")
        self.text(282, 422, "CS 经 R7(1kΩ) 接 P-(GND)", size=9, fill="#555", anchor="middle")
        self.text(282, 442, "OD/OC 控制双MOS串接 B- 与 P-", size=9, fill="#555", anchor="middle")
        self.wire([(470, 466), (365, 466), (365, 440)])
        self.wire([(200, 440), (145, 440), (145, 465)])
        self.gnd(145, 465, "P- (GND)")
        self.wire([(402, 330), (282, 330), (282, 348)])

        # =====================================================================
        # 模块 2：三档开关 SW1 + 点动按键 SW2 + 指示灯/诱蚊灯
        # =====================================================================
        # B+ 引入模块 2
        self.wire([(595, 330), (608, 330), (608, 595), (90, 595)])
        self.net_label(100, 592, "B+ (3.7V 主电源)")

        # SW1 三档拨动开关
        self.rect(58, 615, 128, 110, fill="#e0f2fe", stroke="#0369a1", sw=1.8, rx=4)
        self.text(122, 636, "SW1 (SS-13D07)", size=10.5, fill="#990000", anchor="middle", weight="bold")
        self.text(122, 654, "三档安全总开关", size=10.5, fill="#111", anchor="middle")
        self.text(122, 674, "档1: OFF 彻底断电", size=9.5, fill="#444", anchor="middle")
        self.text(122, 692, "档2: ON 灭蚊待机", size=9.5, fill="#444", anchor="middle")
        self.text(122, 710, "档3: ON + 紫光诱蚊", size=9.5, fill="#6d28d9", anchor="middle")
        self.wire([(90, 595), (90, 615)])

        # 档2/3 公共输出 -> V_SW -> SW2 点动高压按键
        self.wire([(186, 658), (275, 658)])
        self.net_label(194, 654, "V_SW (总控供电)")

        # SW2 点动按键符号
        self.rect(275, 630, 122, 56, fill="#fef3c7", stroke="#b45309", sw=1.8, rx=4)
        self.text(336, 652, "SW2 点动按键", size=10.5, fill="#990000", anchor="middle", weight="bold")
        self.text(336, 670, "按住起振 / 松手停振", size=9.5, fill="#333", anchor="middle")
        self.wire([(397, 658), (668, 658)])
        self.net_label(425, 654, "V_OSC (高压驱动供电)")

        # 高压工作指示灯 D3 + R8
        self.dot(455, 658)
        self.resistor_v(455, 658, 745, "R8", "470Ω", side="right")
        self.led_v(455, 745, 835, "D3", "高压红LED", color="#dc2626", side="right")
        self.gnd(455, 835, "GND")

        # 档3 紫光诱蚊灯支路 D4, D5 + R9, R10
        self.wire([(186, 704), (240, 704), (240, 745)])
        self.net_label(194, 700, "V_UV (3档)")
        self.wire([(240, 745), (335, 745)])
        self.dot(240, 745)
        self.resistor_v(240, 745, 815, "R9", "47Ω", side="left")
        self.led_v(240, 815, 882, "D4", "UV 365nm", color="#7c3aed", side="left")
        self.gnd(240, 882, "")
        self.resistor_v(335, 745, 815, "R10", "47Ω", side="right")
        self.led_v(335, 815, 882, "D5", "UV 365nm", color="#7c3aed", side="right")
        self.gnd(335, 882, "GND")

        # =====================================================================
        # 模块 3：自激反激升压振荡器（2SC2655 + EE16 变压器）
        # =====================================================================
        # V_OSC 供电母线进入模块 3，接入退耦电容 C4 / C5
        self.wire([(668, 658), (668, 215), (905, 215)])
        self.net_label(680, 210, "V_OSC (+3.7V)")
        self.dot(695, 658)
        self.cap_v(695, 658, 765, "C4", "100μF/10V", side="right", polarized=True)
        self.gnd(695, 765, "")
        self.dot(768, 658)
        self.wire([(668, 658), (768, 658)])
        self.cap_v(768, 658, 765, "C5", "100nF/16V", side="right")
        self.gnd(768, 765, "GND")

        # 偏置启动电阻 R11 (1.5k)
        self.dot(750, 215)
        self.resistor_v(750, 215, 365, "R11", "1.5kΩ", side="left")
        self.wire([(750, 365), (750, 480), (805, 480)])

        # 反馈绕组 Nf -> R12 (22Ω) || C6 (4.7nF) -> Q1 基极
        self.wire([(905, 430), (855, 430), (855, 480)])
        self.resistor_h(805, 480, 855, "R12", "22Ω")
        # C6 加速电容并联于 R12 上方
        self.wire([(805, 480), (805, 442)])
        self.cap_h(805, 442, 855, "C6", "4.7nF", wire_color="#0b5394")
        self.wire([(855, 442), (855, 480)])
        self.dot(805, 480)
        self.dot(855, 480)

        # D6 1N4148 反并联保护 Q1 B-E 结
        self.dot(775, 480)
        self.diode_v(775, 480, 585, "D6", "1N4148", direction="up", side="left", wire_color="#0b5394")
        self.gnd(775, 585, "")

        # Q1 2SC2655 NPN 三极管 (中心 x=830, y=545)
        qx, qy = 835, 545
        self.add(f'<circle cx="{qx}" cy="{qy}" r="22" fill="#fffbeb" stroke="#222" stroke-width="1.6"/>')
        # Base line
        self.line(qx - 8, qy - 12, qx - 8, qy + 12, "#222", 2.6)
        self.wire([(805, 480), (805, qy), (qx - 8, qy)])
        # Collector
        self.line(qx - 8, qy - 6, qx + 10, qy - 16, "#222", 2.0)
        self.wire([(qx + 10, qy - 16), (qx + 10, 355), (905, 355)])
        # Emitter with arrow
        self.line(qx - 8, qy + 6, qx + 10, qy + 16, "#222", 2.0)
        self.add(f'<polygon points="{qx+10},{qy+16} {qx+2},{qy+15} {qx+5},{qy+9}" fill="#222"/>')
        self.wire([(qx + 10, qy + 16), (qx + 10, 585)])
        self.gnd(qx + 10, 585, "GND")
        self.text(qx + 28, qy - 6, "Q1", size=11.5, fill="#990000", weight="bold")
        self.text(qx + 28, qy + 9, "2SC2655", size=10.5, fill="#111", weight="bold")
        self.text(qx + 28, qy + 23, "50V / 2A", size=9.5, fill="#555")

        # T1 EE16 高频隔离变压器（横跨低压与高压）
        # 初级绕组 Np (Pin1-2): x=905, y=215..355
        # 反馈绕组 Nf (Pin3-4): x=905, y=430..530 (Pin4 接 GND)
        # 磁芯竖线：x=968, 976 (加气隙标记)
        # 次级绕组 Ns (Pin5-6): x=1135 (穿过隔离带!)
        self.rect(892, 175, 258, 395, fill="none", stroke="#92400e", sw=1.2, dash="4,3", rx=6)
        self.text(1020, 166, "T1: EE16 (PC40, 气隙 0.13mm)", size=11.5, fill="#92400e", anchor="middle", weight="bold")

        # 绘制初级线圈弧线 (Np = 14T)
        for i in range(5):
            cy = 229 + i * 25
            self.add(f'<path d="M 905,{cy-12} A 11,12.5 0 0,1 905,{cy+13}" fill="none" stroke="#1e293b" stroke-width="2.2"/>')
        self.dot(895, 224, r=3.5, fill="#dc2626")  # 同名端 ●
        self.text(922, 278, "Np=14T", size=10, fill="#111", weight="bold")
        self.text(922, 293, "Ø0.35mm", size=9.5, fill="#444")
        self.text(922, 308, "Lp=36μH", size=9.5, fill="#444")

        # 反馈线圈弧线 (Nf = 6T)
        for i in range(3):
            cy = 447 + i * 26
            self.add(f'<path d="M 905,{cy-13} A 10,13 0 0,1 905,{cy+13}" fill="none" stroke="#1e293b" stroke-width="2.2"/>')
        self.dot(895, 514, r=3.5, fill="#dc2626")  # 反相同名端 ●
        self.wire([(905, 526), (905, 585)])
        self.gnd(905, 585, "GND")
        self.text(922, 476, "Nf=6T", size=10, fill="#111", weight="bold")
        self.text(922, 491, "Ø0.20mm", size=9.5, fill="#444")

        # 铁氧体磁芯双竖线（含气隙示意）
        self.line(1015, 200, 1015, 360, "#475569", 3.2)
        self.line(1015, 372, 1015, 540, "#475569", 3.2)
        self.line(1025, 200, 1025, 360, "#475569", 3.2)
        self.line(1025, 372, 1025, 540, "#475569", 3.2)
        self.text(1020, 560, "气隙≈0.13mm", size=9.5, fill="#475569", anchor="middle")

        # 次级高压绕组 Ns (1050T, 位于高压侧 x=1135)
        for i in range(8):
            cy = 232 + i * 28
            self.add(f'<path d="M 1135,{cy-14} A 11,14 0 0,0 1135,{cy+14}" fill="none" stroke="#991b1b" stroke-width="2.2"/>')
        self.dot(1147, 226, r=3.5, fill="#dc2626")  # 同名端 ●
        self.text(1152, 326, "Ns=1050T", size=10, fill="#991b1b", weight="bold")
        self.text(1152, 341, "Ø0.06mm", size=9.5, fill="#555")
        self.text(1152, 356, "Vpp≈1.82kV", size=9.5, fill="#b91c1c", weight="bold")

        # 模块 3 底部参数说明框
        self.rect(662, 815, 382, 104, fill="#fff7ed", stroke="#ea580c", sw=1.2, rx=4)
        self.text(674, 835, "关键设计校验要点：", size=11, fill="#9a3412", weight="bold")
        self.text(674, 854, "• 振荡频率 f ≈ 28 kHz，峰值电流 I_pk ≈ 1.66A (4.2V下 1.91A)", size=10, fill="#333")
        self.text(674, 872, "• 磁芯 B_max = 0.256T < 0.30T (PC40 不饱和)", size=10, fill="#333")
        self.text(674, 890, "• Q1 反射峰值 ≈ 24.6V (含尖峰 ~31V << 50V V_CEO)", size=10, fill="#333")
        self.text(674, 908, "• 变压器次级与低压初级隔离耐压 ≥ 4kV AC", size=10, fill="#333")

        # =====================================================================
        # 模块 4：2 级 Cockcroft-Walton 四倍压整流 + C11/C12 + R13~R16 + 网面
        # =====================================================================
        # 次级高端 (HV_AC_H): y=218; 次级低端 (HV_GND): y=442 -> 延伸到底部参考总线 y=760
        hv_top_y = 218
        hv_bot_y = 442

        # 2 级 CW 梯形拓扑：
        # 上轨（交流耦合轨）：S2(1135, 218) --[C7]--> N1(1265, 218) --[C9]--> N3(1395, 218)
        # 下轨（直流阶梯轨）：S1(1135, 442) --[C8]--> N2(1330, 442) --[C10]--> N4(1460, 442)
        # 二极管之字形连接：
        #   D7: S1(1200, 442) -> N1(1265, 218)  [阴极朝 N1]
        #   D8: N1(1265, 218) -> N2(1330, 442)  [阴极朝 N2]
        #   D9: N2(1330, 442) -> N3(1395, 218)  [阴极朝 N3]
        #   D10: N3(1395, 218) -> N4(1460, 442) [阴极朝 N4 = +3.5kV]
        # 为清晰美观，将 4 颗二极管画为整齐的斜线或垂直/折线：垂直放置最清爽无歧义！
        # 让我们用标准正交梯形布局：
        #   上轨交流母线 y=218: C7(1165..1245), N1=1260, C9(1275..1355), N3=1370
        #   下轨直流母线 y=442: S1(HV_GND)=1135..1200, C8(1200..1300), N2=1315, C10(1330..1410), N4=1425 (+3.5kV)
        #   D7(向上): x=1260 从 HV_GND(下) 指向 N1(上)? 等等：HV_GND 是 1200，所以用折线连到 x=1230 向上!
        # Let's make exact clean orthogonal CW ladder:
        self.wire([(1135, 218), (1175, 218)], "#b30000")
        self.cap_h(1175, 218, 1255, "C7", "2.2nF/3kV", "#b30000")
        self.wire([(1255, 218), (1295, 218)], "#b30000")
        self.dot(1265, 218, fill="#b30000")
        self.net_label(1265, 210, "N1", fill="#b30000", anchor="middle")

        self.cap_h(1295, 218, 1375, "C9", "2.2nF/3kV", "#b30000")
        self.wire([(1375, 218), (1415, 218)], "#b30000")
        self.dot(1385, 218, fill="#b30000")
        self.net_label(1385, 210, "N3", fill="#b30000", anchor="middle")

        # 下轨直流阶梯 y=442
        self.wire([(1135, 442), (1225, 442)], "#b30000")
        self.dot(1200, 442, fill="#b30000")
        self.cap_h(1225, 442, 1305, "C8", "2.2nF/3kV", "#b30000")
        self.wire([(1305, 442), (1345, 442)], "#b30000")
        self.dot(1325, 442, fill="#b30000")
        self.net_label(1325, 462, "N2 (~1.8kV)", fill="#b30000", anchor="middle")

        self.cap_h(1345, 442, 1425, "C10", "2.2nF/3kV", "#b30000")
        self.wire([(1425, 442), (1475, 442)], "#b30000")
        self.dot(1455, 442, fill="#b30000")
        self.net_label(1475, 434, "HV+ (+3.5kV)", fill="#b91c1c", anchor="start")

        # 4 颗高压快恢复二极管 D7~D10 (2CL71A 4kV)
        # D7: 从 S1(1200, 442) 向上至 (1200, 268) 再向右接 N1(1265, 218) -> 垂直向上画在 x=1200?
        # 为了不和 C7 冲突，让 D7 在 x=1265 垂直向上，底端左折接 1200, 442！
        self.wire([(1200, 442), (1200, 405), (1252, 405)], "#b30000")
        self.diode_v(1252, 265, 405, "D7", "2CL71A", direction="up", side="left", wire_color="#b30000")
        self.wire([(1252, 265), (1252, 218), (1265, 218)], "#b30000")

        # D8: 从 N1(1265, 218) 向下至 N2(1325, 442)
        self.wire([(1265, 218), (1265, 255), (1305, 255)], "#b30000")
        self.diode_v(1305, 255, 395, "D8", "2CL71A", direction="down", side="right", wire_color="#b30000")
        self.wire([(1305, 395), (1305, 442), (1325, 442)], "#b30000")

        # D9: 从 N2(1325, 442) 向上至 N3(1385, 218)
        self.wire([(1325, 442), (1325, 405), (1372, 405)], "#b30000")
        self.diode_v(1372, 265, 405, "D9", "2CL71A", direction="up", side="left", wire_color="#b30000")
        self.wire([(1372, 265), (1372, 218), (1385, 218)], "#b30000")

        # D10: 从 N3(1385, 218) 向下至 N4(1455, 442)
        self.wire([(1385, 218), (1385, 255), (1435, 255)], "#b30000")
        self.diode_v(1435, 255, 395, "D10", "2CL71A", direction="down", side="right", wire_color="#b30000")
        self.wire([(1435, 395), (1435, 442), (1455, 442)], "#b30000")

        # 输出储能电容 C11/C12 (串联等效 11nF/4kV) 与 4×3.9MΩ 均压/泄放网络 (置于模块 4 下半区 y=500..820)
        # HV+ 总线向下延伸至 y=515，HV_GND 总线从 (1170, 442) 向下延伸至 y=820
        self.dot(1170, 442, fill="#b30000")
        self.wire([(1170, 442), (1170, 820), (1535, 820)], "#334155", 2.2)
        self.net_label(1180, 814, "HV_GND (外侧双层安全防护网参考电位)", fill="#334155")

        self.wire([(1455, 442), (1455, 515), (1215, 515)], "#b30000", 2.2)
        self.wire([(1455, 515), (1495, 515)], "#b30000", 2.2)
        self.dot(1455, 515, fill="#b30000")

        # C11 (22nF/2kV) + C12 (22nF/2kV) 串联于 x=1235
        self.dot(1235, 515, fill="#b30000")
        self.cap_v(1235, 515, 665, "C11", "22nF/2kV CBB", side="left", wire_color="#b30000")
        self.cap_v(1235, 665, 820, "C12", "22nF/2kV CBB", side="left", wire_color="#b30000")
        self.dot(1235, 820, fill="#334155")

        # 均压中点连线 HV_MID (y=665) 连接电容中点与泄放电阻中点！
        self.dot(1235, 665, fill="#b30000")
        self.wire([(1235, 665), (1385, 665)], "#d97706", 1.8)
        self.dot(1385, 665, fill="#d97706")
        self.net_label(1310, 660, "HV_MID (1.75kV均压)", fill="#b45309", anchor="middle")

        # 4颗串联高压泄放电阻 R13~R16 (4×3.9MΩ = 15.6MΩ, RI40 1/2W 1.5kV) 于 x=1385
        self.dot(1385, 515, fill="#b30000")
        self.resistor_v(1385, 515, 590, "R13", "3.9MΩ", side="right")
        self.resistor_v(1385, 590, 665, "R14", "3.9MΩ", side="right")
        self.resistor_v(1385, 665, 742, "R15", "3.9MΩ", side="right")
        self.resistor_v(1385, 742, 820, "R16", "3.9MΩ", side="right")
        self.dot(1385, 820, fill="#334155")

        # 输出限流抑弧电阻 R17 (100Ω 1W) -> J2 (HV_OUT 内网) & J3 (HV_GND 外网)
        self.resistor_h(1475, 515, 1535, "R17", "100Ω 1W")
        # J2 / J3 高压输出端子与三层安全网面示意
        self.rect(1535, 495, 84, 345, fill="#fef2f2", stroke="#b91c1c", sw=1.8, rx=5)
        self.text(1577, 518, "J2 (HV+)", size=11, fill="#b91c1c", anchor="middle", weight="bold")
        self.text(1577, 535, "中层内网", size=10.5, fill="#991b1b", anchor="middle", weight="bold")
        self.text(1577, 552, "+3.5kV DC", size=10, fill="#dc2626", anchor="middle")

        # 三层网面剖面图示意
        self.line(1552, 580, 1552, 760, "#475569", 3.0, dash="6,3")  # 外网1
        self.line(1577, 580, 1577, 760, "#dc2626", 3.2)              # 中层高压网
        self.line(1602, 580, 1602, 760, "#475569", 3.0, dash="6,3")  # 外网2
        self.text(1577, 778, "间距 3.2mm", size=9.5, fill="#111", anchor="middle", weight="bold")
        self.text(1577, 796, "J3 (HV_GND)", size=10.5, fill="#334155", anchor="middle", weight="bold")
        self.text(1577, 814, "双层外护网", size=10, fill="#475569", anchor="middle")
        self.text(1577, 830, "防误触", size=9.5, fill="#15803d", anchor="middle")

        # 模块 4 底部安规摘要条
        self.rect(1122, 855, 496, 64, fill="#fef2f2", stroke="#dc2626", sw=1.2, rx=4)
        self.text(1134, 875, "高压安规设计摘要（符合 GB 4706.76 / IEC 60335-2-59）：", size=10.5, fill="#991b1b", weight="bold")
        self.text(1134, 893, "• 储能 E = 67.4 mJ (Q = 38.5 μC < 45 μC)；持续短路电流 < 1.0 mA (限值 < 10 mA)", size=9.8, fill="#333")
        self.text(1134, 910, "• 断电 1 秒残余电压：标称 13.3 V / 最坏容差 28.1 V（国标红线 ≤ 34 V）", size=9.8, fill="#15803d", weight="bold")

        # 底部图签
        self.text(28, 968, "警告：高压区（右侧红色虚线框）工作时存在 3.5kV 直流高压，调试时必须佩戴绝缘防护并用高压探头测量，禁止带电触碰！",
                  size=11.5, fill="#b91c1c", weight="bold")
        self.text(self.w - 28, 968, "仓库: dianwenpai | 文档语言: 简体中文 (zh)", size=10.5, fill="#475569", anchor="end")

        return (
            f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
            f'viewBox="0 0 {self.w} {self.h}">\n'
            + "\n".join(self.els)
            + "\n</svg>\n"
        )


def main() -> None:
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out_dir = os.path.join(root, "hardware")
    os.makedirs(out_dir, exist_ok=True)
    out_svg = os.path.join(out_dir, "schematic.svg")
    svg_text = SchematicSVG().build()
    with open(out_svg, "w", encoding="utf-8") as f:
        f.write(svg_text)
    print(f"已生成矢量原理图：{out_svg} ({len(svg_text)} bytes)")


if __name__ == "__main__":
    main()
