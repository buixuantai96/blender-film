"""Sửa sau storyboard 1: IK stretch, camera S12, áo mưa, đèn bàn, ống tay, vị trí đồng hồ."""
import pathlib

B = pathlib.Path(__file__).resolve().parent.parent / "build"


def patch(name, pairs):
    p = B / name
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        if old not in s:
            raise SystemExit(f"{name}: not found: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8")
    print(name, len(pairs), "edits")


patch("characters.py", [
    ('offset=0.02 if tag != "HUY" else 0.03, thickness=0.004)', 'offset=0.013 if tag != "HUY" else 0.02, thickness=0.004)'),
    ('        g.data.materials.clear(); g.data.materials.append(mat(f"M_{gname}", col, r))',
     '        g.data.materials.clear(); g.data.materials.append(mat(f"M_{gname}", col, r))\n'
     '        sm = g.modifiers.new("EdgeSmooth", "SMOOTH"); sm.factor = 0.8; sm.iterations = 6  # rìa áo hết nhọn\n'
     '        g.modifiers.move(len(g.modifiers) - 1, 0)'),
    ('hood = sphere(f"{tag}_Hood", coll, hc + Vector((0, R * 0.95, -R * 0.95)), (R * 0.95, R * 0.45, R * 0.55),',
     'hood = sphere(f"{tag}_Hood", coll, hc + Vector((0, R * 0.72, -R * 1.18)), (R * 0.78, R * 0.34, R * 0.36),'),
])

patch("rigpose.py", [
    ('        rig.pose.bones[n]["IK_FK"] = 0.0  # IK',
     '        rig.pose.bones[n]["IK_FK"] = 0.0  # IK\n        rig.pose.bones[n]["IK_Stretch"] = 0.0  # tay không dài ra để với tới'),
])

s = (B / "set.py").read_text(encoding="utf-8")
a, b = s.index("    # đèn bàn có tay đòn"), s.index("    # dụng cụ trên bàn")
s = s[:a] + '''    # đèn bàn: đế, cột đứng, tay ngang, chao đèn úp xuống
    cyl("LampBase", c, (-0.62, 0.95, 0.89), 0.08, 0.025, M["lamp"])
    box("LampPole", c, (-0.62, 0.95, 1.07), (0.022, 0.022, 0.36), M["steel"])
    arm = box("LampArm", c, (-0.47, 0.86, 1.25), (0.36, 0.022, 0.022), M["steel"]); arm.rotation_euler = (0, 0, math.atan2(-0.2, 0.32))
    cyl("LampShade", c, (-0.32, 0.77, 1.21), 0.085, 0.11, M["lamp"])
    sphere("LampBulb", c, (-0.32, 0.77, 1.15), (0.032, 0.032, 0.032), M["glow"], 12, 6)
''' + s[b:]
(B / "set.py").write_text(s, encoding="utf-8")
patch("set.py", [
    ('L("L_BenchLamp", "SPOT", (-0.36, 0.7, 1.24), 120, (1.0, 0.78, 0.52), (0, 0.9, 0), 0.04, (math.radians(75), 0.4))',
     'L("L_BenchLamp", "SPOT", (-0.32, 0.77, 1.14), 140, (1.0, 0.78, 0.52), (0, 0, 0), 0.04, (math.radians(80), 0.45))'),
    ("root.location = (0.02, 0.55, 0.885)", "root.location = (0.06, 0.64, 0.885)"),
])

