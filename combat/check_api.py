"""Static symbol audit of FocusAlert.pak against the extracted client Lua API.

Run: python work/combat/check_api.py [--verbose]
No third-party packages, archive extraction, Lua execution or client access.
"""
import argparse
from collections import defaultdict
from html import unescape
from pathlib import Path
import re
import zipfile

WORK = Path(__file__).resolve().parents[1]
PACKAGES = ("common", "userMods", "spellLib", "object", "avatar", "group", "raid", "unit")
METHOD_CLASSES = {
    "widget": ("Widget", "TextView", "Button", "ButtonSafe", "WidgetForm", "Form", "ScrollContainer", "EditLine", "EditBase", "RelatedWidgetsLua"),
    "sound": ("Sound2DLua", "RelatedSoundsLua", "ProlongedStateSoundLua"),
}
LEX = re.compile(
    r"--\[(?P<com>=*)\[.*?\](?P=com)\]|--[^\r\n]*"
    r"|\[(?P<str>=*)\[.*?\](?P=str)\]"
    r"""|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'""", re.S)
EVENT = re.compile(r"\bEVENT_[A-Z0-9_]+\b")
FUNCTION = re.compile(r"(?<![.\w])(" + "|".join(PACKAGES) + r")\s*\.\s*([A-Za-z_]\w*)")
METHOD = re.compile(r":\s*([A-Z][A-Za-z_0-9]*)\s*\(")
DECLARED = re.compile(r"\bfunction\s+[\w.]+:([A-Z]\w*)\s*\(")


def collect(pak):
    refs = defaultdict(list)
    lua_files = []
    with zipfile.ZipFile(pak) as archive:
        for name in archive.namelist():
            if not name.lower().endswith(".lua"):
                continue
            lua_files.append(name)
            raw = archive.read(name)
            try:
                src = raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                src = raw.decode("cp1251")
            def place(offset):
                return f"{Path(name).name}:{1 + src.count(chr(10), 0, offset)}"

            def blank(m):
                if not m[0].startswith("--"):
                    for ev in EVENT.finditer(m[0]):
                        refs["events", ev[0]].append(place(m.start() + ev.start()))
                return re.sub(r"[^\n]", " ", m[0])

            code = LEX.sub(blank, src)
            for m in EVENT.finditer(code):
                refs["events", m[0]].append(place(m.start()))
            for m in FUNCTION.finditer(code):
                refs["functions", m[1] + "." + m[2]].append(place(m.start()))
            local = set(DECLARED.findall(code))
            for m in METHOD.finditer(code):
                if m[1] not in local:
                    refs["methods", m[1]].append(place(m.start()))
    if not lua_files or not refs:
        raise ValueError("No Lua API references in package")
    return refs, lua_files


def flags(doc):
    body = re.split(r"\bSearch:|Связанные страницы:", doc, maxsplit=1)[0]
    return bool(re.search(r"\bDEPRECATED\b|\bустарел\w*\b|помечен\w* к удалению", body, re.I))


def load_docs(folder):
    catalog = defaultdict(list)
    if not folder.is_dir():
        raise FileNotFoundError(folder)
    for path in folder.glob("*.html"):
        stem = path.stem
        if not stem.startswith(("Function", "Event")):
            continue
        html = path.read_text(encoding="utf-8-sig")
        title = re.search(r"<h2\b[^>]*>(.*?)</h2>", html, re.I | re.S)
        if not title:
            continue
        heading = unescape(re.sub(r"<[^>]+>", "", title[1])).strip()
        def record(group, key):
            desc = unescape(re.sub(r"<[^>]+>", "", html[title.start():]))
            catalog[group, key].append((path.name, flags(desc)))

        if stem.startswith("Event"):
            for match in EVENT.finditer(heading):
                record("events", match[0])
            continue
        fn = FUNCTION.search(heading)
        if fn:
            record("functions", fn[1] + "." + fn[2])
            continue
        # Some userMods and widget pages omit the library in the signature.
        match = re.search(r"([A-Za-z_]\w*)\s*\(", heading)
        if not match:
            continue
        symbol = match[1]
        for package in PACKAGES:
            prefix = "Function" + package[0].upper() + package[1:]
            if stem == prefix + symbol:
                record("functions", package + "." + symbol)
        for group, classes in METHOD_CLASSES.items():
            if any(stem == "Function" + cls + symbol for cls in classes):
                record(group, symbol)
    if not catalog:
        raise ValueError("No documented API symbols")
    return catalog


def audit(pak, folder, verbose=False):
    refs, files = collect(pak)
    catalog = load_docs(folder)
    statuses, counts = defaultdict(int), defaultdict(int)
    for (group, key), loc in sorted(refs.items()):
        if group == "methods":
            group = "sound" if ("sound", key) in catalog else "widget"
        counts[group] += 1
        docs = catalog.get((group, key), ())
        state = "MISSING" if not docs else "DEPRECATED" if all(old for _, old in docs) else "OK"
        statuses[state] += 1
        if verbose or state != "OK":
            paths = ", ".join(page + (" [deprecated]" if old else "") for page, old in docs)
            print(f"{state:<10} {group:<10} {key} | {', '.join(loc)} | {paths or '-'}")
    print("Lua files:", len(files), "| unique symbols:", len(refs),
          "| references:", sum(map(len, refs.values())))
    print(" | ".join(f"{part}: {counts[part]}" for part in ("functions", "events", "widget", "sound")))
    print(" | ".join(f"{p}: " + str(sum(k.startswith(p + '.') for g, k in refs if g == 'functions'))
                     for p in PACKAGES))
    print(" | ".join(f"{state}: {statuses[state]}" for state in ("OK", "MISSING", "DEPRECATED")))
    return int(bool(statuses["MISSING"] or statuses["DEPRECATED"]))


if __name__ == "__main__":
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--verbose", "-v", action="store_true", help="List all locations and matching pages")
    arg.add_argument("--pak", type=Path, default=WORK / "FocusAlert.pak")
    arg.add_argument("--docs", type=Path, default=WORK / "docs" / "ModdingDocuments" / "LuaApi")
    a = arg.parse_args()
    raise SystemExit(audit(a.pak, a.docs, a.verbose))
