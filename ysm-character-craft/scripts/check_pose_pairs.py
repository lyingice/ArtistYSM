"""只读核对已采集的编辑器世界角点；不播放、不插值、不修改工程。"""
import argparse
import json
import math
from pathlib import Path
import numpy as np

def gap(a, b):
    """取所有候选分离轴的最大间隔；正值仅为表面距离下界。"""
    ca, ra, ha = a; cb, rb, hb = b
    # 非均匀父级缩放与子块旋转可产生剪切；面法线取相邻两条边的叉积。
    normals_a = np.cross(ra.T, np.roll(ra.T, 1, axis=0))
    normals_b = np.cross(rb.T, np.roll(rb.T, 1, axis=0))
    axes = np.vstack((normals_a, normals_b, np.cross(ra.T[:, None, :], rb.T[None, :, :]).reshape(-1,3)))
    axes = axes[np.linalg.norm(axes, axis=1) > 1e-7]
    axes /= np.linalg.norm(axes, axis=1)[:,None]
    return float(np.max(np.abs(axes @ (ca-cb)) - np.abs(axes @ ra) @ ha - np.abs(axes @ rb) @ hb))


def as_box(v):
    edges = (v[[4, 2, 1]] - v[0]).T
    size = np.linalg.norm(edges, axis=0)
    if min(size) < 1e-5:
        raise ValueError('不支持零厚度或极薄采样')
    axes = edges / size
    expected = v[0] + np.array([[i >> 2, (i >> 1) & 1, i & 1] for i in range(8)]) @ edges.T
    if not np.allclose(expected, v, atol=1e-5, rtol=0) or abs(np.linalg.det(axes)) < 1e-5:
        raise ValueError('非平行六面体、顶点顺序错误或退化')
    return v.mean(0), axes, size/2


def inspect(data, moving, other, anchors, stream='frames'):
    labels = data['labels']
    if len({row[0] for row in labels}) != len(labels):
        raise ValueError('重复方块标识')
    def find(names):
        result = []
        for name in names:
            selected = [i for i, (_, cube, group) in enumerate(labels) if name in (cube, '@'+group)]
            if not selected or (not name.startswith('@') and len(selected) != 1):
                raise ValueError('方块名不唯一、缺失或组为空：'+name)
            result.extend(selected)
        return sorted(set(result))
    left, right, fixed = map(find, (moving, other, anchors))
    if not left or not right or set(left) & set(right):
        raise ValueError('需两组不相交的方块列表')
    if not data[stream]:
        raise ValueError('缺少采样')
    previous = -1; contacts = {}; drift = {}; resets = 0; max_step = 0
    joined = set(); separations = {}
    for index, (time, points) in enumerate(data[stream]):
        time = float(time)
        if not math.isfinite(time) or time < 0 or time > data['length'] + 1e-5:
            raise ValueError('采样时间越界')
        if time < previous:
            if stream == 'frames':
                raise ValueError('定位采样时间倒序')
            resets += 1
        if index:
            max_step = max(max_step,time-previous)
        previous = time
        v = np.array(points, float)
        if v.shape != (len(labels), 8, 3) or not np.isfinite(v).all():
            raise ValueError('每块需要 8 个有限的世界角点')
        if not index:
            first = v; start = time
        for k in fixed:
            drift[k] = max(drift.get(k, 0), float(np.linalg.norm(v[k]-first[k], axis=1).max()))
        boxes = {i:as_box(v[i]) for i in left+right}
        for i in left:
            for j in right:
                distance = gap(boxes[i], boxes[j])
                if not index and distance <= 1e-5:
                    joined.add((i,j))
                if (i,j) in joined and distance > 1e-5:
                    row = separations.setdefault((i,j), {'对':[labels[i][1],labels[j][1]],'序号':[i+1,j+1],'首次分离采样秒':time,'最大轴向间隔':0})
                    if distance > row['最大轴向间隔']:
                        row.update({'最大轴向间隔':distance,'峰值秒':time})
                if distance < -1e-5:
                    row = contacts.setdefault((i,j), {'对':[labels[i][1], labels[j][1]], '序号':[i+1,j+1], '首次采样秒':time, '起始已相交':index==0, '命中次数':0})
                    row['命中次数'] += 1
    return {'采样流':stream,'样本数':index+1,'首末秒':[start,previous], '最大正向时间间隔':max_step,
            '观察到时间回绕次数':resets, '固定项最大角点偏移':{str(k+1)+':'+labels[k][1]:d for k,d in drift.items()},
            '首末所有方块最大角点差':float(np.linalg.norm(v-first,axis=2).max()), '相交列表':list(contacts.values()), '起始相接后来分离':list(separations.values())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture',type=Path)
    for name in ['moving','other','anchor']:
        parser.add_argument('--'+name,action='append',required=name!='anchor',default=[],help='唯一块名或 @直属组名，可重复')
    parser.add_argument('--stream', choices=['frames','live'],default='frames')
    opts = parser.parse_args()
    try:
        data=json.loads(opts.capture.read_text(encoding='utf-8-sig'))
        result=inspect(data,opts.moving,opts.other,opts.anchor,opts.stream)
    except (ValueError, TypeError, KeyError, IndexError, OSError, OverflowError) as exc:
        parser.error(str(exc))
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
