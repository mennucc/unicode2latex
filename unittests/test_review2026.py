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


    def test_unicode2latex_words_separated(self):
        """the words on the command line are separated by a space (U7)"""
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ret = U.main(['unicode2latex', 'hello', 'world', '\u00e8'])
        self.assertIn(ret, (0, None))
        self.assertEqual(buf.getvalue(), 'hello world \\`{e}')

    def test_latex2unicode_stdin_encoding(self):
        """latex2unicode --stdin honours --input-encoding (U8)"""
        code = ('import sys; sys.path.insert(0, sys.argv[1]); import unicode2latex.u2l as U; '
                'sys.exit(U.main(["latex2unicode", "--greek", "--stdin", "--input-encoding=latin-1", '
                '"--output", "out.txt"]))')
        p = subprocess.run([sys.executable, '-c', code, _repo_root], input=b'caf\xe8 \\alpha\n',
                           capture_output=True)
        self.assertEqual(p.returncode, 0, p.stderr[-500:])
        with open('out.txt', encoding='utf-8-sig') as f:
            self.assertEqual(f.read(), 'caf\u00e8 \U0001d6fc\n')


class TestFakeTokenizer(unittest.TestCase):
    """the tokenizer used by latex2unicode when plasTeX is not installed (U9)"""

    def run_without_plastex(self, tex):
        code = ('import sys, io; sys.modules["plasTeX"] = None; sys.modules["plasTeX.Tokenizer"] = None; '
                'sys.path.insert(0, sys.argv[1]); import unicode2latex.u2l as U; '
                'from unicode2latex.FakePlasTeX import TokenizerPassThru as T; '
                'assert "FakeTokenizer" in T.Token.__module__; '
                'out = io.StringIO(); U.tex2uni(io.StringIO(sys.argv[2]), out, {"\\\\alpha": "A"}); '
                'print(ascii(out.getvalue()))')
        p = subprocess.run([sys.executable, '-c', code, _repo_root, tex], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr[-500:])
        return eval(p.stdout)

    def test_superscripts(self):
        """^^ at the end of the input used to raise TypeError; ^^ and two hex digits, as in TeX"""
        for tex, expected in (('^^', '^^'), ('x^^', 'x^^'), ('^^41', 'A'), ('^^4x', 'tx'),
                              ('^^M', '\r'), ('^^5calpha', 'A')):
            with self.subTest(tex=tex):
                self.assertEqual(self.run_without_plastex(tex), expected)


class TestDecompositions(unittest.TestCase):
    """uni2tex on characters found in the 2026 review (U5, U6)"""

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

    def test_greek_letters_as_in_tex(self):
        """TeX's \\epsilon and \\phi are the EPSILON/PHI SYMBOL; final sigma is \\varsigma (U6)"""
        for char, expected in (('\u03b5', '\\varepsilon '), ('\u03f5', '\\epsilon '),
                               ('\u03c6', '\\varphi '), ('\u03d5', '\\phi '),
                               ('\u03c2', '\\varsigma '), ('\u03c3', '\\sigma '),
                               ('\u03d1', '\\vartheta '), ('\u0395', '\\Epsilon '),
                               ('\u03a6', '\\Phi ')):
            with self.subTest(char=ascii(char)):
                self.assertEqual(U.uni2tex(char, **self.coldoc), expected)

    def test_font_alphabets(self):
        """the unicode-math alphabet of each MATHEMATICAL letter (U6)"""
        for char, expected in (('\U0001d5d4', '\\symbfsfup{A}'),       # SANS-SERIF BOLD
                               ('\U0001d63c', '\\symbfsfit{A}'),       # SANS-SERIF BOLD ITALIC
                               ('\U0001d56c', '\\symbffrak{A}'),       # BOLD FRAKTUR
                               ('\U0001d400', '\\symbfup{A}'),         # BOLD
                               ('\U0001d6c2', '\\symbfup{\\alpha }'), # BOLD SMALL ALPHA
                               ('\U0001d468', '\\symbfit{A}'),         # BOLD ITALIC
                               ('\U0001d7ec', '\\symbfsfup{0}'),       # SANS-SERIF BOLD DIGIT ZERO
                               ('\U0001d700', '\\symit{\\varepsilon }'),  # ITALIC SMALL EPSILON
                               ('\U0001d716', '\\symit{\\epsilon }'),     # ITALIC EPSILON SYMBOL
                               ):
            with self.subTest(char=ascii(char)):
                self.assertEqual(U.uni2tex(char), expected)

    @unittest.skipUnless(shutil.which('xelatex') and shutil.which('pdftotext')
                         and shutil.which('kpsewhich') and shutil.which('fc-list'),
                         'needs xelatex, pdftotext, kpsewhich, fc-list')
    def test_font_alphabets_xelatex(self):
        """compiled with xelatex and unicode-math, each MATHEMATICAL letter gives back itself"""
        import unicodedata
        if not subprocess.run(['kpsewhich', 'unicode-math.sty'], capture_output=True, text=True).stdout.strip():
            self.skipTest('unicode-math.sty not installed')
        if not subprocess.run(['fc-list', ':family=STIX Two Math'], capture_output=True, text=True).stdout.strip():
            self.skipTest('font STIX Two Math not installed')
        chars = [chr(c) for c in range(0x1D400, 0x1D800)
                 if unicodedata.decomposition(chr(c)).startswith('<font>')]
        body = '\n\n'.join('%04X:$%s$' % (ord(c), U.uni2tex(c)) for c in chars)
        tex = ('\\documentclass{article}\\usepackage{unicode-math}\\setmathfont{STIX Two Math}'
               '\\pagestyle{empty}\\begin{document}\n' + body + '\n\\end{document}\n')
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, 't.tex'), 'w', encoding='utf-8') as f:
                f.write(tex)
            subprocess.run(['xelatex', '-interaction=nonstopmode', 't.tex'], cwd=d,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
            out =subprocess.run(['pdftotext', os.path.join(d, 't.pdf'), '-'],
                                 capture_output=True, encoding='utf-8').stdout
        got = dict(w.split(':', 1) for w in out.split() if ':' in w)
        wrong = [(unicodedata.name(c), U.uni2tex(c), got.get('%04X' % ord(c)))
                 for c in chars if got.get('%04X' % ord(c)) != c]
        self.assertEqual(wrong, [])

if __name__ == '__main__':
    unittest.main()
