"""시연용 설비 3D 모델(공기압축기·송풍기·기어박스)을 Blender로 만들고, 렌더 이미지와 앱용 GLB를 내보낸다.

사용법(Blender 5.2):
  blender --background --python machines.py -- <compressor|fan|gearbox> <출력 폴더> [--samples 96] [--preview]
  blender --background --python machines.py -- compressor <출력 폴더> --hero [--samples 160]   (앱 결과 화면용)

출력
  <machine>.png        카탈로그 렌더(연회색 배경, 1600×1200)
  <machine>.glb        앱 3D 뷰어용 모델(녹음 지점 노드 'rec_point' 포함)
  <machine>_pin.json   렌더 이미지에서 녹음 지점의 화면 좌표(0~1)
  --hero: compressor_hero.png(투명 배경, 그림자 포함), compressor_mask_<부위>.png(고장 부위 가림 마스크),
          compressor_hero_pins.json(부위별 표시 지점의 화면 좌표 0~1)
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
HERO = '--hero' in argv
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


# ───────────────────────── 공기압축기(IIT 칸푸르 실측 장비 형태) ─────────────────────────
# 참고: Verma et al., IEEE Trans. Reliability 65(1), 2016, 그림 1·2(장비 사진).
#  - 가로형 공기 탱크(붉은 도장, 마모), 탱크 위 붉은 받침판
#  - 1단 왕복동 단기통 공랭 펌프(청동색 해머톤 도장): 크랭크실, 가로 냉각핀 실린더, 방사형 핀 헤드, 타공 흡입 필터
#  - 스포크 플라이휠(펌프 −X 쪽), V벨트(라이더 벨트), 뒤쪽(+Y) 회색 유도 전동기(5 HP)
#  - 헤드 → 구리 토출관 → 앞쪽(−Y) 역지 밸브(NRV, 흰 도장) → 탱크
COMPRESSOR_PARTS = {}  # 고장 부위 이름 → (물체 목록, 표시 지점)


def _mix(n, kind='RGBA'):
    """ShaderNodeMix와 (Factor, A, B, Result) 소켓. 같은 이름 소켓이 형식별로 여러 개라 식별자로 찾는다."""
    node = n.new('ShaderNodeMix'); node.data_type = kind
    t = 'Color' if kind == 'RGBA' else 'Float'
    ins = {s.identifier: s for s in node.inputs}
    outs = {s.identifier: s for s in node.outputs}
    return ins['Factor_Float'], ins['A_' + t], ins['B_' + t], outs['Result_' + t]


def _nodes(m):
    nt = m.node_tree
    return nt, nt.nodes, nt.nodes.get('Principled BSDF')


def hammertone(name, base_hex, dark_hex, metallic=0.7, rough=0.36, scale=55.0, bump=0.22, coat=0.35):
    """해머톤 도장: 보로노이 요철 + 색 얼룩 + 틈새 때(AO)."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = mat(name, srgb(base_hex), metallic, rough, coat=coat)
    nt, n, p = _nodes(m)
    tc = n.new('ShaderNodeTexCoord')
    vor = n.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = scale
    nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])
    bmp = n.new('ShaderNodeBump'); bmp.inputs['Strength'].default_value = bump; bmp.inputs['Distance'].default_value = 0.0015
    nt.links.new(vor.outputs['Distance'], bmp.inputs['Height'])
    nt.links.new(bmp.outputs['Normal'], p.inputs['Normal'])
    noise = n.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 9; noise.inputs['Detail'].default_value = 6
    nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
    ao = n.new('ShaderNodeAmbientOcclusion'); ao.inputs['Distance'].default_value = 0.03
    mf, ma, mb, mr = _mix(n)
    ma.default_value = (*srgb(dark_hex), 1); mb.default_value = (*srgb(base_hex), 1)
    fac = n.new('ShaderNodeMath'); fac.operation = 'MULTIPLY'
    nt.links.new(ao.outputs['AO'], fac.inputs[0])
    ramp = n.new('ShaderNodeMapRange'); ramp.inputs['To Min'].default_value = 0.72; ramp.inputs['To Max'].default_value = 1.08
    nt.links.new(noise.outputs['Fac'], ramp.inputs['Value']); nt.links.new(ramp.outputs['Result'], fac.inputs[1])
    nt.links.new(fac.outputs[0], mf)
    nt.links.new(mr, p.inputs['Base Color'])
    rr = n.new('ShaderNodeMapRange'); rr.inputs['To Min'].default_value = rough - 0.08; rr.inputs['To Max'].default_value = rough + 0.18
    nt.links.new(noise.outputs['Fac'], rr.inputs['Value']); nt.links.new(rr.outputs['Result'], p.inputs['Roughness'])
    return m


