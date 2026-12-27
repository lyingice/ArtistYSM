"""只读：开关一个可见骨组，区分改变外轮廓、覆盖相邻部件和仅替换内层的投影。"""
from pathlib import Path
import argparse
import json
import runpy
import numpy as np

occ = runpy.run_path(str(Path(__file__).with_name('check_occlusion.py')))


def inspect(model, layer, anchor, angles, span, pixels=384, offset_y=0, only=None):
    boxes = occ['collect'](model, layer)
    if only is not None:
        names = [name for name, inside, *_ in boxes if inside]
        if not only or len(set(only)) != len(only) or any(names.count(k) != 1 for k in only):
            raise ValueError('局部比较需要组内唯一可见且不重复的方块名')
        chosen = set(only)
        boxes = [(name, inside and name in chosen, *rest) for name, inside, *rest in boxes]
    matches = [b for b in boxes if b[0] == anchor]
    if len(matches) != 1 or matches[0][1]:
        raise ValueError('锚点必须是组外唯一可见方块')
    if not 64 <= pixels <= 768 or not 1 <= len(angles) <= 12:
        raise ValueError('基础分辨率 64..768，角度数 1..12')
    center = matches[0][2] + [0, offset_y, 0]
    ids = [i for i, b in enumerate(boxes) if b[1]]
    rows = []
    for angle in angles:
        for n in (pixels, pixels*2):
            before, after = occ['project'](boxes, center, angle, span, n)
            changed = np.isin(after, ids)
            indices, counts = np.unique(before[changed], return_counts=True)
            covered = {f'{i+1}:{boxes[i][0]}': int(k) for i, k in zip(indices, counts) if i >= 0}
            outer = int((changed & (before < 0)).sum())
            clip = bool(changed[[0,-1]].any() or changed[:,[0,-1]].any())
            rows.append({'角度': angle, '画幅': n, '本层可见': int(changed.sum()),
                         '新增剪影': outer, '遮住的块': covered, '可见层触边': clip})
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path)
    parser.add_argument('--layer', required=True)
    parser.add_argument('--anchor', required=True)
    parser.add_argument('--only', action='append', help='只开关组内指定方块，可重复传入')
    parser.add_argument('--angles', type=float, nargs='+', default=[-38, 0, 38])
    parser.add_argument('--span', type=float, required=True)
    parser.add_argument('--pixels', type=int, default=384)
    parser.add_argument('--offset-y', type=float, default=0)
    args = parser.parse_args()
    try:
        data = json.loads(args.model.read_text('utf-8-sig'))
        print('仅静态实心方块；数字为投影采样数。深度并列优先保留组外面。零贡献可能因遮挡、裁切或采样不足。')
        print(json.dumps(inspect(data, args.layer, args.anchor, args.angles, args.span,
                                 args.pixels, args.offset_y, args.only), ensure_ascii=False))
    except (ValueError, TypeError, KeyError, IndexError, AttributeError, OSError, OverflowError, RecursionError) as exc:
        parser.error(str(exc))
