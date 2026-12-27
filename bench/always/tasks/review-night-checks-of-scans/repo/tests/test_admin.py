import contextlib
import io

from strongroom import admin
from tests.support import StoreTest


class Commands(StoreTest):
    def do(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = admin.main(list(argv))
        return code, (err if code else out).getvalue().strip()

    def test_a_day(self):
        self.set_config(DATABASE=str(self.folder / "strongroom.db"))
        (self.folder / "a.tif").write_bytes(b"letter")
        self.assertEqual(self.do("add-item", "WX/2/8", "Letter from the harbour"), (0, "WX/2/8 added"))
        self.assertEqual(self.do("add-scan", "WX/2/8", str(self.folder / "a.tif")), (0, "scan 1 of WX/2/8 added"))
        self.assertEqual(self.do("night"), (0, "all jobs done"))
        self.assertEqual(self.do("deliver", "WX/2/8", str(self.folder))[0], 0)
        self.assertEqual(self.do("deliver", "WX/2/9", str(self.folder)), (1, "strongroom: no item WX/2/9"))
        self.assertIn("scans added: 1", self.do("report", "2026-11")[1])
