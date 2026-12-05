"""The Macintosh ROMs for the test runners.

The ROMs are Apple's and are not part of this project.  rom() returns where
the Plus's is, and rom(model=...) where another model's is, in this order:

  1. the path given with --rom or in MACPLUS_ROM, used as it is (the Plus
     only);
  2. the cached copy, $XDG_CACHE_HOME/cpm68mac/NAME (by default
     ~/.cache/cpm68mac/NAME);
  3. otherwise it downloads the ROM into the cache, from the Macintosh ROM
     archive at the Internet Archive, the same file izmac fetches when it is
     given no ROM.

The Plus's is the v3 ROM, 'Loud Harmonicas' (checksum $4D1F8172), the one
izmac targets; the 128K's and the 512K's are the two 64K ROMs, checksums
$28BA61CE and $28BA4E50.  A cached or downloaded file is checked against its
SHA-256, so a wrong or damaged one is never used: a bad cached copy is
fetched again.
"""
import hashlib, os, sys, urllib.request

ARCHIVE = ('https://archive.org/download/mac_rom_archive_-_as_of_8-19-2011/'
           'mac_rom_archive_-_as_of_8-19-2011.zip/')
# model: (cached as, file in the archive, SHA-256)
ROMS = {
    'plus': ('macplus.rom', '4D1F8172%20-%20MacPlus%20v3.ROM',
             'dd908e2b65772a6b1f0c859c24e9a0d3dcde17b1c6a24f4abd8955846d7895e7'),
    '128k': ('mac128k.rom', '28BA61CE%20-%20Macintosh-128k.ROM',
             '13fe8312cf6167a2bb4351297b48cc1ee29c523b788e58270434742bfeda864c'),
    '512k': ('mac512k.rom', '28BA4E50%20-%20Macintosh-512k.ROM',
             'fe6a1ceff5b3eefe32f20efea967cdf8cd4cada291ede040600e7f6c9e2dfc0e'),
}
URL = ARCHIVE + ROMS['plus'][1]
SHA256 = ROMS['plus'][2]


def cache_path(model='plus'):
    base = os.environ.get('XDG_CACHE_HOME') or os.path.expanduser('~/.cache')
    return os.path.join(base, 'cpm68mac', ROMS[model][0])


def good(data, model='plus'):
    return hashlib.sha256(data).hexdigest() == ROMS[model][2]


def rom(given=None, model='plus'):
    if given:
        return os.path.abspath(given)
    name, member, _ = ROMS[model]
    path = cache_path(model)
    if os.path.exists(path) and good(open(path, 'rb').read(), model):
        return path
    print('%s: downloading %s' % (name, ARCHIVE + member), file=sys.stderr)
    req = urllib.request.Request(ARCHIVE + member, headers={'User-Agent': 'cpm68mac-tests'})
    data = urllib.request.urlopen(req, timeout=120).read()
    if not good(data, model):
        sys.exit('%s: the download does not have the SHA-256 expected' % name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path + '.tmp', 'wb').write(data)
    os.replace(path + '.tmp', path)
    print('%s: saved as %s' % (name, path), file=sys.stderr)
    return path
