import contextlib
import io

from postroom import cli

from .helpers import MINUTE, PostroomCase


class Commands(PostroomCase):
    def command(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(argv, clock=self.clock, transport=self.relay, environ={"POSTROOM_DATABASE": str(self.path)})
        return code, out.getvalue().strip(), err.getvalue().strip()

    def test_from_sign_up_to_history(self):
        self.assertEqual(self.command("sign-up", "jorun@example.org", "Jorun"), (0, "done", ""))
        self.assertRegex(self.command("waiting")[1], r"^1  welcome +jorun@example.org +ready +0 tries, due 2026-11-01 ")
        self.post.work(MINUTE)
        self.assertRegex(self.command("history", "jorun@example.org")[1], r"^2026-11-01 .{8}  welcome +msg_0001$")
        self.assertEqual(self.command("waiting")[1], "nothing")

    def test_buried(self):
        self.relay.never = {"nobody@example.org"}
        self.command("sign-up", "nobody@example.org", "Nobody")
        self.post.work(MINUTE)
        self.assertRegex(self.command("buried")[1], r"^1  welcome +nobody@example.org +relay said 422$")

    def test_errors(self):
        self.assertEqual(self.command("shipped", "nobody@example.org", "A-17", "P-1"), (1, "", "postroom: no account for nobody@example.org"))
        self.assertEqual(self.command("trace", "3"), (1, "", "postroom: no mail 3"))

    def test_report(self):
        self.command("sign-up", "jorun@example.org", "Jorun")
        self.post.work(MINUTE)
        self.assertIn("welcome              1", self.command("report")[1])
