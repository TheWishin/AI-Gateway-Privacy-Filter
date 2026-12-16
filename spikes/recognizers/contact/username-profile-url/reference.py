#!/usr/bin/env python3
"""Reference checker for the USERNAME / PROFILE_URL recognizer draft.

Concept-phase spike: throwaway validation code, not product code.
Standard library only. URLs are inspected as text only; nothing is fetched,
resolved or looked up (Master v0.2 section 02, lifecycle step 2).

Usage:
    python3 reference.py [path/to/username-profile-url.jsonl]

Exit code 0 when every vector matches (type, start, end as half-open Unicode
code point offsets into the ORIGINAL text) and all self checks pass; 1 otherwise.

Pipeline (see docs/design/recognizers/contact/username-profile-url.md):
    original text
      -> analysis view: per-code-point NFKC, format characters (Cf) removed,
         every view character remembers its original index
      -> rule R1 profile URLs (configured host table + generic '/@name')
      -> rule R2 '@handle' mentions (code and system-name exclusions)
      -> rule R3 context keyword + value
      -> spans mapped back to the original, overlap resolution
"""

from __future__ import annotations

import bisect
import json
import re
import sys
import time
import unicodedata
from pathlib import Path
from typing import NamedTuple

# --- limits (all bounded look-ahead; total work is linear in input length) ---
MAX_INPUT = 65536          # Master v0.2 section 02: body limit 64 KiB
MAX_URL = 2048             # URL token length analysed
MAX_HOST = 253
MAX_SEGMENT = 100          # profile slug in a URL path
HANDLE_MIN, HANDLE_MAX = 2, 39
VALUE_MIN, VALUE_MAX = 2, 64
MAX_GAP = 3                # blanks between keyword, separator and value

CONF = {"url_host": 0.90, "url_generic_at": 0.75, "context": 0.85, "mention": 0.70}

# --- R1 configuration table (host, path pattern, name position) ---
# Pattern tokens: literal segment, "{name}", "{digits}". "@{name}" / "~{name}"
# mean the segment starts with that sign. Reserved = first-segment values that
# are product pages, not accounts (lower case). Platform formats: UNVERIFIED.
SYSTEM_RESERVED = {"login", "signup", "settings", "search", "help", "about",
                   "explore", "privacy", "terms", "share", "home"}
PROFILE_TABLE = [
    ("linkedin.com", ["in", "{name}"], set()),
    ("xing.com", ["profile", "{name}"], set()),
    ("github.com", ["{name}"], SYSTEM_RESERVED | {
        "features", "pricing", "join", "marketplace", "topics", "orgs",
        "organizations", "sponsors", "notifications", "issues", "pulls",
        "enterprise", "security", "site", "apps", "collections", "trending",
        "new", "codespaces", "readme", "team", "contact", "events"}),
    ("gitlab.com", ["{name}"], SYSTEM_RESERVED | {
        "users", "dashboard", "admin", "-", "projects", "groups"}),
    ("x.com", ["{name}"], SYSTEM_RESERVED | {
        "i", "notifications", "messages", "intent", "hashtag", "tos", "compose"}),
    ("twitter.com", ["{name}"], SYSTEM_RESERVED | {
        "i", "notifications", "messages", "intent", "hashtag", "tos", "compose"}),
    ("instagram.com", ["{name}"], SYSTEM_RESERVED | {
        "p", "reel", "reels", "accounts", "stories", "direct", "developer",
        "legal", "tv"}),
    ("facebook.com", ["{name}"], SYSTEM_RESERVED | {
        "pages", "groups", "events", "watch", "marketplace", "gaming",
        "sharer", "sharer.php", "policies", "profile.php", "photo.php",
        "story.php", "permalink.php", "plugins", "dialog", "hashtag", "people"}),
    ("tiktok.com", ["@{name}"], set()),
    ("youtube.com", ["@{name}"], set()),
    ("youtube.com", ["c", "{name}"], set()),
    ("youtube.com", ["user", "{name}"], set()),
    ("reddit.com", ["u", "{name}"], set()),
    ("reddit.com", ["user", "{name}"], set()),
    ("stackoverflow.com", ["users", "{digits}", "{name}"], set()),
    ("npmjs.com", ["~{name}"], set()),
    # fictitious hosts for tests and tenant configuration examples
    ("social.example", ["u", "{name}"], set()),
    ("profil.test", ["{name}"], SYSTEM_RESERVED | {"hilfe", "suche"}),
]
CONFIGURED_HOSTS = sorted({row[0] for row in PROFILE_TABLE}, key=len, reverse=True)
ALLOWED_SUBDOMAINS = {"www", "m", "mobile", "old"}  # plus any 2-letter label

