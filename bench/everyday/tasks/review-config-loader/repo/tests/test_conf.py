"""The same tests for the new loader and for the old one."""
import shutil
import tempfile
import textwrap
import unittest
from decimal import Decimal
from pathlib import Path

from moorings import conf, confload


class LoaderTests:
    module = None

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.write("base.conf", "")
        self.write("env/test.conf", "")

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(text), encoding="utf-8")
        return path

    def load(self, service="booking", environ=None, **more):
        return self.module.load(service, root=self.root, environment="test", environ=environ or {}, **more)

    def loaded(self, text):
        self.write("base.conf", text)
        return self.load()

    # Syntax

    def test_keys_and_comments(self):
        config = self.loaded("""\
            # a comment
            [a]
            one = 1 # the first
            two=  two words
            empty =

            ; another
            [a.b]
            one = 2; 3
            [a]
            one = 4
            """)
        self.assertEqual(config.section("a"), {"one": "4", "two": "two words", "empty": ""})
        self.assertEqual(config.get("a.b.one"), "2; 3")
        self.assertIn("a.empty", config)
        self.assertNotIn("a.three", config)
        self.assertEqual(set(config.names()), {"a.one", "a.two", "a.empty", "a.b.one"})

    def test_quotes(self):
        config = self.loaded('[a]\none = "  x # y  " # z\ntwo = "say \\"hi\\"\\n\\\\"\nthree = 5" x 7"\n')
        self.assertEqual(config.section("a"), {"one": "  x # y  ", "two": 'say "hi"\n\\', "three": '5" x 7"'})

    def test_more_lines(self):
        config = self.loaded("[a]\nlist = x\n    y, z # last\n  # between\n\tw\nafter = 1\n")
        self.assertEqual(config.get_list("a.list"), ["x", "y", "z", "w"])
        self.assertEqual(config.get("a.after"), "1")

    def test_mistakes(self):
        for text in ("one = 1\n", "[a\n", "[A]\n", "[a]\nno sign\n", "[a]\n  one = 1\n", "[a]\none = 1\n\n  two\n",
                     '[a]\none = "x\n', '[a]\none = "x" y\n', '[a]\none = "\\x"\n', '[a]\none = "x"\n  y\n', "@include\n"):
            with self.assertRaises(self.module.ConfigError, msg=text):
                self.loaded(text)

    def test_adding(self):
        config = self.loaded("[a]\nlist += x\nlist += y, z\nlist +=\n[b]\nlist =\nlist += w\n")
        self.assertEqual(config.get_list("a.list"), ["x", "y", "z"])
        self.assertEqual(config.get("b.list"), "w")
        self.assertEqual(config.origin("a.list"), "base.conf:3")

    def test_include(self):
        self.write("shared/more.conf", "[a]\none = 10\ntwo = 20\nlist += y\n")
        config = self.loaded("[a]\none = 1\nlist = x\n@include shared/more.conf\n@include? shared/none.conf\ntwo = 2\nlist += z\n")
        self.assertEqual((config.get("a.one"), config.get("a.two")), ("10", "2"))
        self.assertEqual(config.get_list("a.list"), ["x", "y", "z"])
        self.assertEqual(config.origin("a.one"), "shared/more.conf:2")
        with self.assertRaises(self.module.FileProblem):
            self.loaded("@include shared/none.conf\n")
        with self.assertRaises(self.module.ConfigError):
            self.loaded("@include base.conf\n")

    # Layers

    def test_which_layer_wins(self):
        self.write("base.conf", "[a]\none = base\ntwo = base\nthree = base\nfour = base\nfive = base\nsix = base\n")
        self.write("env/test.conf", "[a]\ntwo = env\nthree = env\n")
        self.write("services/booking.conf", "[a]\nthree = service\nfour = service\n")
        self.write("local.conf", "[a]\nfour = local\nfive = local\n")
        config = self.load(environ={"MOORINGS__A__FIVE": "variable", "MOORINGS__A__SIX": "variable", "HOME": "/x"},
                           overrides={"a.six": "caller"})
        self.assertEqual(config.section("a"), {"one": "base", "two": "env", "three": "service", "four": "local",
                                               "five": "variable", "six": "caller"})
        self.assertEqual([config.origin(f"a.{key}") for key in ("one", "four", "five", "six")],
                         ["base.conf:2", "local.conf:2", "variable MOORINGS__A__FIVE", "override"])

    def test_variables(self):
        self.write("base.conf", "[a.b]\nprefix = x\n")
        config = self.load(environ={"MOORINGS__A__B__PREFIX": "", "MOORINGS__A__POOL_SIZE": '"5" # ${a.b.prefix}'})
        self.assertEqual((config.get("a.b.prefix"), config.get("a.pool_size")), ("", '"5" # '))
        with self.assertRaises(self.module.ConfigError):
            self.load(environ={"MOORINGS__DEBUG": "1"})

    def test_missing_layers(self):
        (self.root / "env/test.conf").unlink()
        with self.assertRaises(self.module.FileProblem):
            self.load()

    # References

    def test_references(self):
        self.write("base.conf", "[a]\nhost = one\nurl = http://${host}:${b.port}/$$x$\ncopy = <${a.url}>\n[b]\nport = 1\n"
                                "home = ${env:HOME}\nother = ${env:NONE:-none}${b.none:-}${a.empty:-x}\n[a]\nempty =\n")
        self.write("local.conf", "[a]\nhost = two\n")
        config = self.load(environ={"HOME": "/home/x", "MOORINGS__B__PORT": "2"})
        self.assertEqual(config.get("a.copy"), "<http://two:2/$x$>")
        self.assertEqual((config.get("b.home"), config.get("b.other")), ("/home/x", "none"))

    def test_references_that_fail(self):
        for text in ("[a]\none = ${two}\n", "[a]\none = ${env:NONE}\n", "[a]\none = ${two}\ntwo = ${a.one}\n"):
            with self.assertRaises(self.module.ConfigError, msg=text):
                self.loaded(text)

    # Values

    def test_values(self):
        config = self.loaded("[a]\nint = -20_000\ndecimal = 12.50\nyes = Yes\nno = off\ntime = 1h30m\nbare = 90\nms = 250ms\n"
                             "size = 64k\nbig = 2G\nlist = a, b,, c\npath = x/y\nroot = /x\n")
        self.assertEqual(config.get_int("a.int"), -20000)
        self.assertEqual(config.get_decimal("a.decimal"), Decimal("12.50"))
        self.assertEqual((config.get_bool("a.yes"), config.get_bool("a.no")), (True, False))
        self.assertEqual([config.get_duration(f"a.{key}") for key in ("time", "bare", "ms")], [5400.0, 90.0, 0.25])
        self.assertEqual((config.get_size("a.size"), config.get_size("a.big"), config.get_size("a.bare")), (65536, 2 ** 31, 90))
        self.assertEqual(config.get_list("a.list"), ["a", "b", "c"])
        self.assertEqual((config.get_path("a.path"), config.get_path("a.root")), (self.root / "x/y", Path("/x")))
        self.assertEqual(config.get_int("a.none", None), None)

    def test_wrong_values(self):
        config = self.loaded("[a]\nword = twelve\nempty =\nparts = 5m1h\nfloat = 1.5\npassword = hunter2\n")
        for call, name in ((config.get_int, "a.word"), (config.get_int, "a.empty"), (config.get_int, "a.float"),
                           (config.get_decimal, "a.word"), (config.get_bool, "a.word"), (config.get_duration, "a.parts"),
                           (config.get_duration, "a.empty"), (config.get_size, "a.word")):
            with self.assertRaises(self.module.BadValue, msg=name):
                call(name)
        with self.assertRaises(ValueError) as caught:
            config.get_int("a.password")
        self.assertNotIn("hunter2", str(caught.exception))
        with self.assertRaises(KeyError):
            config.get("a.none")

    # Secrets

    def test_secrets(self):
        self.write("keys/db", "s3cr3t\n")
        config = self.loaded("[db]\npassword_file = keys/db\nurl = x://u:${password}@h\n[bank]\napi_token = t\nname = n\n"
                             "[mail]\npassword = here\npassword_file = keys/none\n")
        self.assertEqual((config.get("db.password"), config.get("db.url")), ("s3cr3t", "x://u:s3cr3t@h"))
        self.assertEqual(config.get("mail.password"), "here")
        shown = {name: text for name, text, _ in config.describe()}
        self.assertEqual((shown["db.password"], shown["db.url"], shown["bank.api_token"], shown["bank.name"]),
                         ("***", "***", "***", "n"))
        self.write("base.conf", "[db]\npassword_file = keys/none\n")
        with self.assertRaises(OSError):
            self.load()

    # Reloading

    def test_reload(self):
        self.write("base.conf", "[a]\none = 1\ntwo = 2\n")
        config = self.load(required=("a.one",))
        seen = []
        config.on_change(lambda names: seen.append((names, config.get("a.two"))))
        self.assertEqual(config.reload(), set())
        self.write("base.conf", "[a]\none = 1\ntwo = 22\nthree = 3\n")
        self.assertEqual(config.reload(), {"a.two", "a.three"})
        self.assertEqual(seen, [({"a.two", "a.three"}, "22")])
        self.write("base.conf", "[a]\none = 1\ntwo = 222 222\nbroken\n")
        with self.assertRaises(self.module.ConfigError):
            config.reload()
        self.assertEqual((config.get("a.two"), len(seen)), ("22", 1))

    def test_required(self):
        with self.assertRaises(self.module.MissingKey):
            self.load(required=("a.one",))

    def test_a_section_is_a_copy(self):
        config = self.loaded("[a]\none = 1\n")
        config.section("a")["one"] = "2"
        self.assertEqual(config.get("a.one"), "1")
        self.assertEqual(config.section("b"), {})


class NewLoaderTest(LoaderTests, unittest.TestCase):
    module = conf


class OldLoaderTest(LoaderTests, unittest.TestCase):
    module = confload


if __name__ == "__main__":
    unittest.main()
