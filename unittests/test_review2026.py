#!/usr/bin/env python3
"""Problems found in the 2026 review (see BUGS26.md)."""

import os
import sys
import io
import shutil
import tempfile
import subprocess
import unittest
import contextlib

_test_dir = os.path.dirname(os.path.abspath(__file__))
_repo_root = os.path.dirname(_test_dir)
sys.path.insert(0, _repo_root)

import unicode2latex.u2l as U


class TestLocaleIndependence(unittest.TestCase):

    def test_import_under_C_locale(self):
        """the TeX tables are read as UTF-8: importing under LANG=C works (U1)"""
        env = dict(os.environ, LC_ALL='C', PYTHONCOERCECLOCALE='0', PYTHONUTF8='0')
        env.pop('PYTHONIOENCODING', None)
        code = ('import sys; sys.path.insert(0, sys.argv[1]); import unicode2latex.u2l as U; '
                'print(len(U.math_latex2unicode)); '
                'print(ascii(U.uni2tex("\\u03b1 \\u2229", add_font_modifiers=False, convert_accents=False)))')
        p = subprocess.run([sys.executable, '-c', code, _repo_root], env=env,
                           capture_output=True, text=True, errors='replace')
        self.assertEqual(p.returncode, 0, p.stderr[-500:])
        n, conv = p.stdout.split('\n')[:2]
        self.assertEqual(int(n), len(U.math_latex2unicode))
        self.assertIn('\\\\cap', conv)


class TestCLIFiles(unittest.TestCase):

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.old_cwd = os.getcwd()
        os.chdir(self.tmpdir)

    def tearDown(self):
        os.chdir(self.old_cwd)
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_latex2unicode_input_is_utf8(self):
        """latex2unicode --input reads UTF-8, not the encoding of the locale (U2)"""
        with open('in.tex', 'w', encoding='utf-8') as f:
            f.write('caff\u00e8 $\\alpha$\n')
        env = dict(os.environ, LC_ALL='C', PYTHONCOERCECLOCALE='0', PYTHONUTF8='0')
        env.pop('PYTHONIOENCODING', None)
        code = ('import sys; sys.path.insert(0, sys.argv[1]); import unicode2latex.u2l as U; '
                'sys.exit(U.main(["latex2unicode", "--greek", "--input", "in.tex", "--output", "out.txt"]))')
        p = subprocess.run([sys.executable, '-c', code, _repo_root], env=env,
                           capture_output=True, text=True, errors='replace')
        self.assertEqual(p.returncode, 0, p.stderr[-500:])
        with open('out.txt', encoding='utf-8-sig') as f:
            out = f.read()
        self.assertIn('caff\u00e8', out)
        self.assertNotIn('\\alpha', out)

    def test_unicode2latex_output_dash_is_stdout(self):
        """unicode2latex --output - writes to stdout, not to a file named '-' (U3)"""
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ret = U.main(['unicode2latex', '--output', '-', '∩'])
        self.assertIn(ret, (0, None))
        self.assertFalse(os.path.exists('-'))
        self.assertIn('\\cap', buf.getvalue())


class TestDecompositions(unittest.TestCase):
    """uni2tex on characters found in the 2026 review (U5)"""

    coldoc = dict(add_font_modifiers=False, convert_accents=False)  # as ColDoc calls it

    def test_canonical_singleton(self):
        """a decomposition into one character used to raise ValueError (U5)"""
        for char, expected in (('\u2126', '\\Omega '),   # OHM SIGN
                               ('\u037e', ';'),           # GREEK QUESTION MARK
                               ('\u0387', '\\cdotp '),   # GREEK ANO TELEIA = MIDDLE DOT
                               ('\u2329', '\u3008'),     # LEFT-POINTING ANGLE BRACKET
                               ):
            with self.subTest(char=ascii(char)):
                self.assertEqual(U.uni2tex(char, **self.coldoc), expected)
                self.assertEqual(U.uni2tex(char), expected)
        # ANGSTROM SIGN → A WITH RING ABOVE
        self.assertEqual(U.uni2tex('\u212b'), '\\r{A}')
        self.assertEqual(U.uni2tex('\u212b', **self.coldoc), '\u00c5')


if __name__ == '__main__':
    unittest.main()
