"""只读检查第一代素体同源副本和显式分组的前刘海。"""
import argparse
from decimal import Decimal, ROUND_HALF_UP
import json
import math
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / 'assets' / '第一代素体.bbmodel'
EPS = 1e-6


def index(data):
    nodes = {}
    for item in data['groups'] + data['elements']:
        uid = item['uuid']
        if uid in nodes:
            raise ValueError('UUID 重复')
        nodes[uid] = item
    parents = {}

    def walk(items, parent):
        for item in items:
            uid = item if isinstance(item, str) else item['uuid']
            if uid in parents or uid not in nodes:
                raise ValueError('层级重复或引用丢失')
            parents[uid] = parent
            if isinstance(item, dict):
                walk(item['children'], uid)

    walk(data['outliner'], None)
    if nodes.keys() != parents.keys():
        raise ValueError('存在未挂接节点')
    return nodes, parents


def vec(obj, key):
    values = obj[key] if key in ('from', 'to') else obj.get(key, [0, 0, 0])
    if len(values) != 3 or not all(math.isfinite(v) for v in values):
        raise ValueError('无效坐标：' + key)
    return values


def shape(obj):
    return tuple(b - a for a, b in zip(vec(obj, 'from'), vec(obj, 'to')))


def check(data, base, require_fringe=False):
    nodes, parents = index(data)
    issues = []
    strands = {}
    peak = 0.0
    for group in data['groups']:
        name = group['name']
        if not name.startswith('Fringe_'):
            continue
        if name in strands:
            issues.append(name + ' 重名')
        strands[name] = []
        parts = [nodes[k] for k, parent in parents.items() if parent == group['uuid']]
        if not parts or any(p.get('type') != 'cube' for p in parts):
            issues.append(name + ' 须直接包含同一束的全部 Cube')
            continue
        sizes = [shape(p) for p in parts]
        if any(min(size) <= 0 for size in sizes):
            issues.append(name + ' 有退化或反向尺寸')
        for axis in (0, 2):
            values = [s[axis] for s in sizes]
            strands[name].append(f'{"XYZ"[axis]} 极差 {max(values)-min(values):.5f} u')
            if max(values) - min(values) > 0.1 + EPS:
                issues.append(f'{name} 局部{"XZ"[axis // 2]} 极差 {max(values)-min(values):.5f} u 超过 0.1')
        if any(abs(p.get('inflate', 0)) > .001 + EPS for p in parts):
            issues.append(name + ' 检查膨胀量，不得改变截面')
    if require_fringe and not strands:
        issues.append('未识别 Fringe_ 发束，不能判定已验刘海')
    if base is None:
        return issues, strands, None

    ref, old = index(base)
    hair, = [g['uuid'] for g in base['groups'] if g['name'] == 'HairAll']
    eyes, = [g['uuid'] for g in base['groups'] if g['name'] == 'Eyes']
    shell = {k for k, parent in old.items() if parent == hair and ref[k]['name'] != 'bone5'}

    def subtree(parent_map, root):
        found = {root}
        for uid, parent in parent_map.items():  # index 按先父后子遍历
            if parent in found:
                found.add(uid)
        return found

    eye_nodes = subtree(old, eyes)
    eye_parts = {k for k in eye_nodes if 'from' in ref[k]}
    if len(shell) != 9 or len(eye_parts) != 36:
        raise ValueError('随包基模不匹配')
    if subtree(parents, eyes) != eye_nodes:
        issues.append('Eyes 层级增删或换挂')
    locked = shell | eye_nodes
    for root in (eyes, hair):
        while root is not None:
            locked.add(root)
            root = old[root]
    for uid in sorted(locked):
        a, b = ref[uid], nodes.get(uid)
        label = a['name'] + ':' + uid[:8]
        if b is None or parents[uid] != old[uid]:
            issues.append(label + ' 缺失或父级改变')
            continue
        keys = ['origin', 'rotation'] + (['from', 'to'] if uid in shell else [])
        if any(abs(x-y) > EPS for key in keys for x,y in zip(vec(a,key), vec(b,key))):
            issues.append(label + ' 受保护几何或变换改变')
        for key, default in [('name', ''), ('type', 'group'), ('visibility', True), ('export', True), ('inflate', 0), ('scale', [1,1,1])]:
            if a.get(key, default) != b.get(key, default):
                issues.append(label + ' 改动 ' + key)
        if uid in shell or uid in eye_parts:
            if a['faces'] != b['faces'] or a.get('box_uv', False) != b.get('box_uv', False):
                issues.append(label + ' 原面或 UV 变动，请复核')
        if uid in eye_parts:
            for i, (u,v) in enumerate(zip(shape(a), shape(b))):
                delta = (b['from'][i] - a['from'][i]) + (v-u)/2
                change = max(abs(v-u), abs(delta))
                if u:
                    peak = max(peak, change / abs(u))
                elif change > EPS:
                    peak = math.inf
                if change > abs(u)*.25 + EPS:
                    issues.append(f'{label} 局部{"XYZ"[i]} 尺寸或中心位移超过原轴长 25%')
    return issues, strands, peak


