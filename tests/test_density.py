import json
import runpy
import unittest
from pathlib import Path

rc = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'ysm-character-craft/scripts/check_rc1.py'))
base = json.loads(rc['BASE'].read_text(encoding='utf-8-sig'))


class DensityTests(unittest.TestCase):
    def setUp(self):
        self.face = {'texture': 0, 'uv': [0, 0, 2, 3]}
        self.cube = {'uuid': 'new', 'type': 'cube', 'name': '试件', 'from': [0, 0, 0],
                     'to': [1.57, 2.5, .1], 'faces': {'north': self.face}}
        self.data = dict(base, elements=base['elements'] + [self.cube], textures=[dict(base['textures'][0])])

    def test_default(self):
        self.assertEqual(rc['check_density'](base, base), (0, []))
        self.cube['faces']['east'] = {'texture': 0, 'uv': [3, 0, 4, 3]}
        self.assertEqual(rc['check_density'](self.data, base), (2, []))

    def test_half_pixel_after_translation(self):
        self.cube['from'][0] = -4.1
        self.cube['to'][0] = -2.6
        self.assertEqual(rc['check_density'](self.data, base), (1, []))
        self.cube['to'][0] = -2.600001
        self.assertEqual(len(rc['check_density'](self.data, base)[1]), 1)

    def test_override(self):
        self.face['uv'] = [0, 0, 4, 6]
        self.assertEqual(len(rc['check_density'](self.data, base)[1]), 1)
        self.assertEqual(rc['check_density'](self.data, base, 2.5), (1, []))

    def test_rotation_and_scale(self):
        self.data['textures'][0].update(uv_width=256, uv_height=256)
        self.face.update(uv=[1.5, 0, 0, 1], rotation=270)
        self.assertEqual(rc['check_density'](self.data, base), (1, []))
        self.face['rotation'] = 0
        self.assertTrue(rc['check_density'](self.data, base)[1])

    def test_unverified(self):
        self.cube['box_uv'] = True
        with self.assertRaises(ValueError):
            rc['check_density'](self.data, base)
        self.cube['box_uv'] = False
        self.data['textures'][0]['source'] = ''
        with self.assertRaises(ValueError):
            rc['check_density'](self.data, base)
