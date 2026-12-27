"""只读单关节试摆：仅改内存中一个组的局部欧拉角，不生成动画或工程。"""
import argparse
import json
from pathlib import Path
import runpy

import numpy as np

transform = runpy.run_path(str(Path(__file__).with_name('check_cover.py')))['transform']


def hits(a, b, eps=1e-6):
    ca, ra, ha = a; cb, rb, hb = b
    diff = cb - ca
    if np.any(np.abs(diff) >= np.abs(ra) @ ha + np.abs(rb) @ hb - eps):
        return False
    axes = np.vstack((ra.T, rb.T, np.cross(ra.T[:, None, :], rb.T[None, :, :]).reshape(-1, 3)))
    axes = axes[np.linalg.norm(axes, axis=1) > 1e-9]
    axes /= np.linalg.norm(axes, axis=1)[:, None]
    return bool(np.all(np.abs(axes @ diff) + eps < np.abs(axes @ ra) @ ha + np.abs(axes @ rb) @ hb))


def scan(model, joint, fixed, axis, stop, step=1, parent_only=False):
    groups = {g['uuid']: g for g in model.get('groups', [])}
    cubes = {c['uuid']: c for c in model['elements']}
    if joint == fixed or step <= 0 or not 0 < abs(stop) <= 180:
        raise ValueError('需要两个不同组、正步长、非零且不超过 180 度的转幅')
    base = [[], []]; names = [0, 0]
    direct = set()

    def walk(nodes, mat, lane=None):
        for node in nodes:
            if isinstance(node, dict):
                g = groups.get(node['uuid'], node)
                if not g.get('visibility', True):
                    continue
                which = lane
                if parent_only and lane == 1 and g['name'] != joint:
                    continue
                if g['name'] in (joint, fixed):
                    if parent_only and lane == 1 and g['name'] == joint:
                        direct.add(g['uuid'])
                    elif lane is not None:
                        raise ValueError('不能比较相互包含的组，请改选独立子链')
                    which = int(g['name'] == fixed)
                    names[which] += 1
                walk(node['children'], mat @ transform(g), which)
            elif lane is not None:
                b = cubes[node]
                if not b.get('visibility', True):
                    continue
                if b.get('type', 'cube') != 'cube':
                    raise ValueError('只支持原生实心 Cube')
                m = mat @ transform(b)
                lo, hi = np.array(b['from'], float), np.array(b['to'], float)
                size = np.abs(hi-lo)/2+b.get('inflate', 0)
                center = m[:3, :3] @ ((lo+hi)/2) + m[:3, 3]
                if np.min(size) <= 0 or not np.isfinite([center, size]).all():
                    raise ValueError('含零厚度或无效方块')
                base[lane].append((b['name'], (center, m[:3, :3], size)))

    walk(model['outliner'], np.eye(4))
    if parent_only and (len(direct) != 1 or any(sum(g.get('name')==name for g in groups.values())!=1 for name in (joint,fixed))):
        raise ValueError('指定的活动组必须是固定组的直接子组且两者名称唯一')
    if names != [1, 1] or not all(base):
        raise ValueError('需要唯一、可见且含方块的两组')
    if len(base[0])*len(base[1]) > 10000:
        raise ValueError('组太大，按实际关节缩小比较范围')
    ranges = {}; first = None
    angles = list(range(0, abs(stop), step)) + [abs(stop)]
    for magnitude in angles:
        angle = magnitude if stop > 0 else -magnitude
        if angle:
            base[0].clear(); base[1].clear(); names[:] = [0, 0]
            # 单独替换关节的旋转值，避免多次迭代累加误差。
            g = next((g for g in groups.values() if g.get('name') == joint), None)
            if g is None:
                raise ValueError('需要带独立 groups 表的工程')
            local = dict(g); rot = list(g.get('rotation', [0,0,0])); rot['xyz'.index(axis)] += angle
            local['rotation'] = rot; groups[g['uuid']] = local
            walk(model['outliner'], np.eye(4)); groups[g['uuid']] = g
        for i, (name, a) in enumerate(base[0]):
            for j, (other, b) in enumerate(base[1]):
                if hits(a,b):
                    key = (i,j)
                    if key not in ranges:
                        ranges[key] = {'方块': [name,other], '组内序号':[i+1,j+1], '首次': angle, '命中次数':0}
                        if angle and first is None:
                            first = angle
                    ranges[key]['命中次数'] += 1
    return {'采样数':len(angles), '首个新增相交角':first, '起始已相交对数':sum(x['首次']==0 for x in ranges.values()),
            '相交对总数':len(ranges), '示例':list(ranges.values())[:16]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path)
    parser.add_argument('joint'); parser.add_argument('fixed')
    parser.add_argument('axis', choices=('x','y','z'))
    parser.add_argument('stop', type=int)
    parser.add_argument('--step', type=int, default=1)
    parser.add_argument('--parent-only', action='store_true', help='只比较活动子链与其直接父组直属方块，不含兄弟组')
    args = parser.parse_args()
    try:
        result = scan(json.loads(args.model.read_text(encoding='utf-8-sig')), args.joint, args.fixed, args.axis, args.stop, args.step, args.parent_only)
    except (OSError, TypeError, ValueError, AttributeError, KeyError, RecursionError, IndexError, OverflowError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
