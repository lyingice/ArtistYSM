"""按静态实心旋转盒的接触关系找与锚点断开的方块组；不改工程。"""
import argparse
import json
import math
from pathlib import Path
import runpy
import numpy as np

folder=Path(__file__).resolve().parent
collect=runpy.run_path(str(folder/'check_occlusion.py'))['collect']
gap=runpy.run_path(str(folder/'check_pose_pairs.py'))['gap']


def inspect(model,group,anchor,tolerance=.003):
    if not math.isfinite(tolerance) or not 0<=tolerance<=.1:
        raise ValueError('容差须在 0 到 0.1 单位之间')
    boxes=collect(model,group)
    ids=[i for i,(name,*_) in enumerate(boxes) if name==anchor]
    if len(ids)!=1:raise ValueError('需要唯一可见的锚点方块名')
    if len(boxes)>2500:raise ValueError('超过 2500 块，先缩小副本范围')
    lows=np.array([c-abs(m)@e for _,_,c,m,e in boxes]);highs=np.array([c+abs(m)@e for _,_,c,m,e in boxes])
    seen=set();parts=[];tests=0
    for seed in [ids[0],*range(len(boxes))]:
        if seed in seen:continue
        stack=[seed];part=[];seen.add(seed)
        while stack:
            cur=stack.pop();part.append(cur)
            nearby=np.flatnonzero(((lows<=highs[cur]+tolerance)&(highs>=lows[cur]-tolerance)).all(1))
            for j in nearby:
                j=int(j)
                if j in seen:continue
                tests+=1
                if tests>200000:raise ValueError('候选对过多，请缩小副本范围')
                if gap(boxes[cur][2:],boxes[j][2:])<=tolerance:
                    seen.add(j);stack.append(j)
        parts.append(part)
    islands=[]
    for part in parts[1:]:
        members=[f'{i+1}:{boxes[i][0]}' for i in part if boxes[i][1]]
        if members:islands.append({'组内数量':len(members),'组内示例':members[:10]})
    return {'目标组':group,'锚点':anchor,'容差':tolerance,'全部可见块':len(boxes),'目标块':sum(b[1] for b in boxes),
            '目标内未连到锚点':sum(i['组内数量'] for i in islands),'独立分量数':len(islands),'示例':islands[:12]}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model',type=Path);parser.add_argument('--group',required=True);parser.add_argument('--anchor',required=True)
    parser.add_argument('--tolerance',type=float,default=.003)
    args=parser.parse_args()
    try:
        report=inspect(json.loads(args.model.read_text('utf-8-sig')),args.group,args.anchor,args.tolerance)
    except (ValueError,KeyError,TypeError,IndexError,OSError,OverflowError,RecursionError) as exc:parser.error(str(exc))
    print(json.dumps(report,ensure_ascii=False,indent=2))
