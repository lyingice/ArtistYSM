"""只对指定的 Bedrock 几何与动画文件做静态名称检查，不读取包内其他文件。"""
import argparse
import json
from pathlib import Path
from collections import Counter, defaultdict


def unique(items):
    out = {}
    for k, v in items:
        if k in out:
            raise ValueError('JSON 键重复：' + k[:80])
        out[k] = v
    return out


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=unique)


def check(model, motion, identifier=None):
    geos = model.get('minecraft:geometry', [])
    if identifier is not None:
        geos = [g for g in geos if g['description']['identifier'] == identifier]
    if len(geos) != 1:
        raise ValueError('需唯一几何对象，多对象文件请用 --geometry 指定 identifier')
    bones = geos[0]['bones']
    if not bones or not isinstance(bones, list):
        raise ValueError('没有可检查骨架')
    counts = Counter(b['name'] for b in bones)
    if not all(isinstance(n, str) and n.strip() for n in counts):
        raise ValueError('骨名无效')
    parents = {b['name']: b.get('parent') for b in bones}
    folded = defaultdict(list)
    for name in parents:
        folded[name.casefold()].append(name)
    errors = []
    done = set()
    for name, parent in parents.items():
        if counts[name] > 1:
            errors.append('重名：' + name)
        if parent is not None and parent not in parents:
            errors.append(f'缺父：{name} → {parent}')
        chain = set()
        cursor = name
        while cursor in parents and cursor not in done:
            if cursor in chain:
                errors.append('环经过：' + cursor)
                break
            chain.add(cursor)
            cursor = parents[cursor]
        done.update(chain)
    anims = motion['animations']
    if not isinstance(anims, dict) or not anims:
        raise ValueError('需要非空 animations 对象')
    unknown = defaultdict(list)
    targets = set()
    channels = Counter()
    for action, spec in anims.items():
        for name, track in spec.get('bones', {}).items():
            targets.add(name)
            if name not in parents:
                unknown[name].append(action)
            if not isinstance(track, dict):
                raise ValueError('非标准骨通道：' + name)
            channels.update(k for k in track if k in ('position', 'rotation', 'scale'))
    return {'骨数': len(bones), '动作数': len(anims), '通道计数': dict(channels),
            '引用骨名数': len(targets), '精确同名数': len(targets & parents.keys()),
            '层级错误': errors,
            '大小写近似组': [v for v in folded.values() if len(v) > 1],
            '未匹配': {n: {'动作数': len(v), '示例动作': v[:2], '近似名': folded.get(n.casefold(), [])}
                       for n, v in sorted(unknown.items())}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path)
    parser.add_argument('animation', type=Path)
    parser.add_argument('--geometry')
    parser.add_argument('--limit', type=int, default=8)
    args = parser.parse_args()
    if args.limit < 0:
        parser.error('limit 不能为负')
    try:
        result = check(load(args.model), load(args.animation), args.geometry)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError) as exc:
        parser.error(str(exc))
    result['未匹配总数'] = len(result['未匹配'])
    result['未匹配'] = dict(list(result['未匹配'].items())[:args.limit])
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result['层级错误'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
