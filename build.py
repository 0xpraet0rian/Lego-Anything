"""Embeds src/page.html into src/plugin.py and writes one identical copy per platform to dist/ (the file you install
in OrcaSlicer). Orca Cloud wants the OS and architecture at the end of the file name, see NAMING_RULE.md."""
import base64, os, re, zlib
SUFFIXES = ["win_x86_64", "linux_x86_64", "linux_arm64", "macosx_arm64", "macosx_x86_64"]
here = os.path.dirname(os.path.abspath(__file__))
page = open(os.path.join(here, "src", "page.html"), "rb").read()
blob = base64.b64encode(zlib.compress(page, 9)).decode("ascii")
src = open(os.path.join(here, "src", "plugin.py"), encoding="utf-8").read()
out, n = re.subn(r'PAGE_B64 = ""  # @@PAGE@@[^\n]*', lambda m: 'PAGE_B64 = "%s"' % blob, src, count=1)
assert n == 1, "placeholder not found"
os.makedirs(os.path.join(here, "dist"), exist_ok=True)
for old in os.listdir(os.path.join(here, "dist")):
    if old.startswith("lego_anything") and old.endswith(".py"):
        os.remove(os.path.join(here, "dist", old))
for suf in SUFFIXES:
    dst = os.path.join(here, "dist", "lego_anything_%s.py" % suf)
    open(dst, "w", encoding="utf-8", newline="\n").write(out)
    print("wrote", dst, len(out), "bytes")
# the tests import the Windows copy under its plain name
open(os.path.join(here, "tests", "_plugin_under_test.py"), "w", encoding="utf-8", newline="\n").write(out)