patch("anim.py", [
    ('("S12_tu",    S(9) - 0.3,   ((-0.15, -0.25, 1.25), (-0.13, -0.2, 1.24)), ((0.0, 1.1, 1.05), (0.0, 1.1, 1.05)), 50)',
     '("S12_tu",    S(9) - 0.3,   ((-0.62, 0.12, 1.28), (-0.6, 0.15, 1.27)), ((0.0, 1.15, 1.08), (0.0, 1.15, 1.08)), 45)'),
    ('("S15_tu",    S(12) - 0.4,  ((0.35, 0.0, 1.15), (0.32, 0.05, 1.18)), ((-0.05, 1.3, 1.25), (-0.05, 1.3, 1.3)), 45)',
     '("S15_tu",    S(12) - 0.4,  ((0.62, 0.18, 1.2), (0.58, 0.22, 1.22)), ((-0.05, 1.25, 1.12), (-0.05, 1.25, 1.16)), 40)'),
    ('("S10_tick",  E(7) + 0.3,   ((0.04, 0.47, 0.99), (0.035, 0.5, 0.975)), ((0.02, 0.55, 0.9), (0.02, 0.55, 0.9)), 70)',
     '("S10_tick",  E(7) + 0.3,   ((0.08, 0.56, 0.99), (0.075, 0.59, 0.975)), ((0.06, 0.64, 0.9), (0.06, 0.64, 0.9)), 70)'),
    ('("S06_hands", S(4) - 0.4,   ((0.25, 0.25, 1.15), (0.2, 0.3, 1.1)), ((0.02, 0.6, 0.9), (0.02, 0.6, 0.9)), 55)',
     '("S06_hands", S(4) - 0.4,   ((0.3, 0.3, 1.15), (0.25, 0.35, 1.1)), ((0.06, 0.68, 0.9), (0.06, 0.68, 0.9)), 55)'),
    ('("S07_shake", S(5) - 1.8,   ((-0.35, 0.3, 1.08), (-0.32, 0.34, 1.06)), ((0.03, 0.62, 0.95), (0.03, 0.62, 0.95)), 50)',
     '("S07_shake", S(5) - 1.8,   ((-0.35, 0.38, 1.1), (-0.32, 0.42, 1.08)), ((0.07, 0.7, 0.95), (0.07, 0.7, 0.95)), 50)'),
    ('("S11_huy",   S(8) - 0.5,   ((0.35, 0.85, 1.25), (0.32, 0.8, 1.25)), ((0.0, -0.1, 1.45), (0.0, -0.1, 1.45)), 45)',
     '("S11_huy",   S(8) - 0.5,   ((0.4, 0.95, 1.28), (0.36, 0.9, 1.28)), ((0.06, 0.06, 1.42), (0.06, 0.06, 1.42)), 45)'),
    ("L=V((0.06, 0.56, 0.92)), R=V((-0.03, 0.6, 0.94))", "L=V((0.12, 0.66, 0.92)), R=V((0.0, 0.7, 0.94))"),
    ("key_hands(TU, f7 - 8, R=V((-0.03, 0.6, 0.94)))", "key_hands(TU, f7 - 8, R=V((0.0, 0.7, 0.94)))"),
    ('tremble(TU, "R", f7 + 8, F(S(5)) - 2, (0.035, 0.56, 0.985), 0.006)', 'tremble(TU, "R", f7 + 8, F(S(5)) - 2, (0.07, 0.66, 0.985), 0.006)'),
    ("key_hands(LI, F(S(7)) + 6, R=V((0.06, 0.58, 0.99)), L=V((0.0, 0.5, 0.92)))", "key_hands(LI, F(S(7)) + 6, R=V((0.09, 0.66, 0.99)), L=V((0.18, 0.62, 0.92)))"),
    ("key_hands(LI, f, R=V((0.06 + 0.004 * math.sin(k), 0.58, 0.985 + 0.004 * (k % 2))))", "key_hands(LI, f, R=V((0.09 + 0.004 * math.sin(k), 0.66, 0.985 + 0.004 * (k % 2))))"),
    ("key_hands(LI, F(E(7)) + 34, R=V((0.38, 0.74, 0.93)), L=V((0.58, 0.74, 0.93)))", "key_hands(LI, F(E(7)) + 8, R=V((0.26, 0.8, 0.93)), L=V((0.44, 0.8, 0.93)))"),
    ("walk(LI, [(1.62, 1.28), (1.0, 1.05), (0.5, 1.1)], f8 - 6, f8 + 18)", "walk(LI, [(1.62, 1.28), (1.0, 1.02), (0.36, 1.08)], f8 - 6, f8 + 18)"),
    ("stool.location = (0.5, 1.22, 0)", "stool.location = (0.36, 1.2, 0)"),
    ("rp.place(LI, (0.5, 1.12, 0), 0, f8 + 22)", "rp.place(LI, (0.36, 1.1, 0), 0, f8 + 22)"),
    ("sit(LI, f8 + 30, (0.5, 1.22))", "sit(LI, f8 + 30, (0.36, 1.2))"),
    ("key_hands(LI, f8 + 30, L=V((0.58, 0.74, 0.93)), R=V((0.38, 0.74, 0.93)))", "key_hands(LI, f8 + 30, L=V((0.44, 0.8, 0.93)), R=V((0.26, 0.8, 0.93)))"),
    ("key_hands(LI, fh - 12, L=V((0.58, 0.74, 0.93)), R=V((0.38, 0.74, 0.93)))", "key_hands(LI, fh - 12, L=V((0.44, 0.8, 0.93)), R=V((0.26, 0.8, 0.93)))"),
    ("key_hands(LI, fh + 8, L=V((0.15, 1.22, 1.3)), R=V((-0.14, 1.02, 1.28)))", "key_hands(LI, fh + 8, L=V((0.14, 1.2, 1.22)), R=V((-0.12, 1.02, 1.2)))"),
    ("(-0.45, -0.35), (0.02, -0.12)], f_door + 2", "(-0.45, -0.3), (0.06, 0.06)], f_door + 2"),
    ("rp.place(HU, (0.02, -0.12, 0), 180, f_door + 60)", "rp.place(HU, (0.06, 0.06, 0), 180, f_door + 60)"),
    ("rp.place(HU, (0.02, -0.12, 0), 180, fb + 26)", "rp.place(HU, (0.06, 0.06, 0), 180, fb + 26)"),
    ("walk(HU, [(0.02, -0.12), (-0.45, -0.4)", "walk(HU, [(0.06, 0.06), (-0.45, -0.4)"),
    ("key_hands(HU, fput - 10, R=V((0.06, 0.4, 0.98)))", "key_hands(HU, fput - 10, R=V((0.08, 0.5, 0.98)))"),
    ("key_hands(HU, fput, R=V((0.04, 0.52, 0.93)))", "key_hands(HU, fput, R=V((0.07, 0.6, 0.93)))"),
    ("key_hands(HU, fput + 18, R=V((0.12, 0.25, 0.92)), L=V((-0.22, 0.25, 0.9)))", "key_hands(HU, fput + 18, R=V((0.16, 0.38, 0.92)), L=V((-0.14, 0.38, 0.92)))"),
    ("key_hands(HU, F(S(8)) + 20, R=V((0.04, 0.5, 0.95)))", "key_hands(HU, F(S(8)) + 20, R=V((0.07, 0.6, 0.95)))"),
    ("key_hands(HU, F(S(8)) + 32, R=V((0.04, 0.4, 1.0)))", "key_hands(HU, F(S(8)) + 32, R=V((0.07, 0.45, 1.0)))"),
    ("key_hands(HU, F(S(8)) + 50, R=V((0.06, -0.02, 1.25)), L=V((-0.1, 0.0, 1.2)))", "key_hands(HU, F(S(8)) + 50, R=V((0.1, 0.16, 1.22)), L=V((-0.06, 0.18, 1.18)))"),
    ("key_hands(HU, F(E(9)) + 10, R=V((0.08, -0.02, 1.22)), L=V((-0.1, 0.0, 1.18)))", "key_hands(HU, F(E(9)) + 10, R=V((0.12, 0.16, 1.2)), L=V((-0.06, 0.18, 1.16)))"),
    ("key_hands(HU, f_door + 62, R=V((0.12, -0.02, 0.98)))",
     "key_hands(HU, f_door + 62, R=V((0.14, 0.2, 0.98)))\n"
     "    key_rot(HU, \"chest\", fput - 10, (0, 0, 0)); key_rot(HU, \"chest\", fput, (22, 0, 0)); key_rot(HU, \"chest\", fput + 20, (6, 0, 0))\n"
     "    key_rot(HU, \"chest\", F(S(8)) + 14, (6, 0, 0)); key_rot(HU, \"chest\", F(S(8)) + 24, (22, 0, 0)); key_rot(HU, \"chest\", F(S(8)) + 44, (0, 0, 0))"),
])
