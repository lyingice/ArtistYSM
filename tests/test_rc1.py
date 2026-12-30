"""RC1 静态检查回归：所有变体仅在内存里构造，不写模型。"""
import copy
import json
import runpy
import unittest
from pathlib import Path

rc = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'ysm-character-craft/scripts/check_rc1.py'))
base = json.loads(rc['BASE'].read_text(encoding='utf-8-sig'))


def fringe(widths, depths):
    elements = [{'uuid': str(i), 'type': 'cube', 'from': [0, 0, 0],
                 'to': [w, 2 + i, z], 'rotation': [0, 0, i*15]}
                for i, (w, z) in enumerate(zip(widths, depths, strict=True))]
    return {'groups': [{'uuid': 'g', 'name': 'Fringe_Trial'}], 'elements': elements,
            'outliner': [{'uuid': 'g', 'children': [e['uuid'] for e in elements]}]}


class Limits(unittest.TestCase):
    def setUp(self):
        self.data = {k: copy.deepcopy(base[k]) for k in ('elements', 'groups', 'outliner')}
        self.eye = next(e for e in self.data['elements'] if e['name'] == 'RightEyelid')

    def issues(self):
        return rc['check'](self.data, base)[0]

    def test_original(self):
        self.assertEqual(self.issues(), [])
        self.assertTrue(rc['check'](self.data, base, True)[0])

    def test_shell(self):
        next(e for e in self.data['elements'] if e['name'] == 'cube_ext4')['to'][2] += .01
        self.assertTrue(self.issues())

    def test_parent(self):
        next(g for g in self.data['groups'] if g['name'] == 'Hair_All')['rotation'][1] = 5
        self.assertTrue(self.issues())

    def test_eye_length(self):
        w = self.eye['to'][0] - self.eye['from'][0]
        self.assertGreater(w, 0)
        self.eye['to'][0] += .25*w
        self.assertFalse(self.issues())
        self.eye['to'][0] += .001*w
        self.assertTrue(self.issues())

    def test_eye_move(self):
        w = self.eye['to'][0] - self.eye['from'][0]
        for key in ('from', 'to'):
            self.eye[key][0] += .26*w
        self.assertTrue(self.issues())

    def test_eye_plane(self):
        nodes, parents = rc['index'](self.data)
        eye = next(g['uuid'] for g in self.data['groups'] if g['name'] == 'Eyes')
        ids = {eye}
        for uid, parent in parents.items():
            if parent in ids:
                ids.add(uid)
        plane = next(nodes[k] for k in ids if 'from' in nodes[k] and 0 in rc['shape'](nodes[k]))
        plane['to'][rc['shape'](plane).index(0)] += .01
        self.assertTrue(self.issues())

    def test_sections(self):
        for widths, depths, bad in [([1.2, 1.15, 1.1], [.4, .4, .5], False),
                                    ([1.2, 1.12, 1.04], [.4]*3, True),
                                    ([1]*3, [.4, .35, .29], True),
                                    ([1, .91, 1.09], [.4]*3, True)]:
            with self.subTest(widths=widths, depths=depths):
                self.assertEqual(bool(rc['check'](fringe(widths, depths), None, True)[0]), bad)


if __name__ == '__main__':
    unittest.main()
