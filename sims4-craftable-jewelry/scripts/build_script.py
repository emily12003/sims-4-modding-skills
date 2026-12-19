"""Compile the script mod with Python 3.7 (the game's version) and zip it as .ts4script."""
import py_compile, zipfile, sys, os
src, out = sys.argv[1], sys.argv[2]
assert sys.version_info[:2] == (3, 7), 'must run under Python 3.7'
name = os.path.splitext(os.path.basename(src))[0]
pyc = out + '.tmp.pyc'
py_compile.compile(src, cfile=pyc, dfile=name + '.py', doraise=True)
with zipfile.ZipFile(out, 'w', zipfile.ZIP_STORED) as z:
    z.write(pyc, name + '.pyc')
os.remove(pyc)
print('wrote', out)
