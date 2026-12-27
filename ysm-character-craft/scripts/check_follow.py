"""在内存中试转一个骨组，报告指定方块的归属和角点变化。原生静态 Cube，不写回工程。"""
import argparse
from itertools import product
import json
import math
from pathlib import Path
import runpy
import numpy as np

collect = runpy.run_path(str(Path(__file__).with_name('check_occlusion.py')))['collect']
SIGNS = np.array(list(product((-1,1),repeat=3)))


def vertices(box):
    _,_,center,axes,half = box
    return center + (SIGNS*half) @ axes.T


def follow(model, joint, axis, angle, moving, fixed):
    if not math.isfinite(angle) or not 0 < abs(angle) <= 180 or axis not in ('x','y','z'):
        raise ValueError('请指定单轴、非零且不超过 180 度的转角')
    if not moving or not fixed or set(moving) & set(fixed):
        raise ValueError('需要互不重叠的随动和固定观察点')
    groups=model.get('groups',[])
    matches=[g for g in groups if g['name']==joint]
    if len(matches)!=1:
        raise ValueError('需要独立 groups 表且关节名唯一')
    original=matches[0];rot=list(original.get('rotation',[0,0,0]));rot['xyz'.index(axis)]+=angle
    changed=dict(original,rotation=rot)
    posed=dict(model,groups=[changed if g is original else g for g in groups])
    rest=collect(model,joint);after=collect(posed,joint)
    results=[]
    for name in dict.fromkeys(moving+fixed):
        ids=[i for i,b in enumerate(rest) if b[0]==name]
        if len(ids)!=1:
            raise ValueError('观察块必须唯一且可见：'+name)
        i=ids[0];belongs=rest[i][1]
        if after[i][:2]!=rest[i][:2]:raise ValueError('试转前后对象不一致')
        delta=float(np.max(np.linalg.norm(vertices(rest[i])-vertices(after[i]),axis=1)))
        expected=name in moving
        results.append({'块':name,'期望随动':expected,'属于关节子树':belongs,'最大角点位移':round(delta,6),
                        '符合':expected==belongs and (delta>1e-7)==expected})
    return {'关节':joint,'轴':axis,'增量度':angle,'异常数':sum(not row['符合'] for row in results),'观察':results}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model',type=Path);parser.add_argument('joint')
    parser.add_argument('axis',choices=['x','y','z']);parser.add_argument('angle',type=float)
    parser.add_argument('--moving',action='append',required=True);parser.add_argument('--fixed',action='append',required=True)
    args=parser.parse_args()
    try:
        report=follow(json.loads(args.model.read_text('utf-8-sig')),args.joint,args.axis,args.angle,args.moving,args.fixed)
    except (OSError,ValueError,TypeError,KeyError,IndexError,OverflowError,RecursionError) as exc:
        parser.error(str(exc))
    print(json.dumps(report,ensure_ascii=False,indent=2))
    raise SystemExit(int(bool(report['异常数'])))
