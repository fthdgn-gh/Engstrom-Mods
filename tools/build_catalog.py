"""Builds catalog.toml, the file Engstrom's GET MODS reads, from mods/*.toml
(one file per mod; README.md's "Adding your mod").

    python tools/build_catalog.py                  write catalog.toml
    python tools/build_catalog.py --check          fail when catalog.toml is not up to date
    python tools/build_catalog.py --verify [file...]
                                                   download each mod's zip (all, or the files
                                                   named) and check its size, SHA-256, safe
                                                   names and its mod.toml's id
    python tools/build_catalog.py --entry ZIP MOD_TOML URL
                                                   print the mods/<id>.toml for a zip

Every mode checks the entries first: the fields Engstrom needs, written the
way it reads them (Engstrom's src/net/catalog.cpp).
"""

import hashlib
import io
import os
import re
import sys
import tomllib
import urllib.request
import zipfile

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
MODS = os.path.join(ROOT, "mods")
CATALOG = os.path.join(ROOT, "catalog.toml")
FORMAT = 1
NAME = "Engstrom Mods"
FIELDS = ("id", "name", "version", "engstrom", "author", "description", "folder", "url", "size", "sha256")
MAX_SIZE = 1 << 30  # Engstrom's own limit on a zip (core::ZipLimits)
ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
FOLDER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
VERSION = re.compile(r"^[0-9]+(\.[0-9]+){0,3}$")
DEVICES = {"con", "prn", "aux", "nul"} | {"com%d" % i for i in range(10)} | {"lpt%d" % i for i in range(10)}


def fail(msg):
    sys.exit("build_catalog: " + msg)


def toml_str(s):
    out = s.replace("\\", "\\\\").replace('"', '\\"')
    return '"' + "".join(c if c >= " " else "\\u%04x" % ord(c) for c in out) + '"'


def check_entry(path, e):
    """The problems of one mods/<id>.toml."""
    name = os.path.basename(path)
    problems = []
    for key in FIELDS:
        if key not in e:
            problems.append("no " + key)
    for key in e:
        if key not in FIELDS:
            problems.append("an unknown field: " + key)
    if problems:
        return ["%s: %s" % (name, p) for p in problems]
    for key in FIELDS:
        if key != "size" and not isinstance(e[key], str):
            problems.append(key + " is not text")
    if not isinstance(e["size"], int) or isinstance(e["size"], bool):
        problems.append("size is not a number")
    if problems:
        return ["%s: %s" % (name, p) for p in problems]
    if not ID.match(e["id"]):
        problems.append("id: lower-case letters, digits and '-' only")
    if name != e["id"] + ".toml":
        problems.append("the file is not named <id>.toml")
    if not FOLDER.match(e["folder"]) or e["folder"].rstrip(". ") != e["folder"] \
            or e["folder"].split(".")[0].lower() in DEVICES:
        problems.append("folder: letters, digits, '.', '_' and '-' only")
    if not VERSION.match(e["version"]):
        problems.append("version: numbers and dots (1.2.0)")
    if not VERSION.match(e["engstrom"]):
        problems.append("engstrom: an Engstrom version (0.2.1)")
    if not e["url"].startswith("https://"):
        problems.append("url: an https:// address")
    if "/latest/" in e["url"]:
        problems.append("url: a version's own address, not latest (its size and SHA-256 would change)")
    if not re.match(r"^[0-9a-f]{64}$", e["sha256"]):
        problems.append("sha256: 64 lower-case hex digits")
    if not 0 < e["size"] <= MAX_SIZE:
        problems.append("size: between 1 byte and 1 GiB")
    for key in ("name", "author", "description"):
        if not e[key].strip():
            problems.append(key + " is empty")
    return ["%s: %s" % (name, p) for p in problems]


def read_entries():
    entries, problems = [], []
    for name in sorted(os.listdir(MODS)):
        if not name.endswith(".toml"):
            continue
        path = os.path.join(MODS, name)
        try:
            with open(path, "rb") as f:
                e = tomllib.load(f)
        except tomllib.TOMLDecodeError as err:
            problems.append("%s: not TOML: %s" % (name, err))
            continue
        found = check_entry(path, e)
        problems += found
        if not found:
            entries.append((path, e))
    seen = {}
    for path, e in entries:
        for key in ("id", "folder"):
            other = seen.get((key, e[key].lower()))
            if other:
                problems.append("%s: %s %s is taken by %s" % (os.path.basename(path), key, e[key], other))
            seen[(key, e[key].lower())] = os.path.basename(path)
    if problems:
        fail("\n  " + "\n  ".join(problems))
    return entries


