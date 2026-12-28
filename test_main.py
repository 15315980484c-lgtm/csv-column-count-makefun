import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from main import convert, count_fields


class CountFieldsTests(unittest.TestCase):
    def check(self, cases):
        for line, expected in cases:
            with self.subTest(line=line):
                self.assertEqual(count_fields(line), expected)

    def test_plain_and_empty(self):
        self.check([
            (b"", 1),                # empty line = 1 field
            (b"a", 1),
            (b"a,b,c", 3),
            (b",", 2),
            (b",,,", 4),
            (b"a,b,", 3),            # trailing empty field counts
            (b",a", 2),              # leading empty field counts
            (b"   ", 1),             # spaces line is one field
            (b" , ", 2),
        ])

    def test_quoted_commas(self):
        self.check([
            (b'"x,y",2', 2),
            (b'"a,b" ,c', 2),        # comma inside quotes, one outside
            (b' "a,b",c', 2),
            (b'"a,b"  "c,d",e', 2),
            (b'",",', 2),
            (b'","', 1),
        ])

    def test_doubled_quotes(self):
        self.check([
            (b'"he said ""hi""",x', 2),
            (b'""', 1),
            (b'"",""', 2),
            (b'"""a,b""",c', 2),
            (b'"a""b,c",d', 2),
            (b'"a"",b",c', 2),
            (b'"a""",b', 2),
            (b'"",a', 2),
            (b'""",a', 1),           # open, doubled pair, comma inside
            (b'"""",a', 2),
            (b'""""",a', 1),
            (b'""""""', 1),
        ])

    def test_unclosed_quote(self):
        self.check([
            (b'"', 1),
            (b'"a,b', 1),            # flag stays on to end of line
            (b'a,"b,c', 2),
            (b'a,b"', 2),
            (b'a,b",c,d', 2),        # commas after opening quote ignored
            (b'"a"b"c,d"', 1),
        ])

    def test_quote_mid_field(self):
        self.check([
            (b'x"a,b"y,c', 2),
            (b'say "hi, there", ok', 2),
            (b'5" pipe, 3 pieces', 1),        # lone quote swallows comma
            (b'5" x 3" pipe, 3 pieces', 2),
            (b'a","b","c', 1),       # every comma sits inside quotes
        ])

    def test_other_characters_are_ordinary(self):
        self.check([
            (b"'a,b'", 2),           # single quotes quote nothing
            (b"`a,b`", 2),           # backticks quote nothing
            (b"a;b;c", 1),           # semicolons are not separators
            (b"a\tb", 1),
            (b'"a,b\\",c', 2),       # backslash escapes nothing
            (b'\\,', 2),
            (b'\\"a,b\\"', 1),       # quotes still toggle after backslash
            (b"(a,b),[c,d]", 4),
            (b'{"a": 1, "b": [2, 3]}', 3),
            (b"&quot;a,b&quot;", 2),
        ])

    def test_unicode_separators_are_ordinary(self):
        # Fullwidth comma U+FF0C, ideographic comma U+3001, Arabic comma
        # U+060C, curly quotes U+201C/U+201D and fullwidth quote U+FF02
        # are ordinary characters; only U+002C and U+0022 mean anything.
        self.check([
            ("a，b".encode("utf-8"), 1),
            ("a、b".encode("utf-8"), 1),
            ("a،b".encode("utf-8"), 1),
            ("“a,b”".encode("utf-8"), 2),
            ("＂a,b＂".encode("utf-8"), 2),
            ("é,😀,\"x,y\"".encode("utf-8"), 3),
            (b"\xef\xbb\xbfa,b", 2),          # byte-order mark is ordinary
            (b"a\x00,b", 2),                  # NUL is ordinary
            ("a\u2028b,c".encode("utf-8"), 2),  # U+2028 does not end a line
            ("a\u0085b,c".encode("utf-8"), 2),  # U+0085 does not end a line
            (b"a\x0bb\x0c,c", 2),             # VT / FF are ordinary
        ])


class ConvertTests(unittest.TestCase):
    def test_lines_and_trailing_lf(self):
        self.assertEqual(convert(b"a,b\nc\n"), b"2\n1\n")
        self.assertEqual(convert(b"\n"), b"1\n")          # one empty line
        self.assertEqual(convert(b"a\n\n"), b"1\n1\n")    # last line empty
        self.assertEqual(convert(b"\n\n\n"), b"1\n1\n1\n")
        self.assertEqual(convert(b"   \n,\n"), b"1\n2\n")

    def test_flag_resets_each_line(self):
        # Unclosed quote on line 1 must not affect line 2.
        self.assertEqual(convert(b'"a,b\nc,d\n'), b"1\n2\n")

    def test_brief_examples(self):
        self.assertEqual(
            convert(b'a,b,c\n"x,y",2,"he said ""hi"""\n'), b"3\n3\n")
        self.assertEqual(convert(b'\n"a,b" ,c\n'), b"1\n2\n")


class CliTests(unittest.TestCase):
    def test_argv_file_mode(self):
        here = os.path.dirname(os.path.abspath(__file__))
        with tempfile.TemporaryDirectory() as tmp:
            in_path = os.path.join(tmp, "case.in")
            out_path = os.path.join(tmp, "nested", "case.out")
            with open(in_path, "wb") as fh:
                fh.write(b'a,"b,c"\n\n')
            subprocess.run(
                [sys.executable, os.path.join(here, "main.py"),
                 in_path, out_path],
                check=True)
            with open(out_path, "rb") as fh:
                self.assertEqual(fh.read(), b"2\n1\n")
            self.assertEqual(os.stat(out_path).st_mode & 0o777, 0o644)

    def test_env_dir_mode(self):
        here = os.path.dirname(os.path.abspath(__file__))
        with tempfile.TemporaryDirectory() as tmp:
            in_dir = os.path.join(tmp, "input")
            out_dir = os.path.join(tmp, "output")
            os.makedirs(in_dir)
            with open(os.path.join(in_dir, "abc.in"), "wb") as fh:
                fh.write(b",,,\n")
            env = dict(os.environ,
                       MAKEFUN_INPUT_DIR=in_dir,
                       MAKEFUN_OUTPUT_DIR=out_dir)
            subprocess.run(
                [sys.executable, "-P", "-s", os.path.join(here, "main.py")],
                check=True, env=env, cwd=tmp)
            with open(os.path.join(out_dir, "abc.out"), "rb") as fh:
                self.assertEqual(fh.read(), b"4\n")


if __name__ == "__main__":
    unittest.main()
