"""只读抽查原生 Cube 工程；不打开外链，不输出坐标、图像或源数据。"""
import argparse
import base64
import io
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    Image = None

AXES = {'north': (0, 1), 'south': (0, 1), 'east': (2, 1), 'west': (2, 1),
        'up': (0, 2), 'down': (0, 2)}


def vector(a, n):
    return isinstance(a, list) and len(a) == n and all(type(v) in (int, float) and math.isfinite(v) for v in a)


def inspect(data, target=None, group=None):
    errors, warnings, counts = Counter(), Counter(), Counter()
    examples = defaultdict(list)

    def mark(bucket, reason, label):
        bucket[reason] += 1
        if len(examples[reason]) < 3:
            examples[reason].append(str(label)[:100])

    def index(items, kind):
        result = {}
        for item in items:
            key = item.get('uuid')
            if not key or key in result:
                mark(errors, kind + ' UUID 缺失或重复', item.get('name'))
            else:
                result[key] = item
        return result

    if not isinstance(data.get('elements'), list) or not isinstance(data.get('outliner'), list):
        raise ValueError('需要带 elements 和 outliner 的 .bbmodel')
    elements = index(data['elements'], '元素')
    groups = index(data.get('groups', []), '组')
    seen, names = set(), Counter()
    selected = []

    def walk(nodes, inside):
        for node in nodes:
            key = node if isinstance(node, str) else node.get('uuid')
            if not key or key in seen:
                mark(errors, '层级节点重复或无标识', 'outliner')
                continue
            seen.add(key)
            if isinstance(node, str):
                if key not in elements:
                    mark(errors, '层级引用缺失元素', 'outliner')
                elif inside:
                    selected.append(elements[key])
                continue
            meta = groups.get(key, node)
            name = meta.get('name', '')
            if not name:
                mark(warnings, '没有组名或未能解析组', 'outliner')
            names[name] += 1
            if 'origin' in meta and not vector(meta['origin'], 3):
                mark(errors, '枢轴无效', name)
            walk(node.get('children', []), inside or group == name)

    walk(data['outliner'], group is None)
    for key in (set(elements) | set(groups)) - seen:
        mark(errors, '层级未引用', (elements.get(key) or groups[key]).get('name'))
    for name, n in names.items():
        if n > 1:
            mark(warnings, '组名重复，检查动画绑定', name)
    if group is not None and names[group] != 1:
        raise ValueError('目标组不存在或不唯一')
    if not selected:
        mark(warnings, '范围内没有元素', group or '整模')
    textures = data.get('textures', [])
    images = {}
    for i, tex in enumerate(textures):
        src = tex.get('source', '') or ''
        if not src.startswith('data:image/png;base64,') or Image is None:
            mark(warnings, '没有内嵌 PNG 或缺 Pillow，未测物理像素', i)
            continue
        try:
            raw = base64.b64decode(src.split(',', 1)[1], validate=True)
            with Image.open(io.BytesIO(raw), formats=['PNG']) as im:
                if im.width * im.height > 16777216:
                    raise ValueError('像素过多')
                images[i] = im.convert('RGBA')
        except (ValueError, OSError, Image.DecompressionBombError):
            mark(warnings, 'PNG 无法解码或超出检查预算', i)
    resolution = data.get('resolution', {})
    samples = defaultdict(list)
    islands = {}
    for b in selected:
        label = b.get('name', '?')
        if b.get('type', 'cube') != 'cube':
            mark(warnings, '非 Cube 未测', label)
            continue
        counts['方块'] += 1
        if b.get('box_uv', data.get('meta', {}).get('box_uv', False)):
            mark(warnings, '盒式 UV，跳过逐面测量', label)
            continue
        if not all(vector(b.get(k), 3) for k in ['from', 'to']):
            mark(errors, '尺寸无效', label)
            continue
        size = [abs(a - z) for a, z in zip(b['from'], b['to'])]
        if min(size) == 0:
            mark(warnings, '零厚度，核对是否有意', label)
        for side, axes in AXES.items():
            face = b.get('faces', {}).get(side)
            loc = f'{label}/{side}'
            if not face or face.get('texture') is None:
                counts['未绑定或禁用面'] += 1
                continue
            counts['绑定面'] += 1
            ref = face['texture']
            if isinstance(ref, str):
                ref = next((i for i, t in enumerate(textures) if t.get('uuid') == ref), None)
            if type(ref) is not int or not 0 <= ref < len(textures):
                mark(errors, '贴图引用不可解析', loc)
                continue
            tex = textures[ref]
            logical = [tex.get('uv_' + k) or resolution.get(k) for k in ('width', 'height')]
            uv = face.get('uv')
            if not vector(uv, 4) or not vector(logical, 2) or min(logical) <= 0:
                mark(errors, 'UV 或逻辑尺寸无效', loc)
                continue
            if any(v < -1e-6 or v > logical[i % 2] + 1e-6 for i, v in enumerate(uv)):
                mark(errors, 'UV 越界', loc)
                continue
            if ref not in images:
                continue
            im = images[ref]
            coords = [v * im.size[i % 2] / logical[i % 2] for i, v in enumerate(uv)]
            x, X = sorted(coords[::2]); y, Y = sorted(coords[1::2])
            if X == x or Y == y:
                mark(warnings, '零面积 UV', loc)
                continue
            region = im.crop((math.floor(x), math.floor(y), math.ceil(X), math.ceil(Y)))
            if region.getchannel('A').getextrema()[0] < 255:
                counts['含透明或半透明面'] += 1
                continue
            if region.getcolors(1) is not None:
                counts['纯色面'] += 1
                continue
            key = (ref, x, y, X, Y)
            if key in islands:
                mark(warnings, '同区非纯色，核对镜像或误共享', islands[key] + ' / ' + loc)
            islands[key] = loc
            edges = [size[i] for i in axes]
            if min(edges) < 1:
                counts['窄面排除'] += 1
                continue
            pixels = [X - x, Y - y]
            if face.get('rotation', 0) % 180 == 90:
                pixels.reverse()
            samples[ref].append([v / length for v, length in zip(pixels, edges)])
            if target is not None and any(abs(v - max(1, math.floor(length * target + .5))) > 1 + 1e-6 for v, length in zip(pixels, edges)):
                mark(warnings, '偏离指定值超过一像素', loc)
    if not samples:
        mark(warnings, '没有可定标宽面，不推断密度', group or '整模')
    density = {i: {'面数': len(rows), '横纵中位数': [round(statistics.median(axis), 4) for axis in zip(*rows)]} for i, rows in samples.items()}
    return {'范围': group or '整模', '全工程组数': sum(names.values()), '计数': counts, '按贴图密度': density,
            '错误': errors, '待复核': warnings, '示例': examples}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path)
    parser.add_argument('--group')
    parser.add_argument('--target', type=float, default=1.0, help='默认 1 px/u')
    args = parser.parse_args()
    if args.target is not None and not (math.isfinite(args.target) and args.target > 0):
        parser.error('目标密度必须为有限正数')
    try:
        result = inspect(json.loads(args.model.read_text(encoding='utf-8-sig')), args.target, args.group)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result['错误'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
