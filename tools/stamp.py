#!/usr/bin/env python3
"""Stamp the installer page's files with their contents, so that a browser never mixes old and new ones.

  python3 tools/stamp.py            # after any change under docs/, before committing
  python3 tools/stamp.py --check    # say whether the stamps are right

Every script and picture the page loads gets "?v=" and the first eight digits of its MD5. A changed file then has a
new address, and a browser that still holds the old one fetches it instead of running it against a new page.
"""
import hashlib, os, re, sys

DOCS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'docs')
# the files that name others, innermost first: a stamp changes the file it is written into
HOLDERS = ['installer/walk.js', 'index.html']
NAMED = re.compile(r'((?:installer|img)/[\w.-]+\.(?:js|png))(\?v=[0-9a-f]{8})?')


def stamp(text):
    def one(m):
        path = os.path.join(DOCS, m.group(1))
        return m.group(1) + '?v=' + hashlib.md5(open(path, 'rb').read()).hexdigest()[:8] if os.path.exists(path) else m.group(0)
    return NAMED.sub(one, text)


def main():
    wrong = []
    for name in HOLDERS:
        path = os.path.join(DOCS, name)
        old = open(path).read()
        new = stamp(old)
        if new != old:
            wrong.append(name)
            if '--check' not in sys.argv:
                open(path, 'w').write(new)
    if '--check' in sys.argv:
        print('stamps are right' if not wrong else 'stale stamps in: ' + ', '.join(wrong))
        sys.exit(1 if wrong else 0)
    print('stamped: ' + (', '.join(wrong) or 'nothing to do'))


if __name__ == '__main__':
    main()