def check_density(data, base, density=1):
    if not math.isfinite(density) or density <= 0:
        raise ValueError('密度必须为正有限数')
    old = {e['uuid'] for e in base['elements']}
    added = [e for e in data['elements'] if e['uuid'] not in old]
    if not added:
        return 0, []

    import base64
    import io
    from PIL import Image

    texture, = data['textures']
    prefix, encoded = texture['source'].split(',', 1)
    if prefix != 'data:image/png;base64':
        raise ValueError('新增面仅支持单张内嵌静态 PNG')
    with Image.open(io.BytesIO(base64.b64decode(encoded, validate=True))) as image:
        if image.format != 'PNG' or image.is_animated:
            raise ValueError('需要静态 PNG')
        width, height = image.size
        image.load()
    res = data['resolution']
    logical = [texture.get('uv_' + axis, res[axis]) for axis in ('width', 'height')]
    if not all(math.isfinite(n) and n > 0 for n in logical):
        raise ValueError('逻辑 UV 尺寸无效')
    sx, sy = width / logical[0], height / logical[1]
    axes = {'north': (0,1), 'south': (0,1), 'east': (2,1),
            'west': (2,1), 'up': (0,2), 'down': (0,2)}
    errors = []
    count = 0
    for cube in added:
        label = cube['name']
        if cube['type'] != 'cube' or cube.get('box_uv', data.get('meta', {}).get('box_uv')):
            raise ValueError(label + ' 新件须为逐面 UV 方块')
        # 先按工程十进制坐标求差，避免恰好半格的边因浮点减法被向下取整。
        lengths = (abs(Decimal(str(b)) - Decimal(str(a)))
                   for a, b in zip(vec(cube, 'from'), vec(cube, 'to')))
        pixels = [max(1, int((n * Decimal(str(density))).to_integral_value(rounding=ROUND_HALF_UP)))
                  for n in lengths]
        start = count
        for side, face in cube['faces'].items():
            if face.get('texture') is None:
                continue
            count += 1
            rotation = face.get('rotation', 0)
            if face['texture'] != 0 or rotation % 90:
                raise ValueError(f'{label}/{side} 纹理引用或面旋转异常')
            u, v, r, b = face['uv']
            actual = (abs(r-u)*sx, abs(b-v)*sy)
            if rotation % 180:
                actual = actual[::-1]
            expected = tuple(pixels[i] for i in axes[side])
            if not all(abs(a-e) <= EPS for a, e in zip(actual, expected)):
                errors.append(f'{label}/{side} 实际 {actual[0]:g}×{actual[1]:g}，应为 {expected[0]}×{expected[1]} px')
        if count == start:
            raise ValueError(label + ' 没有绑定纹理的面')
    return count, errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project', type=Path)
    parser.add_argument('--require-fringe', action='store_true', help='本批含刘海，缺束组时报错')
    parser.add_argument('--fringe-only', action='store_true', help='仅查前发，不比较基模')
    parser.add_argument('--density', type=float, default=1, help='新增面物理像素/单位，默认 1×')
    args = parser.parse_args()
    try:
        data = json.loads(args.project.read_text(encoding='utf-8-sig'))
        base = None if args.fringe_only else json.loads(BASE.read_text(encoding='utf-8-sig'))
        issues, strands, peak = check(data, base, args.require_fringe or args.fringe_only)
        if base is not None:
            count, errors = check_density(data, base, args.density)
            print(f'新增绑定面 {args.density:g}×：共 {count}，符合 {count-len(errors)}，偏差 {len(errors)}（最多列 5 项）')
            issues.extend(errors[:5])
    except (ImportError, OSError, ValueError, KeyError, TypeError, IndexError, OverflowError) as exc:
        print('无法检查：', exc, file=sys.stderr)
        return 2
    print('基模：' + ('未查' if base is None else '对照 9 块发壳、36 块眉眼及父链'))
    if peak is not None:
        print(f'可比眉眼轴最大变化：{peak:.2%}' if math.isfinite(peak) else '眉眼原零尺寸轴改变')
    if not strands:
        print('前发未检出，不代表刘海通过')
    for name, ranges in sorted(strands.items()):
        print(name, '，'.join(ranges))
    for issue in issues:
        print('-', issue)
    print('仅查所列静态字段；另核对漏标发束、遮盖、绘色和动作。')
    return int(bool(issues))


if __name__ == '__main__':
    sys.exit(main())
