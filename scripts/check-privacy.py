#!/usr/bin/env python3
"""提交前检查：拦截本机路径、个人世界名/角色名等不该进公开仓库的内容。

用法：
  python scripts/check-privacy.py            # 检查工作树里被 git 跟踪的文本文件
  python scripts/check-privacy.py --staged   # 只检查已 add 的内容（pre-commit 用）
退出码 1 表示命中，需先清理。

注：下面的模式串用拼接/转义构造，避免本文件自身被扫描命中。
"""
import re
import subprocess
import sys

_WORKSPACE = 'DSH' + '_Work' + 'space'
_PROMO = 'terramap' + '-promo'
_USER = 'l' + '686' + 'l'
_CHICKEN = '\u9e21'
_WORLD = '\u67d4\u5f31\u7684\u98a4\u6296\u51e0\u628a'

PATTERNS = [
    ('windows-abs-path', re.compile(r'[A-Za-z]:\\\\?[^\s`"\)\|，。；]+')),
    ('local-workspace', re.compile(_WORKSPACE + '|' + _PROMO)),
    ('user-name', re.compile(_USER)),
    ('player-name', re.compile('Players\\\\' + _CHICKEN + '|玩家「' + _CHICKEN + '」|角色「' + _CHICKEN + '」|`' + _CHICKEN + '`')),
    ('world-name', re.compile(_WORLD)),
]

GENERIC = re.compile(r'^[A-Za-z]:\\(|App\b|Program Files|Windows\b|ProgramData\b|Temp\b|Users\\<)')

SKIP_EXT = ('.png', '.ico', '.jpg', '.jpeg', '.webp', '.gif', '.zip',
            '.exe', '.dll', '.wld', '.map', '.ttf', '.otf', '.mo', '.pyc')

SELF = 'scripts/check-privacy.py'


def staged_files():
    out = subprocess.run(['git', 'diff', '--cached', '--name-only', '--diff-filter=ACM'],
                         capture_output=True, text=True, encoding='utf-8')
    return [l for l in out.stdout.splitlines() if l.strip()]


def tracked_files():
    out = subprocess.run(['git', 'ls-files'], capture_output=True, text=True, encoding='utf-8')
    return [l for l in out.stdout.splitlines() if l.strip()]


def read(f, staged):
    if staged:
        p = subprocess.run(['git', 'show', ':' + f], capture_output=True, encoding='utf-8', errors='replace')
        return p.stdout
    try:
        return open(f, encoding='utf-8', errors='replace').read()
    except OSError:
        return ''


def main():
    staged = '--staged' in sys.argv
    files = staged_files() if staged else tracked_files()
    hits = []
    for f in files:
        if f.lower().endswith(SKIP_EXT) or f.replace('\\', '/') == SELF:
            continue
        txt = read(f, staged)
        for name, rx in PATTERNS:
            for m in rx.finditer(txt):
                s = m.group(0)
                if name == 'windows-abs-path' and GENERIC.match(s.replace('\\\\', '\\')):
                    continue
                line = txt[:m.start()].count('\n') + 1
                hits.append((f, line, name))
    if hits:
        print('privacy check failed: %d hit(s)' % len(hits))
        for f, line, name in hits[:40]:
            print('  %s:%d  %s' % (f, line, name))
        print('清理后再提交（见 AGENTS.md「文档卫生」）。')
        return 1
    print('privacy check ok (%d files)' % len(files))
    return 0


if __name__ == '__main__':
    sys.exit(main())
