"""Compare two builds of the configurator, file by file.

Usage: compare_deployment.py <git tree> <ours> <theirs>
Both are commits or trees that git can find from the git tree. Every build has
a random id and keys of its own, and the pages use a font that Google serves in
new versions. Each file is counted under the mildest reason that explains its
difference. Exit code 1 if something is left that none of them explains.
"""
import collections
import json
import re
import subprocess
import sys

REPO, OURS, THEIRS = sys.argv[1:4]
BUILD = "app/build/"


def git(*args, **kwargs):
    return subprocess.run(["git", "-C", REPO, *args], check=True,
                          capture_output=True, **kwargs).stdout


def tree(commit):
    entries = {}
    for line in git("ls-tree", "-r", "-l", "-z", commit).split(b"\0"):
        if line:
            meta, path = line.split(b"\t", 1)
            mode, _, blob, size = meta.split()
            entries[path.decode()] = (mode.decode(), blob.decode(), int(size))
    return entries


def read(blob):
    return git("cat-file", "blob", blob)


def randoms(entries):
    """What this build drew at random: {bytes: name}"""
    drawn = {read(entries[BUILD + "BUILD_ID"][1]).strip(): b"BUILD-ID"}
    preview = json.loads(read(entries[BUILD + "prerender-manifest.json"][1]))["preview"]
    for name, value in preview.items():
        drawn[value.encode()] = name.encode()
    return drawn


def replace(data, drawn):
    for value, name in drawn.items():
        data = data.replace(value, name)
    return data


HASH = re.compile(rb"(?<![0-9a-f])[0-9a-f]{16}(?![0-9a-f])")
FONT = re.compile(rb"(?<=__Inter_)[0-9a-f]{6}|(?<=__Inter_Fallback_)[0-9a-f]{6}"
                  rb"|(?<=__className_)[0-9a-f]{6}|(?<=__variable_)[0-9a-f]{6}")


def names(data):
    """Files are named after their content and a font's name is part of the
    content, so a new font gives new names to everything that uses it."""
    return FONT.sub(b"FONT", HASH.sub(b"HASH", data))


def in_order(value):
    if isinstance(value, dict):
        return {k: in_order(v) for k, v in value.items()}
    if isinstance(value, list):
        return sorted(map(in_order, value), key=lambda v: json.dumps(v, sort_keys=True))
    return value


def entries(data):
    """The JSON in a file, without its order"""
    return in_order(json.loads(names(data)[data.index(b"={") + 1:] if data[:1] == b"g" else names(data)))


def sources(data):
    """The source files that a source map was made from, with their text"""
    data = json.loads(data)
    return collections.Counter(
        (name, text) for name, text in zip(data["sources"], data["sourcesContent"])
        if not re.search(r"/next/font/google/|<no source>|[0-9a-f]{16}", name))


def words(data):
    """The code without the order of its parts, numbers and one-letter names"""
    return collections.Counter(re.findall(rb"[A-Za-z_$][\w$]{2,}", names(data)))


def steps(path):
    """Ways in which two builds of the same source may differ, mildest first"""
    yield "same but for the random ids", lambda d: d
    yield "same but for names made from the font", names
    if path.endswith((".json", "client-reference-manifest.js")):
        yield "same entries in another order", entries
    elif path.endswith(".d.ts"):
        yield "same entries in another order", lambda d: sorted(re.split(rb"\s+", d))
    elif path.endswith(".css"):
        yield "same styles, other font from Google", (
            lambda d: re.sub(rb"@font-face\{font-family:__Inter_[^}]*\}", b"", names(d)))
    elif path.endswith(".js"):
        yield "same code with other module numbers", words
    elif path.endswith(".map"):
        yield "source maps of the same sources", sources
    if path == BUILD + "required-server-files.json":
        yield "number of processors of the builder", lambda d: re.sub(rb'"cpus":\d+', b"", d)
    if path == BUILD + "trace":
        yield "time log of the build", lambda d: b""


sides = []
for commit in (OURS, THEIRS):
    listing = tree(commit)
    drawn = randoms(listing)
    files, fonts = {}, {}
    # Style sheets are named by a hash alone: match them by size
    for path, entry in sorted(listing.items(), key=lambda e: (e[1][2], e[0])):
        path = names(replace(path.encode(), drawn)).decode()
        if path.endswith(".woff2"):
            fonts[entry[1]] = path
            continue
        while path in files:
            path += "+"
        files[path] = entry
    sides.append((files, drawn, fonts))
(ours, our_ids, our_fonts), (theirs, their_ids, their_fonts) = sides

result = collections.Counter()
different = []
for path in sorted(set(ours) | set(theirs)):
    if path not in theirs or path not in ours:
        different.append((path, "only in " + ("ours" if path in ours else "theirs")))
    elif ours[path][:2] == theirs[path][:2]:
        result["identical"] += 1
    elif ours[path][0] != theirs[path][0]:
        different.append((path, "mode %s, theirs %s" % (ours[path][0], theirs[path][0])))
    else:
        a = replace(read(ours[path][1]), our_ids)
        b = replace(read(theirs[path][1]), their_ids)
        for kind, step in steps(path.rstrip("+")):
            if step(a) == step(b):
                result[kind] += 1
                break
        else:
            at = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
            different.append((path, "differs from byte %d of %d/%d\n      ours   %r\n      theirs %r" % (
                at, len(a), len(b), a[max(0, at - 40):at + 60], b[max(0, at - 40):at + 60])))
if set(our_fonts) == set(their_fonts):
    result["identical"] += len(our_fonts)
else:
    result["font files from Google (theirs: %d)" % len(their_fonts)] += len(our_fonts)
for kind, count in result.items():
    print("%5d %s" % (count, kind))
print("%5d not explained" % len(different))
for path, why in different:
    print("  %s: %s" % (path, why))
sys.exit(bool(different))
