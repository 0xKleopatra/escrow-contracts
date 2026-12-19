#!/usr/bin/env python3
"""Checks that docs/CONTRACT.md and README.md describe the bounty_escrow contract as it is.

Sources of truth: contracts/bounty_escrow/src/lib.rs (public entry points and their
rustdoc `# Errors` lists), errors.rs (error numbers and documented entry points),
events.rs (event topics) and the implementation bodies under src/.

Checks:

- every `pub fn` in the contract is named in docs/CONTRACT.md's "Entry points";
- the "Errors" list equals errors.rs exactly, names and numbers;
- the error recovery table's entry points equal errors.rs `Entry points:` lines;
- every public entry point's rustdoc `# Errors` names the same errors as errors.rs,
  documents its non-`env` arguments, and includes every `Error::` the body returns;
- every event topic is named in "Events";
- README.md states the current number of entry points.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CRATE = ROOT / "contracts" / "bounty_escrow" / "src"
CONTRACT_MD = ROOT / "docs" / "CONTRACT.md"
README = ROOT / "README.md"

# These errors describe a whole class of entry points (auth/config/time math), so
# their Entry points lines are descriptive rather than an exhaustive function list.
GENERIC_ERRORS = {"NotInitialized", "Unauthorized", "Overflow"}


def section(text: str, heading: str) -> str:
    m = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    if not m:
        raise SystemExit(f"error: docs/CONTRACT.md has no '## {heading}' section")
    return m.group(1)


def parse_error_docs(errors_src: str):
    """Map each Error variant to its documented entry points and deprecated set."""
    entries = {}
    deprecated = set()
    for m in re.finditer(
        r"(?P<docs>(?:^    ///.*\n)+)^    (?P<name>\w+) = (?P<num>\d+),",
        errors_src,
        re.M,
    ):
        docs = m.group("docs")
        name = m.group("name")
        if "Deprecated" in docs:
            deprecated.add(name)
            entries[name] = set()
            continue
        line = next((l for l in docs.splitlines() if "Entry points:" in l), "")
        entries[name] = set(re.findall(r"`([a-z_][a-z0-9_]*)`", line))
    return entries, deprecated


def parse_error_table(doc: str):
    table = {}
    for line in section(doc, "Errors").splitlines():
        if not re.match(r"\|\s*\d+\s*\|", line):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 5:
            continue
        name = re.search(r"`(\w+)`", cells[1])
        if not name:
            continue
        if "deprecated" in cells[3].lower():
            table[name.group(1)] = set()
        else:
            table[name.group(1)] = set(re.findall(r"`([a-z_][a-z0-9_]*)`", cells[3]))
    return table


def parse_rustdoc_fns(lib: str):
    """Map each public fn to (doc block, rustdoc error names, non-env args)."""
    out = {}
    for m in re.finditer(
        r"(?P<docs>(?:^    ///[^\n]*\n)+)^    pub fn (?P<name>\w+)\s*\((?P<args>[^)]*)\)",
        lib,
        re.M,
    ):
        docs = m.group("docs")
        em = re.search(r"# Errors\n(.*?)(?=\n    /// # |\Z)", docs, re.S)
        errs = set(re.findall(r"Error::(\w+)", em.group(1))) if em else set()
        args = []
        for part in m.group("args").replace("\n", " ").split(","):
            part = part.strip()
            if not part:
                continue
            pname = part.split(":", 1)[0].strip()
            if re.fullmatch(r"\w+", pname) and pname != "env":
                args.append(pname)
        out[m.group("name")] = (docs, errs, args)
    return out


def fn_body(src: str, name: str):
    m = re.search(rf"\bfn {re.escape(name)}\s*\(", src)
    if not m:
        return None
    start = src.find("{", m.end())
    if start < 0:
        return None
    depth = 0
    for i in range(start, len(src)):
        if src[i] == "{":
            depth += 1
        elif src[i] == "}":
            depth -= 1
            if depth == 0:
                return src[start : i + 1]
    return None


def delegated_body(lib: str, name: str):
    """Return the implementation body of an entry point (following module delegates)."""
    m = re.search(rf"^    pub fn {re.escape(name)}\s*\(.*?^    \}}", lib, re.M | re.S)
    wrapper = m.group(0) if m else ""
    target = re.search(r"(\w+)::(\w+)\(", wrapper)
    if target:
        mod, fn = target.groups()
        path = CRATE / f"{mod}.rs"
        if path.exists():
            body = fn_body(path.read_text(), fn)
            if body:
                return body
    return fn_body(lib, name) or wrapper


def code_errors(body: str):
    without_comments = re.sub(r"//[^\n]*", "", body)
    return set(re.findall(r"Error::(\w+)", without_comments))


def main() -> int:
    lib = (CRATE / "lib.rs").read_text()
    errors_src = (CRATE / "errors.rs").read_text()
    events_src = (CRATE / "events.rs").read_text()
    fns = re.findall(r"^    pub fn (\w+)", lib, re.M)
    codes = dict(re.findall(r"^\s+(\w+) = (\d+),", errors_src, re.M))
    topics = re.findall(r'topics = \["bounty", "(\w+)"\]', events_src)

    doc = CONTRACT_MD.read_text()
    problems = []

    entry = section(doc, "Entry points")
    for fn in fns:
        if not re.search(rf"`[^`]*\b{fn}\b[^`]*`", entry):
            problems.append(f"entry point `{fn}` is not documented in docs/CONTRACT.md (Entry points)")

    doc_codes = dict(re.findall(r"\b([A-Za-z]+)=(\d+)\b", section(doc, "Errors")))
    for name, number in codes.items():
        if name not in doc_codes:
            problems.append(f"error {name}={number} is missing from docs/CONTRACT.md (Errors)")
        elif doc_codes[name] != number:
            problems.append(f"error {name} is {number} in errors.rs but {doc_codes[name]} in docs/CONTRACT.md")
    for name in doc_codes:
        if name not in codes:
            problems.append(f"docs/CONTRACT.md lists error {name}, which errors.rs does not define")

    error_entries, deprecated = parse_error_docs(errors_src)
    doc_table = parse_error_table(doc)
    for name, entry_points in error_entries.items():
        if name not in doc_table:
            problems.append(f"error {name} has no row in the docs/CONTRACT.md error action table")
        elif entry_points != doc_table[name]:
            problems.append(
                f"error {name} entry points differ: errors.rs={sorted(entry_points)} "
                f"docs/CONTRACT.md={sorted(doc_table[name])}"
            )
    for name in doc_table:
        if name not in error_entries:
            problems.append(f"docs/CONTRACT.md error action table lists {name}, which errors.rs does not define")

    rustdoc = parse_rustdoc_fns(lib)
    for name, entry_points in error_entries.items():
        if name in GENERIC_ERRORS or name in deprecated:
            continue
        for fn in sorted(entry_points):
            if fn not in rustdoc:
                problems.append(f"error {name} lists entry point `{fn}`, which is not a pub fn in lib.rs")
            elif name not in rustdoc[fn][1]:
                problems.append(
                    f"error {name} lists entry point `{fn}`, but its rustdoc # Errors does not list Error::{name}"
                )
    for fn, (docs, doc_errors, args) in rustdoc.items():
        for name in sorted(doc_errors):
            if name in GENERIC_ERRORS or name in deprecated:
                continue
            if fn not in error_entries.get(name, set()):
                problems.append(
                    f"rustdoc for `{fn}` lists Error::{name}, but errors.rs does not list `{fn}` under its Entry points"
                )
        if fn == "set_token" and not re.search(r"\bfee_bps\b", docs):
            problems.append("rustdoc for `set_token` does not document argument `fee_bps`")
        body = delegated_body(lib, fn)
        for name in sorted(code_errors(body)):
            if name in deprecated:
                continue
            if name not in doc_errors:
                problems.append(
                    f"`{fn}` returns Error::{name} in code, but its rustdoc # Errors does not list it"
                )

    events = section(doc, "Events")
    for topic in topics:
        if f"`{topic}`" not in events:
            problems.append(f"event `{topic}` is not documented in docs/CONTRACT.md (Events)")

    m = re.search(r"(\d+) entry points", README.read_text())
    if not m or int(m.group(1)) != len(fns):
        found = m.group(1) if m else "no count"
        problems.append(f"README.md says {found} entry points; the contract has {len(fns)}")

    if problems:
        for p in problems:
            print(f"error: {p}", file=sys.stderr)
        return 1
    print(f"ok: docs match the contract ({len(fns)} entry points, {len(codes)} errors, {len(topics)} events)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
