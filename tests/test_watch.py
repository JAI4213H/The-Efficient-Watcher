import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location(
    "watch", Path(__file__).resolve().parents[1] / "scripts" / "watch.py")
watch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(watch)


class WatchTests(unittest.TestCase):
    def test_changes_and_filters(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sub").mkdir()
            (root / "ignored").mkdir()
            (root / "ignored" / "x.py").write_text("x")
            opts = (True, ["ignored"], ["*.py"])
            before = watch.snapshot(root, *opts)
            f = root / "sub" / "a.py"
            f.write_text("a")
            after = watch.snapshot(root, *opts)
            self.assertEqual(watch.changes(before, after, {"added"}),
                             [{"type": "added", "path": "sub/a.py"}])
            f.write_text("longer")
            modified = watch.snapshot(root, *opts)
            self.assertEqual(watch.changes(after, modified, {"modified"})[0]["type"], "modified")
            f.unlink()
            self.assertEqual(watch.changes(modified, watch.snapshot(root, *opts),
                                           {"removed"})[0]["type"], "removed")
            self.assertEqual(watch.changes(before, before, {"added", "modified", "removed"}), [])
            self.assertNotIn("sub/a.py", watch.snapshot(root, False))

    def test_symlink_not_followed(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            root = Path(tmp)
            (root / "link").symlink_to(outside, target_is_directory=True)
            (Path(outside) / "secret").write_text("x")
            self.assertEqual(set(watch.snapshot(root, True)), {"link"})


if __name__ == "__main__":
    unittest.main()
