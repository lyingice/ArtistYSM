"""只读检查单图集逐面 UV 是否越过指定的等分色格。不读取或执行图像内容。"""
import argparse
import json
import math
from collections import Counter
from pathlib import Path


def inspect(model, columns, rows, margin=0):
    if not (1 <= columns <= 4096 and 1 <= rows <= 4096 and math.isfinite(margin) and margin >= 0):
        raise ValueError('色格数量或物理留边无效')
    texture, = model['textures']
    size = model['resolution']
    logical = (size['width'], size['height'])
    physical = (texture['width'], texture['height'])
    if not all(math.isfinite(v) and v > 0 for v in logical + physical):
        raise ValueError('缺少可靠的逻辑或物理尺寸')
    if any(texture.get('uv_' + axis, value) not in (value, 0, None) for axis, value in zip(('width', 'height'), logical)):
        raise ValueError('贴图与工程逻辑尺寸不一致')
    if physical[0] % columns or physical[1] % rows:
        raise ValueError('物理色格不是整数大小')
    grid = columns, rows
    counts = Counter()
    examples = []
    for cube in model['elements']:
        if cube.get('type', 'cube') != 'cube' or cube.get('box_uv', model.get('meta', {}).get('box_uv', False)):
            raise ValueError('仅支持逐面 UV 原生方块')
        faces = cube['faces']
        if set(faces) != {'north', 'south', 'east', 'west', 'up', 'down'}:
            raise ValueError('六面记录不完整')
        for name, face in faces.items():
            ref = face.get('texture', False)
            if ref is None:
                counts['禁用'] += 1
                continue
            if isinstance(ref, bool) or ref not in (0, '0', texture.get('uuid')):
                raise ValueError('存在未绑定或未知贴图的面')
            u, v, U, V = face['uv']
            if not all(math.isfinite(a) for a in (u, v, U, V)):
                raise ValueError('非有限 UV')
            problems = set()
            for i, ends in enumerate(((u, U), (v, V))):
                low, high = sorted(ends)
                if low < 0 or high > logical[i] or low == high:
                    problems.add('退化或越界')
                    continue
                step = logical[i] / grid[i]
                cell = math.floor(low / step)
                left = low - cell * step
                right = (cell + 1) * step - high
                if right < -1e-9:
                    problems.add('跨格')
                elif min(left, right) * physical[i] / logical[i] + 1e-8 < margin:
                    problems.add('留边不足')
            counts['检查面'] += 1
            if problems:
                counts['异常面'] += 1
                counts.update(problems)
                if len(examples) < 12:
                    examples.append([cube['name'], name, sorted(problems), face['uv']])
    if not counts['检查面']:
        raise ValueError('没有可检查的面')
    return {'计数': dict(counts), '示例': examples, '限制': '只检查矩形与等分网格，不验证选色、透明度、图案、共享或宿主实际渲染。'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path)
    parser.add_argument('--columns', type=int, required=True)
    parser.add_argument('--rows', type=int, required=True)
    parser.add_argument('--margin', type=float, default=0, help='每条边至少离色格边界多少个物理纹素')
    args = parser.parse_args()
    try:
        result = inspect(json.loads(args.model.read_text(encoding='utf-8-sig')), args.columns, args.rows, args.margin)
        print(json.dumps(result, ensure_ascii=False))
        raise SystemExit(int(bool(result['计数'].get('异常面'))))
    except (TypeError, ValueError, OSError, KeyError, AttributeError, OverflowError) as exc:
        parser.error(str(exc))
