#!/usr/bin/env python3
"""Prepare TE's sources for Alcyon C.

    tools/te.py third_party/te src/te OUTDIR

Writes to OUTDIR the sources of TE, Miguel Garcia's text editor (see
third_party/te/PROVENANCE.md), with our Macintosh adaptation (src/te), changed
for Alcyon C, which TE, written for MESCC on the Z80, does not fit as it is:

- MESCC's headers become temac.h, and TE's MESCC-only bits go: the Z80
  code (te_mac.c defines the variables of te_conf.c's configuration block
  in C) and the // comments, which Alcyon does not know.
- Pointers.  MESCC's pointers are 16 bits wide, like its ints, Alcyon's
  are 32 bits and its ints 16: so the arrays of line pointers are arrays of
  pointers (temac.h makes WORD a char *), argv is not an array of ints,
  and the functions that return pointers say so.
- Names.  Alcyon tells names apart by their first 8 characters only, all
  of them: functions, variables and macros; and the 8 of a global name
  include the _ the compiler puts before it.  Every name that shares its
  first 7 characters with another gets a new one, its first 4 characters
  and a number; a name of 7 characters or less keeps its own.

Fails, writing nothing, if a source is not the one these changes fit.
"""
import os, re, sys

UPSTREAM = ['te.c', 'te.h', 'te_keys.h', 'te_conf.c', 'te_ui.c', 'te_file.c',
            'te_keys.c', 'te_edit.c', 'te_lines.c', 'te_misc.c', 'te_error.c',
            'te_macro.c']
OURS = ['te_mac.c', 'temac.h']

# what TE calls in Alcyon's library and headers, never renamed
LIBRARY = {'strcpy', 'strlen', 'malloc', 'free', 'fopen', 'fclose', 'strcat',
           'unlink', 'rename', 'toupper', 'tolower', 'strchr', 'fgetc',
           'strcmp', 'sprintf', 'isdigit', 'isalpha', 'fputs', 'fputc',
           'fgets', 'atoi', '__BDOS', 'FILE', 'EOF', 'NULL'}

# (file, old, new): each old must be there exactly once
FIXES = [
    ('te.c', '#include <mescc.h>\n#include <string.h>\n#include <ctype.h>\n'
     '#include <fileio.h>\n#include <sprintf.h>\n', '#include "temac.h"\n'),
    ('te.c', 'int argc, argv[];', 'int argc; char *argv[];'),
    ('te_misc.c', '\nAllocMem(bytes)', '\nchar *AllocMem(bytes)'),
    ('te_misc.c', 'FreeArray(arr, count, flag)\nint *arr, count, flag;',
     'FreeArray(arr, count, flag)\nWORD *arr; int count, flag;'),
    ('te_ui.c', '\nCurrentFile()', '\nchar *CurrentFile()'),
    ('te_keys.c', '\nGetKeyName(key)', '\nchar *GetKeyName(key)'),
    ('te_keys.c', '\nGetKeyWhat(key)', '\nchar *GetKeyWhat(key)'),
]

TOKEN = re.compile(r'''
    (?P<comment>/\*.*?\*/)
  | (?P<line>//[^\n]*)
  | (?P<string>"(?:\\.|[^"\\\n])*")
  | (?P<char>'(?:\\.|[^'\\\n])*')
  | (?P<number>\b\d\w*)
  | (?P<name>\b[A-Za-z_]\w*)
''', re.S | re.X)


def fail(msg):
    sys.exit('te.py: ' + msg)


def names(text):
    return {m.group('name') for m in TOKEN.finditer(text) if m.group('name')}


def rewrite(text, renames):
    """// comments to /* */, names renamed; strings and comments kept"""
    def sub(m):
        if m.group('line'):
            return '/*' + m.group('line')[2:].replace('*/', '* /') + ' */'
        if m.group('name'):
            return renames.get(m.group('name'), m.group('name'))
        return m.group(0)
    return TOKEN.sub(sub, text)


def main():
    if len(sys.argv) != 4:
        sys.exit('usage: te.py UPSTREAMDIR OURDIR OUTDIR')
    up, ours, out = sys.argv[1:]
    src = {}
    for f in UPSTREAM:
        src[f] = open(os.path.join(up, f), 'rb').read().decode('latin-1').replace('\r\n', '\n')
    for f in OURS:
        src[f] = open(os.path.join(ours, f), 'rb').read().decode('latin-1').replace('\r\n', '\n')

    for f, old, new in FIXES:
        if src[f].count(old) != 1:
            fail('%s is not the one these changes fit' % f)
        src[f] = src[f].replace(old, new)
    # the Z80 code: te_conf.c's block, and te_ui.c's, which OPT_Z80 0 leaves
    # out but CP68 rejects even there
    for f, blocks in (('te_conf.c', 1), ('te_ui.c', 2)):
        src[f], n = re.subn(r'\n#asm\n.*?\n#endasm\n', '\n', src[f], flags=re.S)
        if n != blocks:
            fail('%s is not the one these changes fit' % f)

    # names that Alcyon would take for each other
    groups = {}
    for n in set().union(*(names(t) for t in src.values())):
        groups.setdefault(n[:7], set()).add(n)
    taken = set(groups)
    renames = {}
    count = 0
    for key in sorted(groups):
        group = groups[key]
        if len(group) < 2:
            continue
        keep = [n for n in group if len(n) <= 7]
        if group & LIBRARY - set(keep):
            fail('would rename %s' % ', '.join(sorted(group & LIBRARY)))
        for n in sorted(group - set(keep)):
            while True:
                count += 1
                new = '%s%03d' % (n[:4], count)
                if new not in taken:
                    break
            taken.add(new)
            renames[n] = new

    os.makedirs(out, exist_ok=True)
    for f, text in src.items():
        text = rewrite(text, renames)
        open(os.path.join(out, f.upper()), 'wb').write(
            text.replace('\n', '\r\n').encode('latin-1'))
    with open(os.path.join(out, 'RENAMES.TXT'), 'w') as f:
        for old in sorted(renames):
            f.write('%-16s %s\n' % (old, renames[old]))


main()
