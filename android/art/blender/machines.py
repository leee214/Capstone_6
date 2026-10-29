"""시연용 설비 3D 모델(공기압축기·송풍기·기어박스)을 Blender로 만들고, 렌더 이미지와 앱용 GLB를 내보낸다.

사용법(Blender 5.2):
  blender --background --python machines.py -- <compressor|fan|gearbox> <출력 폴더> [--samples 96] [--preview]

출력
  <machine>.png        카탈로그 렌더(연회색 배경, 1600×1200)
  <machine>.glb        앱 3D 뷰어용 모델(녹음 지점 노드 'rec_point' 포함)
  <machine>_pin.json   렌더 이미지에서 녹음 지점의 화면 좌표(0~1)
단위는 m. X = 설비 길이 방향, Y = 깊이(앞쪽이 −Y), Z = 위.
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Vector

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['compressor', '.']
MACHINE, OUT = argv[0], Path(argv[1])
SPOT = '--spot' in argv
TAG = '--tag' in argv
SAMPLES = int(argv[argv.index('--samples') + 1]) if '--samples' in argv else 96
PREVIEW = '--preview' in argv
OUT.mkdir(parents=True, exist_ok=True)

# ───────────────────────── 장면 초기화 ─────────────────────────
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
MACHINE_OBJS = []


def mat(name, color, metallic=0.0, rough=0.5, coat=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*color, 1.0)
    p.inputs['Metallic'].default_value = metallic
    p.inputs['Roughness'].default_value = rough
    if coat and 'Coat Weight' in p.inputs:
        p.inputs['Coat Weight'].default_value = coat
        p.inputs['Coat Roughness'].default_value = 0.25
    m.diffuse_color = (*color, 1.0)
    return m


def srgb(h):
    """#RRGGBB → 선형 RGB."""
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


PAINT = mat('paint', srgb('#3B5573'), 0.12, 0.46, coat=0.22)
PAINT_DARK = mat('paint_dark', srgb('#2C405A'), 0.12, 0.5, coat=0.18)
STEEL = mat('steel', srgb('#B9C0C8'), 1.0, 0.28)
STEEL_DARK = mat('steel_dark', srgb('#5B636D'), 1.0, 0.38)
CAST = mat('cast_black', srgb('#2A2E33'), 0.4, 0.55)
RUBBER = mat('rubber', srgb('#141618'), 0.0, 0.75)
BRASS = mat('brass', srgb('#C9A24A'), 1.0, 0.3)
COPPER = mat('copper', srgb('#B86B3E'), 1.0, 0.33)
GLASS = mat('gauge_face', srgb('#F4F5F2'), 0.0, 0.2)
SIGHT = mat('sight_glass', srgb('#C7A23A'), 0.0, 0.1)
def paint_texture(m, scale=180.0, strength=0.06):
    nt = m.node_tree
    n = nt.nodes
    p = n.get('Principled BSDF')
    tex = n.new('ShaderNodeTexNoise'); tex.inputs['Scale'].default_value = scale; tex.inputs['Detail'].default_value = 8
    bump = n.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = strength; bump.inputs['Distance'].default_value = 0.002
    nt.links.new(tex.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], p.inputs['Normal'])
    smudge = n.new('ShaderNodeTexNoise'); smudge.inputs['Scale'].default_value = 6; smudge.inputs['Detail'].default_value = 4
    ramp = n.new('ShaderNodeMapRange'); ramp.inputs['To Min'].default_value = p.inputs['Roughness'].default_value - 0.08; ramp.inputs['To Max'].default_value = p.inputs['Roughness'].default_value + 0.16
    nt.links.new(smudge.outputs['Fac'], ramp.inputs['Value']); nt.links.new(ramp.outputs['Result'], p.inputs['Roughness'])


for _m in (PAINT, PAINT_DARK):
    paint_texture(_m)
RENDER_ONLY = []  # 렌더에만 쓰는 물체(GLB에서는 뺀다: 앱 3D에서 안쪽이 보이도록)


def mesh_mat(name, color, pitch=0.03, wire=0.11):
    """마름모 철망: 물체 좌표 기준 45° 격자, 철사 부분만 불투명."""
    m = mat(name, color, 0.6, 0.45)
    nt = m.node_tree
    n = nt.nodes
    p = n.get('Principled BSDF')
    out = n.get('Material Output')
    tc = n.new('ShaderNodeTexCoord')
    rot = n.new('ShaderNodeVectorRotate')
    rot.rotation_type = 'Y_AXIS'
    rot.inputs['Angle'].default_value = math.radians(45)
    sep = n.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], rot.inputs['Vector'])
    nt.links.new(rot.outputs['Vector'], sep.inputs['Vector'])
    masks = []
    for axis in ('X', 'Z'):
        mul = n.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = 1 / pitch
        fr = n.new('ShaderNodeMath'); fr.operation = 'FRACT'
        lt = n.new('ShaderNodeMath'); lt.operation = 'LESS_THAN'; lt.inputs[1].default_value = wire
        nt.links.new(sep.outputs[axis], mul.inputs[0]); nt.links.new(mul.outputs[0], fr.inputs[0]); nt.links.new(fr.outputs[0], lt.inputs[0])
        masks.append(lt)
    mx = n.new('ShaderNodeMath'); mx.operation = 'MAXIMUM'
    nt.links.new(masks[0].outputs[0], mx.inputs[0]); nt.links.new(masks[1].outputs[0], mx.inputs[1])
    tr = n.new('ShaderNodeBsdfTransparent')
    mix = n.new('ShaderNodeMixShader')
    nt.links.new(mx.outputs[0], mix.inputs['Fac'])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(p.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])
    return m



