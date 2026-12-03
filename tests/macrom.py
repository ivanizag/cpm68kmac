"""The Macintosh Plus ROM for the test runners.

The ROM is Apple's and is not part of this project.  rom() returns where it
is, in this order:

  1. the path given with --rom or in MACPLUS_ROM, used as it is;
  2. the cached copy, $XDG_CACHE_HOME/cpm68mac/macplus.rom (by default
     ~/.cache/cpm68mac/macplus.rom);
  3. otherwise it downloads the ROM into the cache, from the Macintosh ROM
     archive at the Internet Archive, the same file izmac fetches when it is
     given no ROM.

It is the Mac Plus v3 ROM, 'Loud Harmonicas' (checksum $4D1F8172), the one
izmac targets.  A cached or downloaded file is checked against its SHA-256,
so a wrong or damaged one is never used: a bad cached copy is fetched again.
"""
import hashlib, os, sys, urllib.request

URL = ('https://archive.org/download/mac_rom_archive_-_as_of_8-19-2011/'
       'mac_rom_archive_-_as_of_8-19-2011.zip/4D1F8172%20-%20MacPlus%20v3.ROM')
SHA256 = 'dd908e2b65772a6b1f0c859c24e9a0d3dcde17b1c6a24f4abd8955846d7895e7'


def cache_path():
    base = os.environ.get('XDG_CACHE_HOME') or os.path.expanduser('~/.cache')
    return os.path.join(base, 'cpm68mac', 'macplus.rom')


def good(data):
    return hashlib.sha256(data).hexdigest() == SHA256


def rom(given=None):
    if given:
        return os.path.abspath(given)
    path = cache_path()
    if os.path.exists(path) and good(open(path, 'rb').read()):
        return path
    print('macplus.rom: downloading %s' % URL, file=sys.stderr)
    req = urllib.request.Request(URL, headers={'User-Agent': 'cpm68mac-tests'})
    data = urllib.request.urlopen(req, timeout=120).read()
    if not good(data):
        sys.exit('macplus.rom: the download does not have the SHA-256 expected')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path + '.tmp', 'wb').write(data)
    os.replace(path + '.tmp', path)
    print('macplus.rom: saved as %s' % path, file=sys.stderr)
    return path
