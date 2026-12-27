"""只读对比同一 .bbmodel 绘色前后两个副本；不导出贴图。"""
import argparse
import base64
from collections import Counter, defaultdict
import io
import json
import math
from pathlib import Path

from PIL import Image, ImageChops


def decode(model, index):
    if index < 0:
        raise ValueError('贴图序号应从 0 开始')
    tex = model['textures'][index]
    src = tex.get('source', '')
    if not src.startswith('data:image/png;base64,'):
        raise ValueError('仅支持内嵌静态 PNG')
    with Image.open(io.BytesIO(base64.b64decode(src.split(',', 1)[1], validate=True)), formats=['PNG']) as pic:
        if pic.width * pic.height > 4194304 or getattr(pic, 'is_animated', False):
            raise ValueError('图像太大或不是静态图')
        result = pic.convert('RGBA')
    dims = tuple(tex.get('uv_' + axis) or model['resolution'][axis] for axis in ('width', 'height'))
    if not all(math.isfinite(x) and x > 0 for x in dims):
        raise ValueError('逻辑 UV 尺寸无效')
    return result, dims, tex['uuid']


def index(items):
    result = {item['uuid']: item for item in items}
    if len(result) != len(items):
        raise ValueError('UUID 重复，不能比较')
    return result


def parents(nodes, parent=None):
    for node in nodes:
        if isinstance(node, str):
            yield node, parent
        else:
            yield node['uuid'], parent
            yield from parents(node['children'], node['uuid'])


def signatures(model):
    geom = {}
    uv = {}
    for key, obj in index(model['elements'] + model.get('groups', [])).items():
        geom[key] = {k: obj.get(k) for k in ('type','from','to','origin','rotation','inflate','visibility','export','scale')}
        if 'faces' in obj:
            uv[key] = (obj.get('box_uv', model['meta'].get('box_uv', False)), obj['faces'])
    return geom, uv, dict(parents(model['outliner']))


def compare(before, after, number=0, show_faces=False):
    img, dims, uid = decode(before, number)
    painted, new_dims, current = decode(after, number)
    if not uid or uid != current or dims != new_dims or img.size != painted.size:
        raise ValueError('贴图身份、逻辑尺寸或物理尺寸改变，不做同图差分')
    differences = {}
    for label, left, right in zip(('几何或显隐','逐面UV或材质','父链'), signatures(before), signatures(after)):
        differences[label] = sum(k not in left or k not in right or left[k] != right[k] for k in left.keys() | right.keys())
    delta = ImageChops.difference(img, painted)
    pixels = delta.get_flattened_data() if hasattr(delta, 'get_flattened_data') else delta.getdata()
    changed = {i for i, px in enumerate(pixels) if any(px)}
    w, h = painted.size
    usages = Counter(); by_cube = defaultdict(set); counts = Counter(); examples = []
    occupied = bytearray(w*h)
    regions = []
    per_face = []
    budget = 0
    for ordinal, cube in enumerate(after['elements'], 1):
        if cube.get('type', 'cube') != 'cube' or cube.get('box_uv', after['meta'].get('box_uv',False)):
            raise ValueError('仅支持原生逐面 UV 方块')
        for side, face in cube['faces'].items():
            if type(face.get('texture')) is bool or face.get('texture') not in (number, uid):
                continue
            coords = [v * (w,h)[i%2] / dims[i%2] for i,v in enumerate(face['uv'])]
            if not all(math.isfinite(v) and abs(v-round(v)) < 1e-5 for v in coords):
                raise ValueError('存在非整数物理像素边界，先核对 UV，不能精确计数')
            x, X = sorted(round(v) for v in coords[::2]); y, Y = sorted(round(v) for v in coords[1::2])
            if not (0 <= x < X <= w and 0 <= y < Y <= h):
                raise ValueError('存在退化或越界面')
            counts['绑定面'] += 1
            area = (X-x)*(Y-y)
            budget += area
            if budget > 16000000:
                raise ValueError('累计采样面积过大，请缩小检查范围')
            hit = 0
            for row in range(y,Y):
                for i in range(row*w+x,row*w+X):
                    occupied[i] = 1
                    if i not in changed:
                        continue
                    hit += 1
                    usages[i] += 1
                    by_cube[i].add(cube['uuid'])
                    if usages[i] == 2 and len(examples) < 5:
                        examples.append(i)
            if show_faces:
                per_face.append({'面':f"{ordinal}:{cube.get('name','?')}/{side}", '像素':area, '变化':hit, '未变':area-hit})
            if hit == area:
                counts['全部像素有变化的面'] += 1
            if hit:
                counts['有改色面'] += 1
                if painted.crop((x,y,X,Y)).getcolors(1) is None:
                    counts['改后多色面'] += 1
                regions.append((x,y,X,Y,f"{ordinal}:{cube.get('name','?')}/{side}"))
    details = []
    for i in examples:
        recipients = [label for x,y,X,Y,label in regions if x <= i%w < X and y <= i//w < Y]
        details.append({'位置':[i%w,i//w], '接收面数':usages[i], '接收面':recipients[:8]})
    outside = changed-usages.keys()
    return {'结构差异数':differences, '物理尺寸':img.size, '变化像素':len(changed), '未落入所查UV的变化像素':len(outside),
            '分配区像素':sum(occupied), '分配区未变像素':sum(occupied)-len(usages), '区外示例':[[i%w,i//w] for i in sorted(outside)[:5]],
            '跨面共享变化像素':sum(n>1 for n in usages.values()), '跨块共享变化像素':sum(len(items)>1 for items in by_cube.values()),
            '共享示例':details,'面统计':dict(counts), **({'逐面':per_face} if show_faces else {})}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path); parser.add_argument('after', type=Path)
    parser.add_argument('--texture', type=int, default=0)
    parser.add_argument('--faces', action='store_true', help='列出每个绑定面的变化和未变像素')
    args = parser.parse_args()
    try:
        a,b = (json.loads(p.read_text(encoding='utf-8-sig')) for p in (args.before,args.after))
        result = compare(a,b,args.texture,args.faces)
    except (ValueError,OSError,KeyError,TypeError,AttributeError,IndexError,OverflowError,RecursionError,Image.DecompressionBombError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(any(result['结构差异数'].values()))


if __name__ == '__main__':
    raise SystemExit(main())