def finish(obj, material, bevel=0.0, segments=3, smooth=True, angle=35):
    obj.data.materials.clear()
    obj.data.materials.append(material)
    if bevel > 0:
        b = obj.modifiers.new('bevel', 'BEVEL')
        b.width = bevel
        b.segments = segments
        b.limit_method = 'ANGLE'
        b.angle_limit = math.radians(angle)
        b.harden_normals = False
    if smooth:
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        try:
            bpy.ops.object.shade_smooth_by_angle(angle=math.radians(angle))
        except Exception:
            bpy.ops.object.shade_smooth()
        obj.select_set(False)
    MACHINE_OBJS.append(obj)
    return obj


def cyl(r, depth, loc, rot=(0, 0, 0), m=PAINT, verts=48, bevel=0.0, name='cyl'):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    return finish(o, m, bevel)


def box(size, loc, rot=(0, 0, 0), m=PAINT, bevel=0.004, name='box'):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    o.name = name
    return finish(o, m, bevel)


def sphere(r, loc, scale=(1, 1, 1), m=PAINT, name='sph'):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=r, location=loc)
    o = bpy.context.active_object
    o.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    o.name = name
    return finish(o, m)


def torus(major, minor, loc, rot=(0, 0, 0), m=PAINT, name='torus'):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, location=loc, rotation=rot, major_segments=72, minor_segments=18)
    o = bpy.context.active_object
    o.name = name
    return finish(o, m)


def bolt(loc, axis='Z', r=0.008, h=0.008, m=STEEL):
    rot = {'Z': (0, 0, 0), 'Y': (math.pi / 2, 0, 0), 'X': (0, math.pi / 2, 0)}[axis]
    return cyl(r, h, loc, rot, m, verts=6, bevel=0.0015, name='bolt')


def tube(points, radius, m=COPPER, name='tube'):
    """점들을 잇는 부드러운 관(커브 + 두께)."""
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = radius
    cu.bevel_resolution = 6
    cu.use_fill_caps = True
    sp = cu.splines.new('BEZIER')
    sp.bezier_points.add(len(points) - 1)
    for bp, p in zip(sp.bezier_points, points):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = 'AUTO'
    o = bpy.data.objects.new(name, cu)
    scene.collection.objects.link(o)
    o.data.materials.append(m)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.convert(target='MESH')
    o.select_set(False)
    MACHINE_OBJS.append(o)
    return o


def hull_plate(circles, thickness, y, m=PAINT, name='plate'):
    """XZ 평면의 원 여러 개를 감싸는 판(벨트 가드 등). circles = [(x, z, r), ...]."""
    bm = bmesh.new()
    for (x, z, r) in circles:
        for k in range(64):
            a = 2 * math.pi * k / 64
            bm.verts.new((x + r * math.cos(a), y, z + r * math.sin(a)))
    bmesh.ops.convex_hull(bm, input=bm.verts)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.dissolve_limited()
    bpy.ops.object.mode_set(mode='OBJECT')
    o.select_set(False)
    s = o.modifiers.new('solid', 'SOLIDIFY')
    s.thickness = thickness
    return finish(o, m, bevel=0.003, angle=60)


def fins_ring(center, r_in, r_out, count, pitch, thick, axis='Z', m=PAINT, square=False):
    """냉각 핀(원판 또는 각진 판) 묶음."""
    for i in range(count):
        off = (i - (count - 1) / 2) * pitch
        if axis == 'Z':
            loc = (center[0], center[1], center[2] + off)
            if square:
                box((r_out * 2, r_out * 2, thick), loc, m=m, bevel=0.003, name='fin')
            else:
                cyl(r_out, thick, loc, m=m, verts=48, bevel=0.002, name='fin')
        else:
            loc = (center[0], center[1] + off, center[2]) if axis == 'Y' else (center[0] + off, center[1], center[2])
            rot = (math.pi / 2, 0, 0) if axis == 'Y' else (0, math.pi / 2, 0)
            cyl(r_out, thick, loc, rot, m=m, verts=48, bevel=0.002, name='fin')