# --- R2 exclusions ---
CODE_AND_GROUP_WORDS = {
    # decorators / annotations
    "property", "staticmethod", "classmethod", "dataclass", "abstractmethod",
    "cached_property", "override", "test", "autowired", "component",
    "injectable", "input", "output", "deprecated", "suppresswarnings",
    "before", "after", "beforeeach", "aftereach", "jit",
    # doc tags
    "param", "returns", "return", "throws", "type", "see", "since", "author",
    "example", "todo",
    # CSS / preprocessor at-rules
    "media", "import", "font-face", "keyframes", "supports", "charset", "page",
    "layer", "container", "apply", "tailwind", "extend", "mixin", "include",
    "use", "forward",
    # group mentions in chat tools
    "channel", "here", "everyone", "all", "team",
}
SYSTEM_NAMES = {
    "root", "admin", "administrator", "sysadmin", "system", "daemon", "nobody",
    "guest", "user", "test", "support", "info", "noreply", "no-reply",
    "postmaster", "webmaster", "service", "operator", "localhost", "null",
}
DECL_LINE = re.compile(
    r"\s*(def|class|async|function|public|private|protected|static|export|fun|@)")

# --- R3 context keywords (lower case; matched case-insensitively) ---
CONTEXT_KEYWORDS = [
    "benutzername", "benutzer-name", "nutzername", "benutzerkennung",
    "anmeldename", "benutzer", "nom d'utilisateur", "nom d’utilisateur",
    "identifiant", "utilisateur", "pseudo", "nome utente", "utente",
    "nickname", "username", "user name", "screen name", "user", "login",
    "handle",
]
CONTEXT_RE = re.compile(
    r"(?<![\w])(" + "|".join(re.escape(k) for k in
                             sorted(CONTEXT_KEYWORDS, key=len, reverse=True))
    + r")(?![\w])", re.IGNORECASE)
SEPARATOR_WORDS = ("lautet", "ist", "est", "is", "è")
QUOTES_OPEN = "\"'«‹“„‘`"
QUOTES_CLOSE = "\"'»›”“’`"

URL_STOP = set(" \t\r\n<>\"'`«»‹›")
URL_TRAIL = ".,;:!?"
RESERVED_MAIL_SUFFIXES = ("example.com", "example.org", "example.net",
                          ".example", ".test", ".invalid")
FICTION_MARKERS = ("demo", "test", "beispiel", "fiktiv")


class Span(NamedTuple):
    type: str
    start: int
    end: int
    confidence: float
    rule: str


# ---------------------------------------------------------------- view -----

def build_view(text: str) -> tuple[str, list[int]]:
    chars: list[str] = []
    origin: list[int] = []
    for i, ch in enumerate(text):
        if unicodedata.category(ch) == "Cf":
            continue  # zero-width and other format characters
        for c in unicodedata.normalize("NFKC", ch):
            chars.append(c)
            origin.append(i)
    return "".join(chars), origin


def to_original(origin: list[int], s: int, e: int) -> tuple[int, int]:
    return origin[s], origin[e - 1] + 1


def code_regions(view: str) -> list[tuple[int, int]]:
    """Markdown fenced blocks and inline code spans (single line)."""
    regions: list[tuple[int, int]] = []
    i, n = 0, len(view)
    while i < n:
        if view.startswith("```", i):
            j = view.find("```", i + 3)
            j = n if j < 0 else j + 3
            regions.append((i, j))
            i = j
        elif view[i] == "`":
            j = i + 1
            while j < n and view[j] not in "`\n":
                j += 1
            if j < n and view[j] == "`":
                regions.append((i, j + 1))
                i = j + 1
            else:
                i += 1
        else:
            i += 1
    return regions


def inside(regions: list[tuple[int, int]], pos: int) -> bool:
    k = bisect.bisect_right(regions, (pos, float("inf"))) - 1  # regions are sorted
    return k >= 0 and regions[k][0] <= pos < regions[k][1]


# ---------------------------------------------------------------- R1 -------

def valid_slug(seg: str) -> bool:
    if not 1 <= len(seg) <= MAX_SEGMENT:
        return False
    if not all(c.isalnum() or c in "._-%" for c in seg):
        return False
    return any(c.isalnum() for c in seg)


