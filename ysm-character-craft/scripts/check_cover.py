"""对一个完整实心头壳与指定实心发组做正交射线抽检，不写文件。"""
from pathlib import Path
import argparse
import json
import math
from collections import Counter

import numpy as np


# 仅支持零缩放偏移、静态 XYZ 旋转的原生 Cube / Group。
def transform(obj):
    if 'scale' in obj and not np.allclose(obj['scale'], 1):
        raise ValueError('不支持缩放组')
    x, y, z = np.radians(obj.get('rotation', [0, 0, 0]))
    sx, sy, sz = np.sin([x, y, z]); cx, cy, cz = np.cos([x, y, z])
    mat = np.eye(4)
    mat[:3, :3] = [[cy*cz, sx*sy*cz-cx*sz, cx*sy*cz+sx*sz],
                   [cy*sz, sx*sy*sz+cx*cz, cx*sy*sz-sx*cz],
                   [-sy, sx*cy, cx*cy]]
    pivot = np.asarray(obj.get('origin', [0, 0, 0]), float)
    mat[:3, 3] = pivot - mat[:3, :3] @ pivot
    if not np.isfinite(mat).all():
        raise ValueError('非有限变换')
    return mat


def boxes(model, shell, hair):
    elements = {b['uuid']: b for b in model['elements']}
    groups = {g['uuid']: g for g in model.get('groups', [])}
    found = Counter(); heads = []; covers = []

    def walk(nodes, mat, selected):
        for item in nodes:
            if isinstance(item, dict):
                g = groups.get(item['uuid'], item)
                if not g.get('visibility', True):
                    continue
                name = g['name']
                found[name] += 1
                walk(item['children'], mat @ transform(g), selected or name in hair)
                continue
            b = elements[item]
            if not b.get('visibility', True):
                continue
            is_head = b['name'] == shell
            if not (selected or is_head):
                continue
            if is_head and selected:
                raise ValueError('发组包含头壳，请缩小选区')
            if b.get('type', 'cube') != 'cube':
                raise ValueError('仅检查原生方块')
            local = mat @ transform(b)
            lo, hi = np.array(b['from'], float), np.array(b['to'], float)
            half = np.abs(hi-lo)/2 + b.get('inflate', 0)
            mid = local[:3, :3] @ ((lo+hi)/2) + local[:3, 3]
            if min(half) <= 0 or not np.isfinite([half, mid]).all():
                raise ValueError('不支持零厚度或无效方块：' + b['name'])
            (heads if is_head else covers).append((mid, local[:3, :3], half))

    walk(model['outliner'], np.eye(4), False)
    if len(heads) != 1 or not covers or any(found[g] != 1 for g in hair):
        raise ValueError('头壳或发组未找到、非唯一、隐藏或为空')
    return heads[0], covers


def sample(head, covers, azimuth, elevation, density, locations=None):
    # 在头壳局部空间选相机：0° 位于 -Z，180° 位于 +Z；仰角为正表示相机在上方。
    center, axes, half = head
    a, e = np.radians([azimuth, elevation])
    toward = axes @ np.array([np.sin(a)*np.cos(e), np.sin(e), -np.cos(a)*np.cos(e)])
    visible = Counter(); tested = Counter()
    for axis, label in enumerate([('west','east'), ('down','up'), ('north','south')]):
        normal = toward @ axes[:, axis]
        if abs(normal) < 1e-8:
            continue
        side = label[int(normal > 0)]
        other = [i for i in range(3) if i != axis]
        counts = [max(1, math.ceil(2*half[k]*density)) for k in other]
        if math.prod(counts) > 1000000:
            raise ValueError('采样过密，请减小 --density')
        grid = [(np.arange(n)+.5)*2*half[k]/n-half[k] for k,n in zip(other,counts)]
        local = np.array(np.meshgrid(*grid)).reshape(2,-1).T
        points = center + np.sign(normal)*half[axis]*axes[:,axis] + local @ axes[:,other].T
        tested[side] += len(points)
        for mid, rot, extent in covers:
            if not len(points):
                break
            q = (points-mid) @ rot; ray = toward @ rot
            enter = np.zeros(len(points)); leave = np.full(len(points), np.inf)
            valid = np.ones(len(points), bool)
            for k in range(3):
                if abs(ray[k]) < 1e-9:
                    valid &= np.abs(q[:,k]) <= extent[k]
                else:
                    t = -q[:,k]/ray[k]; dt = extent[k]/abs(ray[k])
                    enter = np.maximum(enter, t-dt); leave = np.minimum(leave, t+dt)
            points = points[~(valid & (leave > enter+1e-7))]
        visible[side] += len(points)
        if locations is not None and len(points):
            # 头壳局部归一化坐标，便于区分后角、颈侧和设计留白。
            locations[side] = ((points-center) @ axes) / half
    return tested, visible


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path)
    parser.add_argument('--shell', required=True)
    parser.add_argument('--hair', action='append', required=True)
    parser.add_argument('--density', type=int, default=4, choices=range(1,33), metavar='1..32')
    parser.add_argument('--bounds',action='store_true',help='列出各面最大漏点机位的头壳局部包围范围（中心为零，边界为 ±1）')
    args = parser.parse_args()
    try:
        head, covers = boxes(json.loads(args.model.read_text(encoding='utf-8-sig')), args.shell, args.hair)
        totals = Counter(); leaks = Counter(); worst = {}; bounds = {}
        for a in range(100,261,10):
            for e in (-35,-15,0,15,35):
                locations = {} if args.bounds else None
                tested, visible = sample(head,covers,a,e,args.density,locations)
                totals.update(tested); leaks.update(visible)
                for face,count in visible.items():
                    if count > worst.get(face,[0])[0]:
                        worst[face] = [count,a,e]
                        if args.bounds:
                            points = locations[face]
                            bounds[face] = np.round([points.min(0),points.max(0)],4).tolist()
        report = {face:{'累计采样':total,'未被指定发组盖住':leaks[face], '最多漏点及方位仰角':worst.get(face)} for face,total in totals.items()}
        if args.bounds:
            for face,extent in bounds.items():
                report[face]['该机位局部范围XYZ'] = extent
        print(json.dumps(report, ensure_ascii=False, indent=2))
    except (ValueError, OSError, TypeError, AttributeError, KeyError, IndexError, OverflowError, RecursionError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
