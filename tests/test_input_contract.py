import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from check_dummy_input import check_dummy, policy

class InputTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        (self.root / 'dummy').mkdir()
        (self.root / 'dummy/fixture.csv').write_text('game_pk,outs\n1,2\n')

    def test_local(self):
        self.assertEqual(check_dummy(self.root, 'dummy/fixture.csv', policy()), ['game_pk','outs'])

    def test_protected_and_escape_rejected_before_open(self):
        for path in ['/absolute/final.csv','dummy/../outside.csv','dummy/final360.csv','dummy/validation.csv','data/train.csv']:
            with self.subTest(path=path), self.assertRaises(PermissionError):
                check_dummy(self.root, path, policy())

    def test_symlink(self):
        (self.root / 'dummy/alias.csv').symlink_to(self.root / 'dummy/fixture.csv')
        with self.assertRaises(PermissionError):
            check_dummy(self.root, 'dummy/alias.csv', policy())

    def test_speed(self):
        (self.root / 'dummy/fixture.csv').write_text('game_pk,release_speed\n1,95\n')
        with self.assertRaises(ValueError):
            check_dummy(self.root, 'dummy/fixture.csv', policy())

if __name__ == '__main__':
    unittest.main(verbosity=2)
