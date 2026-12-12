"""Minimal YAML subset writer/reader for the A18 derivation outputs (standard library only).

Writer: block mappings and sequences; every string is a double-quoted JSON string (valid YAML); ints, floats, true,
false, null; empty containers as [] / {}.  Key order is preserved (callers pass ordered dicts), so the output is
deterministic.  Reader: parses exactly what the writer emits (and the same subset written by hand for final rows).
"""

import json
import re


def _scalar(v):
    if v is None:
        return "null"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return repr(round(v, 4))
    return json.dumps(str(v), ensure_ascii=False)


def _key(k):
    k = str(k)
    return k if re.match(r"^[A-Za-z_][\w.-]*$", k) else json.dumps(k, ensure_ascii=False)


def dump(obj, indent=0):
    pad = "  " * indent
    out = []
    if isinstance(obj, dict):
        if not obj:
            return pad + "{}\n"
        for k, v in obj.items():
            if isinstance(v, (dict, list)) and v:
                out.append("%s%s:\n%s" % (pad, _key(k), dump(v, indent + 1)))
            elif isinstance(v, dict):
                out.append("%s%s: {}\n" % (pad, _key(k)))
            elif isinstance(v, list):
                out.append("%s%s: []\n" % (pad, _key(k)))
            else:
                out.append("%s%s: %s\n" % (pad, _key(k), _scalar(v)))
        return "".join(out)
    if isinstance(obj, list):
        if not obj:
            return pad + "[]\n"
        for v in obj:
            if isinstance(v, (dict, list)) and v:
                body = dump(v, indent + 1)
                # put the first line after "- "
                first, _, rest = body.partition("\n")
                out.append("%s- %s\n%s" % (pad, first.strip(), rest))
            else:
                out.append("%s- %s\n" % (pad, _scalar(v) if not isinstance(v, (dict, list)) else
                                          ("{}" if isinstance(v, dict) else "[]")))
        return "".join(out)
    return pad + _scalar(obj) + "\n"


# ---------------------------------------------------------------------------------------------------------------------

def _parse_scalar(s):
    s = s.strip()
    if s == "" or s == "null" or s == "~":
        return None
    if s == "true":
        return True
    if s == "false":
        return False
    if s == "[]":
        return []
    if s == "{}":
        return {}
    if s.startswith('"'):
        return json.loads(s)
    if s.startswith("'") and s.endswith("'"):
        return s[1:-1].replace("''", "'")
    if re.match(r"^-?\d+$", s):
        return int(s)
    if re.match(r"^-?\d+\.\d*(e-?\d+)?$", s):
        return float(s)
    return s


_KEY_RE = re.compile(r'^("(?:[^"\\]|\\.)*"|[^:#"\s][^:#]*?)\s*:(?:\s+(.*))?$')


def load(text):
    lines = []
    for raw in text.split("\n"):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        ind = len(raw) - len(raw.lstrip(" "))
        lines.append((ind, raw.strip()))
    pos = [0]

    def parse_block(ind):
        if pos[0] >= len(lines):
            return None
        if lines[pos[0]][1].startswith("- ") or lines[pos[0]][1] == "-":
            return parse_list(lines[pos[0]][0])
        return parse_map(lines[pos[0]][0])

    def parse_map(ind, first=None):
        d = {}
        if first is not None:
            k, v = first
            _put(d, k, v, ind)
        while pos[0] < len(lines) and lines[pos[0]][0] == ind and not lines[pos[0]][1].startswith("- "):
            m = _KEY_RE.match(lines[pos[0]][1])
            if not m:
                raise ValueError("bad line: %r" % (lines[pos[0]][1],))
            pos[0] += 1
            _put(d, m.group(1), m.group(2), ind)
        return d

    def _put(d, k, v, ind):
        key = json.loads(k) if k.startswith('"') else k
        if v is None or v.strip() == "":
            if pos[0] < len(lines) and lines[pos[0]][0] > ind:
                d[key] = parse_block(lines[pos[0]][0])
            elif pos[0] < len(lines) and lines[pos[0]][0] == ind and lines[pos[0]][1].startswith("- "):
                d[key] = parse_list(ind)
            else:
                d[key] = None
        else:
            d[key] = _parse_scalar(v)

    def parse_list(ind):
        out = []
        while pos[0] < len(lines) and lines[pos[0]][0] == ind and lines[pos[0]][1].startswith("-"):
            item = lines[pos[0]][1][1:].strip()
            pos[0] += 1
            if item == "":
                out.append(parse_block(lines[pos[0]][0]) if pos[0] < len(lines) and lines[pos[0]][0] > ind
                           else None)
                continue
            m = _KEY_RE.match(item) if not item.startswith('"') or re.match(r'^"(?:[^"\\]|\\.)*"\s*:', item) else None
            if m:
                sub_ind = ind + 2
                # nested keys of this item are at indent ind+2
                d = {}
                key = json.loads(m.group(1)) if m.group(1).startswith('"') else m.group(1)
                v = m.group(2)
                if v is None or v.strip() == "":
                    if pos[0] < len(lines) and lines[pos[0]][0] > sub_ind:
                        d[key] = parse_block(lines[pos[0]][0])
                    else:
                        d[key] = None
                else:
                    d[key] = _parse_scalar(v)
                if pos[0] < len(lines) and lines[pos[0]][0] == sub_ind and not lines[pos[0]][1].startswith("- "):
                    d.update(parse_map(sub_ind))
                out.append(d)
            else:
                out.append(_parse_scalar(item))
        return out

    return parse_block(0)