def worn_paint(name, base_hex, chip_hex, rough=0.34, coat=0.55, chips=0.0, chip_scale=14.0):
    """오래된 도장: 얼룩·때 + (chips>0이면) 벗겨진 점."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = mat(name, srgb(base_hex), 0.08, rough, coat=coat)
    nt, n, p = _nodes(m)
    tc = n.new('ShaderNodeTexCoord')
    grime = n.new('ShaderNodeTexNoise'); grime.inputs['Scale'].default_value = 4; grime.inputs['Detail'].default_value = 8
    nt.links.new(tc.outputs['Object'], grime.inputs['Vector'])
    ao = n.new('ShaderNodeAmbientOcclusion'); ao.inputs['Distance'].default_value = 0.05
    bf, ba, bb, br = _mix(n)
    ba.default_value = (*[c * 0.45 for c in srgb(base_hex)], 1); bb.default_value = (*srgb(base_hex), 1)
    f = n.new('ShaderNodeMath'); f.operation = 'MULTIPLY'
    g = n.new('ShaderNodeMapRange'); g.inputs['To Min'].default_value = 0.7; g.inputs['To Max'].default_value = 1.15
    nt.links.new(grime.outputs['Fac'], g.inputs['Value'])
    nt.links.new(ao.outputs['AO'], f.inputs[0]); nt.links.new(g.outputs['Result'], f.inputs[1])
    nt.links.new(f.outputs[0], bf)
    color_out = br
    rough_node = n.new('ShaderNodeMapRange'); rough_node.inputs['To Min'].default_value = rough - 0.1; rough_node.inputs['To Max'].default_value = rough + 0.25
    nt.links.new(grime.outputs['Fac'], rough_node.inputs['Value'])
    rough_out = rough_node.outputs['Result']
    if chips > 0:
        cn = n.new('ShaderNodeTexNoise'); cn.inputs['Scale'].default_value = chip_scale; cn.inputs['Detail'].default_value = 10; cn.inputs['Roughness'].default_value = 0.7
        nt.links.new(tc.outputs['Object'], cn.inputs['Vector'])
        th = n.new('ShaderNodeMapRange'); th.inputs['From Min'].default_value = 1 - chips; th.inputs['From Max'].default_value = 1 - chips + 0.03
        nt.links.new(cn.outputs['Fac'], th.inputs['Value'])
        cf, ca, cb, cr = _mix(n)
        cb.default_value = (*srgb(chip_hex), 1)
        nt.links.new(th.outputs['Result'], cf); nt.links.new(color_out, ca)
        color_out = cr
        rf, ra, rb, rres = _mix(n, 'FLOAT')
        rb.default_value = 0.8
        nt.links.new(th.outputs['Result'], rf); nt.links.new(rough_out, ra)
        rough_out = rres
    nt.links.new(color_out, p.inputs['Base Color'])
    nt.links.new(rough_out, p.inputs['Roughness'])
    return m


def perforated(name, base_hex, pitch=0.006, hole=0.38):
    """타공판: 원형 구멍(투명)이 격자로 뚫린 금속."""
    m = mat(name, srgb(base_hex), 0.9, 0.35)
    nt, n, p = _nodes(m)
    out = n.get('Material Output')
    tc = n.new('ShaderNodeTexCoord')
    sep = n.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Object'], sep.inputs['Vector'])
    # 원통 옆면: 각도(atan2) × 반지름, 높이(z)로 격자
    at = n.new('ShaderNodeMath'); at.operation = 'ARCTAN2'
    nt.links.new(sep.outputs['Y'], at.inputs[0]); nt.links.new(sep.outputs['X'], at.inputs[1])
    u = n.new('ShaderNodeMath'); u.operation = 'MULTIPLY'; u.inputs[1].default_value = 0.045 / pitch
    nt.links.new(at.outputs[0], u.inputs[0])
    v = n.new('ShaderNodeMath'); v.operation = 'MULTIPLY'; v.inputs[1].default_value = 1 / pitch
    nt.links.new(sep.outputs['Z'], v.inputs[0])
    comb = n.new('ShaderNodeCombineXYZ'); nt.links.new(u.outputs[0], comb.inputs['X']); nt.links.new(v.outputs[0], comb.inputs['Y'])
    fr = n.new('ShaderNodeVectorMath'); fr.operation = 'FRACTION'; nt.links.new(comb.outputs[0], fr.inputs[0])
    sub = n.new('ShaderNodeVectorMath'); sub.operation = 'SUBTRACT'; sub.inputs[1].default_value = (0.5, 0.5, 0)
    nt.links.new(fr.outputs[0], sub.inputs[0])
    ln = n.new('ShaderNodeVectorMath'); ln.operation = 'LENGTH'; nt.links.new(sub.outputs[0], ln.inputs[0])
    lt = n.new('ShaderNodeMath'); lt.operation = 'GREATER_THAN'; lt.inputs[1].default_value = hole
    nt.links.new(ln.outputs['Value'], lt.inputs[0])
    tr = n.new('ShaderNodeBsdfTransparent'); mix = n.new('ShaderNodeMixShader')
    nt.links.new(lt.outputs[0], mix.inputs['Fac']); nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(p.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])
    return m


def tagged(name, objs_before):
    """objs_before 이후 만든 물체를 고장 부위 name에 묶는다."""
    new = MACHINE_OBJS[objs_before:]
    COMPRESSOR_PARTS.setdefault(name, [[], None])[0].extend(new)
    return new


def belt_loop(c1, r1, c2, r2, x, width, thick, m, name='belt'):
    """YZ 평면의 두 풀리(c1=(y,z) r1, c2 r2)를 감싸는 V벨트(바깥 접선 + 호)."""
    (y1, z1), (y2, z2) = c1, c2
    dy, dz = y2 - y1, z2 - z1
    d = math.hypot(dy, dz)
    base = math.atan2(dz, dy)
    a = math.acos((r1 - r2) / d)
    pts = []
    # 큰 풀리 호(바깥쪽): base + a → base + 2π − a
    for k in range(73):
        t = base + a + (2 * math.pi - 2 * a) * k / 72
        pts.append((y1 + r1 * math.cos(t), z1 + r1 * math.sin(t)))
    for k in range(37):
        t = base - a + (2 * a) * k / 36
        pts.append((y2 + r2 * math.cos(t), z2 + r2 * math.sin(t)))
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'
    sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
    for p_, (yy, zz) in zip(sp.points, pts):
        p_.co = (x, yy, zz, 1)
    sp.use_cyclic_u = True
    # 사다리꼴 단면(V벨트)
    prof = bpy.data.curves.new(name + '_prof', 'CURVE'); prof.dimensions = '2D'
    ps = prof.splines.new('POLY'); ps.points.add(3)
    for p_, (u, v) in zip(ps.points, ((-width / 2, thick / 2), (width / 2, thick / 2), (width * 0.3, -thick / 2), (-width * 0.3, -thick / 2))):
        p_.co = (u, v, 0, 1)
    ps.use_cyclic_u = True
    po = bpy.data.objects.new(name + '_prof', prof); scene.collection.objects.link(po)
    cu.bevel_mode = 'OBJECT'; cu.bevel_object = po; cu.use_fill_caps = False
    o = bpy.data.objects.new(name, cu); scene.collection.objects.link(o)
    o.data.materials.append(m)
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    bpy.ops.object.convert(target='MESH'); o.select_set(False)
    po.hide_render = True; po.hide_viewport = True
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    try:
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    except Exception:
        bpy.ops.object.shade_smooth()
    o.select_set(False)
    MACHINE_OBJS.append(o)
    return o


def ring_x(r_out, r_in, width, loc, m, verts=128, name='ring'):
    """X축 방향 고리(속이 빈 원통)."""
    bm = bmesh.new()
    x0, y0, z0 = loc
    rings = []
    for xo in (-width / 2, width / 2):
        for r in (r_out, r_in):
            rings.append([bm.verts.new((x0 + xo, y0 + r * math.cos(2 * math.pi * k / verts), z0 + r * math.sin(2 * math.pi * k / verts))) for k in range(verts)])
    o_a, i_a, o_b, i_b = rings
    for k in range(verts):
        j = (k + 1) % verts
        bm.faces.new((o_a[k], o_a[j], o_b[j], o_b[k]))      # 바깥면
        bm.faces.new((i_a[j], i_a[k], i_b[k], i_b[j]))      # 안쪽면
        bm.faces.new((o_a[j], o_a[k], i_a[k], i_a[j]))      # −X 면
        bm.faces.new((o_b[k], o_b[j], i_b[j], i_b[k]))      # +X 면
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); scene.collection.objects.link(o)
    return finish(o, m, bevel=0.003, angle=30)


def emboss_text(body, loc, size, m, normal='-Y', extrude=0.0006, name='text'):
    """명판·주물의 돋을새김 글자(메시로 바꿔 GLB에도 들어간다)."""
    rot = {'-Y': (math.pi / 2, 0, 0), '+X': (math.pi / 2, 0, math.pi / 2)}[normal]
    bpy.ops.object.text_add(location=loc, rotation=rot)
    t = bpy.context.active_object
    t.data.body = body; t.data.align_x = 'CENTER'; t.data.align_y = 'CENTER'
    t.data.size = size; t.data.extrude = extrude
    t.name = name
    bpy.ops.object.convert(target='MESH')
    t.data.materials.clear(); t.data.materials.append(m)
    MACHINE_OBJS.append(t)
    return t


def build_compressor():
    BRONZE = hammertone('bronze_hammer', '#8C6B3C', '#3A2A16', metallic=0.72, rough=0.36)
    BRONZE_DARK = hammertone('bronze_dark', '#6E5230', '#2A1E10', metallic=0.7, rough=0.42)
    RED = worn_paint('tank_red', '#62101A', '#2B2524', rough=0.36, coat=0.45, chips=0.06, chip_scale=12)
    RED_BASE = worn_paint('base_red', '#74141E', '#1E1B1B', rough=0.55, coat=0.15, chips=0.24, chip_scale=34)
    MOTOR = worn_paint('motor_grey', '#5E6E7C', '#3A4148', rough=0.45, coat=0.25)
    NRV_W = worn_paint('nrv_white', '#D8D5CB', '#7C7466', rough=0.5, coat=0.15, chips=0.05, chip_scale=30)
    COPPER_W = hammertone('copper_pipe', '#B9713F', '#5A3218', metallic=1.0, rough=0.28, scale=8, bump=0.02, coat=0.0)
    BLACK = mat('black_cap', srgb('#1B1D20'), 0.2, 0.5)
    FILTER = perforated('filter_mesh', '#C9CCD0')
    CHROME = mat('chrome', srgb('#D7DBDF'), 1.0, 0.16)

    # 탱크: X축 가로형, 반타원 끝판
    tank_r, tank_len, tz = 0.23, 1.30, 0.44
    cyl(tank_r, tank_len, (0, 0, tz), (0, math.pi / 2, 0), RED, verts=128, name='tank')
    for sx in (-1, 1):
        sphere(tank_r, (sx * tank_len / 2, 0, tz), (0.42, 1, 1), RED, name='tank_head')
        torus(tank_r + 0.0015, 0.0045, (sx * tank_len / 2, 0, tz), (0, math.pi / 2, 0), RED, name='weld')
    torus(tank_r + 0.0012, 0.0035, (0.05, 0, tz), (0, math.pi / 2, 0), RED, name='weld_mid')
    # 다리(굽힌 판) + 받침
    # 다리: 탱크를 감싸는 띠(새들 밴드)에 용접된 판 다리. 다리 윗면은 탱크 아래 곡면까지 올라간다
    leg_y = 0.16
    surf_z = tz - math.sqrt(tank_r ** 2 - leg_y ** 2)   # 다리 위치의 탱크 아랫면 높이
    for sx in (-0.45, 0.45):
        ring_x(tank_r + 0.007, tank_r - 0.002, 0.075, (sx, 0, tz), RED_BASE, name='saddle_band')
        top = surf_z + 0.012
        for sy in (-1, 1):
            h = top - 0.012
            box((0.075, 0.016, h), (sx, sy * leg_y, 0.012 + h / 2), m=RED_BASE, bevel=0.003, name='leg')
            hw = surf_z - 0.02 - 0.012
            box((0.016, 0.06, hw), (sx, sy * (leg_y - 0.03), 0.012 + hw / 2), m=RED_BASE, bevel=0.003, name='leg_web')
            box((0.10, 0.09, 0.012), (sx, sy * 0.18, 0.006), m=RED_BASE, bevel=0.003, name='foot')
            bolt((sx, sy * 0.18, 0.016), 'Z', r=0.008, h=0.01)
    # 탱크 명판 + 드레인 + 안전밸브 + 압력계 + 압력 스위치
    box((0.17, 0.004, 0.10), (0.30, -tank_r - 0.002, tz - 0.02), m=mat('plate_alu', srgb('#B9BEC3'), 0.85, 0.35), bevel=0.002, name='tank_plate')
    for i, line in enumerate(('AIR RECEIVER', 'MAX W.P. 12 kg/cm2', 'CAP. 220 L   TEST 18 kg/cm2')):
        emboss_text(line, (0.30, -tank_r - 0.0045, tz + 0.012 - i * 0.022), 0.012 if i == 0 else 0.0085, mat('plate_ink', srgb('#22262B'), 0.2, 0.5), name='plate_text')
    for dx in (-0.075, 0.075):
        for dz in (-0.04, 0.04):
            bolt((0.30 + dx, -tank_r - 0.005, tz - 0.02 + dz), 'Y', r=0.004, h=0.004)
    cyl(0.016, 0.05, (0.0, 0, tz - tank_r - 0.02), m=BRASS, verts=6, name='drain_valve')
    cyl(0.028, 0.01, (0.0, 0, tz - tank_r - 0.05), (0, math.pi / 2, 0), BLACK, verts=24, name='drain_handle')

    # 받침판(탱크 위) + 펌프 받침대(붉은 상자, 도장 벗겨짐)
    deck_z = tz + tank_r + 0.012
    for sx in (-0.42, 0.0, 0.32):
        box((0.05, 0.36, 0.05), (sx, 0.08, tz + tank_r - 0.02), m=RED_BASE, bevel=0.004, name='saddle')
    box((0.94, 0.62, 0.022), (-0.05, 0.08, deck_z), m=RED_BASE, bevel=0.005, name='deck')
    px, py = -0.18, -0.04
    ped_h = 0.09
    box((0.34, 0.32, ped_h), (px, py, deck_z + ped_h / 2 + 0.007), m=RED_BASE, bevel=0.006, name='pedestal')
    base_z = deck_z + ped_h + 0.007

    # ── 크랭크실(축 = X) ──
    ck_w, ck_d, ck_h = 0.30, 0.25, 0.21
    ck_z = base_z + 0.018 + ck_h / 2
    n0 = len(MACHINE_OBJS)
    box((0.36, 0.30, 0.018), (px, py, base_z + 0.009), m=BRONZE, bevel=0.006, name='ck_flange')
    for sx in (-0.15, 0.15):
        for sy in (-0.12, 0.12):
            bolt((px + sx, py + sy, base_z + 0.022), 'Z', r=0.009, h=0.012)
    box((ck_w, ck_d, ck_h), (px, py, ck_z), m=BRONZE, bevel=0.035, name='crankcase')
    # 앞면(−Y) 덮개판 + 볼트 6개 + 주물 리브
    box((0.17, 0.012, 0.14), (px, py - ck_d / 2 - 0.004, ck_z - 0.005), m=BRONZE, bevel=0.012, name='ck_cover')
    for sx in (-0.07, 0.0, 0.07):
        for sz in (-0.055, 0.055):
            bolt((px + sx, py - ck_d / 2 - 0.012, ck_z - 0.005 + sz), 'Y', r=0.006, h=0.008)
    box((0.10, 0.004, 0.035), (px, py - ck_d / 2 - 0.011, ck_z - 0.005), m=BRONZE_DARK, bevel=0.003, name='ck_badge')
    emboss_text('AIR COMPRESSOR', (px, py - ck_d / 2 - 0.0135, ck_z - 0.0005), 0.011, BRONZE, name='badge_text')
    emboss_text('5 HP  1440 RPM', (px, py - ck_d / 2 - 0.0135, ck_z - 0.0125), 0.008, BRONZE, name='badge_text2')
    for sx in (-0.11, 0.11):
        box((0.014, 0.02, ck_h * 0.9), (px + sx, py - ck_d / 2 - 0.004, ck_z), m=BRONZE, bevel=0.005, name='ck_rib')
    cyl(0.016, 0.02, (px + 0.09, py - 0.05, ck_z + ck_h / 2 + 0.008), m=BLACK, verts=24, bevel=0.003, name='oil_cap')
    cyl(0.012, 0.016, (px - 0.06, py - ck_d / 2 - 0.006, ck_z - ck_h / 2 + 0.025), (math.pi / 2, 0, 0), BRASS, verts=6, name='drain_plug')
    tagged('Crankcase', n0)
    # 베어링 하우징: 반대쪽(+X)은 둥근 덮개, 플라이휠 쪽(−X)은 축 보스
    n0 = len(MACHINE_OBJS)
    cyl(0.078, 0.03, (px + ck_w / 2 + 0.012, py, ck_z - 0.01), (0, math.pi / 2, 0), BRONZE, verts=64, bevel=0.006, name='brg_cover_far')
    for k in range(6):
        a = 2 * math.pi * k / 6
        bolt((px + ck_w / 2 + 0.03, py + 0.058 * math.cos(a), ck_z - 0.01 + 0.058 * math.sin(a)), 'X', r=0.006, h=0.008)
    cyl(0.07, 0.04, (px - ck_w / 2 - 0.016, py, ck_z - 0.01), (0, math.pi / 2, 0), BRONZE, verts=64, bevel=0.006, name='brg_housing')
    for k in range(4):
        a = 2 * math.pi * k / 4 + math.pi / 4
        bolt((px - ck_w / 2 - 0.038, py + 0.05 * math.cos(a), ck_z - 0.01 + 0.05 * math.sin(a)), 'X', r=0.006, h=0.008)
    tagged('Bearing', n0)
    COMPRESSOR_PARTS['Bearing'][1] = Vector((px - ck_w / 2 - 0.04, py, ck_z - 0.01))

    # ── 실린더(가로 냉각핀) ──
    n0 = len(MACHINE_OBJS)
    cy_z0 = ck_z + ck_h / 2 - 0.01
    cy_h = 0.17
    cyl(0.064, cy_h, (px, py, cy_z0 + cy_h / 2), m=BRONZE, verts=64, name='cylinder')
    nfin = 8
    for i in range(nfin):
        z = cy_z0 + 0.018 + i * (cy_h - 0.03) / (nfin - 1)
        w = 0.215 - 0.004 * i
        box((w, w * 0.92, 0.008), (px, py, z), m=BRONZE, bevel=0.0035, name='cyl_fin')
        # 핀 모서리를 둥글게(얇은 판 + 큰 모따기 대신 원판 겹치기)
        cyl(w * 0.6, 0.0085, (px, py, z), m=BRONZE, verts=64, name='cyl_fin_round')
    tagged('Piston', n0)
    COMPRESSOR_PARTS['Piston'][1] = Vector((px, py - 0.10, cy_z0 + cy_h * 0.45))

    # ── 헤드(방사형 핀 원판 + 밸브실) ──
    hd_z = cy_z0 + cy_h + 0.004
    n0 = len(MACHINE_OBJS)
    cyl(0.125, 0.034, (px, py, hd_z + 0.017), m=BRONZE, verts=96, bevel=0.008, name='head_disc')
    for k in range(18):
        a = 2 * math.pi * k / 18 + math.pi / 18
        r0 = 0.075
        box((0.055, 0.007, 0.03), (px + (r0 + 0.026) * math.cos(a), py + (r0 + 0.026) * math.sin(a), hd_z + 0.045), (0, 0, a), BRONZE, bevel=0.003, name='head_fin')
    for k in range(6):
        a = 2 * math.pi * k / 6
        bolt((px + 0.108 * math.cos(a), py + 0.108 * math.sin(a), hd_z + 0.038), 'Z', r=0.008, h=0.012)
    head_objs = tagged('Head', n0)
    # 밸브실(가운데 둥근 사각) + 흡입(−X)·토출(+X) 밸브 마개
    box((0.17, 0.085, 0.05), (px, py, hd_z + 0.058), m=BRONZE, bevel=0.022, name='valve_chest')
    for sx in (-0.05, 0.05):
        for sy in (-0.03, 0.03):
            bolt((px + sx, py + sy, hd_z + 0.086), 'Z', r=0.006, h=0.01)
    n0 = len(MACHINE_OBJS)
    cyl(0.03, 0.03, (px - 0.055, py, hd_z + 0.095), m=BRONZE, verts=48, bevel=0.006, name='inlet_valve_cap')
    # 타공 흡입 필터(원통) + 검은 덮개
    fz = hd_z + 0.14
    cyl(0.048, 0.055, (px - 0.055, py, fz), m=FILTER, verts=64, name='intake_filter')
    cyl(0.051, 0.008, (px - 0.055, py, fz + 0.03), m=BLACK, verts=64, bevel=0.003, name='filter_top')
    cyl(0.051, 0.008, (px - 0.055, py, fz - 0.03), m=BLACK, verts=64, bevel=0.003, name='filter_bottom')
    cyl(0.03, 0.05, (px - 0.055, py, fz), m=mat('filter_element', srgb('#E8DDBF'), 0.0, 0.8), verts=48, name='filter_element')
    bolt((px - 0.055, py, fz + 0.04), 'Z', r=0.008, h=0.012, m=BLACK)
    tagged('LIV', n0)
    COMPRESSOR_PARTS['LIV'][1] = Vector((px - 0.055, py - 0.02, hd_z + 0.10))
    n0 = len(MACHINE_OBJS)
    cyl(0.03, 0.03, (px + 0.055, py, hd_z + 0.095), m=BRONZE, verts=48, bevel=0.006, name='outlet_valve_cap')
    cyl(0.016, 0.04, (px + 0.10, py - 0.0, hd_z + 0.07), (0, math.pi / 2, 0), BRASS, verts=6, name='discharge_fitting')
    tagged('LOV', n0)
    COMPRESSOR_PARTS['LOV'][1] = Vector((px + 0.06, py - 0.02, hd_z + 0.10))

    # ── 토출관(구리) → 역지 밸브(NRV, 앞쪽) → 탱크 ──
    nrv_x, nrv_y = px + 0.17, py - 0.17
    nrv_z = deck_z + 0.06
    tube([(px + 0.12, py, hd_z + 0.07), (px + 0.20, py - 0.03, hd_z + 0.04), (px + 0.215, py - 0.12, hd_z - 0.12),
          (nrv_x + 0.005, nrv_y + 0.005, nrv_z + 0.14), (nrv_x, nrv_y, nrv_z + 0.055)], 0.0105, COPPER_W, 'discharge_pipe')
    n0 = len(MACHINE_OBJS)
    box((0.075, 0.065, 0.075), (nrv_x, nrv_y, nrv_z), m=NRV_W, bevel=0.012, name='nrv_body')
    cyl(0.026, 0.03, (nrv_x, nrv_y, nrv_z + 0.05), m=NRV_W, verts=6, bevel=0.002, name='nrv_nut_top')
    cyl(0.022, 0.03, (nrv_x - 0.05, nrv_y, nrv_z), (0, math.pi / 2, 0), NRV_W, verts=6, bevel=0.002, name='nrv_nut_side')
    cyl(0.024, 0.035, (nrv_x, nrv_y, nrv_z - 0.05), m=NRV_W, verts=6, bevel=0.002, name='nrv_nut_bottom')
    tagged('NRV', n0)
    COMPRESSOR_PARTS['NRV'][1] = Vector((nrv_x, nrv_y - 0.035, nrv_z + 0.01))
    # 압력 스위치로 가는 가는 구리관(언로더 라인)
    tube([(nrv_x + 0.04, nrv_y, nrv_z + 0.01), (nrv_x + 0.09, nrv_y + 0.01, nrv_z + 0.03), (0.20, -0.135, deck_z + 0.05),
          (0.26 - 0.045, -0.13, deck_z + 0.06)], 0.004, COPPER_W, 'unloader_line')

    # ── 플라이휠(−X 쪽, YZ 평면) ──
    fw_x = px - ck_w / 2 - 0.075
    fw_r = 0.205
    fw_c = (py, ck_z - 0.01)
    n0 = len(MACHINE_OBJS)
    rot_x = (0, math.pi / 2, 0)
    ring_x(fw_r, fw_r - 0.03, 0.055, (fw_x, *fw_c), BRONZE, name='flywheel_rim')
    ring_x(fw_r - 0.026, fw_r - 0.04, 0.03, (fw_x, *fw_c), BRONZE_DARK, name='flywheel_web')
    for gx in (-0.012, 0.012):
        torus(fw_r + 0.001, 0.0045, (fw_x + gx, *fw_c), rot_x, BRONZE_DARK, name='v_groove')
    cyl(0.048, 0.085, (fw_x, *fw_c), rot_x, BRONZE, verts=64, bevel=0.006, name='flywheel_hub')
    cyl(0.018, 0.09, (fw_x - 0.004, *fw_c), rot_x, STEEL, verts=6, name='hub_nut')
    for k in range(4):
        a = 2 * math.pi * k / 4 + 0.35
        rr = (fw_r - 0.026 + 0.048) / 2
        o = box((0.026, fw_r - 0.07, 0.03), (fw_x, fw_c[0] + rr * math.cos(a), fw_c[1] + rr * math.sin(a)), (a, 0, 0), BRONZE, bevel=0.009, name='spoke')
    tagged('Flywheel', n0)
    COMPRESSOR_PARTS['Flywheel'][1] = Vector((fw_x - 0.03, fw_c[0] - 0.06, fw_c[1] + fw_r * 0.86))

    # ── 전동기(뒤쪽 +Y, 축 = X) + 풀리 + 벨트 ──
    m_r, m_len = 0.115, 0.36
    m_y = py + 0.34
    m_z = deck_z + 0.012 + m_r + 0.03
    m_x = fw_x + 0.07 + m_len / 2
    motor((m_x, m_y, m_z), m_len, m_r, 'X', MOTOR, foot_z=deck_z + 0.007, name='motor')
    pul_r = 0.058
    cyl(pul_r, 0.04, (fw_x, m_y, m_z), rot_x, mat('pulley_cast', srgb('#3C4248'), 0.6, 0.4), verts=64, bevel=0.003, name='motor_pulley')
    cyl(0.016, 0.07, (fw_x + 0.04, m_y, m_z), rot_x, STEEL, verts=32, name='motor_shaft')
    n0 = len(MACHINE_OBJS)
    belt_loop(fw_c, fw_r + 0.004, (m_y, m_z), pul_r + 0.004, fw_x - 0.012, 0.017, 0.011, RUBBER, 'rider_belt')
    tagged('Riderbelt', n0)
    mid = ((fw_c[0] + m_y) / 2, (fw_c[1] + fw_r + m_z + pul_r) / 2)
    COMPRESSOR_PARTS['Riderbelt'][1] = Vector((fw_x - 0.015, mid[0], mid[1] + 0.01))
    # 압력 스위치(PR-15) + 압력계 + 안전밸브
    sw_x, sw_y = 0.26, -0.13
    box((0.08, 0.06, 0.10), (sw_x, sw_y, deck_z + 0.075), m=mat('switch_grey', srgb('#8C949B'), 0.3, 0.45), bevel=0.01, name='pressure_switch')
    cyl(0.01, 0.03, (sw_x, sw_y, deck_z + 0.02), m=BRASS, verts=12, name='switch_stem')
    gx, gy, gz = 0.16, -0.17, deck_z + 0.11
    cyl(0.009, 0.10, (gx, gy, deck_z + 0.05), m=BRASS, verts=12, name='gauge_stem')
    cyl(0.042, 0.028, (gx, gy - 0.012, gz), (math.pi / 2, 0, 0), CHROME, verts=64, bevel=0.004, name='gauge_body')
    cyl(0.036, 0.003, (gx, gy - 0.027, gz), (math.pi / 2, 0, 0), GLASS, verts=64, name='gauge_face')
    box((0.0025, 0.0015, 0.028), (gx + 0.006, gy - 0.03, gz + 0.008), (0, 0.6, 0), BLACK, bevel=0.0, name='needle')
    cyl(0.012, 0.07, (0.05, 0.30, deck_z + 0.04), m=BRASS, verts=12, name='safety_valve')
    cyl(0.02, 0.012, (0.05, 0.30, deck_z + 0.08), m=BRASS, verts=24, name='safety_ring')

    rec = Vector((px, py - 0.02, hd_z + 0.10))  # 녹음 지점: 헤드(흡입 밸브) 위
    rec_normal = Vector((0, -0.6, 0.8)).normalized()
    cam = dict(loc=(-2.25, -2.55, 1.45), target=(-0.05, 0.02, 0.62), lens=60)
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


def coil_spring(base, r, h, turns, wire, m, name='spring'):
    """방진 스프링(나선)."""
    pts = []
    n = int(turns * 24)
    for k in range(n + 1):
        t = k / n
        a = 2 * math.pi * turns * t
        pts.append((base[0] + r * math.cos(a), base[1] + r * math.sin(a), base[2] + h * t))
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'
    cu.bevel_depth = wire; cu.bevel_resolution = 4
    sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
    for p_, q in zip(sp.points, pts):
        p_.co = (*q, 1)
    o = bpy.data.objects.new(name, cu); scene.collection.objects.link(o)
    o.data.materials.append(m)
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    bpy.ops.object.convert(target='MESH'); o.select_set(False)
    MACHINE_OBJS.append(o)
    return o


def channel_x(x0, x1, y, z0, h, w, t, m, open_side=1, name='channel'):
    """X 방향 ㄷ형강(높이 h, 플랜지 폭 w, 두께 t). open_side = 열린 쪽(+1: +Y)."""
    L = x1 - x0
    cx = (x0 + x1) / 2
    box((L, t, h), (cx, y - open_side * (w / 2 - t / 2), z0 + h / 2), m=m, bevel=0.002, name=name + '_web')
    for zz in (z0 + t / 2, z0 + h - t / 2):
        box((L, w, t), (cx, y, zz), m=m, bevel=0.002, name=name + '_flange')


def arrow_decal(center, length, m, name='arrow'):
    """회전 방향 화살표(앞면 −Y에 붙는 얇은 판)."""
    x, y, z = center
    box((length * 0.7, 0.002, 0.018), (x - length * 0.15, y, z), m=m, bevel=0.0, name=name)
    bm = bmesh.new()
    tip = x + length * 0.5
    v = [bm.verts.new((tip - length * 0.3, y, z + 0.032)), bm.verts.new((tip, y, z)), bm.verts.new((tip - length * 0.3, y, z - 0.032))]
    f = bm.faces.new(v)
    bmesh.ops.solidify(bm, geom=[f], thickness=0.002)
    me = bpy.data.meshes.new(name + '_head'); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name + '_head', me); scene.collection.objects.link(o)
    return finish(o, m, smooth=False)


def build_fan():
    CASING = worn_paint('fan_casing', '#9DA5A1', '#5E6461', rough=0.44, coat=0.3, chips=0.03, chip_scale=18)
    FRAME = worn_paint('frame_dark', '#3A4044', '#1B1D1F', rough=0.5, coat=0.15, chips=0.08, chip_scale=24)
    MOTOR_B = worn_paint('motor_blue', '#33597C', '#1E3346', rough=0.4, coat=0.35)
    GUARD = worn_paint('guard_yellow', '#F2B705', '#5A4A10', rough=0.45, coat=0.25, chips=0.04, chip_scale=20)
    GALV = hammertone('galvanized', '#B7BDC2', '#7D858C', metallic=0.85, rough=0.42, scale=6, bump=0.03, coat=0.0)
    CANVAS = worn_paint('canvas', '#2E3236', '#151719', rough=0.85, coat=0.0)
    IMPELLER = mat('impeller', srgb('#4C545C'), 0.7, 0.4)
    WIRE = mat('wire_guard', srgb('#B8BEC4'), 1.0, 0.3)
    RED_DECAL = mat('decal_red', srgb('#C8202E'), 0.0, 0.45)
    BLACK = mat('black_cap', srgb('#1B1D20'), 0.2, 0.5)

    base_z = 0.14
    # 베이스: ㄷ형강 2줄 + 가로재, 스프링 방진 마운트 4개
    for sy in (-0.26, 0.26):
        channel_x(-0.52, 0.80, sy, base_z - 0.10, 0.10, 0.06, 0.008, FRAME, open_side=1 if sy < 0 else -1, name='rail')
    for sx in (-0.40, 0.12, 0.66):
        box((0.06, 0.52, 0.05), (sx, 0, base_z - 0.035), m=FRAME, bevel=0.003, name='cross')
    for sx in (-0.44, 0.72):
        for sy in (-0.30, 0.30):
            box((0.13, 0.13, 0.012), (sx, sy, 0.006), m=FRAME, bevel=0.002, name='iso_base')
            coil_spring((sx, sy, 0.012), 0.032, 0.022, 4.5, 0.0055, STEEL, name='iso_spring')
            box((0.11, 0.11, 0.01), (sx, sy, 0.039), m=FRAME, bevel=0.002, name='iso_top')
            bolt((sx, sy, 0.05), 'Z', r=0.011, h=0.016)
            for dx in (-0.05, 0.05):
                bolt((sx + dx, sy + 0.05, 0.014), 'Z', r=0.006, h=0.006)

    # 볼류트 케이싱(밝은 회색) + 둘레 접합선
    cx, cz = -0.12, 0.66
    width = 0.34
    r0, r1, oh = 0.36, 0.50, 0.70
    vol = volute_mesh(cx, cz, 0.0, width, r0, r1, oh)
    vol.data.materials.clear(); vol.data.materials.append(CASING)
    prof = []
    for k in range(0, 121, 2):
        t = k / 120
        a = math.radians(90) - t * math.radians(330)
        r = r0 + (r1 - r0) * t
        prof.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    prof.append((prof[-1][0], cz + oh))
    for yy in (-width / 2, width / 2):
        tube([(x, yy, z) for x, z in prof], 0.007, CASING, 'casing_seam')
    # 케이싱 받침 다리
    for sx in (-0.30, 0.06):
        box((0.05, width * 0.9, cz - 0.42 - base_z), (cx + sx + 0.12, 0, (cz - 0.42 + base_z) / 2), m=FRAME, bevel=0.004, name='casing_leg')
    # 점검문 + 손잡이, 배수 마개
    door_z = cz - 0.30
    box((0.20, 0.008, 0.13), (cx + 0.05, -width / 2 - 0.004, door_z), m=CASING, bevel=0.006, name='inspection_door')
    for dx in (-0.085, 0.085):
        for dz in (-0.05, 0.05):
            bolt((cx + 0.05 + dx, -width / 2 - 0.01, door_z + dz), 'Y', r=0.006, h=0.008)
    tube([(cx - 0.01, -width / 2 - 0.01, door_z), (cx + 0.05, -width / 2 - 0.035, door_z), (cx + 0.11, -width / 2 - 0.01, door_z)], 0.005, STEEL, 'door_handle')
    cyl(0.014, 0.02, (cx + 0.05, 0, cz - r0 - 0.035), m=BRASS, verts=6, name='drain_plug')
    # 회전 방향 화살표 + 명판
    arrow_decal((cx + 0.27, -width / 2 - 0.006, cz + 0.30), 0.13, RED_DECAL, 'rotation_arrow')
    box((0.15, 0.004, 0.075), (cx - 0.30, -width / 2 - 0.004, cz - 0.05), m=mat('plate_alu', srgb('#B9BEC3'), 0.85, 0.35), bevel=0.002, name='fan_plate')
    emboss_text('CENTRIFUGAL FAN', (cx - 0.30, -width / 2 - 0.0065, cz - 0.04), 0.0105, mat('plate_ink', srgb('#22262B'), 0.2, 0.5), name='fan_plate_text')
    emboss_text('7.5 kW  1780 rpm', (cx - 0.30, -width / 2 - 0.0065, cz - 0.062), 0.0085, mat('plate_ink', srgb('#22262B'), 0.2, 0.5), name='fan_plate_text2')

    # 토출구: 사각 플랜지 + 캔버스 신축이음 + 조임 띠 + 아연도 덕트
    duct_x0 = cx + r1 * math.cos(math.radians(120))
    ox = (duct_x0 + cx) / 2
    ow = abs(cx - duct_x0) + 0.06
    top = cz + oh
    box((ow + 0.06, width + 0.06, 0.03), (ox, 0.0, top + 0.015), m=CASING, bevel=0.005, name='outlet_flange')
    for sx in (-0.12, 0.0, 0.12):
        for sy in (-0.19, 0.19):
            bolt((ox + sx, sy, top + 0.033), 'Z', r=0.008, h=0.012)
    box((ow - 0.01, width - 0.01, 0.10), (ox, 0.0, top + 0.08), m=CANVAS, bevel=0.012, name='flex_connector')
    for zz in (top + 0.045, top + 0.115):
        box((ow + 0.004, width + 0.004, 0.012), (ox, 0.0, zz), m=STEEL, bevel=0.003, name='clamp_band')
    box((ow + 0.06, width + 0.06, 0.025), (ox, 0.0, top + 0.142), m=GALV, bevel=0.004, name='duct_flange')
    box((ow, width, 0.22), (ox, 0.0, top + 0.26), m=GALV, bevel=0.006, name='duct')

    # 흡입구(앞쪽): 흡입 콘 + 철망 보호망 + 후향 날개
    iy = -width / 2 - 0.02
    cyl(0.27, 0.03, (cx, iy + 0.01, cz), (math.pi / 2, 0, 0), CASING, verts=96, bevel=0.006, name='inlet_flange')
    ring_x(0.235, 0.205, 0.06, (0, 0, 0), CASING, name='inlet_cone')  # 임시(아래에서 회전)
    cone = MACHINE_OBJS[-1]
    cone.rotation_euler = (0, 0, math.pi / 2); cone.location = (cx, iy - 0.005, cz)
    for k in range(8):
        a = 2 * math.pi * k / 8 + math.pi / 8
        bolt((cx + 0.255 * math.cos(a), iy - 0.008, cz + 0.255 * math.sin(a)), 'Y', r=0.009)
    for rr in (0.045, 0.085, 0.125, 0.165, 0.205):
        torus(rr, 0.0028, (cx, iy - 0.045, cz), (math.pi / 2, 0, 0), WIRE, name='guard_ring')
    for k in range(12):
        a = math.pi * k / 12
        box((0.42, 0.005, 0.005), (cx, iy - 0.045, cz), (0, -a, 0), WIRE, bevel=0.0, name='guard_spoke')
    for k in range(4):
        a = 2 * math.pi * k / 4 + math.pi / 4
        box((0.006, 0.05, 0.006), (cx + 0.205 * math.cos(a), iy - 0.022, cz + 0.205 * math.sin(a)), m=WIRE, bevel=0.0, name='guard_stay')
    cyl(0.215, 0.015, (cx, iy + 0.10, cz), (math.pi / 2, 0, 0), IMPELLER, verts=96, name='impeller_backplate')
    for k in range(12):
        a = 2 * math.pi * k / 12
        box((0.12, 0.08, 0.008), (cx + 0.14 * math.cos(a), iy + 0.06, cz + 0.14 * math.sin(a)), (0, -a - 0.6, 0), IMPELLER, bevel=0.002, name='blade')
    cyl(0.05, 0.05, (cx, iy + 0.05, cz), (math.pi / 2, 0, 0), IMPELLER, verts=48, bevel=0.01, name='impeller_hub')
    sphere(0.035, (cx, iy + 0.03, cz), (1, 0.6, 1), STEEL, name='hub_nose')

    # 베어링 받침 + 필로우 블록 2개(그리스 니플) + 축 + 커플링(노란 보호 덮개) + 전동기
    box((0.34, 0.20, cz - 0.07 - base_z), (cx + 0.42, 0, (cz - 0.07 + base_z) / 2), m=FRAME, bevel=0.008, name='pedestal')
    for bx in (cx + 0.32, cx + 0.52):
        box((0.07, 0.20, 0.05), (bx, 0, cz - 0.065), m=FRAME, bevel=0.006, name='pillow_base')
        cyl(0.065, 0.07, (bx, 0, cz), (0, math.pi / 2, 0), FRAME, verts=48, bevel=0.008, name='pillow_block')
        cyl(0.006, 0.02, (bx, 0, cz + 0.07), m=BRASS, verts=6, name='grease_nipple')
        for sy in (-0.075, 0.075):
            bolt((bx, sy, cz - 0.035), 'Z', r=0.008, h=0.012)
    cyl(0.028, 0.40, (cx + 0.40, 0, cz), (0, math.pi / 2, 0), STEEL, verts=32, name='shaft')
    cyl(0.065, 0.06, (cx + 0.66, 0, cz), (0, math.pi / 2, 0), STEEL_DARK, verts=48, bevel=0.005, name='coupling_hub')
    cyl(0.065, 0.06, (cx + 0.74, 0, cz), (0, math.pi / 2, 0), STEEL_DARK, verts=48, bevel=0.005, name='coupling_hub2')
    box((0.22, 0.19, 0.16), (cx + 0.70, 0, cz + 0.02), m=GUARD, bevel=0.06, name='coupling_guard')
    box((0.22, 0.20, 0.012), (cx + 0.70, 0, cz - 0.07), m=GUARD, bevel=0.004, name='guard_foot')
    mped = cz - 0.14 - 0.035 - base_z
    box((0.38, 0.30, mped), (cx + 0.99, 0, base_z + mped / 2), m=FRAME, bevel=0.006, name='motor_pedestal')
    motor((cx + 0.98, 0, cz), 0.42, 0.14, 'X', MOTOR_B, foot_z=base_z + mped, name='motor')
    cyl(0.015, 0.03, (cx + 0.99, -0.07, cz + 0.205), (math.pi / 2, 0, 0), BRASS, verts=6, name='cable_gland')
    tube([(cx + 0.99, -0.085, cz + 0.205), (cx + 0.99, -0.15, cz + 0.17), (cx + 1.0, -0.17, base_z + mped + 0.02), (cx + 1.02, -0.17, base_z + 0.02)], 0.009, BLACK, 'power_cable')
    rec = Vector((cx, iy - 0.06, cz))
    rec_normal = Vector((0, -1, 0))
    cam = dict(loc=(-1.95, -2.5, 1.55), target=(0.12, 0.0, 0.56), lens=60)
    return rec, rec_normal, cam


# ───────────────────────── 기어박스(감속기) ─────────────────────────

def build_gearbox():
    CASTG = hammertone('gear_cast', '#5F6F7B', '#2C343A', metallic=0.35, rough=0.48, scale=34, bump=0.28, coat=0.25)
    FRAME = worn_paint('frame_dark', '#3A4044', '#1B1D1F', rough=0.5, coat=0.15, chips=0.08, chip_scale=24)
    MOTOR_B = worn_paint('motor_bluegrey', '#5A6C7B', '#2E3840', rough=0.42, coat=0.3)
    GUARD = worn_paint('guard_yellow', '#F2B705', '#5A4A10', rough=0.45, coat=0.25, chips=0.04, chip_scale=20)
    SEAL = mat('seal_black', srgb('#141517'), 0.0, 0.6)
    BLACK = mat('black_cap', srgb('#1B1D20'), 0.2, 0.5)

    base_z = 0.10
    # 받침 프레임(ㄷ형강) + 앵커 볼트
    for sy in (-0.19, 0.19):
        channel_x(-0.62, 0.86, sy, base_z - 0.10, 0.10, 0.055, 0.008, FRAME, open_side=1 if sy < 0 else -1, name='rail')
    for sx in (-0.56, -0.12, 0.38, 0.80):
        box((0.05, 0.40, 0.04), (sx, 0, base_z - 0.02), m=FRAME, bevel=0.003, name='cross')
    for sx in (-0.58, 0.82):
        for sy in (-0.22, 0.22):
            box((0.10, 0.10, 0.012), (sx, sy * 1.0, 0.006), m=FRAME, bevel=0.002, name='anchor_pad')
            cyl(0.008, 0.05, (sx, sy, 0.025), m=STEEL, verts=12, name='anchor_bolt')
            bolt((sx, sy, 0.018), 'Z', r=0.012, h=0.012)
    box((0.50, 0.40, 0.02), (-0.12, 0, base_z + 0.01), m=FRAME, bevel=0.003, name='gear_mount_plate')

    # 하우징(주물): 아래·위 몸체, 분할 플랜지, 리브, 베어링 보스, 점검 커버, 공기빼기, 유면창, 배유 마개, 들고리
    hx = -0.12
    z0 = base_z + 0.02
    hz = z0 + 0.25
    box((0.44, 0.34, 0.31), (hx, 0, z0 + 0.155), m=CASTG, bevel=0.03, name='housing_lower')
    box((0.40, 0.30, 0.17), (hx, 0, z0 + 0.39), m=CASTG, bevel=0.04, name='housing_upper')
    box((0.48, 0.38, 0.022), (hx, 0, z0 + 0.31), m=CASTG, bevel=0.006, name='split_flange')
    for sx in (-0.21, -0.07, 0.07, 0.21):
        for sy in (-0.18, 0.18):
            bolt((hx + sx, sy, z0 + 0.327), 'Z', r=0.008, h=0.016)
    for sy in (-0.172, 0.172):
        for sx in (-0.15, 0.0, 0.15):
            box((0.018, 0.022, 0.27), (hx + sx, sy, z0 + 0.155), m=CASTG, bevel=0.006, name='rib')
    for side, r_ in ((-1, 0.115), (1, 0.10)):
        cyl(r_, 0.05, (hx + side * 0.235, 0, hz), (0, math.pi / 2, 0), CASTG, verts=64, bevel=0.01, name='bearing_boss')
    box((0.20, 0.012, 0.15), (hx + 0.07, -0.176, z0 + 0.16), m=CASTG, bevel=0.01, name='inspection_cover')
    for sx in (-0.085, 0.085):
        for sz in (-0.06, 0.06):
            bolt((hx + 0.07 + sx, -0.186, z0 + 0.16 + sz), 'Y', r=0.007)
    cyl(0.022, 0.012, (hx - 0.12, -0.176, z0 + 0.10), (math.pi / 2, 0, 0), BRASS, verts=32, name='sight_ring')
    cyl(0.016, 0.014, (hx - 0.12, -0.178, z0 + 0.10), (math.pi / 2, 0, 0), SIGHT, verts=32, name='sight_glass')
    cyl(0.013, 0.02, (hx - 0.12, -0.176, z0 + 0.03), (math.pi / 2, 0, 0), BRASS, verts=6, name='drain_plug')
    cyl(0.012, 0.03, (hx + 0.05, 0, z0 + 0.49), m=BRASS, verts=6, name='breather_stem')
    sphere(0.022, (hx + 0.05, 0, z0 + 0.51), (1, 1, 0.6), BRASS, name='breather_cap')
    for sx in (-0.13, 0.13):
        torus(0.03, 0.01, (hx + sx, 0, z0 + 0.50), (math.pi / 2, 0, 0), CASTG, name='lifting_eye')
    box((0.13, 0.004, 0.07), (hx - 0.05, -0.172, z0 + 0.40), m=mat('plate_alu', srgb('#B9BEC3'), 0.85, 0.35), bevel=0.002, name='gear_plate')
    emboss_text('HELICAL GEAR', (hx - 0.05, -0.1745, z0 + 0.41), 0.0095, mat('plate_ink', srgb('#22262B'), 0.2, 0.5), name='gear_plate_text')
    emboss_text('i = 20.0', (hx - 0.05, -0.1745, z0 + 0.39), 0.0085, mat('plate_ink', srgb('#22262B'), 0.2, 0.5), name='gear_plate_text2')

    # 출력축(왼쪽 −X): 베어링 커버 + 오일 실 + 축 + 키
    cyl(0.12, 0.03, (hx - 0.275, 0, hz), (0, math.pi / 2, 0), CASTG, verts=64, bevel=0.006, name='output_cover')
    for k in range(6):
        a = 2 * math.pi * k / 6
        bolt((hx - 0.292, 0.095 * math.cos(a), hz + 0.095 * math.sin(a)), 'X', r=0.007)
    torus(0.058, 0.008, (hx - 0.295, 0, hz), (0, math.pi / 2, 0), SEAL, name='oil_seal')
    cyl(0.052, 0.24, (hx - 0.41, 0, hz), (0, math.pi / 2, 0), STEEL, verts=64, bevel=0.003, name='output_shaft')
    box((0.12, 0.016, 0.012), (hx - 0.45, 0, hz + 0.051), m=STEEL_DARK, bevel=0.001, name='key')

    # 입력측: 입력축 + 커플링(노란 덮개) + 전동기 받침 + 전동기
    cyl(0.03, 0.14, (hx + 0.31, 0, hz), (0, math.pi / 2, 0), STEEL, verts=32, name='input_shaft')
    for k, xx in enumerate((hx + 0.36, hx + 0.44)):
        cyl(0.075, 0.06, (xx, 0, hz), (0, math.pi / 2, 0), STEEL_DARK, verts=48, bevel=0.005, name='coupling_hub')
    box((0.22, 0.20, 0.18), (hx + 0.40, 0, hz + 0.01), m=GUARD, bevel=0.07, name='coupling_guard')
    box((0.24, 0.24, 0.012), (hx + 0.40, 0, z0 + 0.006), m=GUARD, bevel=0.004, name='guard_foot')
    tube([(hx + 0.32, 0.10, z0 + 0.012), (hx + 0.33, 0.10, hz - 0.08)], 0.008, GUARD, 'guard_post')
    tube([(hx + 0.48, -0.10, z0 + 0.012), (hx + 0.47, -0.10, hz - 0.08)], 0.008, GUARD, 'guard_post')
    m_r = 0.13
    ped_h = hz - m_r - 0.02 - z0
    box((0.36, 0.30, ped_h), (hx + 0.72, 0, z0 + ped_h / 2), m=FRAME, bevel=0.006, name='motor_pedestal')
    motor((hx + 0.74, 0, hz), 0.42, m_r, 'X', MOTOR_B, foot_z=z0 + ped_h, name='motor')
    cyl(0.015, 0.03, (hx + 0.75, -0.065, hz + 0.195), (math.pi / 2, 0, 0), BRASS, verts=6, name='cable_gland')
    tube([(hx + 0.75, -0.08, hz + 0.195), (hx + 0.76, -0.16, hz + 0.15), (hx + 0.78, -0.20, z0 + 0.10), (hx + 0.80, -0.22, 0.02)], 0.009, BLACK, 'power_cable')
    rec = Vector((hx + 0.02, -0.12, z0 + 0.48))
    rec_normal = Vector((0, -0.7, 0.7)).normalized()
    cam = dict(loc=(-1.6, -2.2, 1.25), target=(0.12, 0.0, 0.32), lens=62)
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



def hero_render(rec, cam_cfg):
    """앱 결과 화면용: 고해상도 미용 렌더 + 고장 부위별 마스크 + 표시 지점 좌표."""
    cam = studio(cam_cfg)
    setup_render()
    r = scene.render
    r.resolution_x, r.resolution_y = (1000, 750) if PREVIEW else (2000, 1500)
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    bpy.context.view_layer.update()
    pins = {}
    for part, (objs, pt) in COMPRESSOR_PARTS.items():
        if pt is None:
            continue
        q = world_to_camera_view(scene, cam, pt)
        pins[part] = dict(x=round(q.x, 4), y=round(1 - q.y, 4))
    q = world_to_camera_view(scene, cam, rec)
    pins['rec'] = dict(x=round(q.x, 4), y=round(1 - q.y, 4))
    (OUT / 'compressor_hero_pins.json').write_text(json.dumps(pins, indent=1), encoding='utf-8')
    r.filepath = str(OUT / 'compressor_hero.png')
    bpy.ops.render.render(write_still=True)
    # 마스크: 해당 부위는 흰 발광, 나머지는 가림(holdout). 바닥 그림자는 끈다.
    white = bpy.data.materials.new('mask_white')
    white.use_nodes = True
    wn = white.node_tree.nodes
    for nd in list(wn):
        if nd.type != 'OUTPUT_MATERIAL':
            wn.remove(nd)
    em = wn.new('ShaderNodeEmission'); em.inputs['Strength'].default_value = 1.0
    white.node_tree.links.new(em.outputs[0], wn['Material Output'].inputs['Surface'])
    hold = bpy.data.materials.new('mask_hold')
    hold.use_nodes = True
    hn = hold.node_tree.nodes
    for nd in list(hn):
        if nd.type != 'OUTPUT_MATERIAL':
            hn.remove(nd)
    ho = hn.new('ShaderNodeHoldout')
    hold.node_tree.links.new(ho.outputs[0], hn['Material Output'].inputs['Surface'])
    bpy.data.objects['backdrop'].hide_render = True
    scene.cycles.samples = 16
    scene.cycles.use_denoising = False
    scene.view_settings.view_transform = 'Standard'
    for part, (objs, pt) in COMPRESSOR_PARTS.items():
        if pt is None:
            continue
        ids = {o.name for o in objs}
        for o in MACHINE_OBJS:
            if o.type == 'MESH':
                o.data.materials.clear()
                o.data.materials.append(white if o.name in ids else hold)
        r.filepath = str(OUT / f'compressor_mask_{part}.png')
        bpy.ops.render.render(write_still=True)
        print('mask', part, len(ids))
    print('hero done', pins)


def main():
    builders = dict(compressor=build_compressor, fan=build_fan, gearbox=build_gearbox)
    rec, rec_normal, cam_cfg = builders[MACHINE]()
    # 녹음 지점 노드(앱 3D 뷰어가 이 위치에 핀을 띄운다)
    e = bpy.data.objects.new('rec_point', None)
    e.location = rec
    e.empty_display_size = 0.03
    e['normal'] = list(rec_normal)
    scene.collection.objects.link(e)
    # 앱 3D 뷰어용: 고장 부위 물체 이름에 'fault_<부위>__' 접두어, 부위 표시 지점에 빈 노드 'mark_<부위>'
    markers = []
    for part, (objs, pt) in COMPRESSOR_PARTS.items():
        for o in objs:
            o.name = f'fault_{part}__{o.name}'
        if pt is not None:
            mk = bpy.data.objects.new(f'mark_{part}', None)
            mk.location = pt
            mk.empty_display_size = 0.02
            scene.collection.objects.link(mk)
            markers.append(mk)
    if HERO:
        hero_render(rec, cam_cfg)
        return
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
            tag_c = Vector((0.0, -0.234, 0.47)) if MACHINE == 'compressor' else Vector((0.12, -0.25, 0.40))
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
    # 렌더 이미지와 핀 좌표(카메라 위치가 반영되도록 먼저 갱신)
    bpy.context.view_layer.update()
    p = world_to_camera_view(scene, cam, rec)
    (OUT / f'{MACHINE}_pin.json').write_text(json.dumps(dict(x=round(p.x, 4), y=round(1 - p.y, 4))), encoding='utf-8')
    scene.render.filepath = str(OUT / f'{MACHINE}.png')
    bpy.ops.render.render(write_still=True)
    # GLB(기계 + rec_point만). glTF는 절차적 노드를 옮기지 못하므로 렌더 뒤 재질을 기본 색·거칠기만 남긴다
    for m in bpy.data.materials:
        if not m.node_tree:
            continue
        nt = m.node_tree
        pr = nt.nodes.get('Principled BSDF')
        out = nt.nodes.get('Material Output')
        if pr is None or out is None:
            continue
        for name in ('Base Color', 'Roughness', 'Normal', 'Metallic'):
            for lk in list(pr.inputs[name].links):
                nt.links.remove(lk)
        pr.inputs['Base Color'].default_value = m.diffuse_color
        nt.links.new(pr.outputs[0], out.inputs['Surface'])
    bpy.ops.object.select_all(action='DESELECT')
    for o in MACHINE_OBJS + [e] + markers:
        if o not in RENDER_ONLY:
            o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(OUT / f'{MACHINE}.glb'), export_format='GLB', use_selection=True,
                              export_apply=True, export_extras=True, export_yup=True)
    print('done', MACHINE, 'pin', p.x, 1 - p.y)


main()