def motor(loc, length, r, axis='Y', m=PAINT, foot_z=None, name='motor'):
    """냉각 리브가 있는 전동기(TEFC). axis = 축 방향."""
    x, y, z = loc
    rot = (math.pi / 2, 0, 0) if axis == 'Y' else (0, math.pi / 2, 0)
    cyl(r, length, loc, rot, m, verts=64, bevel=0.008, name=name)
    # 리브: 원통 둘레의 얇은 판
    for k in range(18):
        a = 2 * math.pi * k / 18
        if a > math.pi * 1.15 and a < math.pi * 1.85:
            continue  # 아래쪽(발판 쪽)은 비움
        if axis == 'Y':
            p = (x + (r + 0.008) * math.cos(a), y, z + (r + 0.008) * math.sin(a))
            box((0.012, length * 0.86, 0.018), p, (0, -a, 0), m, bevel=0.002, name='rib')
        else:
            p = (x, y + (r + 0.008) * math.cos(a), z + (r + 0.008) * math.sin(a))
            box((length * 0.86, 0.012, 0.018), p, (a, 0, 0), m, bevel=0.002, name='rib')
    # 팬 커버(뒤쪽 캡)
    if axis == 'Y':
        cyl(r * 1.02, length * 0.22, (x, y + length * 0.55, z), rot, m, verts=64, bevel=0.01, name='fancover')
        cyl(r * 0.92, length * 0.1, (x, y - length * 0.52, z), rot, m, verts=64, bevel=0.006, name='endshield')
        cyl(r * 0.16, length * 0.25, (x, y - length * 0.62, z), rot, STEEL, verts=32, name='shaft')
        box((r * 0.9, r * 0.8, r * 0.55), (x, y - length * 0.05, z + r + r * 0.25), m=m, bevel=0.006, name='terminal_box')
    else:
        cyl(r * 1.02, length * 0.22, (x + length * 0.55, y, z), rot, m, verts=64, bevel=0.01, name='fancover')
        cyl(r * 0.92, length * 0.1, (x - length * 0.52, y, z), rot, m, verts=64, bevel=0.006, name='endshield')
        box((r * 0.8, r * 0.9, r * 0.55), (x + length * 0.05, y, z + r + r * 0.25), m=m, bevel=0.006, name='terminal_box')
    if foot_z is not None:
        fz = (z - r + foot_z) / 2
        h = (z - r) - foot_z + 0.03
        if axis == 'Y':
            for dy in (-length * 0.3, length * 0.3):
                box((r * 1.6, 0.05, h), (x, y + dy, fz + 0.015), m=m, bevel=0.004, name='foot')
        else:
            for dx in (-length * 0.3, length * 0.3):
                box((0.05, r * 1.6, h), (x + dx, y, fz + 0.015), m=m, bevel=0.004, name='foot')


# ───────────────────────── 공기압축기 ─────────────────────────