def host_matches(host: str) -> str | None:
    for base in CONFIGURED_HOSTS:
        if host == base:
            return base
        if host.endswith("." + base):
            sub = host[: -len(base) - 1]
            if sub in ALLOWED_SUBDOMAINS or re.fullmatch(r"[a-z]{2}", sub):
                return base
    return None


def match_path(base: str, segs: list[str]) -> bool:
    for host, pattern, reserved in PROFILE_TABLE:
        if host != base or len(segs) < len(pattern):
            continue
        ok = True
        for tok, seg in zip(pattern, segs):
            if tok == "{name}":
                ok = valid_slug(seg) and seg.lower() not in reserved
            elif tok == "{digits}":
                ok = seg.isdigit() and len(seg) <= 20
            elif tok in ("@{name}", "~{name}"):
                ok = seg[:1] == tok[0] and valid_slug(seg[1:])
            else:
                ok = seg.lower() == tok
            if not ok:
                break
        if ok:
            return True
    return False


def trim_url(view: str, s: int, e: int) -> int:
    while e > s:
        c = view[e - 1]
        if c in URL_TRAIL:
            e -= 1
        elif c in ")]}":
            opener = {")": "(", "]": "[", "}": "{"}[c]
            seg = view[s:e]
            if seg.count(opener) < seg.count(c):
                e -= 1
            else:
                break
        else:
            break
    return e


def scan_urls(view: str) -> list[tuple[int, int, str]]:
    out: list[tuple[int, int, str]] = []
    low = view.lower()
    n = len(view)
    i = 0
    while i < n:
        if view[i] in URL_STOP:
            i += 1
            continue
        j = i
        while j < n and view[j] not in URL_STOP:
            j += 1
        tok_low = low[i:j]
        k = tok_low.find("http://")
        k2 = tok_low.find("https://")
        if k < 0 or (0 <= k2 < k):
            k = k2
        if k >= 0:
            start = i + k
            has_scheme = True
        else:
            start = i
            while start < j and view[start] in "([{":
                start += 1
            has_scheme = False
        end = trim_url(view, start, j)
        if 0 < end - start <= MAX_URL:
            res = classify_url(low[start:end], has_scheme)
            if res:
                out.append((start, end, res))
        i = j
    return out


def classify_url(u: str, has_scheme: bool) -> str | None:
    rest = u.split("://", 1)[1] if has_scheme else u
    cut = len(rest)
    for ch in "/?#":
        p = rest.find(ch)
        if p >= 0:
            cut = min(cut, p)
    authority, path = rest[:cut], rest[cut:]
    if "@" in authority or not path.startswith("/"):
        return None  # userinfo belongs to the secrets package; no path = no profile
    host = authority.split(":", 1)[0].rstrip(".")
    if not host or len(host) > MAX_HOST:
        return None
    path = re.split(r"[?#]", path, maxsplit=1)[0]
    segs = [s for s in path.split("/") if s]
    base = host_matches(host)
    if base is not None:
        if not has_scheme and not re.fullmatch(r"[a-z0-9.-]+", host):
            return None
        if match_path(base, segs):
            return "url_host"
    if has_scheme and segs and segs[0].startswith("@") and valid_slug(segs[0][1:]) \
            and "." in host:
        return "url_generic_at"
    return None


# ---------------------------------------------------------------- R2 -------

HANDLE_CHARS = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-")
PRECEDE_OK = set(" \t\r\n([{«‹\"'“„‘,;:!?–—")


def is_decorator_line(view: str, at: int, end: int) -> bool:
    b = at
    while b > 0 and view[b - 1] in " \t":  # only indentation may precede
        b -= 1
    if b > 0 and view[b - 1] != "\n":
        return False
    line_end = view.find("\n", end)
    line_end = len(view) if line_end < 0 else line_end
    tail = view[end:line_end].strip()
    if tail and not tail.startswith("("):
        return False
    nxt = line_end + 1
    while nxt < len(view):
        e2 = view.find("\n", nxt)
        e2 = len(view) if e2 < 0 else e2
        line = view[nxt:e2]
        if line.strip():
            return DECL_LINE.match(line) is not None
        nxt = e2 + 1
    return False


def scan_mentions(view: str, regions: list[tuple[int, int]]) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    n = len(view)
    at = view.find("@")
    while at >= 0:
        span = mention_at(view, at, n, regions)
        if span:
            out.append(span)
        at = view.find("@", at + 1)
    return out


