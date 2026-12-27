"""按同一视角比较隐藏和显示指定发组时的可见方块采样；只读原生静态 Cube。"""
import argparse
import json
import math
from pathlib import Path
import runpy
import numpy as np

transform = runpy.run_path(str(Path(__file__).with_name('check_cover.py')))['transform']


def collect(data, group):
    nodes = {g['uuid']:g for g in data.get('groups', [])}
    cubes = {b['uuid']:b for b in data['elements']}
    result = []
    matches = []
    def walk(items, parent, inside):
        for item in items:
            if isinstance(item, dict):
                g = nodes.get(item['uuid'],item)
                if not g.get('visibility',True):
                    continue
                if g['name'] == group:
                    matches.append(g['uuid'])
                walk(item['children'],parent @ transform(g),inside or g['name']==group)
                continue
            b = cubes[item]
            if not b.get('visibility',True):
                continue
            if b.get('type','cube') != 'cube':
                raise ValueError('仅支持实心方块')
            low,high = np.array(b['from'],float),np.array(b['to'],float)
            half = abs(high-low)/2 + b.get('inflate',0)
            m = parent @ transform(b)
            center = m[:3,:3] @ ((low+high)/2) + m[:3,3]
            if not np.isfinite([half,center]).all() or min(half)<=0:
                raise ValueError('非有限尺寸或无厚度面：'+b['name'])
            result.append((b['name'],inside,center,m[:3,:3],half))
    walk(data['outliner'],np.eye(4),False)
    if len(matches)!=1 or not any(row[1] for row in result):
        raise ValueError('指定发组须唯一、可见且非空')
    return result


def project(boxes, origin, angle, span, pixels):
    if not (0 < span < 1e6 and 32<=pixels<=1536 and np.isfinite([*origin,angle]).all()):
        raise ValueError('相机参数无效')
    a = math.radians(angle);c,s = math.cos(a),math.sin(a)
    camera = np.array([[-c,0,s],[0,1,0],[-s,0,-c]])
    axis = (np.arange(pixels)+.5-pixels/2)*span/pixels
    z = np.full((pixels,pixels),-np.inf);owner = np.full(z.shape,-1,int)
    for layer in (False,True):
        for idx,(_,hair,center,basis,half) in enumerate(boxes):
            if hair!=layer:
                continue
            mid = (center-origin) @ camera;axes = basis.T @ camera
            ext = half @ abs(axes)
            lo = np.searchsorted(axis,mid-ext);hi = np.searchsorted(axis,mid+ext,side='right')
            sx = slice(lo[0],hi[0]);sy = slice(lo[1],hi[1]);depth = z[sy,sx]
            if not depth.size:
                continue
            xx = axis[sx][None,:]-mid[0];yy = axis[sy][:,None]-mid[1]
            for k,n in enumerate(axes):
                if abs(n[2]) < 1e-9:
                    continue
                zz = (np.copysign(half[k],n[2])-n[0]*xx-n[1]*yy)/n[2]
                valid = zz+mid[2] > depth + 1e-8
                for j,m in enumerate(axes):
                    if j!=k:
                        valid &= abs(m[0]*xx+m[1]*yy+m[2]*zz)<=half[j]+1e-8
                depth[valid] = zz[valid]+mid[2];owner[sy,sx][valid] = idx
        if not layer:
            before = owner[::-1].copy()
    return before,owner[::-1].copy()


def compare(boxes, targets, angle, span, pixels):
    ids = []
    for name in targets:
        matches = [i for i,b in enumerate(boxes) if b[0]==name]
        if len(matches)!=1 or boxes[matches[0]][1]:
            raise ValueError('测量目标应为遮挡组外的唯一可见块：'+name)
        ids.append(matches[0])
    center = np.mean([boxes[i][2] for i in ids],axis=0)
    before,after = project(boxes,center,angle,span,pixels)
    report = {}
    for i in ids:
        mask = before==i;count = int(mask.sum());left = int((after==i).sum())
        changed = after[mask & (after!=i)]
        keys,nums = np.unique(changed,return_counts=True)
        report[boxes[i][0]] = {'无发组':count,'有发组':left,'保留比':round(left/count,4) if count else None,
            '遮挡来源':{f'{k+1}:{boxes[k][0]}':int(n) for k,n in zip(keys,nums)},
            '基线触边':bool(mask[[0,-1],:].any() or mask[:,[0,-1]].any())}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model',type=Path);parser.add_argument('--group',required=True)
    parser.add_argument('--target',action='append',required=True)
    parser.add_argument('--angles',type=float,nargs='+',default=[-35,0,35])
    parser.add_argument('--span',type=float,default=14);parser.add_argument('--pixels',type=int,default=512)
    args = parser.parse_args()
    try:
        boxes=collect(json.loads(args.model.read_text(encoding='utf-8-sig')),args.group)
        result={a:compare(boxes,args.target,a,args.span,args.pixels) for a in args.angles}
    except (TypeError,KeyError,IndexError,ValueError,OSError,OverflowError,RecursionError) as exc:
        parser.error(str(exc))
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