def build_compressor():
    tank_r, tank_len, tz = 0.25, 1.15, 0.40
    # 공기 탱크(타원 끝판)
    cyl(tank_r, tank_len, (0, 0, tz), (0, math.pi / 2, 0), PAINT, verts=96, name='tank')
    for sx in (-1, 1):
        sphere(tank_r, (sx * tank_len / 2, 0, tz), (0.45, 1, 1), PAINT, name='tank_head')
    # 원주 용접선
    for sx in (-1, 1):
        torus(tank_r + 0.001, 0.004, (sx * tank_len / 2, 0, tz), (0, math.pi / 2, 0), PAINT_DARK, name='weld')
    # 받침 다리 + 고무 패드
    for sx in (-0.38, 0.38):
        box((0.07, 0.42, 0.04), (sx, 0, 0.02), m=PAINT_DARK, name='skid')
        box((0.05, 0.08, 0.17), (sx, -0.15, 0.12), m=PAINT_DARK, name='leg')
        box((0.05, 0.08, 0.17), (sx, 0.15, 0.12), m=PAINT_DARK, name='leg')
        for sy in (-0.17, 0.17):
            cyl(0.03, 0.016, (sx, sy, 0.008), m=RUBBER, verts=32, name='pad')
    # 상판(펌프·모터 받침)
    box((0.95, 0.40, 0.025), (0, 0, tz + tank_r + 0.005), m=PAINT_DARK, bevel=0.005, name='deck')
    for sx in (-0.42, 0.0, 0.42):
        box((0.04, 0.30, 0.06), (sx, 0, tz + tank_r - 0.03), m=PAINT_DARK, name='saddle')
    deck_z = tz + tank_r + 0.018

    # 압축기 펌프(크랭크실 + 냉각핀 실린더 + 헤드)
    px = -0.26
    box((0.30, 0.26, 0.20), (px, 0.02, deck_z + 0.10), m=PAINT, bevel=0.018, name='crankcase')
    cyl(0.07, 0.012, (px, -0.115, deck_z + 0.10), (math.pi / 2, 0, 0), PAINT_DARK, bevel=0.003, name='bearing_cap')
    for k in range(6):
        a = 2 * math.pi * k / 6
        bolt((px + 0.055 * math.cos(a), -0.124, deck_z + 0.10 + 0.055 * math.sin(a)), 'Y', r=0.006)
    cyl_z0 = deck_z + 0.20
    cyl(0.085, 0.22, (px, 0.02, cyl_z0 + 0.11), m=PAINT, verts=48, name='cylinder')
    for i in range(9):
        box((0.25, 0.23, 0.011), (px, 0.02, cyl_z0 + 0.02 + i * 0.022), m=PAINT, bevel=0.004, name='fin')
    head_z = cyl_z0 + 0.235
    box((0.27, 0.25, 0.05), (px, 0.02, head_z), m=PAINT, bevel=0.012, name='head_base')
    box((0.22, 0.20, 0.045), (px, 0.02, head_z + 0.045), m=PAINT, bevel=0.012, name='valve_cover')
    for i in range(5):
        box((0.20, 0.008, 0.03), (px, -0.06 + i * 0.035, head_z + 0.08), m=PAINT, bevel=0.003, name='head_fin')
    for sx in (-0.11, 0.11):
        for sy in (-0.09, 0.13):
            bolt((px + sx, sy, head_z + 0.03), 'Z', r=0.009, h=0.03)
    # 흡입 필터
    cyl(0.055, 0.11, (px - 0.17, 0.02, head_z + 0.02), m=CAST, verts=48, bevel=0.008, name='intake_filter')
    cyl(0.06, 0.02, (px - 0.17, 0.02, head_z + 0.085), m=CAST, verts=48, bevel=0.006, name='filter_cap')
    bolt((px - 0.17, 0.02, head_z + 0.1), 'Z', r=0.01, h=0.015)
    cyl(0.018, 0.06, (px - 0.135, 0.02, head_z + 0.0), (0, math.pi / 2, 0), BRASS, verts=6, name='filter_nipple')
    # 토출관(구리) 헤드 → 탱크
    tube([(px + 0.13, 0.08, head_z), (px + 0.20, 0.10, head_z - 0.05), (px + 0.22, 0.12, deck_z + 0.08), (px + 0.20, 0.13, deck_z + 0.01)], 0.012, COPPER, 'discharge')
    cyl(0.02, 0.03, (px + 0.20, 0.13, deck_z + 0.005), m=BRASS, verts=6, name='fitting')

    # 플라이휠(앞쪽, Y−)
    fy = -0.20
    fz = deck_z + 0.20
    torus(0.205, 0.022, (px, fy, fz), (math.pi / 2, 0, 0), PAINT, name='flywheel_rim')
    cyl(0.215, 0.045, (px, fy, fz), (math.pi / 2, 0, 0), PAINT, verts=96, name='flywheel_band')
    cyl(0.19, 0.05, (px, fy, fz), (math.pi / 2, 0, 0), PAINT_DARK, verts=96, name='flywheel_inner')
    cyl(0.045, 0.07, (px, fy, fz), (math.pi / 2, 0, 0), PAINT, verts=48, bevel=0.005, name='hub')
    for k in range(6):
        a = 2 * math.pi * k / 6 + 0.2
        box((0.17, 0.025, 0.03), (px + 0.105 * math.cos(a), fy - 0.01, fz + 0.105 * math.sin(a)), (0, -a, 0), PAINT, bevel=0.006, name='spoke')

    # 전동기 + 풀리
    mx = 0.27
    mz = deck_z + 0.13
    motor((mx, 0.05, mz), 0.34, 0.115, 'Y', PAINT, foot_z=deck_z, name='motor')
    cyl(0.06, 0.04, (mx, fy, mz), (math.pi / 2, 0, 0), PAINT_DARK, verts=48, bevel=0.004, name='pulley')

    # 벨트 가드(타공망 느낌: 테두리 판 + 반투명 망)
    guard_y = fy - 0.045
    front = hull_plate([(px, fz, 0.262), (mx, mz, 0.105)], 0.003, guard_y - 0.07, mesh_mat('guard_mesh', srgb('#24384F')), 'belt_guard_front')
    RENDER_ONLY.append(front)
    # 둘레 테두리(속이 빈 띠): 큰 판에서 작은 판을 빼는 대신 얇은 링 두 개 + 띠
    outer = hull_plate([(px, fz, 0.268), (mx, mz, 0.111)], 0.07, guard_y + 0.0, PAINT, 'belt_guard_band')
    outer.modifiers['solid'].thickness = -0.07
    inner_cut = hull_plate([(px, fz, 0.248), (mx, mz, 0.092)], 0.2, guard_y + 0.06, PAINT, 'cut')
    MACHINE_OBJS.remove(inner_cut)
    inner_cut.modifiers['solid'].thickness = -0.2
    bpy.context.view_layer.objects.active = inner_cut
    inner_cut.select_set(True); bpy.ops.object.modifier_apply(modifier='solid'); inner_cut.select_set(False)
    bo = outer.modifiers.new('hollow', 'BOOLEAN'); bo.operation = 'DIFFERENCE'; bo.object = inner_cut; bo.solver = 'EXACT'
    inner_cut.hide_render = True; inner_cut.hide_viewport = True
    # 벨트
    tube([(px, fy - 0.01, fz + 0.205), (mx, fy - 0.01, mz + 0.06)], 0.009, RUBBER, 'belt_top')
    tube([(px, fy - 0.01, fz - 0.205), (mx, fy - 0.01, mz - 0.06)], 0.009, RUBBER, 'belt_bottom')

    # 압력계 + 압력 스위치 + 안전밸브 + 드레인
    gx, gy, gz = 0.47, -0.17, tz + tank_r + 0.09
    cyl(0.012, 0.09, (gx, gy, gz - 0.045), m=BRASS, verts=12, name='gauge_stem')
    cyl(0.045, 0.03, (gx, gy - 0.015, gz + 0.02), (math.pi / 2, 0, 0), STEEL, verts=64, bevel=0.004, name='gauge_body')
    cyl(0.039, 0.004, (gx, gy - 0.031, gz + 0.02), (math.pi / 2, 0, 0), GLASS, verts=64, name='gauge_face')
    box((0.003, 0.002, 0.03), (gx + 0.008, gy - 0.034, gz + 0.03), (0, 0.5, 0), CAST, bevel=0.0, name='needle')
    box((0.09, 0.07, 0.11), (0.45, 0.12, deck_z + 0.06), m=CAST, bevel=0.01, name='pressure_switch')
    cyl(0.014, 0.08, (0.36, 0.14, deck_z + 0.04), m=BRASS, verts=12, name='safety_valve')
    cyl(0.016, 0.05, (0.3, -0.05, tz - tank_r - 0.02), m=BRASS, verts=6, name='drain_valve')
    cyl(0.03, 0.01, (0.3, -0.05, tz - tank_r - 0.05), (0, math.pi / 2, 0), CAST, verts=24, name='drain_handle')

    box((0.16, 0.004, 0.09), (-0.05, -tank_r - 0.001, tz + 0.02), m=STEEL, bevel=0.002, name='nameplate')
    for sx in (-0.07, 0.07):
        for sz in (-0.035, 0.035):
            bolt((-0.05 + sx, -tank_r - 0.004, tz + 0.02 + sz), 'Y', r=0.004, h=0.004)
    cyl(0.022, 0.07, (0.07, 0.15, deck_z + 0.03), (0, math.pi / 2, 0), BRASS, verts=6, name='check_valve')
    tube([(0.11, 0.15, deck_z + 0.03), (0.30, 0.14, deck_z + 0.05), (0.40, 0.12, deck_z + 0.05)], 0.006, COPPER, 'unloader')
    rec = Vector((px, 0.02, head_z + 0.075))  # 흡입 밸브 커버 위
    rec_normal = Vector((0, -0.6, 0.8)).normalized()
    cam = dict(loc=(1.9, -2.7, 1.35), target=(0.0, 0.0, 0.55), lens=62)
    return rec, rec_normal, cam