def mention_at(view: str, at: int, n: int, regions) -> tuple[int, int] | None:
    if at > 0 and view[at - 1] not in PRECEDE_OK:
        return None
    s = at + 1
    e = s
    while e < n and view[e] in HANDLE_CHARS and e - s <= HANDLE_MAX:
        e += 1
    while e > s and view[e - 1] in ".-":
        e -= 1
    name = view[s:e]
    if not HANDLE_MIN <= len(name) <= HANDLE_MAX or name[0] in ".-":
        return None
    if e < n and view[e] in HANDLE_CHARS and view[e] not in ".-":
        return None  # run longer than HANDLE_MAX: reject, never truncate
    if ".." in name or not any(c.isalpha() for c in name):
        return None
    nxt = view[e] if e < n else ""
    if nxt.isalnum():
        return None  # continues with an unsupported (non-ASCII) letter
    if nxt in ("/", "("):
        return None  # package scope '@scope/pkg', call or decorator with args
    if nxt == "@":  # fediverse address '@name@host.example'
        d = e + 1
        while d < n and (view[d].isascii() and (view[d].isalnum() or view[d] in ".-")) \
                and d - e <= MAX_HOST:
            d += 1
        while d > e + 1 and view[d - 1] in ".-":
            d -= 1
        domain = view[e + 1:d]
        labels = domain.split(".")
        if len(labels) < 2 or not all(labels) or not re.fullmatch(r"[a-zA-Z]{2,63}", labels[-1]):
            return None
        e = d
    low = name.lower()
    if low in CODE_AND_GROUP_WORDS or low in SYSTEM_NAMES:
        return None
    if inside(regions, at) or is_decorator_line(view, at, e):
        return None
    return s, e


# ---------------------------------------------------------------- R3 -------

def skip_blanks(view: str, i: int) -> int:
    j = i
    while j < len(view) and view[j] in " \t" and j - i < MAX_GAP:
        j += 1
    return j


def scan_context(view: str) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    for m in CONTEXT_RE.finditer(view):
        i = skip_blanks(view, m.end())
        if i < len(view) and view[i] in ":=":
            i = skip_blanks(view, i + 1)
        else:
            for w in SEPARATOR_WORDS:
                if view[i:i + len(w)].lower() == w and (i + len(w) == len(view)
                                                       or view[i + len(w)] in " \t"):
                    i = skip_blanks(view, i + len(w))
                    break
            else:
                continue
        if i < len(view) and view[i] in QUOTES_OPEN:
            i += 1
        if i < len(view) and view[i] == "@":
            i += 1
        s = i
        while i < len(view) and (view[i].isalnum() or view[i] in "._-") and i - s <= VALUE_MAX:
            i += 1
        while i > s and view[i - 1] in ".-":
            i -= 1
        value = view[s:i]
        if not VALUE_MIN <= len(value) <= VALUE_MAX or not value[0].isalnum():
            continue
        if i < len(view) and (view[i].isalnum() or view[i] in "_@"):
            continue  # too long, or an e-mail address (own package)
        if not any(c.isalpha() for c in value) or ".." in value:
            continue
        if value.lower() in SYSTEM_NAMES:
            continue
        out.append((s, i))
    return out


# ---------------------------------------------------------------- engine ---

def detect(text: str) -> list[Span]:
    if len(text) > MAX_INPUT:
        raise ValueError("input exceeds MAX_INPUT; caller must block (fail closed)")
    view, origin = build_view(text)
    regions = code_regions(view)
    cands: list[Span] = []
    urls = scan_urls(view)
    for s, e, rule in urls:
        cands.append(Span("PROFILE_URL", s, e, CONF[rule], rule))
    for s, e in scan_context(view):
        cands.append(Span("USERNAME", s, e, CONF["context"], "context"))
    for s, e in scan_mentions(view, regions):
        if not any(us <= s < ue for us, ue, _ in urls):
            cands.append(Span("USERNAME", s, e, CONF["mention"], "mention"))
    # overlap resolution: longest span first, then earliest start, then rule order
    cands.sort(key=lambda c: (-(c.end - c.start), c.start, c.rule))
    chosen: list[Span] = []
    starts: list[int] = []  # sorted, parallel to chosen; O(log k) overlap test
    for c in cands:
        k = bisect.bisect_left(starts, c.start)
        if k > 0 and chosen[k - 1].end > c.start:
            continue
        if k < len(chosen) and chosen[k].start < c.end:
            continue
        starts.insert(k, c.start)
        chosen.insert(k, c)
    result = []
    for c in sorted(chosen, key=lambda c: c.start):
        os_, oe = to_original(origin, c.start, c.end)
        result.append(Span(c.type, os_, oe, c.confidence, c.rule))
    return result


