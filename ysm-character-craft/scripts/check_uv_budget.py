"""按物理像素估算原生方块逐面展开的面积下限；不分配 UV，不尝试排版。"""
import argparse
from collections import Counter
import json
import math
from pathlib import Path


def occupancy(model):
    """统计当前图集实际引用的纹素，不将没有被引用的区域视为无主素材。"""
    if len(model['textures']) != 1:
        raise ValueError('仅支持单图集')
    tex=model['textures'][0]
    w,h=tex['width'],tex['height']
    if not all(type(x) is int and x>0 for x in (w,h)) or w*h>4194304:
        raise ValueError('纹理尺寸无效或过大')
    uw=tex.get('uv_width') or model['resolution']['width']
    vh=tex.get('uv_height') or model['resolution']['height']
    if not all(math.isfinite(x) and x>0 for x in (uw,vh)):
        raise ValueError('逻辑尺寸无效')
    usage=bytearray(w*h);limit=16000000
    for cube in model['elements']:
        if cube.get('type','cube')!='cube' or cube.get('box_uv',model.get('meta',{}).get('box_uv',False)):
            raise ValueError('占用统计只支持原生逐面 UV 方块')
        for face in cube['faces'].values():
            ref=face.get('texture')
            if ref is None or ref is False:continue
            if isinstance(ref,bool) or ref not in (0,tex.get('uuid')):raise ValueError('纹理引用异常')
            u,v,U,V=face['uv'];x,X=sorted((u*w/uw,U*w/uw));y,Y=sorted((v*h/vh,V*h/vh))
            if not (0<=x<X<=w and 0<=y<Y<=h):raise ValueError('存在越界或退化面')
            x,X=math.floor(x),math.ceil(X);y,Y=math.floor(y),math.ceil(Y)
            limit-=(X-x)*(Y-y)
            if limit<0:raise ValueError('累计面积过大')
            for row in range(y,Y):
                for i in range(row*w+x,row*w+X):usage[i]=min(2,usage[i]+1)
    return {'被引用像素':len(usage)-usage.count(0),'多面共用像素':usage.count(2),'未引用像素':usage.count(0)}


def budget(model, density, padding=0):
    if not math.isfinite(density) or not 0 < density <= 256 or not 0 <= padding <= 64:
        raise ValueError('密度或间隔超出范围')
    if len(model['textures']) != 1:
        raise ValueError('仅支持单图集')
    tex = model['textures'][0]
    width, height = tex['width'], tex['height']
    if not all(isinstance(x,int) and x>0 for x in (width,height)):
        raise ValueError('需要工程记录有效的物理尺寸')
    counts = Counter(); oversize = []
    for cube in model['elements']:
        if cube.get('type','cube') != 'cube':
            raise ValueError('仅支持原生 Cube')
        size = [abs(b-a) for a,b in zip(cube['from'],cube['to'],strict=True)]
        if len(size)!=3 or not all(math.isfinite(x) for x in size):
            raise ValueError('尺寸无效')
        x,y,z = [max(1,math.floor(v*density+.5)) for v in size]
        for face, data in cube['faces'].items():
            ref=data.get('texture')
            if ref is None or ref is False:
                counts['未绑定或禁用']+=1
                continue
            if isinstance(ref,bool) or ref not in (0,tex.get('uuid')):
                raise ValueError('纹理引用异常')
            if face in ('north','south'): u,v=x,y
            elif face in ('east','west'): u,v=z,y
            elif face in ('up','down'): u,v=x,z
            else: raise ValueError('面名无效')
            counts['已绑定面']+=1
            counts['净面积']+=u*v
            w,h=u+2*padding,v+2*padding
            counts['含边距面积']+=w*h
            if not ((w<=width and h<=height) or (h<=width and w<=height)):
                oversize.append((cube['name'],face,w,h))
    return {'图集':[width,height],'密度':density,'每面四周边距':padding,**counts,
            '超尺寸面数':len(oversize),'超尺寸示例':oversize[:5],
            '结论':'独立展开必定放不下' if oversize or counts['含边距面积']>width*height else '面积未超限，仍需试排'}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model',type=Path)
    parser.add_argument('--density',type=float,default=1.0,help='物理像素/单位，默认 1×')
    parser.add_argument('--padding',type=int,default=0)
    parser.add_argument('--occupancy',action='store_true',help='额外统计当前逐面 UV 的引用与共享像素')
    args=parser.parse_args()
    try:
        data=json.loads(args.model.read_text(encoding='utf-8-sig'))
        report=budget(data,args.density,args.padding)
        if args.occupancy:report['当前占用']=occupancy(data)
        print(json.dumps(report,ensure_ascii=False,indent=2))
    except (OSError,ValueError,TypeError,KeyError,OverflowError) as exc:
        parser.error(str(exc))