def catalog_text(entries):
    lines = [
        "# Engstrom Mods' catalog, read by Engstrom's GET MODS. Written by",
        "# tools/build_catalog.py from mods/*.toml: change those, not this.",
        "format = %d" % FORMAT,
        "name = " + toml_str(NAME),
    ]
    for _, e in sorted(entries, key=lambda pe: pe[1]["id"]):
        lines += ["", "[[mod]]"]
        for key in FIELDS:
            value = e[key]
            lines.append("%s = %s" % (key, value if key == "size" else toml_str(value)))
    return "\n".join(lines) + "\n"


def safe_name(n):
    parts = n.rstrip("/").split("/")
    if n.startswith("/") or "\\" in n or ":" in n:
        return False
    for p in parts:
        if p in ("", ".", "..") or p.rstrip(". ") != p or p.split(".")[0].lower() in DEVICES:
            return False
        if any(c in '*?"<>|' or ord(c) < 32 or ord(c) > 126 for c in p):
            return False
    return True


def verify(path, e):
    """Downloads the zip and checks it as Engstrom will."""
    req = urllib.request.Request(e["url"], headers={"User-Agent": "Engstrom-Mods-check"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read(MAX_SIZE + 1)
    problems = []
    if len(data) != e["size"]:
        problems.append("size %d, the entry says %d" % (len(data), e["size"]))
    digest = hashlib.sha256(data).hexdigest()
    if digest != e["sha256"]:
        problems.append("SHA-256 %s, the entry says %s" % (digest, e["sha256"]))
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        return problems + ["not a zip"]
    names = [i.filename for i in z.infolist()]
    bad = [n for n in names if not safe_name(n)]
    if bad:
        problems.append("names Engstrom refuses: " + ", ".join(bad[:5]))
    # Its mod.toml: at the top, or in its one folder.
    tops = {n.split("/")[0] for n in names}
    manifest = "mod.toml" if "mod.toml" in names else None
    if not manifest and len(tops) == 1:
        top = next(iter(tops))
        if top + "/mod.toml" in names:
            manifest = top + "/mod.toml"
    if not manifest:
        problems.append("no mod.toml at its top or in its one folder")
    else:
        mod = tomllib.loads(z.read(manifest).decode("utf-8"))
        if mod.get("id") != e["id"]:
            problems.append("its mod.toml's id is %r" % mod.get("id"))
        if mod.get("version") != e["version"]:
            problems.append("its mod.toml's version is %r, the entry says %r" % (mod.get("version"), e["version"]))
    return problems


def entry(zip_path, manifest, url):
    with open(zip_path, "rb") as f:
        data = f.read()
    with open(manifest, "rb") as f:
        mod = tomllib.load(f)
    e = {key: mod.get(key, "") for key in ("id", "name", "version", "engstrom", "author", "description")}
    e.update(folder=mod.get("id", ""), url=url, size=len(data), sha256=hashlib.sha256(data).hexdigest())
    width = max(len(k) for k in FIELDS)
    for key in FIELDS:
        value = e[key] if key == "size" else toml_str(str(e[key]))
        print("%s = %s" % (key.ljust(width), value))


def main(args):
    if args[:1] == ["--entry"]:
        if len(args) != 4:
            fail("--entry ZIP MOD_TOML URL")
        return entry(*args[1:])
    entries = read_entries()
    text = catalog_text(entries)
    if args[:1] == ["--check"]:
        with open(CATALOG, encoding="utf-8") as f:
            if f.read() != text:
                fail("catalog.toml is not up to date: run python tools/build_catalog.py")
        print("catalog.toml: %d mod(s), up to date" % len(entries))
        return
    if args[:1] == ["--verify"]:
        wanted = {os.path.abspath(a) for a in args[1:]}
        problems = []
        for path, e in entries:
            if wanted and os.path.abspath(path) not in wanted:
                continue
            try:
                found = verify(path, e)
            except Exception as err:  # the download itself
                found = ["cannot download %s: %s" % (e["url"], err)]
            print("%s: %s" % (e["id"], "ok" if not found else "; ".join(found)))
            problems += found
        if problems:
            sys.exit(1)
        return
    if args:
        fail("unknown arguments: " + " ".join(args))
    with open(CATALOG, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("catalog.toml: %d mod(s)" % len(entries))


if __name__ == "__main__":
    main(sys.argv[1:])