# ---------------------------------------------------------------- checks ---

REQUIRED = {"id", "expect", "tags", "note"}
MAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)")


def load(path: Path) -> list[dict]:
    rows = []
    for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise SystemExit(f"line {no}: invalid JSON: {exc}")
    return rows


def vector_text(row: dict) -> str:
    if ("text" in row) == ("text_parts" in row):
        raise ValueError("exactly one of text / text_parts required")
    return row["text"] if "text" in row else "".join(row["text_parts"])


def check_vector(row: dict, errors: list[str]) -> None:
    vid = row.get("id", "?")
    missing = REQUIRED - row.keys()
    if missing:
        errors.append(f"{vid}: missing fields {sorted(missing)}")
        return
    text = vector_text(row)
    if not isinstance(row["tags"], list) or not isinstance(row["note"], str):
        errors.append(f"{vid}: tags must be a list, note a string")
    for exp in row["expect"]:
        if not (isinstance(exp.get("start"), int) and isinstance(exp.get("end"), int)
                and 0 <= exp["start"] < exp["end"] <= len(text)):
            errors.append(f"{vid}: offsets out of range {exp}")
            return
        surface = unicodedata.normalize("NFKC", text[exp["start"]:exp["end"]]).lower()
        if not any(m in surface for m in FICTION_MARKERS):
            errors.append(f"{vid}: expected span is not recognisably fictitious")
    for m in MAIL_RE.finditer(text):
        if not m.group(1).lower().endswith(RESERVED_MAIL_SUFFIXES):
            errors.append(f"{vid}: non-reserved e-mail domain in text")
    got = sorted((s.type, s.start, s.end) for s in detect(text))
    want = sorted((e["type"], e["start"], e["end"]) for e in row["expect"])
    if got != want:
        errors.append(f"{vid}: expected {want}, got {got}")


def linearity_check() -> list[str]:
    """Adversarial 64 KiB inputs must finish quickly (no catastrophic backtracking)."""
    errors = []
    samples = {
        "at_run": "@" * MAX_INPUT,
        "at_name_run": ("@" + "a" * 50) * (MAX_INPUT // 51),
        "dots": "@a" + "." * (MAX_INPUT - 2),
        "url_run": ("https://github.com/" + "a" * 40 + " ") * (MAX_INPUT // 60),
        "keyword_run": ("Benutzername: " * (MAX_INPUT // 14)),
        "slash_run": "https://x.com" + "/" * (MAX_INPUT - 13),
        "backticks": "`" * MAX_INPUT,
        "code_mix": "`a` @demo_x " * (MAX_INPUT // 12),
        "one_line": "@demo_x " * (MAX_INPUT // 8),
        "decl_lines": "@demo_x\n" * (MAX_INPUT // 8),
    }
    for name, sample in samples.items():
        sample = sample[:MAX_INPUT]
        t0 = time.perf_counter()
        detect(sample)
        dt = time.perf_counter() - t0
        print(f"  linearity {name:12s} {len(sample):6d} cp  {dt * 1000:8.1f} ms")
        if dt > 2.0:
            errors.append(f"linearity: {name} took {dt:.2f} s")
    return errors


def main() -> int:
    default = (Path(__file__).resolve().parents[4] / "tests" / "fixtures" / "recognizers"
               / "contact" / "username-profile-url.jsonl")
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else default
    rows = load(path)
    errors: list[str] = []
    ids = [r.get("id") for r in rows]
    if len(ids) != len(set(ids)):
        errors.append("duplicate ids")
    for row in rows:
        try:
            check_vector(row, errors)
        except Exception as exc:  # report and continue; any error fails the run
            errors.append(f"{row.get('id', '?')}: {type(exc).__name__}: {exc}")
    pos = sum(1 for r in rows if r["expect"])
    print(f"vectors: {len(rows)} (with expected spans: {pos}, negative: {len(rows) - pos})")
    errors += linearity_check()
    for err in errors:
        print("FAIL", err)
    print("RESULT:", "OK" if not errors else f"{len(errors)} error(s)")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