# ───────────────────────── 원심 송풍기 ─────────────────────────

def volute_mesh(cx, cz, y0, width, r0, r1, outlet_h):
    """나선형 케이싱: 반지름이 r0 → r1로 커지는 측판 2장 + 둘레판, 위쪽으로 토출구."""
    bm = bmesh.new()
    n = 120
    prof = []
    for k in range(n + 1):
        t = k / n
        a = math.radians(90) - t * math.radians(330)  # 위(토출구 쪽)에서 시작해 시계 방향
        r = r0 + (r1 - r0) * t
        prof.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    # 토출구까지 직선 연장
    last = prof[-1]
    prof.append((last[0], cz + outlet_h))
    prof.append((cx, cz + outlet_h))
    ring_front, ring_back = [], []
    for (x, z) in prof:
        ring_front.append(bm.verts.new((x, y0 - width / 2, z)))
        ring_back.append(bm.verts.new((x, y0 + width / 2, z)))
    c_front = bm.verts.new((cx, y0 - width / 2, cz))
    c_back = bm.verts.new((cx, y0 + width / 2, cz))
    for i in range(len(prof) - 1):
        bm.faces.new((ring_front[i], ring_front[i + 1], ring_back[i + 1], ring_back[i]))
        bm.faces.new((c_front, ring_front[i + 1], ring_front[i]))
        bm.faces.new((c_back, ring_back[i], ring_back[i + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new('volute')
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new('volute', me)
    scene.collection.objects.link(o)
    s = o.modifiers.new('solid', 'SOLIDIFY')
    s.thickness = 0.008
    return finish(o, PAINT, bevel=0.006, angle=50)


def build_fan():
    base_z = 0.10
    # 베이스 프레임(ㄷ형강) + 방진 마운트
    for sy in (-0.24, 0.24):
        box((1.15, 0.07, 0.10), (0.12, sy, base_z - 0.02), m=PAINT_DARK, bevel=0.004, name='rail')
    for sx in (-0.38, 0.12, 0.62):
        box((0.06, 0.50, 0.06), (sx, 0, base_z - 0.03), m=PAINT_DARK, bevel=0.004, name='cross')
    for sx in (-0.42, 0.66):
        for sy in (-0.28, 0.28):
            box((0.12, 0.12, 0.012), (sx, sy, 0.006), m=PAINT_DARK, name='mount_plate')
            cyl(0.045, 0.05, (sx, sy, 0.035), m=RUBBER, verts=32, bevel=0.006, name='mount_rubber')
            box((0.10, 0.10, 0.01), (sx, sy, 0.065), m=PAINT_DARK, name='mount_top')
            bolt((sx, sy, 0.075), 'Z', r=0.012, h=0.02)
    # 볼류트 케이싱
    cx, cz = -0.12, 0.62
    width = 0.34
    volute_mesh(cx, cz, 0.0, width, 0.36, 0.50, 0.70)
    # 토출 플랜지(사각)
    duct_x0 = cx + 0.50 * math.cos(math.radians(120))
    ox = (duct_x0 + cx) / 2
    box((abs(cx - duct_x0) + 0.08, width + 0.08, 0.035), (ox, 0.0, cz + 0.70 + 0.015), m=PAINT, bevel=0.006, name='outlet_flange')
    for sx in (-0.13, 0.0, 0.13):
        for sy in (-0.19, 0.19):
            bolt((ox + sx, sy, cz + 0.735), 'Z', r=0.009, h=0.014)
    # 흡입구(앞쪽 Y−): 링 + 보호망 + 날개
    iy = -width / 2 - 0.02
    torus(0.24, 0.025, (cx, iy, cz), (math.pi / 2, 0, 0), PAINT, name='inlet_ring')
    cyl(0.27, 0.03, (cx, iy + 0.01, cz), (math.pi / 2, 0, 0), PAINT, verts=96, bevel=0.006, name='inlet_flange')
    for k in range(8):
        a = 2 * math.pi * k / 8
        bolt((cx + 0.255 * math.cos(a), iy - 0.008, cz + 0.255 * math.sin(a)), 'Y', r=0.01)
    grille = mat('grille', srgb('#A9B2BC'), 1.0, 0.35)
    for rr in (0.05, 0.10, 0.15, 0.20):
        torus(rr, 0.004, (cx, iy - 0.03, cz), (math.pi / 2, 0, 0), grille, name='grille_ring')
    for k in range(8):
        a = math.pi * k / 8
        box((0.44, 0.006, 0.006), (cx, iy - 0.03, cz), (0, -a, 0), grille, bevel=0.0, name='grille_spoke')
    cyl(0.22, 0.02, (cx, iy + 0.06, cz), (math.pi / 2, 0, 0), CAST, verts=64, name='inlet_dark')
    for k in range(10):
        a = 2 * math.pi * k / 10
        box((0.14, 0.012, 0.05), (cx + 0.12 * math.cos(a), iy + 0.09, cz + 0.12 * math.sin(a)), (0, -a - 0.5, 0), STEEL_DARK, bevel=0.002, name='blade')
    # 베어링 받침 + 축 + 커플링 + 전동기(뒤쪽 X+ 방향으로 직결)
    box((0.26, 0.16, 0.36), (cx + 0.40, 0, base_z + 0.20), m=PAINT, bevel=0.012, name='pedestal')
    cyl(0.09, 0.10, (cx + 0.40, 0, cz), (0, math.pi / 2, 0), PAINT, verts=48, bevel=0.008, name='bearing_housing')
    cyl(0.03, 0.22, (cx + 0.53, 0, cz), (0, math.pi / 2, 0), STEEL, verts=32, name='shaft')
    cyl(0.07, 0.08, (cx + 0.62, 0, cz), (0, math.pi / 2, 0), PAINT_DARK, verts=48, bevel=0.006, name='coupling')
    motor((cx + 0.86, 0, cz), 0.40, 0.14, 'X', PAINT, foot_z=base_z + 0.03, name='motor')
    rec = Vector((cx, iy - 0.05, cz))
    rec_normal = Vector((0, -1, 0))
    cam = dict(loc=(-1.95, -2.5, 1.55), target=(0.12, 0.0, 0.52), lens=60)
    return rec, rec_normal, cam


# ───────────────────────── 기어박스(감속기) ─────────────────────────

def build_gearbox():
    base_z = 0.04
    box((1.25, 0.42, 0.04), (0.20, 0, base_z / 2), m=PAINT_DARK, bevel=0.006, name='base_plate')
    for sx in (-0.33, 0.15, 0.73):
        for sy in (-0.17, 0.17):
            bolt((sx, sy, base_z + 0.006), 'Z', r=0.012, h=0.016)
    # 하우징: 아래 몸체 + 위 몸체 + 리브 + 점검 커버
    hx, hz = -0.12, base_z + 0.24
    box((0.42, 0.34, 0.30), (hx, 0, base_z + 0.15), m=PAINT, bevel=0.025, name='housing_lower')
    box((0.38, 0.30, 0.17), (hx, 0, base_z + 0.385), m=PAINT, bevel=0.03, name='housing_upper')
    box((0.46, 0.38, 0.02), (hx, 0, base_z + 0.30), m=PAINT, bevel=0.006, name='split_flange')
    for sx in (-0.2, -0.07, 0.07, 0.2):
        for sy in (-0.18, 0.18):
            bolt((hx + sx, sy, base_z + 0.315), 'Z', r=0.008, h=0.016)
    for sy in (-0.172, 0.172):
        for sx in (-0.14, 0.0, 0.14):
            box((0.018, 0.02, 0.26), (hx + sx, sy, base_z + 0.15), m=PAINT, bevel=0.005, name='rib')
    box((0.20, 0.012, 0.15), (hx + 0.06, -0.176, base_z + 0.16), m=PAINT, bevel=0.008, name='inspection_cover')
    for sx in (-0.08, 0.08):
        for sz in (-0.06, 0.06):
            bolt((hx + 0.06 + sx, -0.186, base_z + 0.16 + sz), 'Y', r=0.008)
    cyl(0.022, 0.012, (hx - 0.11, -0.176, base_z + 0.09), (math.pi / 2, 0, 0), BRASS, verts=32, name='sight_ring')
    cyl(0.016, 0.014, (hx - 0.11, -0.178, base_z + 0.09), (math.pi / 2, 0, 0), SIGHT, verts=32, name='sight_glass')
    cyl(0.018, 0.03, (hx, 0, base_z + 0.485), m=BRASS, verts=24, bevel=0.003, name='breather')
    # 출력축(왼쪽, X−) + 키홈
    cyl(0.12, 0.05, (hx - 0.23, 0, hz), (0, math.pi / 2, 0), PAINT, verts=64, bevel=0.008, name='output_bearing')
    cyl(0.055, 0.22, (hx - 0.36, 0, hz), (0, math.pi / 2, 0), STEEL, verts=64, bevel=0.003, name='output_shaft')
    box((0.12, 0.016, 0.012), (hx - 0.40, 0, hz + 0.054), m=STEEL_DARK, bevel=0.001, name='key')
    for k in range(6):
        a = 2 * math.pi * k / 6
        bolt((hx - 0.26, 0.095 * math.cos(a), hz + 0.095 * math.sin(a)), 'X', r=0.008)
    # 입력측 어댑터 + 커플링 + 전동기(X+)
    cyl(0.11, 0.10, (hx + 0.26, 0, hz), (0, math.pi / 2, 0), PAINT, verts=64, bevel=0.01, name='adapter')
    cyl(0.12, 0.08, (hx + 0.36, 0, hz), (0, math.pi / 2, 0), PAINT_DARK, verts=64, bevel=0.008, name='coupling')
    for k in range(8):
        a = 2 * math.pi * k / 8
        bolt((hx + 0.36, 0.1 * math.cos(a), hz + 0.1 * math.sin(a)), 'X', r=0.008, h=0.09)
    motor((hx + 0.62, 0, hz), 0.40, 0.13, 'X', PAINT, foot_z=base_z, name='motor')
    rec = Vector((hx + 0.02, -0.12, base_z + 0.47))  # 위 하우징 앞쪽 상단
    rec_normal = Vector((0, -0.7, 0.7)).normalized()
    cam = dict(loc=(-1.6, -2.2, 1.25), target=(0.12, 0.0, 0.25), lens=62)
    return rec, rec_normal, cam


# ───────────────────────── 스튜디오·렌더·내보내기 ─────────────────────────

def studio(cam_cfg):
    bg = srgb('#EEF1F5')
    floor_m = mat('backdrop', bg, 0.0, 0.85)
    # 곡면 배경(사이클로라마)
    bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, 0))
    fl = bpy.context.active_object
    fl.name = 'backdrop'
    fl.data.materials.append(floor_m)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.subdivide(number_cuts=40)
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.shade_smooth()
    fl.is_shadow_catcher = True
    world = bpy.data.worlds.new('world')
    scene.world = world
    try:
        world.use_nodes = True
    except Exception:
        pass
    world.node_tree.nodes['Background'].inputs[0].default_value = (*bg, 1)
    world.node_tree.nodes['Background'].inputs[1].default_value = 0.35

    def area(name, loc, energy, size, rot):
        ld = bpy.data.lights.new(name, 'AREA')
        ld.energy = energy
        ld.size = size
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = Euler(rot)
        scene.collection.objects.link(lo)

    area('key', (-2.5, -2.5, 3.2), 260, 3.0, (math.radians(50), 0, math.radians(-45)))
    area('fill', (3.0, -1.8, 1.8), 90, 3.5, (math.radians(65), 0, math.radians(55)))
    area('rim', (0.5, 3.0, 2.6), 220, 2.5, (math.radians(-55), 0, math.radians(180)))
    area('top', (0, 0, 4.0), 80, 4.0, (0, 0, 0))

    cd = bpy.data.cameras.new('cam')
    cd.lens = cam_cfg['lens']
    co = bpy.data.objects.new('cam', cd)
    scene.collection.objects.link(co)
    pts = [o.matrix_world @ Vector(c) for o in MACHINE_OBJS for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    center = (lo + hi) / 2
    radius = (hi - lo).length / 2
    view = (Vector(cam_cfg['loc']) - Vector(cam_cfg['target'])).normalized()
    fov = 2 * math.atan(36 / 2 / cam_cfg['lens'])
    dist = radius / math.sin(fov * 0.75 / 2) * 0.84
    co.location = center + view * dist
    co.rotation_euler = (-view).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = co
    return co


def setup_render():
    r = scene.render
    r.engine = 'CYCLES'
    r.resolution_x, r.resolution_y = (800, 600) if PREVIEW else (1600, 1200)
    r.resolution_percentage = 100
    r.film_transparent = True
    r.image_settings.color_mode = 'RGBA'
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    scene.cycles.samples = 24 if PREVIEW else SAMPLES
    scene.cycles.use_denoising = True
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'ONEAPI'
        prefs.get_devices()
        gpus = [d for d in prefs.devices if d.type == 'ONEAPI']
        for d in prefs.devices:
            d.use = d.type == 'ONEAPI'
        scene.cycles.device = 'GPU' if gpus else 'CPU'
    except Exception:
        scene.cycles.device = 'CPU'
    print('cycles device', scene.cycles.device)


def environment():
    """근접 사진용 공장 배경: 에폭시 바닥, 벽, 배관, 다른 설비 실루엣. 피사계 심도로 흐리게 보인다."""
    floor = mat('epoxy_floor', srgb('#8E9A93'), 0.0, 0.35)
    paint_texture(floor, scale=40, strength=0.02)
    bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 0, 0))
    bpy.context.active_object.data.materials.append(floor)
    wall = mat('wall', srgb('#D9DCD6'), 0.0, 0.8)
    bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 2.6, 5), rotation=(math.pi / 2, 0, 0))
    bpy.context.active_object.data.materials.append(wall)
    pipe = mat('pipe', srgb('#9AA3AB'), 1.0, 0.35)
    for i, x in enumerate((-2.2, -1.4, -0.4, 1.1, 1.9)):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.05 + 0.02 * (i % 2), depth=6, location=(x, 2.45, 3))
        bpy.context.active_object.data.materials.append(pipe)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.08, depth=8, location=(0, 2.4, 2.6), rotation=(0, math.pi / 2, 0))
    bpy.context.active_object.data.materials.append(pipe)
    yellow = mat('safety_yellow', srgb('#E0B020'), 0.0, 0.5)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, -1.4, 0.002))
    o = bpy.context.active_object; o.scale = (6, 0.05, 1); o.data.materials.append(yellow)
    dark = mat('far_machine', srgb('#4A5868'), 0.2, 0.5)
    for x, w, h in ((-2.6, 1.0, 1.4), (2.4, 1.2, 1.1)):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 1.8, h / 2))
        o = bpy.context.active_object; o.scale = (w, 0.8, h); o.data.materials.append(dark)
    world = bpy.data.worlds.new('world'); scene.world = world
    world.node_tree.nodes['Background'].inputs[0].default_value = (*srgb('#C9CED3'), 1)
    world.node_tree.nodes['Background'].inputs[1].default_value = 0.22
    for name, loc, energy, size in (('ceiling1', (-1, -1, 3.2), 140, 2.5), ('ceiling2', (1.5, 0.5, 3.2), 110, 2.5), ('window', (-3, -2, 1.6), 70, 3.0)):
        ld = bpy.data.lights.new(name, 'AREA'); ld.energy = energy; ld.size = size
        lo = bpy.data.objects.new(name, ld); lo.location = loc
        lo.rotation_euler = (Vector((0, 0, 0.8)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        scene.collection.objects.link(lo)


def spot_camera(target, normal, distance, lens=30, portrait=True, up_bias=0.25):
    cd = bpy.data.cameras.new('spotcam'); cd.lens = lens
    cd.dof.use_dof = True; cd.dof.focus_distance = distance; cd.dof.aperture_fstop = 2.2
    co = bpy.data.objects.new('spotcam', cd); scene.collection.objects.link(co)
    d = (Vector((normal.x, normal.y, normal.z * 0.45)) + Vector((0.22, 0, up_bias))).normalized()
    co.location = target + d * distance
    co.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = co
    r = scene.render
    r.resolution_x, r.resolution_y = (600, 800) if PREVIEW else (1200, 1600)
    if not portrait:
        r.resolution_x, r.resolution_y = r.resolution_y, r.resolution_x
    return co


def qr_tag(center, normal):
    """설비 QR 스티커(흰 바탕 + 25×25 모듈 무늬 + 위치 찾기 패턴). 실제 QR은 등록 때 인쇄한 것을 쓴다."""
    import random
    rnd = random.Random(1)
    size = 0.075
    white = mat('tag_white', (0.92, 0.92, 0.92), 0.0, 0.4)
    black = mat('tag_black', (0.01, 0.01, 0.01), 0.0, 0.5)
    rot = normal.to_track_quat('Z', 'Y').to_euler()
    bpy.ops.mesh.primitive_plane_add(size=1, location=center + normal * 0.002, rotation=rot)
    o = bpy.context.active_object; o.scale = (size * 1.25, size * 1.55, 1); o.data.materials.append(white)
    n = 25
    cell = size / n
    finders = [(0, 0), (0, n - 7), (n - 7, 0)]
    def in_finder(i, j):
        for fi, fj in finders:
            if fi <= i < fi + 7 and fj <= j < fj + 7:
                a, b = i - fi, j - fj
                return a in (0, 6) or b in (0, 6) or (2 <= a <= 4 and 2 <= b <= 4)
        return None
    bm = bmesh.new()
    for i in range(n):
        for j in range(n):
            f = in_finder(i, j)
            on = f if f is not None else rnd.random() < 0.5
            if on:
                x = (j - n / 2 + 0.5) * cell; y = (n / 2 - i - 0.5) * cell + size * 0.12
                vs = [bm.verts.new((x + dx * cell / 2, y + dy * cell / 2, 0.0)) for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                bm.faces.new(vs)
    me = bpy.data.meshes.new('qr'); bm.to_mesh(me); bm.free()
    q = bpy.data.objects.new('qr', me); scene.collection.objects.link(q)
    q.location = center + normal * 0.003; q.rotation_euler = rot
    q.data.materials.append(black)
    # 'AC-01' 글자
    bpy.ops.object.text_add(location=center + normal * 0.003, rotation=rot)
    t = bpy.context.active_object; t.data.body = 'AC-01'; t.data.align_x = 'CENTER'; t.data.size = 0.018
    t.data.materials.append(black)
    t.location = center + normal * 0.003 + (rot.to_matrix() @ Vector((0, -size * 0.62, 0)))


def main():
    builders = dict(compressor=build_compressor, fan=build_fan, gearbox=build_gearbox)
    rec, rec_normal, cam_cfg = builders[MACHINE]()
    # 녹음 지점 노드(앱 3D 뷰어가 이 위치에 핀을 띄운다)
    e = bpy.data.objects.new('rec_point', None)
    e.location = rec
    e.empty_display_size = 0.03
    e['normal'] = list(rec_normal)
    scene.collection.objects.link(e)
    if SPOT or TAG:
        setup_render()
        scene.render.film_transparent = False
        scene.view_settings.view_transform = 'AgX'
        try:
            scene.view_settings.look = 'AgX - Medium High Contrast'
        except Exception:
            pass
        environment()
        if TAG:
            tag_c = Vector((0.12, -0.25, 0.40))
            tag_n = Vector((0, -1, 0))
            qr_tag(tag_c, tag_n)
            cam = spot_camera(tag_c, tag_n, 0.32, lens=26, up_bias=0.05)
            cam.data.dof.aperture_fstop = 4.0
            suffix = '_tag'
        else:
            dist = {'compressor': 0.55, 'fan': 0.75, 'gearbox': 0.55}[MACHINE]
            cam = spot_camera(rec, rec_normal, dist, lens=28)
            suffix = '_spot'
        bpy.context.view_layer.update()
        p = world_to_camera_view(scene, cam, rec)
        (OUT / f'{MACHINE}{suffix}_pin.json').write_text(json.dumps(dict(x=round(p.x, 4), y=round(1 - p.y, 4))), encoding='utf-8')
        scene.render.filepath = str(OUT / f'{MACHINE}{suffix}.png')
        bpy.ops.render.render(write_still=True)
        print('done', MACHINE, suffix, p.x, 1 - p.y)
        return
    cam = studio(cam_cfg)
    setup_render()
    # GLB(기계 + rec_point만)
    bpy.ops.object.select_all(action='DESELECT')
    for o in MACHINE_OBJS + [e]:
        if o not in RENDER_ONLY:
            o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(OUT / f'{MACHINE}.glb'), export_format='GLB', use_selection=True,
                              export_apply=True, export_extras=True, export_yup=True)
    # 렌더 이미지와 핀 좌표
    p = world_to_camera_view(scene, cam, rec)
    (OUT / f'{MACHINE}_pin.json').write_text(json.dumps(dict(x=round(p.x, 4), y=round(1 - p.y, 4))), encoding='utf-8')
    scene.render.filepath = str(OUT / f'{MACHINE}.png')
    bpy.ops.render.render(write_still=True)
    print('done', MACHINE, 'pin', p.x, 1 - p.y)


main()
