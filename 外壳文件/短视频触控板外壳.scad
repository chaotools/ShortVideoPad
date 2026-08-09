// ============================================================
// ShortVideoPad 短视频辅助触控板 - 3D 打印外壳（OpenSCAD 参数化模型）
// 用法：
//   openscad -D PART=1 -o bottom.stl 短视频触控板外壳.scad
//   openscad -D PART=2 -o top.stl    短视频触控板外壳.scad
// ============================================================

// ---------- 外壳尺寸（mm） ----------
W = 190;           // 外形宽
H = 110;           // 外形深
TOTAL_H = 26;      // 总高
BOTTOM_H = 16;     // 下壳高（容纳 ESP32 排针 + 母对母杜邦插头）
TOP_H = 10;        // 上壳高
TH = 2;            // 壁厚（建议 >= 1.5）
R = 6;             // 外形圆角
MEMBRANE = 0.7;    // 触摸窗口剩余薄膜厚度

// ---------- 可选开孔 ----------
ENABLE_OLED_WINDOW = false;  // true=保留 OLED 窗口（未装 OLED 时保持 false）
ENABLE_SWITCH_SLOT = false;  // true=保留电源开关槽
PART = 0;                    // 0=上下壳一起；1=只导出下壳；2=只导出上壳

EPS = 0.1;

// ---------- 螺丝柱 ----------
SCREWS = [[-90, -50], [90, -50], [-90, 50], [90, 50]];
BOSS_R = 4;        // 螺丝柱半径
BOSS_H = 8;        // 螺丝柱高度
PILOT_R = 0.8;     // M2 自攻导孔半径（直径 1.6mm）
TOP_HOLE_R = 1.1;  // 上壳过孔半径（直径 2.2mm）
CBORE_R = 2.2;     // 沉头半径
CBORE_D = 2.5;     // 沉头深度

// ---------- 开孔 ----------
FSR_W = 75; FSR_H = 95;       // 触摸窗口
FSR_XS = [-52.5, 52.5];       // 左右窗口中心 X
FSR_Y = -2.5;                 // 窗口中心 Y
OLED_W = 24; OLED_H = 16;     // OLED 窗口
USB_W = 14; USB_H = 8; USB_Z = 4.5;   // USB-C 开孔
SW_W = 7; SW_H = 3; SW_Z = 3.5;       // 电源开关槽

// ---------- 基础图元 ----------
module rrect(w, h, r) {
  offset(r = r) square([w - 2 * r, h - 2 * r], center = true);
}

module rprism(w, h, d, r) {
  linear_extrude(height = d) rrect(w, h, r);
}

// ---------- 下壳 ----------
module bottom() {
  difference() {
    rprism(W, H, BOTTOM_H, R);

    // 内部空腔：从顶面开口，底部留 TH 厚
    translate([0, 0, TH])
      rprism(W - 2 * TH, H - 2 * TH, BOTTOM_H - TH + EPS, R - TH);

    // USB-C 开孔（前侧中央）
    translate([0, H / 2 + 3, USB_Z])
      cube([USB_W, USB_H + 6, USB_H], center = true);

    // 电源开关槽（可选）
    if (ENABLE_SWITCH_SLOT)
      translate([-70, H / 2 + 3, SW_Z])
        cube([SW_W, SW_H + 6, SW_H], center = true);
  }

  // 螺丝柱：空腔掏空后再添加，与底板融合
  for (p = SCREWS) {
    translate([p[0], p[1], 0])
      difference() {
        cylinder(h = BOSS_H, r = BOSS_R, $fn = 48);
        translate([0, 0, 1])           // 底部留 1mm，不穿透
          cylinder(h = BOSS_H, r = PILOT_R, $fn = 24);
      }
  }
}

// ---------- 上壳 ----------
module top() {
  difference() {
    rprism(W, H, TOP_H, R);

    // 内部空腔：从底面开口，顶部留 TH 厚
    rprism(W - 2 * TH, H - 2 * TH, TOP_H - TH + EPS, R - TH);

    // 触摸窗口：顶面挖掉 1.3mm，剩余 MEMBRANE 薄膜
    for (x = FSR_XS)
      translate([x, FSR_Y, TOP_H - (TH - MEMBRANE)])
        linear_extrude(height = TH - MEMBRANE + EPS)
          rrect(FSR_W, FSR_H, 3);

    // OLED 窗口（可选）
    if (ENABLE_OLED_WINDOW)
      translate([0, 0, -EPS])
        linear_extrude(height = TOP_H + 2 * EPS)
          rrect(OLED_W, OLED_H, 1);

    // 螺丝过孔
    for (p = SCREWS)
      translate([p[0], p[1], -EPS])
        cylinder(h = TOP_H + 2 * EPS, r = TOP_HOLE_R, $fn = 32);

    // 沉头（螺丝帽沉入顶面）
    for (p = SCREWS)
      translate([p[0], p[1], TOP_H - CBORE_D])
        cylinder(h = CBORE_D + EPS, r = CBORE_R, $fn = 32);
  }
}

// ---------- 输出 ----------
if (PART == 1) {
  bottom();
} else if (PART == 2) {
  top();
} else {
  translate([0, 0, BOTTOM_H]) bottom();
  top();
}
