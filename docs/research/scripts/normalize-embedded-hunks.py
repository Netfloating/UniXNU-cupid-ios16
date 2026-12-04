#!/usr/bin/env python3
"""Rewrite the embedded unified-diff hunk headers of a patch file.

A device patch such as patches/unixnu/0004 edits a UniXNU patch file line by
line. Adding '+' lines inside an embedded hunk changes that hunk's new-line
count and every later hunk's new start, but the embedded '@@' text does not
change by itself; git then calls the patch corrupt. This script recounts each
embedded hunk from its body and rewrites the header.
"""
import re
import sys
from pathlib import Path

HUNK = re.compile(r'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(.*)$')


def normalize(text):
    lines = text.splitlines(keepends=True)
    out = []
    i = 0
    delta = 0
    in_file = False
    while i < len(lines):
        line = lines[i]
        if line.startswith('diff --git '):
            in_file = True
            delta = 0
            out.append(line)
            i += 1
            continue
        match = HUNK.match(line.rstrip('\n'))
        if not match:
            out.append(line)
            i += 1
            continue
        old_start = int(match.group(1))
        old_count_header = int(match.group(2)) if match.group(2) else 1
        suffix = match.group(5)
        i += 1
        body = []
        while i < len(lines):
            candidate = lines[i]
            if candidate.startswith('@@ ') or candidate.startswith('diff --git '):
                break
            body.append(candidate)
            i += 1
        context = sum(1 for b in body if b.startswith(' '))
        added = sum(1 for b in body if b.startswith('+'))
        removed = sum(1 for b in body if b.startswith('-'))
        old_count = context + removed
        new_count = context + added
        if old_count != old_count_header:
            raise SystemExit(f'hunk at {old_start}: old count {old_count_header} != body {old_count}')
        new_start = old_start + delta
        out.append(f'@@ -{old_start},{old_count} +{new_start},{new_count} @@{suffix}\n')
        out.extend(body)
        delta += added - removed
    return ''.join(out)


def main():
    path = Path(sys.argv[1])
    text = path.read_text()
    normalized = normalize(text)
    path.write_text(normalized)
    print(f'{path}: {"updated" if normalized != text else "unchanged"}')


if __name__ == '__main__':
    main()
