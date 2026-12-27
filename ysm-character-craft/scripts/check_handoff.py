"""只读：比较两份同源、仅允许追加部件的 Blockbench 5 原生逐面灰模。"""
from pathlib import Path
import argparse
import json


def snapshot(d):
    if not str(d['meta']['format_version']).startswith('5.') or d.get('animations'):
        raise ValueError('仅支持 5.x 分离骨组的无动画灰模')
    nodes = {}
    groups = set()
    for kind in ('groups', 'elements'):
        for obj in d[kind]:
            uid = obj['uuid']
            if not isinstance(uid, str) or not uid or uid in nodes:
                raise ValueError('节点 UUID 缺失或重复')
            if kind == 'groups':
                groups.add(uid)
            elif obj.get('type') != 'cube' or obj.get('box_uv', d['meta'].get('box_uv', True)):
                raise ValueError('只支持逐面 Cube')
            item = dict(obj)
            for key in ('selected', 'primary_selected', 'isOpen', '_static'):
                item.pop(key, None)
            item.setdefault('rotation', [0, 0, 0])
            item.setdefault('visibility', True)
            nodes[uid] = item
    paths = {}
    def walk(items, parents):
        for item in items:
            group = isinstance(item, dict)
            uid = item['uuid'] if group else item
            if uid not in nodes or group != (uid in groups) or uid in paths:
                raise ValueError('大纲节点重复、缺失或类型不匹配')
            paths[uid] = parents
            if group:
                walk(item['children'], parents + (uid,))
    walk(d['outliner'], ())
    if nodes.keys() != paths.keys():
        raise ValueError('有节点未挂入大纲')
    textures = []
    for tex in d['textures']:
        if not tex.get('source','').startswith('data:image/') or tex.get('layers_enabled'):
            raise ValueError('要求内嵌无分层色卡')
        textures.append({k:v for k,v in tex.items() if k not in ('saved','selected')})
    if not textures:
        raise ValueError('没有可核对的色卡')
    return nodes, paths, groups, (d['meta']['model_format'], d['resolution'], textures)


def inspect(before, after, parent):
    old, a, groups, tex = snapshot(before)
    new, b, _, updated = snapshot(after)
    roots = [k for k in groups if old[k]['name'] == parent]
    if len(roots) != 1:
        raise ValueError('指定的原有父组必须唯一')
    root = roots[0]
    common = old.keys() & new.keys()
    extra = new.keys() - old.keys()
    def names(table, ids):
        return sorted(table[k]['name'] + ':' + k for k in ids)
    issues = {'删除': names(old, old.keys()-new.keys()),
              '原节点属性变化': names(old, [k for k in common if old[k] != new[k]]),
              '原父链变化': names(old, [k for k in common if a[k] != b[k]]),
              '越界新增': names(new, [k for k in extra if root not in b[k]]),
              '格式、分辨率或色卡变化': tex != updated}
    return {'原节点': len(old), '新增节点': len(extra), '差异': {k:v for k,v in issues.items() if v}}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('before', type=Path)
    p.add_argument('after', type=Path)
    p.add_argument('--parent', required=True)
    args = p.parse_args()
    try:
        result = inspect(*(json.loads(f.read_text('utf-8-sig')) for f in (args.before, args.after)), args.parent)
        print(json.dumps(result, ensure_ascii=False))
        if result['差异']:
            raise SystemExit(1)
    except (KeyError, ValueError, OSError, TypeError, AttributeError, RecursionError) as exc:
        p.error(str(exc))
