"""只读检查 Blockbench 5 原生 .bbmodel 骨组关键帧，不执行表达式或播放动作。"""
import argparse
import json
import math
from pathlib import Path
import re


NUMBER = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?')


def number(value):
    if isinstance(value, str):
        value = value.strip()
        if not NUMBER.fullmatch(value):
            return None
    elif type(value) not in (int, float):
        return None
    try:
        n = float(value)
    except OverflowError:
        return None
    return n if math.isfinite(n) else None


def points_of(frame, where, errors, notes):
    points = frame.get('data_points')
    if not isinstance(points, list) or not points:
        errors.append(f'{where}: 缺少有效 data_points')
        return []
    values = []
    for i, point in enumerate(points):
        if not isinstance(point, dict):
            errors.append(f'{where}: data_points[{i}] 不是对象')
            return []
        axes = {}
        for axis in 'xyz':
            if axis not in point:
                continue
            value = number(point[axis])
            if value is None:
                notes.append(f'{where} data_points[{i}].{axis}: 非数值或表达式，未求值')
            else:
                axes[axis] = value
        if not any(axis in point for axis in 'xyz'):
            notes.append(f'{where} data_points[{i}]: 无 xyz 分量，无法比较')
        values.append(axes)
    return values


def check_loop(target, channel, frames, length, notes):
    label = f'{target}/{channel}'
    if 0 not in frames or length not in frames:
        notes.append(f'{label}: 缺循环首帧或尾帧，不推算')
        return
    start, end = frames[0], frames[length]
    if not start or not end:
        notes.append(f'{label}: 循环端点无效或冲突，未比较')
        return
    # 双数据点按 pre/post 存放：比较起点出值与终点入值。
    a, b = start[-1], end[0]
    for axis in 'xyz':
        if axis in a and axis in b and not math.isclose(a[axis], b[axis], rel_tol=0, abs_tol=1e-6):
            notes.append(f'{label}.{axis}: 循环起止值差异 {a[axis]} → {b[axis]}')


def inspect_animation(anim, groups, index):
    errors, notes = [], []
    length = number(anim.get('length'))
    if length is None or length < 0:
        errors.append('动作长度缺失、非有限数或为负')
        length = None
    loop = anim.get('loop')
    looping = loop == 'loop' or loop is True
    hits = skipped = count = 0
    animators = anim.get('animators', {})
    if not isinstance(animators, dict):
        raise ValueError(f'animations[{index}].animators 应为 UUID 索引对象')
    for target, animator in animators.items():
        if target == 'effects':
            skipped += 1
            continue
        if not isinstance(animator, dict):
            errors.append(f'{target}: animator 不是对象')
            continue
        if animator.get('type', 'bone') != 'bone':
            skipped += 1
            continue
        keys = animator.get('keyframes', [])
        if not isinstance(keys, list):
            errors.append(f'{target}: keyframes 不是数组')
            continue
        if target not in groups:
            errors.append(f'悬空目标: {target}')
        elif keys:
            hits += 1
        channels = {}
        for i, key in enumerate(keys):
            count += 1
            where = f'{target} keyframes[{i}]'
            if not isinstance(key, dict):
                errors.append(f'{where}: 关键帧不是对象')
                continue
            channel = key.get('channel')
            t = number(key.get('time'))
            if not isinstance(channel, str) or not channel.strip() or t is None:
                errors.append(f'{where}: 通道或时间无效')
                continue
            where += f' {channel} @ {t}s'
            if t < 0 or (length is not None and t > length):
                errors.append(f'{where}: 越界时间')
            points = points_of(key, where, errors, notes)
            frames = channels.setdefault(channel, {})
            if t in frames:
                errors.append(f'{where}: 同帧冲突')
                frames[t] = None
            else:
                frames[t] = points
        if looping and length is not None and length > 0:
            for channel, frames in channels.items():
                check_loop(target, channel, frames, length, notes)
    if not hits:
        notes.append('没有命中带关键帧的骨组')
    return {'动作': anim.get('name', f'#{index}'), '长度秒': length, '循环': looping,
            '命中组数': hits, '骨组关键帧数': count, '跳过非骨轨数': skipped,
            '错误': errors, '提示': notes}


def scan(model):
    if not isinstance(model, dict):
        raise ValueError('工程根节点应为对象')
    groups = model.get('groups', [])
    animations = model.get('animations', [])
    if not isinstance(groups, list) or not isinstance(animations, list):
        raise ValueError('groups 和 animations 应为数组')
    ids = set()
    for group in groups:
        uid = group.get('uuid') if isinstance(group, dict) else None
        if not isinstance(uid, str) or not uid or uid in ids:
            raise ValueError('组 UUID 缺失、无效或重复')
        ids.add(uid)
    results = []
    for i, anim in enumerate(animations):
        if not isinstance(anim, dict):
            raise ValueError(f'animations[{i}] 不是对象')
        results.append(inspect_animation(anim, ids, i))
    return {'范围': '静态关键帧检查，非实播；不求值、不插值、不验证运行时效果',
            '动作数': len(results), '错误数': sum(len(r['错误']) for r in results),
            '提示': [] if results else ['无原生动作可检查'], '动作列表': results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path)
    args = parser.parse_args()
    try:
        report = scan(json.loads(args.model.read_text(encoding='utf-8-sig')))
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(bool(report['错误数']))


if __name__ == '__main__':
    raise SystemExit(main())
