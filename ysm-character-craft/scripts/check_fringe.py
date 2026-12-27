"""只读：在固定正交画面中区分发面内部闭孔与通向裁切边的开口。"""
from pathlib import Path
import argparse
import json
import runpy
import numpy as np

occ = runpy.run_path(str(Path(__file__).with_name('check_occlusion.py')))


def holes(mask, diagonal=False):
    # 比较只认上下左右和允许斜向接通时的闭孔，避免误补尖缝。
    reach = int(diagonal)
    previous = []
    parent = []
    stats = []
    height, width = mask.shape

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for y, row in enumerate(mask):
        edges = np.flatnonzero(np.diff(np.r_[False, ~row, False]))
        current = []
        start = 0
        for x, end in edges.reshape(-1, 2).tolist():
            i = len(parent)
            if i >= 150000:
                raise ValueError('区域过碎，请减小分辨率或缩小范围')
            parent.append(i)
            stats.append([end-x, x, y, end, y+1, x == 0 or end == width or y in (0, height-1)])
            while start < len(previous) and previous[start][1] <= x - reach:
                start += 1
            for k in range(start, len(previous)):
                a, b, j = previous[k]
                if a >= end + reach:
                    break
                u, v = find(i), find(j)
                if u == v:
                    continue
                parent[v] = u
                old, extra = stats[u], stats[v]
                old[0] += extra[0]
                old[1] = min(old[1], extra[1]); old[2] = min(old[2], extra[2])
                old[3] = max(old[3], extra[3]); old[4] = max(old[4], extra[4])
                old[5] |= extra[5]
            current.append((x, end, i))
        previous = current
    return sorted((s[:5] for i, s in enumerate(stats) if parent[i] == i and not s[5]), reverse=True)


def inspect(model, group, anchor, include, angle, span, pixels):
    boxes = occ['collect'](model, group)
    index = {}
    for i, box in enumerate(boxes):
        index.setdefault(box[0], []).append(i)
    if any(len(index.get(name, [])) != 1 for name in [anchor, *include]):
        raise ValueError('定位块和附加块必须唯一且可见')
    origin = boxes[index[anchor][0]][2]
    if not 64 <= pixels <= 768 or not 0 < span < 1000000 or not np.isfinite(angle):
        raise ValueError('基础分辨率应为 64..768，跨度和角度必须有效')
    ids = [i for i, box in enumerate(boxes) if box[1] or box[0] in include]
    results = []
    for n in (pixels, 2*pixels):
        _, owners = occ['project'](boxes, origin, angle, span, n)
        mask = np.isin(owners, ids)
        if not mask.any() or mask.all():
            raise ValueError('没有可判读的发面边界，请核实目标和取景')
        gaps = holes(mask)
        alternate = holes(mask, diagonal=True)
        results.append({'画幅': n, '发面触边': bool(mask[[0,-1]].any() or mask[:,[0,-1]].any()),
                        '四邻域候选数': len(gaps), '八邻域候选数': len(alternate),
                        '连通性敏感': gaps != alternate,
                        '四邻域前十二处': gaps[:12], '八邻域前十二处': alternate[:12]})
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path)
    parser.add_argument('--group', required=True, help='可见的前发组名')
    parser.add_argument('--anchor', required=True, help='画面中心定位方块名')
    parser.add_argument('--include', action='append', default=[], help='一并视作发面的可见块名，例如顶盖')
    parser.add_argument('--angle', type=float, default=0)
    parser.add_argument('--span', type=float, required=True, help='正交画面宽高，模型单位')
    parser.add_argument('--pixels', type=int, default=512)
    args = parser.parse_args()
    try:
        model = json.loads(args.model.read_text(encoding='utf-8-sig'))
        result = inspect(model, args.group, args.anchor, args.include, args.angle, args.span, args.pixels)
        print('每项为采样数、左、上、右、下；左上为原点，右下不含。分辨率或连通性敏感时放大复看，不能自动判错。')
        print(json.dumps(result, ensure_ascii=False))
    except (ValueError, OSError, KeyError, TypeError, IndexError, AttributeError, OverflowError, RecursionError) as exc:
        parser.error(str(exc))
