"""按头壳侧面的前后、上下分区统计实心发组未覆盖的点；不推断是否应该补。"""
import argparse
import json
from pathlib import Path
import runpy

import numpy as np

cover = runpy.run_path(str(Path(__file__).with_name('check_cover.py')))


def bins(points, divisions):
    # 一行对应同一真实采样点；不把两个方向上不同点的极值拼成后角。
    return np.histogram2d(-points[:, 1], points[:, 2], bins=divisions,
                          range=[[-1, 1], [-1, 1]])[0].astype(int)


def inspect(model, shell, hair, density=8, divisions=4, views=None):
    if not 1 <= density <= 32 or not 2 <= divisions <= 8:
        raise ValueError('密度 1..32，分区 2..8')
    head, covers = cover['boxes'](model, shell, hair)
    if views is None:
        views = [(a, e) for a in range(100, 261, 10) for e in (-35, -15, 0, 15, 35)]
    result = {}
    for a, e in views:
        locations = {}
        tested, visible = cover['sample'](head, covers, a, e, density, locations)
        for face in ('east', 'west'):
            if not tested[face]:
                continue
            row = result.setdefault(face, {'观测机位数': 0, '整面最差': None, '逐区峰值': {}})
            row['观测机位数'] += 1
            counts = bins(locations.get(face, np.empty((0, 3))), divisions)
            if counts.sum() != visible[face]:
                raise ValueError('侧面采样越界')
            if row['整面最差'] is None or visible[face] > row['整面最差']['漏点']:
                row['整面最差'] = {'方位仰角': [a, e], '采样': tested[face], '漏点': visible[face], '分区': counts.tolist()}
            for i, j in zip(*np.nonzero(counts)):
                key = f'{i+1},{j+1}'
                if counts[i, j] > row['逐区峰值'].get(key, [0])[0]:
                    row['逐区峰值'][key] = [int(counts[i, j]), a, e]
    return {face: result.get(face) for face in ('east', 'west')}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path)
    parser.add_argument('--shell', required=True)
    parser.add_argument('--hair', action='append', required=True)
    parser.add_argument('--density', type=int, default=8)
    parser.add_argument('--divisions', type=int, default=4)
    args = parser.parse_args()
    try:
        model = json.loads(args.model.read_text(encoding='utf-8-sig'))
        print('局部行从顶到底，列从额到后；逐区峰值为 [点数,方位,仰角]，不同机位不可相加。null 表示未观测。')
        print(json.dumps(inspect(model, args.shell, args.hair, args.density, args.divisions), ensure_ascii=False))
    except (ValueError, OSError, TypeError, AttributeError, KeyError, IndexError, OverflowError, RecursionError) as exc:
        parser.error(str(exc))
