#!/usr/bin/env python3
# Adapted from ref-verify (https://github.com/Moonweave-Research/ref-verify), MIT License, Copyright (c) 2026 moonweave; the MIT notice is reproduced below.
#
# MIT License
#
# Copyright (c) 2026 moonweave
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
#
# What was taken from ref-verify: the protocol (identifier first, Crossref as the
# metadata source, retraction notices read from the `updated-by` list, a seven-day
# response cache with a shorter life for 404s, one retry on 429 honouring
# Retry-After), the Crossref record handling (JATS markup stripped from titles,
# subtitle and original-title as alternative titles, several publication years,
# editors standing in for authors, the "RETRACTED:" title prefix ignored, the
# retraction/withdrawal/removal update types) and the rule that a differing number
# in a title is a different work. Everything else is rewritten.
#
# NOTES (assumptions made while building this; the skill's SKILL.md sections 4 to 6
# are the contract, these are the gaps the contract leaves open)
#  1. Stands for a reference whose confirmed record has a DOI but whose citation
#     carried none: the contract says "no identifier -> not checked (no
#     identifier)", and that is the default. `--stands-from-record` checks the
#     matched record's DOI instead; the JSON always carries `record.doi`.
#  2. A citation with an identifier that is not a DOI (ISBN, arXiv, PMID) and no
#     DOI gets `not checked (no DOI)`; a PMID-only citation is read against
#     PubMed's publication types and says "PubMed", not "Crossref and OpenAlex".
#  3. An ISBN that fails its check digit is reported `identifier does not
#     resolve`. An ISBN that Open Library does not hold is NOT reported that way
#     (the catalogue is incomplete); the search chain runs instead.
#  4. When a DOI does not resolve, or points elsewhere, the search chain still
#     runs once, and a record that fully matches the citation is added to the
#     Exists cell as a hint ("a record matching the cited title and first author
#     exists"). The verdict itself stays `identifier does not resolve` or
#     `identifier points elsewhere`.
#  5. When the identifier route succeeds on the title but the first author or the
#     year disagree, the verdict is `confirmed, with differences` and the
#     disagreement is listed. In the search route the same disagreement means no
#     confirmation (section 5: author, year and title must all hold).
#  6. Surname particles removed: van, de, von, der, du, la, le (the contract) plus
#     den, ter, ten, di, da, del. A surname matches when its tokens are contained
#     in the record's name (or the reverse), or, for 5+ letters, when the joined
#     surnames reach a similarity of 0.85 (Muller / Mueller, Johnson / Jonson).
#     Wider transliteration gaps (Tchaikovsky / Chaikovskii scores 0.82) do not
#     match: the table then shows the first-author difference for a human to judge.
#  7. A leading article is a/an/the (English only).
#  8. Container comparison: equal after normalising, or one contained in the other
#     (so "Applied Linguistics" matches "Applied Linguistics (Oxford)"), else a
#     difference is shown. For books the container is the publisher. When the
#     record carries no container nothing is said.
#  9. Year: any of the record's years within one of the cited year passes (Open
#     Library supplies every edition year, so a later reprint is not an error).
#     An exact year absent but a year within one is shown as a difference.
# 10. `pages` is an optional input field (not in the contract); when present it is
#     compared with the record's first page.
# 11. Extra response fields are requested beyond the contract's `select` list
#     (subtitle, editor, publisher, page, short-container-title for Crossref; key,
#     publish_year for Open Library; select/limit for OpenAlex) so the comparison
#     has what it needs.
# 12. For a book, a candidate whose type is not a book type (Crossref: book,
#     monograph, edited-book, reference-book, book-set, book-series; OpenAlex:
#     book), or whose title reads as a review, is marked `not the book` and never
#     confirms. A candidate without a type is allowed.
# 13. thesis/report/web with a URL: the page's <title> is compared with the cited
#     title (the whole title, or any piece split at | - : separators, or the cited
#     title contained in the page title). Match -> `confirmed, with differences`
#     (author and year are not compared, and the cell says so). Mismatch or an
#     unreadable page -> `cannot check`, both titles shown. HTTP 404/410 ->
#     `identifier does not resolve`.
# 14. PubMed search (a biomedical article without an identifier) is not part of
#     the contract's chain and is not implemented; PubMed is used for PMIDs only.
# 15. Failure outcomes: HTTP 401/403/406/451/other 4xx and a refused connection
#     are `host refused`; 429 after one retry is `rate-limited`; timeouts, DNS,
#     TLS, 5xx and unreadable bodies are `network error`. None is `not found`.
#     After three consecutive network errors from one host the host is skipped
#     for the rest of the run (reported as network error).
# 16. A 404 is cached for one day, everything else that succeeded for seven days.
#     Errors are never cached. The probe is never read from or written to the cache.
# 17. In `--format json` the `Reach:` line goes to stderr so stdout stays a pure
#     JSON list.
# 18. No pacing is applied beyond a minimum gap per host (Crossref 0.3 s, Semantic
#     Scholar 1.1 s, arXiv 3 s, others 0.15 to 0.4 s).
# 19. Texts section (after the table and the Could-not-check lines): for each
#     confirmed or confirmed-with-differences reference except web pages, the
#     abstract rebuilt verbatim from OpenAlex's abstract_inverted_index (words
#     sorted by position, joined by single spaces), else Crossref's `abstract`
#     with JATS tags stripped, with its source named and open_access.oa_url when
#     present; else "no abstract in Crossref or OpenAlex". It needs a DOI (cited,
#     matched, or the book DOI of note 20); without one the line says so. The
#     source text is deliberately NOT passed through the forbidden-word scrub,
#     because the point is the source's own words. Every other line still is.
#     OpenAlex is asked once per DOI (one address serves Stands and Texts; answers
#     are also remembered within a run).
# 20. Books: after a book is confirmed (Open Library or any source), if the citation
#     has no DOI, the matched record's DOI is used when that record is already a
#     book or monograph, else one Crossref bibliographic search (title, first
#     author) is run and a record of type book, monograph, edited-book or
#     reference-book that passes the title rule and the first-author rule (year
#     ignored: reprints) supplies the DOI. The Stands cell then names that DOI and
#     how it was found. If none passes, Stands stays `not checked (no identifier)`.

"""Check the references of an AI-assisted academic text against open scholarly records.

Usage:
    python check.py refs.json [--email you@example.org] [--format md|json]
    python check.py --text refs.txt           (best-effort parser, one reference per line)

`refs.json` is a list of objects with the fields: id, authors (surnames, first
author first), year, title, subtitle, container, kind (article | book | chapter |
thesis | report | web | preprint), doi, isbn, pmid, arxiv, url. Missing fields may
be null or absent.

For each reference the script looks the work up (identifier first, then by kind),
compares the record with the citation by the rule in section 5 of the skill, and
prints the Exists and Stands cells of the report table, with the URLs used as
evidence. It never decides what a result means; the model and the human do that.
Standard library only; Python 3.10 or newer.
"""

from __future__ import annotations

import argparse
import datetime as dt
import difflib
import html
import http.client
import json
import os
import re
import socket
import sys
import tempfile
import time
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, quote_plus, urlsplit
from urllib.request import Request, urlopen

VERSION = "1.0"
PROBE_DOI = "10.1016/S0140-6736(97)11096-0"
CACHE_TTL = 7 * 86400.0
NOT_FOUND_TTL = 86400.0
TITLE_THRESHOLD = 0.9
PARTICLES = {"van", "de", "von", "der", "du", "la", "le", "den", "ter", "ten", "di", "da", "del"}
ARTICLES = {"the", "a", "an"}
FORBIDDEN = re.compile(r"\b(fabricated|hallucinated|invented)\b|\bnot retracted\b", re.IGNORECASE)

# --------------------------------------------------------------------------------------
# Normalising and comparing
# --------------------------------------------------------------------------------------

_SPECIAL = str.maketrans({"ø": "o", "Ø": "O", "ß": "ss", "æ": "ae", "Æ": "AE",
                          "œ": "oe", "Œ": "OE", "đ": "d", "Đ": "D", "ł": "l",
                          "Ł": "L", "ı": "i"})


def strip_diacritics(text: str) -> str:
    text = text.translate(_SPECIAL)
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def norm(text: str | None) -> str:
    """Lower case, diacritics and punctuation removed, '&' read as 'and', spaces
    collapsed, a leading article dropped."""
    if not text:
        return ""
    s = strip_diacritics(html.unescape(str(text))).lower()
    s = s.replace("&", " and ")
    s = re.sub(r"[’'`´]", "", s)
    s = re.sub(r"[^\w\s]|_", " ", s)
    toks = s.split()
    if len(toks) > 1 and toks[0] in ARTICLES:
        toks = toks[1:]
    return " ".join(toks)


def surname_tokens(name: str | None) -> list[str]:
    """Normalised surname tokens without particles (all kept if only particles)."""
    toks = norm(name).split()
    kept = [t for t in toks if t not in PARTICLES]
    return kept or toks


def ratio(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def surname_match(cited: str, record_name: str) -> bool:
    """Is the cited surname present in the record's author name (surname or full name)?"""
    c = surname_tokens(cited)
    r_all = norm(record_name).split()
    r_sur = surname_tokens(record_name)
    if not c or not r_all:
        return False
    if set(c) <= set(r_all) or (set(r_sur) <= set(c)):
        return True
    cj, rj = "".join(c), (r_sur[-1] if r_sur else "")
    for cand in {rj, "".join(r_sur)}:
        if cand and len(cj) >= 5 and len(cand) >= 5 and ratio(cj, cand) >= 0.85:
            return True
    return False


def display_surname(name: str) -> str:
    name = name.strip()
    if "," in name:
        return name.split(",")[0].strip()
    parts = name.split()
    return parts[-1] if parts else name


_SPLIT = re.compile(r"(?::(?:\s|$)|\s[:\-–—]\s)")


def split_title(text: str) -> tuple[str, str | None]:
    """Normalised (main title, subtitle or None), split at the first ':' or spaced dash."""
    m = _SPLIT.search(text or "")
    if not m or not norm(text[: m.start()]):
        return norm(text), None
    sub = norm(text[m.end():])
    return norm(text[: m.start()]), (sub or None)


def numbers_in(normed: str) -> list[str]:
    return re.findall(r"\d+", normed)


def title_compare(cited_full: str, variants: list[str]) -> tuple[bool, float, str]:
    """Section 5 title rule. ratio >= 0.9, or equal main titles where one side has no
    subtitle. A differing number (volume, part) is a different work."""
    best: tuple[bool, float, str] = (False, 0.0, "")
    cn = norm(cited_full)
    c_main, c_sub = split_title(cited_full)
    for v in variants:
        if not v:
            continue
        vn = norm(v)
        score = ratio(cn, vn)
        v_main, v_sub = split_title(v)
        same_numbers = numbers_in(cn) == numbers_in(vn)
        ok, how = False, ""
        if score >= TITLE_THRESHOLD and same_numbers:
            ok, how = True, "similarity"
        elif c_main and c_main == v_main and (c_sub is None or v_sub is None) and same_numbers:
            ok, how, score = True, "main title equal", max(score, 0.9)
        if (ok, score) > (best[0], best[1]):
            best = (ok, score, how)
    return best


def year_check(cited: int | None, rec_years: list[int]) -> tuple[bool, str | None]:
    if cited is None or not rec_years:
        return True, None
    if cited in rec_years:
        return True, None
    near = min(rec_years, key=lambda y: (abs(y - cited), y))
    shown = f"record {near}" if len(rec_years) == 1 else f"record lists {min(rec_years)} to {max(rec_years)}, nearest {near}"
    if abs(near - cited) <= 1:
        return True, f"year: cited {cited}; {shown}"
    return False, f"year: cited {cited}; {shown}"


def container_diff(cited: str | None, rec_containers: list[str], label: str = "container") -> str | None:
    if not cited or not rec_containers:
        return None
    c = norm(cited)
    for r in rec_containers:
        n = norm(r)
        if n and c and (n == c or (len(min(n, c, key=len)) >= 4 and (c in n or n in c))):
            return None
    return f"{label}: cited {cited}; record {rec_containers[0]}"


# --------------------------------------------------------------------------------------
# Data classes
# --------------------------------------------------------------------------------------

@dataclass
class Ref:
    id: str
    authors: list[str] = field(default_factory=list)
    year: int | None = None
    title: str | None = None
    subtitle: str | None = None
    container: str | None = None
    kind: str = "article"
    doi: str | None = None
    isbn: str | None = None
    pmid: str | None = None
    arxiv: str | None = None
    url: str | None = None
    pages: str | None = None
    parsed_by: str = "model"

    @staticmethod
    def from_dict(d: dict, index: int) -> "Ref":
        def s(key: str) -> str | None:
            v = d.get(key)
            if v is None:
                return None
            v = str(v).strip()
            return v or None
        authors = d.get("authors") or []
        if isinstance(authors, str):
            authors = [a.strip() for a in re.split(r"[;&]|\band\b", authors) if a.strip()]
        year = d.get("year")
        try:
            year = int(year) if year not in (None, "") else None
        except (TypeError, ValueError):
            m = re.search(r"\d{4}", str(year))
            year = int(m.group(0)) if m else None
        kind = (s("kind") or "article").lower()
        return Ref(id=str(d.get("id") if d.get("id") not in (None, "") else index), authors=[str(a) for a in authors],
                   year=year, title=s("title"), subtitle=s("subtitle"), container=s("container"), kind=kind,
                   doi=clean_doi(s("doi")), isbn=s("isbn"), pmid=s("pmid"), arxiv=clean_arxiv(s("arxiv")),
                   url=s("url"), pages=s("pages"), parsed_by=s("parsed_by") or "model")

    def full_title(self) -> str:
        return f"{self.title}: {self.subtitle}" if self.title and self.subtitle else (self.title or "")

    def has_identifier(self) -> bool:
        return bool(self.doi or self.isbn or self.pmid or self.arxiv)

    def cited(self) -> str:
        names = [display_surname(a) for a in self.authors]
        if len(names) > 3:
            who = f"{names[0]} et al."
        elif len(names) > 1:
            who = ", ".join(names[:-1]) + " & " + names[-1]
        else:
            who = names[0] if names else "[no author]"
        year = f" ({self.year})" if self.year else ""
        title = f' "{self.full_title()}"' if self.title else ""
        cont = f", {self.container}" if self.container else ""
        ident = ""
        for label, v in (("DOI", self.doi), ("ISBN", self.isbn), ("PMID", self.pmid), ("arXiv", self.arxiv)):
            if v:
                ident += f" {label} {v}"
        tail = " [parsed by script: re-check the fields]" if self.parsed_by == "script" else ""
        return f"{who}{year}.{title}{cont}.{ident}{tail}".replace("..", ".")


@dataclass
class Record:
    source: str
    title: str
    subtitle: str | None = None
    authors: list[str] = field(default_factory=list)
    years: list[int] = field(default_factory=list)
    containers: list[str] = field(default_factory=list)
    publishers: list[str] = field(default_factory=list)
    type: str | None = None
    doi: str | None = None
    link: str | None = None
    pages: str | None = None
    alt_titles: list[str] = field(default_factory=list)
    extra: dict = field(default_factory=dict)

    def variants(self) -> list[str]:
        out = [self.title]
        if self.subtitle:
            out.append(f"{self.title}: {self.subtitle}")
        out.extend(self.alt_titles)
        return out

    def short(self) -> dict:
        return {"source": self.source, "title": self.full(), "authors": self.authors, "years": self.years,
                "containers": self.containers, "publishers": self.publishers, "type": self.type,
                "doi": self.doi, "link": self.link}

    def full(self) -> str:
        return f"{self.title}: {self.subtitle}" if self.subtitle else self.title

    def describe(self) -> str:
        who = ", ".join(display_surname(a) for a in self.authors[:4]) + (" et al." if len(self.authors) > 4 else "")
        yr = f", {self.years[0]}" if self.years else ""
        return f'"{self.full()}" ({who or "no authors listed"}{yr})'


@dataclass
class Eval:
    title_ok: bool = False
    score: float = 0.0
    how: str = ""
    author_ok: bool = True
    year_ok: bool = True
    differences: list[str] = field(default_factory=list)
    flag: str | None = None

    def confirms(self) -> bool:
        return self.title_ok and self.author_ok and self.year_ok and not self.flag


_REVIEW = re.compile(r"^\s*(book\s+)?reviews?\b(\s+of\b|\s*:)|^\s*reviewed\s*:", re.IGNORECASE)
BOOK_TYPES = {"book", "monograph", "edited-book", "reference-book", "book-set", "book-series", "edited_book"}


def evaluate(ref: Ref, rec: Record) -> Eval:
    ev = Eval()
    ev.title_ok, ev.score, ev.how = title_compare(ref.full_title(), rec.variants())
    if ref.title and ev.title_ok and norm(ref.full_title()) != norm(rec.full()):
        ev.differences.append(f'title: record reads "{rec.full()}"')
    # first author, then co-authors
    if ref.authors and rec.authors:
        ev.author_ok = any(surname_match(ref.authors[0], r) for r in rec.authors)
        if not ev.author_ok:
            ev.differences.append(f"first author: cited {ref.authors[0]}; record lists "
                                  + ", ".join(display_surname(a) for a in rec.authors[:4]))
        else:
            missing = [a for a in ref.authors[1:] if not any(surname_match(a, r) for r in rec.authors)]
            if missing:
                listed = ", ".join(display_surname(a) for a in rec.authors[:6])
                ev.differences.append(f"authors: record lists only {listed}; citation adds {', '.join(missing)}")
    elif ref.authors and not rec.authors:
        ev.differences.append("authors: the record lists none")
    ev.year_ok, ydiff = year_check(ref.year, rec.years)
    if ydiff:
        ev.differences.append(ydiff)
    cd = container_diff(ref.container, rec.publishers if ref.kind == "book" else rec.containers,
                        "publisher" if ref.kind == "book" else "container")
    if cd and not (ref.kind == "book" and not rec.publishers):
        ev.differences.append(cd)
    if ref.pages and rec.pages:
        first = re.split(r"\s*[-–—]\s*", ref.pages.strip())[0]
        if first and first != re.split(r"\s*[-–—]\s*", rec.pages.strip())[0]:
            ev.differences.append(f"pages: cited {ref.pages}; record {rec.pages}")
    if ref.kind == "book":
        if rec.type and rec.type.lower() not in BOOK_TYPES:
            ev.flag = f"not the book ({rec.source} type: {rec.type})"
        elif _REVIEW.search(rec.title or ""):
            ev.flag = f"not the book ({rec.source} record reads as a review)"
    return ev


# --------------------------------------------------------------------------------------
# HTTP layer: cache, retry, outcomes
# --------------------------------------------------------------------------------------

OK, NOTFOUND, RATE, REFUSED, NETERR = "ok", "notfound", "rate-limited", "host refused", "network error"
FAILURES = (RATE, REFUSED, NETERR)
FAILURE_KEY = {RATE: "rate_limited", REFUSED: "host_refused", NETERR: "network_error"}


@dataclass
class Raw:
    status: int | None
    body: str = ""
    retry_after: float | None = None
    error: str | None = None   # NETERR or REFUSED when no HTTP status
    detail: str = ""


@dataclass
class Resp:
    kind: str
    status: int | None
    body: str
    url: str
    detail: str = ""
    cached: bool = False

    def json(self):
        try:
            return json.loads(self.body)
        except (ValueError, TypeError):
            return None


class Cache:
    """URL -> response, one JSON file, 7 days (404s one day). Errors are never stored."""

    def __init__(self, path: Path | None, clock=time.time):
        self.path, self.clock, self.data, self.dirty = path, clock, {}, False
        if path:
            try:
                loaded = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self.data = loaded
            except (OSError, ValueError):
                self.data = {}

    def get(self, url: str) -> Resp | None:
        e = self.data.get(url)
        if not isinstance(e, dict):
            return None
        ttl = NOT_FOUND_TTL if e.get("kind") == NOTFOUND else CACHE_TTL
        try:
            if self.clock() - float(e["t"]) >= ttl:
                return None
            return Resp(e["kind"], e.get("status"), e.get("body", ""), url, cached=True)
        except (KeyError, TypeError, ValueError):
            return None

    def put(self, resp: Resp) -> None:
        if resp.kind in (OK, NOTFOUND) and len(resp.body) <= 600_000:
            self.data[resp.url] = {"t": self.clock(), "kind": resp.kind, "status": resp.status, "body": resp.body}
            self.dirty = True

    def save(self) -> None:
        if not (self.path and self.dirty):
            return
        now = self.clock()
        live = {u: e for u, e in self.data.items()
                if isinstance(e, dict) and now - float(e.get("t", 0)) < CACHE_TTL}
        try:
            fd, tmp = tempfile.mkstemp(dir=str(self.path.parent), suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(live, fh)
            os.replace(tmp, self.path)
        except OSError:
            pass


MIN_GAP = {"api.crossref.org": 0.3, "api.semanticscholar.org": 1.1, "export.arxiv.org": 3.0,
           "eutils.ncbi.nlm.nih.gov": 0.4, "openlibrary.org": 0.2, "api.openalex.org": 0.15,
           "api.datacite.org": 0.15}


class Fetcher:
    def __init__(self, email: str | None = None, cache: Cache | None = None, timeout: float = 20.0,
                 sleep=time.sleep, pace: bool = True):
        self.email, self.cache, self.timeout, self.sleep, self.pace = email, cache, timeout, sleep, pace
        self.reach: dict[str, dict] = {}
        self._last: dict[str, float] = {}
        self._dead: dict[str, int] = {}
        self.memo: dict[str, Resp] = {}   # answers already obtained in this run (no second request)

    @property
    def user_agent(self) -> str:
        return "hallucination-check/1.0" + (f" (mailto:{self.email})" if self.email else "")

    def _note(self, host: str, kind: str, cached: bool) -> None:
        r = self.reach.setdefault(host, {"live": 0, "cached": 0, "fail": {}})
        if kind in (OK, NOTFOUND):
            r["cached" if cached else "live"] += 1
        else:
            r["fail"][kind] = r["fail"].get(kind, 0) + 1

    def _request(self, url: str, accept: str, max_bytes: int) -> Raw:
        req = Request(url, headers={"User-Agent": self.user_agent, "Accept": accept})
        try:
            with urlopen(req, timeout=self.timeout) as r:
                charset = r.headers.get_content_charset() or "utf-8"
                return Raw(r.status, r.read(max_bytes).decode(charset, "replace"))
        except HTTPError as e:
            try:
                body = e.read(max_bytes).decode("utf-8", "replace")
            except Exception:
                body = ""
            ra = None
            try:
                ra = float(e.headers.get("Retry-After")) if e.headers and e.headers.get("Retry-After") else None
            except ValueError:
                ra = None
            return Raw(e.code, body, ra)
        except URLError as e:
            if isinstance(e.reason, ConnectionRefusedError):
                return Raw(None, error=REFUSED, detail="connection refused")
            return Raw(None, error=NETERR, detail=str(e.reason))
        except (socket.timeout, TimeoutError, OSError, http.client.HTTPException) as e:
            return Raw(None, error=NETERR, detail=str(e) or e.__class__.__name__)

    @staticmethod
    def classify(raw: Raw, url: str) -> Resp:
        if raw.error:
            return Resp(raw.error, None, "", url, raw.detail)
        s = raw.status or 0
        if 200 <= s < 300:
            return Resp(OK, s, raw.body, url)
        if s in (404, 410):
            return Resp(NOTFOUND, s, raw.body, url)
        if s == 429:
            return Resp(RATE, s, raw.body, url, "HTTP 429")
        if s >= 500:
            return Resp(NETERR, s, raw.body, url, f"server error HTTP {s}")
        return Resp(REFUSED, s, raw.body, url, f"HTTP {s}")

    def get(self, url: str, accept: str = "application/json", use_cache: bool = True,
            max_bytes: int = 3_000_000) -> Resp:
        host = urlsplit(url).netloc
        if use_cache and url in self.memo:
            return self.memo[url]
        if use_cache and self.cache:
            hit = self.cache.get(url)
            if hit:
                self._note(host, hit.kind, True)
                return hit
        if self._dead.get(host, 0) >= 3:
            self._note(host, NETERR, False)
            return Resp(NETERR, None, "", url, "host skipped after repeated network errors in this run")
        gap = MIN_GAP.get(host, 0.15) if self.pace else 0.0
        wait = self._last.get(host, 0.0) + gap - time.monotonic()
        if wait > 0:
            self.sleep(wait)
        raw = self._request(url, accept, max_bytes)
        if raw.status == 429:
            self.sleep(min(raw.retry_after if raw.retry_after is not None else 3.0, 10.0))
            raw = self._request(url, accept, max_bytes)
        self._last[host] = time.monotonic()
        resp = self.classify(raw, url)
        self._dead[host] = self._dead.get(host, 0) + 1 if resp.kind == NETERR else 0
        self._note(host, resp.kind, False)
        if use_cache and self.cache:
            self.cache.put(resp)
        if use_cache and resp.kind in (OK, NOTFOUND):
            self.memo[url] = resp
        return resp


@dataclass
class Attempt:
    db: str
    url: str
    kind: str
    detail: str = ""


class Trace:
    def __init__(self, fetcher: Fetcher):
        self.f, self.attempts = fetcher, []

    def get(self, db: str, url: str, **kw) -> Resp:
        r = self.f.get(url, **kw)
        self.attempts.append(Attempt(db, url, r.kind, r.detail))
        return r

    def evidence(self) -> list[str]:
        seen, out = set(), []
        for a in self.attempts:
            if a.kind in (OK, NOTFOUND) and a.url not in seen:
                seen.add(a.url)
                out.append(a.url)
        return out

    def failures(self) -> list[Attempt]:
        return [a for a in self.attempts if a.kind in FAILURES]


# --------------------------------------------------------------------------------------
# Record parsers (one per source)
# --------------------------------------------------------------------------------------

_TAG = re.compile(r"</?[A-Za-z][^<>]*>")


def clean_markup(value) -> str | None:
    if not value:
        return None
    text = _TAG.sub("", html.unescape(_TAG.sub("", str(value))))
    text = re.sub(r"^\s*(?:retracted(?:\s+article)?|withdrawn|retraction)\s*:\s*", "", " ".join(text.split()),
                  flags=re.IGNORECASE)
    return text or None


def first_str(v) -> str | None:
    if isinstance(v, list) and v:
        v = v[0]
    return str(v).strip() if isinstance(v, (str, int)) and str(v).strip() else None


def clean_doi(value: str | None) -> str | None:
    if not value:
        return None
    s = value.strip()
    s = re.sub(r"^(?:https?://)?(?:dx\.)?doi\.org/", "", s, flags=re.IGNORECASE)
    s = re.sub(r"^doi:\s*", "", s, flags=re.IGNORECASE)
    while s:
        t = s.rstrip(".,;:")
        if t != s:
            s = t
            continue
        if s.endswith(")") and s.count(")") > s.count("("):
            s = s[:-1]
            continue
        break
    return s or None


def clean_arxiv(value: str | None) -> str | None:
    if not value:
        return None
    s = re.sub(r"^(?:https?://arxiv\.org/(?:abs|pdf)/|arxiv:\s*)", "", value.strip(), flags=re.IGNORECASE)
    return re.sub(r"\.pdf$", "", s) or None


def doi_path(doi: str) -> str:
    return quote(doi, safe="/()")


def parse_crossref(msg: dict) -> Record:
    title = clean_markup(first_str(msg.get("title"))) or "[title missing]"
    subtitle = clean_markup(first_str(msg.get("subtitle")))
    alts = [c for v in (msg.get("original-title") or []) if isinstance(v, str) and (c := clean_markup(v))]
    people = msg.get("author") or msg.get("editor") or []
    authors = []
    for a in people:
        if isinstance(a, dict):
            n = str(a.get("family") or a.get("name") or "").strip()
            if n:
                authors.append(n)
    years: list[int] = []
    for key in ("published-print", "published-online", "published", "issued"):
        parts = ((msg.get(key) or {}).get("date-parts") or [[None]])[0]
        if parts and parts[0] is not None and int(parts[0]) not in years:
            years.append(int(parts[0]))
    containers = [str(c) for c in (msg.get("container-title") or []) if c]
    containers += [str(c) for c in (msg.get("short-container-title") or []) if c]
    doi = msg.get("DOI")
    return Record("Crossref", title, subtitle, authors, years, containers,
                  [msg["publisher"]] if msg.get("publisher") else [], msg.get("type"), doi,
                  f"https://doi.org/{doi}" if doi else msg.get("URL"), first_str(msg.get("page")), alts,
                  {"updated-by": msg.get("updated-by") or []})


def parse_datacite(data: dict) -> Record | None:
    a = (data.get("data") or {}).get("attributes") or {}
    titles = a.get("titles") or []
    if not titles:
        return None
    authors = [str(c.get("familyName") or c.get("name") or "").strip() for c in (a.get("creators") or [])
               if isinstance(c, dict)]
    pub = a.get("publisher")
    pub = pub.get("name") if isinstance(pub, dict) else pub
    cont = (a.get("container") or {}).get("title")
    year = a.get("publicationYear")
    doi = a.get("doi")
    sub = next((t.get("title") for t in titles if t.get("titleType") == "Subtitle"), None)
    return Record("DataCite", str(titles[0].get("title") or "[title missing]"), sub, [x for x in authors if x],
                  [int(year)] if year else [], [cont] if cont else [], [pub] if pub else [], None, doi,
                  f"https://doi.org/{doi}" if doi else None)


def parse_openalex(w: dict) -> Record:
    doi = clean_doi(w.get("doi"))
    loc = (w.get("primary_location") or {}).get("source") or {}
    authors = [str((a.get("author") or {}).get("display_name") or "").strip() for a in (w.get("authorships") or [])]
    return Record("OpenAlex", clean_markup(w.get("title") or w.get("display_name")) or "[title missing]", None,
                  [a for a in authors if a], [int(w["publication_year"])] if w.get("publication_year") else [],
                  [loc["display_name"]] if loc.get("display_name") else [],
                  [loc["host_organization_name"]] if loc.get("host_organization_name") else [],
                  w.get("type"), doi, f"https://doi.org/{doi}" if doi else w.get("id"),
                  (w.get("biblio") or {}).get("first_page"))


def parse_s2(p: dict) -> Record:
    ext = p.get("externalIds") or {}
    doi = ext.get("DOI")
    pid = p.get("paperId")
    return Record("Semantic Scholar", clean_markup(p.get("title")) or "[title missing]", None,
                  [str(a.get("name") or "") for a in (p.get("authors") or []) if a.get("name")],
                  [int(p["year"])] if p.get("year") else [], [p["venue"]] if p.get("venue") else [], [], None, doi,
                  f"https://doi.org/{doi}" if doi else (f"https://www.semanticscholar.org/paper/{pid}" if pid else None))


def parse_ol_doc(d: dict) -> Record:
    years = {int(y) for y in (d.get("publish_year") or []) if isinstance(y, int)}
    if isinstance(d.get("first_publish_year"), int):
        years.add(d["first_publish_year"])
    return Record("Open Library", str(d.get("title") or "[title missing]"), d.get("subtitle"),
                  list(d.get("author_name") or []), sorted(years), [], list(d.get("publisher") or [])[:12], "book",
                  None, f"https://openlibrary.org{d['key']}" if d.get("key") else None, None, [],
                  {"isbn": (d.get("isbn") or [])[:3]})


def parse_pubmed(data: dict, pmid: str) -> Record | None:
    r = (data.get("result") or {}).get(pmid)
    if not isinstance(r, dict) or r.get("error") or not r.get("title"):
        return None
    authors = []
    for a in r.get("authors") or []:
        n = str(a.get("name") or "").strip()
        parts = n.split()
        if len(parts) > 1 and re.fullmatch(r"[A-Z]{1,4}", parts[-1]):
            n = " ".join(parts[:-1])
        if n:
            authors.append(n)
    m = re.search(r"\d{4}", str(r.get("pubdate") or ""))
    doi = next((i.get("value") for i in (r.get("articleids") or []) if i.get("idtype") == "doi"), None)
    return Record("PubMed", str(r["title"]).rstrip("."), None, authors, [int(m.group(0))] if m else [],
                  [c for c in (r.get("fulljournalname"), r.get("source")) if c], [], None, doi,
                  f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/", r.get("pages"), [],
                  {"pubtype": r.get("pubtype") or []})


_ATOM = {"a": "http://www.w3.org/2005/Atom", "x": "http://arxiv.org/schemas/atom"}


def parse_arxiv(xml_text: str) -> list[Record]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []
    out = []
    for e in root.findall("a:entry", _ATOM):
        eid = (e.findtext("a:id", "", _ATOM) or "").strip()
        title = " ".join((e.findtext("a:title", "", _ATOM) or "").split())
        if "api/errors" in eid or title.lower() == "error":
            continue
        pub = e.findtext("a:published", "", _ATOM) or ""
        out.append(Record("arXiv", title, None,
                          [(a.findtext("a:name", "", _ATOM) or "").strip() for a in e.findall("a:author", _ATOM)],
                          [int(pub[:4])] if pub[:4].isdigit() else [],
                          [j for j in [e.findtext("x:journal_ref", None, _ATOM)] if j], [], "preprint",
                          e.findtext("x:doi", None, _ATOM), eid))
    return out


# --------------------------------------------------------------------------------------
# Stands (section 6)
# --------------------------------------------------------------------------------------

RETRACT_TYPES = {"retraction", "withdrawal", "removal", "partial_retraction"}
CONCERN_TYPES = {"expression_of_concern"}
CORRECT_TYPES = {"correction", "corrigendum", "erratum", "addendum", "clarification"}


def _date_of(updated: dict | None) -> str:
    parts = ((updated or {}).get("date-parts") or [[]])[0]
    return "-".join(f"{int(p):02d}" if i else str(int(p)) for i, p in enumerate(parts) if p is not None) or "date not given"


def crossref_notices(updated_by: list) -> list[dict]:
    out = []
    for u in updated_by or []:
        if not isinstance(u, dict):
            continue
        t = str(u.get("type") or "").lower().replace("-", "_")
        status = ("retracted" if t in RETRACT_TYPES else "expression of concern" if t in CONCERN_TYPES
                  else "corrected" if t in CORRECT_TYPES else None)
        if status:
            out.append({"status": status, "type": t.replace("_", " "), "doi": u.get("DOI"),
                        "date": _date_of(u.get("updated")), "source": u.get("source") or "unspecified"})
    return out


def stands_text(notices: list[dict], oa_retracted: bool | None, answered: list[str], failed: list[str],
                today: str) -> str:
    parts = []
    for status in ("retracted", "expression of concern", "corrected"):
        items = [n for n in notices if n["status"] == status]
        if items:
            bits = "; ".join(f"{n['type']} notice {('https://doi.org/' + n['doi']) if n['doi'] else '(no DOI)'}, "
                             f"{n['date']}, source {n['source']}" for n in items)
            parts.append(f"{status} ({bits})")
    if oa_retracted:
        if any(p.startswith("retracted") for p in parts):
            parts = [p + " [OpenAlex is_retracted: true]" if p.startswith("retracted") else p for p in parts]
        else:
            parts.insert(0, "retracted (OpenAlex is_retracted: true)")
    if parts:
        return "; ".join(parts)
    if set(answered) == {"Crossref", "OpenAlex"}:
        return f"no notice recorded in Crossref and OpenAlex on {today}"
    if answered:
        return f"no notice recorded in {' and '.join(answered)} on {today} ({'; '.join(failed)})"
    return f"not checked ({'; '.join(failed) or 'no source answered'})"


def openalex_doi_url(doi: str) -> str:
    """One OpenAlex address serves both Stands (is_retracted) and the Texts section, so a run asks once."""
    return (f"https://api.openalex.org/works/doi:{doi_path(doi)}"
            "?select=id,doi,is_retracted,abstract_inverted_index,open_access")


def rebuild_abstract(inverted: object) -> str | None:
    """OpenAlex stores an abstract as {word: [positions]}; put the words back in order, verbatim."""
    if not isinstance(inverted, dict) or not inverted:
        return None
    pairs = [(p, tok) for tok, positions in inverted.items() if isinstance(positions, list)
             for p in positions if isinstance(p, int)]
    pairs.sort(key=lambda x: x[0])
    return " ".join(tok for _, tok in pairs) or None


def strip_jats(value: object) -> str | None:
    """Crossref abstracts carry JATS tags; block elements become a space, inline tags vanish."""
    if not value or not isinstance(value, str):
        return None
    s = re.sub(r"</?jats:(?:p|title|sec|list-item|list|abstract)\b[^>]*>", " ", value)
    s = _TAG.sub("", s)
    s = " ".join(html.unescape(s).split())
    return s or None


def source_text(tr: Trace, doi: str | None) -> dict:
    """The source's own words for the Supports column: OpenAlex first, then Crossref."""
    out = {"text": None, "source": None, "oa_url": None, "note": []}
    if not doi:
        out["note"].append("no DOI to look up")
        return out
    oa = tr.get("OpenAlex", openalex_doi_url(doi))
    if oa.kind == OK and isinstance(oa.json(), dict):
        d = oa.json()
        out["oa_url"] = (d.get("open_access") or {}).get("oa_url") or None
        text = rebuild_abstract(d.get("abstract_inverted_index"))
        if text:
            out.update(text=text, source=f"OpenAlex abstract_inverted_index, {oa.url}")
            return out
    elif oa.kind != NOTFOUND:
        out["note"].append(f"OpenAlex: {oa.kind}")
    cr = tr.get("Crossref", "https://api.crossref.org/works/" + doi_path(doi))
    if cr.kind == OK and isinstance(cr.json(), dict):
        text = strip_jats(((cr.json().get("message")) or {}).get("abstract"))
        if text:
            out.update(text=text, source=f"Crossref abstract, JATS tags stripped, {cr.url}")
            return out
    elif cr.kind != NOTFOUND:
        out["note"].append(f"Crossref: {cr.kind}")
    return out


def book_doi(tr: Trace, ref: Ref, rec: Record) -> tuple[str | None, str]:
    """For a confirmed book: the DOI of its Crossref record (type book or monograph), if one passes the
    title rule, so that Stands can be read. Returns (doi or None, how it was found / why not)."""
    types = {"book", "monograph", "edited-book", "reference-book"}
    if rec.doi and (rec.type or "").lower() in types:
        return rec.doi, f"the matched {rec.source} book record"
    s = Search()
    search_crossref(tr, s, ref)
    if not s.answered:
        return None, "Crossref book search: " + (s.failed[0][1] if s.failed else "no answer")
    good = [(r, e) for r, e in s.candidates if r.doi and (r.type or "").lower() in types and e.title_ok and e.author_ok]
    if not good:
        return None, "no Crossref record of type book or monograph passes the title rule"
    r, _ = max(good, key=lambda c: c[1].score)
    return r.doi, "found by a Crossref title and first-author search"


def stands_for_doi(tr: Trace, doi: str, today: str) -> str:
    answered, failed, notices, oa = [], [], [], None
    cr = tr.get("Crossref", "https://api.crossref.org/works/" + doi_path(doi))
    if cr.kind == OK and isinstance(cr.json(), dict):
        answered.append("Crossref")
        notices = crossref_notices(((cr.json().get("message") or {}).get("updated-by")) or [])
    elif cr.kind == NOTFOUND:
        failed.append("Crossref: DOI not registered there")
    else:
        failed.append(f"Crossref: {cr.kind}")
    ur = tr.get("OpenAlex", openalex_doi_url(doi))
    if ur.kind == OK and isinstance(ur.json(), dict):
        answered.append("OpenAlex")
        oa = bool(ur.json().get("is_retracted"))
    elif ur.kind == NOTFOUND:
        failed.append("OpenAlex: DOI not indexed")
    else:
        failed.append(f"OpenAlex: {ur.kind}")
    return stands_text(notices, oa, answered, failed, today)


def stands_for_pubmed(rec: Record, today: str) -> str:
    types = [str(t) for t in rec.extra.get("pubtype", [])]
    if any("retracted publication" in t.lower() for t in types):
        return 'retracted (PubMed publication type "Retracted Publication")'
    return f"no notice recorded in PubMed on {today}"


# --------------------------------------------------------------------------------------
# Lookups
# --------------------------------------------------------------------------------------

def resolve_doi(tr: Trace, doi: str) -> tuple[str, Record | None, str]:
    """('record' | 'none' | 'unindexed' | 'failed', record, detail). Crossref, DataCite, doi.org handle."""
    cr = tr.get("Crossref", "https://api.crossref.org/works/" + doi_path(doi))
    if cr.kind == OK:
        data = cr.json()
        if isinstance(data, dict) and isinstance(data.get("message"), dict):
            return "record", parse_crossref(data["message"]), ""
        return "failed", None, "Crossref: unreadable response (network error)"
    if cr.kind != NOTFOUND:
        return "failed", None, f"Crossref: {cr.kind}"
    dc = tr.get("DataCite", "https://api.datacite.org/dois/" + doi_path(doi))
    if dc.kind == OK:
        rec = parse_datacite(dc.json() or {})
        if rec:
            return "record", rec, ""
        return "failed", None, "DataCite: unreadable response (network error)"
    if dc.kind != NOTFOUND:
        return "failed", None, f"DataCite: {dc.kind}"
    hd = tr.get("doi.org", "https://doi.org/api/handles/" + doi_path(doi))
    if hd.kind not in (OK, NOTFOUND):
        return "failed", None, f"doi.org: {hd.kind}"
    data = hd.json()
    code = data.get("responseCode") if isinstance(data, dict) else None
    if code == 1 or code == 200:
        target = next((v.get("data", {}).get("value") for v in (data.get("values") or [])
                       if isinstance(v, dict) and v.get("type") == "URL"), None)
        return "unindexed", None, f"the DOI exists at doi.org but neither Crossref nor DataCite holds a record" + (
            f" (target {target})" if target else "")
    return "none", None, "doi.org handle service reports responseCode 100 (the DOI does not exist)" if code == 100 \
        else "no registry holds this DOI"


def isbn_valid(isbn: str) -> bool:
    d = re.sub(r"[\s\-]", "", isbn).upper()
    if len(d) == 10 and re.fullmatch(r"\d{9}[\dX]", d):
        return sum((10 - i) * (10 if c == "X" else int(c)) for i, c in enumerate(d)) % 11 == 0
    if len(d) == 13 and d.isdigit():
        return sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(d)) % 10 == 0
    return False


def ol_author_names(tr: Trace, keys: list[str]) -> list[str]:
    names = []
    for k in keys[:4]:
        r = tr.get("Open Library", f"https://openlibrary.org{k}.json")
        d = r.json() if r.kind == OK else None
        if isinstance(d, dict) and d.get("name"):
            names.append(str(d["name"]))
    return names


def lookup_isbn(tr: Trace, isbn: str) -> tuple[str, Record | None, str]:
    clean = re.sub(r"[\s\-]", "", isbn).upper()
    r = tr.get("Open Library", f"https://openlibrary.org/isbn/{clean}.json")
    if r.kind == NOTFOUND:
        return "absent", None, f"ISBN {isbn} not held by Open Library"
    if r.kind != OK or not isinstance(r.json(), dict):
        return "failed", None, f"Open Library: {r.kind if r.kind != OK else 'unreadable response'}"
    d = r.json()
    keys = [a["key"] for a in (d.get("authors") or []) if isinstance(a, dict) and a.get("key")]
    if not keys and d.get("works"):
        wk = d["works"][0].get("key") if isinstance(d["works"][0], dict) else None
        if wk:
            w = tr.get("Open Library", f"https://openlibrary.org{wk}.json")
            wd = w.json() if w.kind == OK else None
            if isinstance(wd, dict):
                keys = [a["author"]["key"] for a in (wd.get("authors") or [])
                        if isinstance(a, dict) and isinstance(a.get("author"), dict) and a["author"].get("key")]
    names = ol_author_names(tr, keys) or ([str(d["by_statement"]).rstrip(".")] if d.get("by_statement") else [])
    years = [int(y) for y in re.findall(r"\b(\d{4})\b", str(d.get("publish_date") or ""))]
    rec = Record("Open Library", str(d.get("title") or "[title missing]"), d.get("subtitle"), names, years[:1], [],
                 list(d.get("publishers") or []), "book", None,
                 f"https://openlibrary.org{d['key']}" if d.get("key") else r.url, None, [], {})
    return "record", rec, ""


def lookup_pmid(tr: Trace, pmid: str) -> tuple[str, Record | None, str]:
    r = tr.get("PubMed", "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&id="
               f"{quote_plus(pmid)}&retmode=json")
    if r.kind == NOTFOUND:
        return "none", None, f"PMID {pmid} is not in PubMed"
    if r.kind != OK or not isinstance(r.json(), dict):
        return "failed", None, f"PubMed: {r.kind if r.kind != OK else 'unreadable response'}"
    rec = parse_pubmed(r.json(), pmid)
    return ("record", rec, "") if rec else ("none", None, f"PMID {pmid} is not in PubMed")


def lookup_arxiv(tr: Trace, aid: str) -> tuple[str, Record | None, str]:
    r = tr.get("arXiv", f"https://export.arxiv.org/api/query?id_list={quote(aid, safe='/.')}")
    if r.kind == NOTFOUND:
        return "none", None, f"arXiv id {aid} not found"
    if r.kind != OK:
        return "failed", None, f"arXiv: {r.kind}"
    recs = parse_arxiv(r.body)
    return ("record", recs[0], "") if recs else ("none", None, f"arXiv id {aid} not found")


@dataclass
class Search:
    confirmed: tuple[Record, Eval] | None = None
    candidates: list[tuple[Record, Eval]] = field(default_factory=list)
    answered: list[str] = field(default_factory=list)
    failed: list[tuple[str, str]] = field(default_factory=list)
    applicable: bool = True
    note: str = ""


def main_raw(title: str) -> str:
    m = _SPLIT.search(title or "")
    return title[: m.start()].strip() if m and title[: m.start()].strip() else (title or "")


def _consider(s: Search, ref: Ref, recs: list[Record]) -> bool:
    for rec in recs:
        ev = evaluate(ref, rec)
        s.candidates.append((rec, ev))
        if ev.confirms() and s.confirmed is None:
            s.confirmed = (rec, ev)
    return s.confirmed is not None


def _db(s: Search, name: str, resp: Resp) -> bool:
    if resp.kind in (OK, NOTFOUND):
        if name not in s.answered:
            s.answered.append(name)
        return True
    s.failed.append((name, resp.kind))
    return False


def search_crossref(tr: Trace, s: Search, ref: Ref) -> None:
    q = " ".join(x for x in (display_surname(ref.authors[0]) if ref.authors else "", str(ref.year or ""),
                             ref.full_title()) if x)
    url = ("https://api.crossref.org/works?query.bibliographic=" + quote_plus(q) + "&rows=5&select=DOI,title,subtitle,"
           "author,editor,issued,published-print,container-title,short-container-title,publisher,page,type,score")
    r = tr.get("Crossref", url)
    if _db(s, "Crossref", r):
        items = ((r.json() or {}).get("message") or {}).get("items") or [] if r.kind == OK else []
        _consider(s, ref, [parse_crossref(i) for i in items if isinstance(i, dict)])


def search_openalex(tr: Trace, s: Search, ref: Ref) -> None:
    url = ("https://api.openalex.org/works?search=" + quote_plus(ref.full_title()) + "&per_page=5&select=id,doi,title,"
           "display_name,publication_year,authorships,primary_location,type,biblio")
    r = tr.get("OpenAlex", url)
    if _db(s, "OpenAlex", r):
        items = (r.json() or {}).get("results") or [] if r.kind == OK else []
        _consider(s, ref, [parse_openalex(i) for i in items if isinstance(i, dict)])


def search_s2(tr: Trace, s: Search, ref: Ref) -> None:
    url = ("https://api.semanticscholar.org/graph/v1/paper/search/match?query=" + quote_plus(ref.full_title())
           + "&fields=title,year,authors,venue,externalIds")
    r = tr.get("Semantic Scholar", url)
    if _db(s, "Semantic Scholar", r):
        items = (r.json() or {}).get("data") or [] if r.kind == OK else []
        _consider(s, ref, [parse_s2(i) for i in items if isinstance(i, dict)])


def search_arxiv(tr: Trace, s: Search, ref: Ref) -> None:
    r = tr.get("arXiv", "https://export.arxiv.org/api/query?search_query=ti:%22" + quote_plus(ref.full_title())
               + "%22&max_results=5")
    if _db(s, "arXiv", r) and r.kind == OK:
        _consider(s, ref, parse_arxiv(r.body))


def search_openlibrary(tr: Trace, s: Search, ref: Ref) -> None:
    fields = "key,title,subtitle,author_name,first_publish_year,publish_year,publisher,isbn,edition_count"
    base = "https://openlibrary.org/search.json?title=" + quote_plus(main_raw(ref.title or ""))
    surname = display_surname(ref.authors[0]) if ref.authors else ""
    for with_author in ([True, False] if surname else [False]):
        url = base + (("&author=" + quote_plus(surname)) if with_author else "") + f"&fields={fields}&limit=5"
        r = tr.get("Open Library", url)
        if not _db(s, "Open Library", r):
            return
        docs = (r.json() or {}).get("docs") or [] if r.kind == OK else []
        if _consider(s, ref, [parse_ol_doc(d) for d in docs if isinstance(d, dict)]) or docs:
            return


_PAGE_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
_OG_TITLE = re.compile(r"""<meta[^>]+property=["']og:title["'][^>]+content=["'](.*?)["']""", re.IGNORECASE | re.DOTALL)
_UNREADABLE = ("just a moment", "checking your browser", "redirecting", "access denied", "attention required",
               "are you a robot", "sign in", "log in", "login", "please wait")


def page_titles(body: str) -> list[str]:
    out = []
    for rx in (_PAGE_TITLE, _OG_TITLE):
        m = rx.search(body or "")
        if m:
            t = " ".join(html.unescape(_TAG.sub("", m.group(1))).split())
            if t and t not in out:
                out.append(t)
    return out


def page_matches(cited_full: str, cited_main: str, titles: list[str]) -> bool:
    cn, cm = norm(cited_full), norm(cited_main)
    for t in titles:
        pieces = [t] + re.split(r"\s[|·\-–—:]\s|\s*\|\s*", t)
        for p in pieces:
            pn = norm(p)
            if pn and (ratio(cn, pn) >= TITLE_THRESHOLD or (cm and ratio(cm, pn) >= TITLE_THRESHOLD)):
                return True
        tn = norm(t)
        if len(cn) >= 12 and cn in tn:
            return True
    return False


# --------------------------------------------------------------------------------------
# One reference
# --------------------------------------------------------------------------------------

@dataclass
class Result:
    ref: Ref
    verdict: str
    exists: str
    stands: str
    evidence: list[str]
    differences: list[str] = field(default_factory=list)
    record: dict | None = None
    nearest: dict | None = None
    could_not_check: list[str] = field(default_factory=list)
    text: dict | None = None   # the source's own words, for confirmed references (Texts section)

    def to_dict(self) -> dict:
        return {"id": self.ref.id, "reference": self.ref.cited(), "parsed_by": self.ref.parsed_by,
                "verdict": self.verdict, "exists": self.exists, "stands": self.stands, "evidence": self.evidence,
                "differences": self.differences, "record": self.record, "nearest": self.nearest,
                "could_not_check": self.could_not_check, "text": self.text}


@dataclass
class Ctx:
    fetcher: Fetcher
    today: str
    stands_from_record: bool = False


def run_search(tr: Trace, ref: Ref) -> Search:
    s = Search()
    if not ref.title:
        s.applicable, s.note = False, "the reference carries no title to search for"
        return s
    kind = ref.kind
    if kind in ("thesis", "report", "web"):
        s.applicable = False
        s.note = (f"no database this tool queries indexes a {kind}, and no address was given" if not ref.url
                  else "")
        return s
    steps = [search_openlibrary, search_crossref, search_openalex] if kind == "book" else \
        [search_crossref, search_openalex, search_s2] + ([search_arxiv] if kind == "preprint" else [])
    for step in steps:
        if step(tr, s, ref) or s.confirmed:
            break
    return s


def nearest_of(s: Search) -> tuple[Record, Eval] | None:
    if not s.candidates:
        return None
    return max(s.candidates, key=lambda c: (c[1].score + 0.05 * c[1].author_ok + 0.02 * c[1].year_ok, c[1].title_ok))


def link_of(rec: Record) -> str:
    return rec.link or (f"https://doi.org/{rec.doi}" if rec.doi else "no link")


def exists_confirmed(rec: Record, ev: Eval) -> str:
    head = "confirmed, with differences" if ev.differences else "confirmed"
    return f"{head} ({rec.source})" + (": " + "; ".join(ev.differences) if ev.differences else "")


def failure_verdict(failed: list[tuple[str, str]]) -> tuple[str, str]:
    for k in (RATE, REFUSED, NETERR):
        names = sorted({n for n, kind in failed if kind == k})
        if names:
            return k, f"{k} ({', '.join(names)}); no conclusion drawn"
    return NETERR, "network error; no conclusion drawn"


def stands_for_result(ctx: Ctx, tr: Trace, ref: Ref, rec: Record | None, state: str, via: str | None) -> str:
    if state != "confirmed" or rec is None:
        return "not checked (not confirmed)"
    if ref.doi:
        return stands_for_doi(tr, ref.doi, ctx.today)
    if via == "pmid":
        return stands_for_pubmed(rec, ctx.today)
    if not ref.has_identifier():
        if ctx.stands_from_record and rec.doi:
            return stands_for_doi(tr, rec.doi, ctx.today) + f" (via the matched record's DOI {rec.doi})"
        return "not checked (no identifier)"
    return "not checked (no DOI)"


def finish_confirmed(ctx: Ctx, tr: Trace, ref: Ref, rec: Record, ev: Eval, via: str | None,
                     extra_notes: list[str]) -> Result:
    """Build the Result of a confirmed reference: Stands (books: through the Crossref book DOI) and the
    source's own text."""
    notes = list(extra_notes)
    doi = ref.doi
    stands = None
    if ref.kind == "book" and not ref.doi:
        bdoi, how = book_doi(tr, ref, rec)
        if bdoi:
            doi = bdoi
            stands = (stands_for_doi(tr, bdoi, ctx.today) + f" (read through DOI {bdoi}, {how})")
        else:
            notes.append(f"Stands for the book: {how}")
    if stands is None:
        stands = stands_for_result(ctx, tr, ref, rec, "confirmed", via)
    doi = doi or rec.doi
    text = source_text(tr, doi)
    notes += [f"Texts: {n}" for n in text["note"] if n != "no DOI to look up"]
    for a in tr.failures():
        line = f"{a.db}: {a.kind}"
        if line not in notes and not any(line in n for n in notes):
            notes.append(line)
    res = Result(ref, "confirmed_with_differences" if ev.differences else "confirmed", exists_confirmed(rec, ev),
                 stands, tr.evidence(), ev.differences, rec.short(), None, notes, text)
    return res


def check_web(ctx: Ctx, tr: Trace, ref: Ref) -> Result:
    r = tr.get("web page", ref.url, accept="text/html,application/xhtml+xml,*/*;q=0.8")
    stands = "not checked (no identifier)"
    if r.kind == NOTFOUND:
        return Result(ref, "identifier_does_not_resolve",
                      f"identifier does not resolve (the address returns HTTP {r.status})", stands, tr.evidence())
    if r.kind != OK:
        k, text = failure_verdict([("web page", r.kind)])
        return Result(ref, FAILURE_KEY[k], text, stands, [], could_not_check=[f"{ref.url}: {r.kind} {r.detail}".strip()])
    titles = page_titles(r.body)
    lowered = " ".join(titles).lower()
    if not titles or any(m in lowered for m in _UNREADABLE):
        return Result(ref, "cannot_check", "cannot check (page found, record not readable)", stands, tr.evidence(),
                      could_not_check=[f"{ref.url}: page found, record not readable"])
    if page_matches(ref.full_title(), main_raw(ref.title or ""), titles):
        return Result(ref, "confirmed_with_differences",
                      "confirmed, with differences (web page): only the page title was compared; author and year "
                      f'are not checked; the page title reads "{titles[0]}"', stands, tr.evidence(),
                      differences=["only the page title was compared"],
                      record={"source": "web page", "title": titles[0], "link": ref.url})
    return Result(ref, "cannot_check",
                  f'cannot check (page found; its title "{titles[0]}" does not match the cited title '
                  f'"{ref.full_title()}"; compare by hand)', stands, tr.evidence(),
                  could_not_check=[f"{ref.url}: page title differs from the cited title"],
                  record={"source": "web page", "title": titles[0], "link": ref.url})


ID_PRIORITY = ["elsewhere", "noresolve", "untitled", "unindexed", "failed", "absent"]


def check_reference(ref: Ref, ctx: Ctx) -> Result:
    tr = Trace(ctx.fetcher)
    cannot: list[str] = []
    outcomes: list[dict] = []
    via = None
    # ---- 1. identifiers ----
    idsteps = []
    if ref.doi:
        idsteps.append(("doi", ref.doi))
    if ref.isbn:
        idsteps.append(("isbn", ref.isbn))
    if ref.pmid:
        idsteps.append(("pmid", ref.pmid))
    if ref.arxiv:
        idsteps.append(("arxiv", ref.arxiv))
    for name, val in idsteps:
        label = {"doi": "DOI", "isbn": "ISBN", "pmid": "PMID", "arxiv": "arXiv id"}[name]
        if name == "isbn" and not isbn_valid(val):
            outcomes.append({"state": "noresolve", "detail": f"ISBN {val} fails its check digit", "label": label})
            continue
        st, rec, detail = {"doi": lambda: resolve_doi(tr, val), "isbn": lambda: lookup_isbn(tr, val),
                           "pmid": lambda: lookup_pmid(tr, val), "arxiv": lambda: lookup_arxiv(tr, val)}[name]()
        st = "noresolve" if st == "none" else st
        o = {"state": st, "rec": rec, "detail": detail, "label": f"{label} {val}", "name": name}
        if st == "record":
            ev = evaluate(ref, rec)
            o["ev"] = ev
            if not ref.title:
                o["state"] = "untitled"
            elif ev.title_ok and not ev.flag:
                o["state"] = "confirmed"
            else:
                o["state"] = "elsewhere"
        outcomes.append(o)
        if o["state"] == "confirmed":
            via = name
            break
    confirmed = next((o for o in outcomes if o["state"] == "confirmed"), None)
    if confirmed:
        rec, ev = confirmed["rec"], confirmed["ev"]
        return finish_confirmed(ctx, tr, ref, rec, ev, via, [])
    for o in outcomes:
        if o["state"] in ("failed",):
            cannot.append(f"{o['label']}: {o['detail']}")
    top = next((o for st in ID_PRIORITY for o in outcomes if o["state"] == st), None)
    stands = "not checked (not confirmed)"

    # ---- 2. search chain (also run once as a hint after a dead or misdirected identifier) ----
    if ref.kind in ("thesis", "report", "web") and ref.url and not top:
        return check_web(ctx, tr, ref)
    s = run_search(tr, ref)
    cannot += [f"{n}: {k}" for n, k in s.failed]

    if top and top["state"] in ("elsewhere", "noresolve"):
        hint = ""
        if s.confirmed:
            hint = f"; a record matching the cited title and first author exists: {s.confirmed[0].describe()} " \
                   f"{link_of(s.confirmed[0])}"
        if top["state"] == "noresolve":
            text = f"identifier does not resolve ({top['detail']}){hint}"
            return Result(ref, "identifier_does_not_resolve", text, stands, tr.evidence(), could_not_check=cannot,
                          record=s.confirmed[0].short() if s.confirmed else None)
        rec, ev = top["rec"], top["ev"]
        why = f" [{ev.flag}]" if ev.flag else ""
        text = (f'identifier points elsewhere ({top["label"]} names {rec.describe()}{why}; '
                f'the citation names "{ref.full_title()}"){hint}')
        return Result(ref, "identifier_points_elsewhere", text, stands, tr.evidence(), ev.differences,
                      rec.short(), None, cannot)

    if top and top["state"] == "untitled":
        rec = top["rec"]
        return Result(ref, "cannot_check", f"cannot check (the identifier resolves to {rec.describe()}; the reference "
                      "carries no title to compare)", stands, tr.evidence(), record=rec.short(), could_not_check=cannot)

    if s.confirmed:
        rec, ev = s.confirmed
        notes = [f"{o['label']}: {o['detail']}" for o in outcomes if o["state"] in ("absent", "unindexed")]
        return finish_confirmed(ctx, tr, ref, rec, ev, None, cannot + notes)

    id_notes = [f"{o['label']}: {o['detail']}" for o in outcomes if o["state"] in ("absent", "unindexed")]
    cannot += id_notes
    near = nearest_of(s)
    nearest = None
    if near:
        nearest = near[0].short() | {"similarity": round(near[1].score, 2), "flag": near[1].flag}
    if not s.applicable:
        reached = ", ".join(a.db for a in tr.attempts if a.kind in (OK, NOTFOUND)) or "none"
        why = s.note or "nothing to look up"
        return Result(ref, "cannot_check", f"cannot check ({why}; databases reached: {reached})", stands, tr.evidence(),
                      could_not_check=cannot + [why])
    if s.answered:
        looked = ", ".join(s.answered)
        if near:
            rec, ev = near
            flag = f" [{ev.flag}]" if ev.flag else ""
            text = (f"not found, nearest record named: {rec.describe()}{flag} {link_of(rec)}, title similarity "
                    f"{ev.score:.2f}; looked in {looked}")
        else:
            text = f"not found, no record returned; looked in {looked}"
        return Result(ref, "not_found", text, stands, tr.evidence(), record=None, nearest=nearest, could_not_check=cannot)
    k, text = failure_verdict(s.failed)
    return Result(ref, FAILURE_KEY[k], text, stands, [], could_not_check=cannot)


# --------------------------------------------------------------------------------------
# The text route (best effort; the model parses, this is a convenience)
# --------------------------------------------------------------------------------------

_DOI_IN = re.compile(r"10\.\d{4,9}/[^\s\"<>]+")
_SURNAME_INIT = re.compile(r"((?:(?:van|de|von|der|du|la|le|den|ter|di|da)\s+)*[A-ZÀ-Ý][\w'’\-]+"
                           r"(?:\s+[A-ZÀ-Ý][\w'’\-]+)*),\s*(?:[A-Z]\.\s*-?\s*)+")
_PUBLISHER = re.compile(r"\b(press|publisher|publishers|routledge|wiley|springer|sage|elsevier|benjamins|"
                        r"university|verlag|palgrave|macmillan|oxford|cambridge|penguin|mit)\b", re.IGNORECASE)


def parse_text_line(line: str, index: int) -> Ref:
    raw = re.sub(r"^\s*(\[\d+\]|\(\d+\)|\d+[.)])\s*", "", line.strip())
    m = _DOI_IN.search(raw)
    doi = clean_doi(m.group(0)) if m else None
    im = re.search(r"ISBN(?:-1[03])?:?\s*([0-9Xx][0-9Xx\- ]{8,16}[0-9Xx])", raw)
    am = re.search(r"arXiv:\s*((?:[a-z\-]+(?:\.[A-Z]{2})?/\d{7})|\d{4}\.\d{4,5})(?:v\d+)?", raw, re.IGNORECASE)
    pm = re.search(r"PMID:?\s*(\d{1,9})", raw)
    ym = re.search(r"\((\d{4})[a-z]?(?:,[^)]*)?\)", raw) or re.search(r"\b(1[5-9]\d\d|20[0-3]\d)\b", raw)
    year = int(ym.group(1)) if ym else None
    before = raw[: ym.start()] if ym else ""
    rest = raw[ym.end():].lstrip(" .,:;") if ym else raw
    authors = [a.strip() for a in _SURNAME_INIT.findall(before)]
    if not authors and before.strip():
        first = re.split(r"[,&;]| and ", before.strip())[0].strip()
        authors = [first.split()[-1]] if first else []
    rest_nodoi = _DOI_IN.sub("", rest)
    rest_nodoi = re.sub(r"(https?://\S+|ISBN\S*\s*[\d\-Xx ]+|PMID:?\s*\d+|arXiv:\S+)", "", rest_nodoi, flags=re.IGNORECASE)
    tm = re.search(r"[.?!](?=\s+[A-Z\"“‘(])|[.?!]$", rest_nodoi)
    title = rest_nodoi[: tm.end() if tm and rest_nodoi[tm.start()] == "?" else (tm.start() if tm else len(rest_nodoi))]
    title = title.strip(" .")
    after = rest_nodoi[tm.end():].strip(" .") if tm else ""
    url_m = re.search(r"https?://\S+", raw)
    url = None if (doi or not url_m) else url_m.group(0).rstrip(".,;)")
    low = raw.lower()
    if am:
        kind = "preprint"
    elif re.search(r"\b(ph\.?d|dissertation|thesis)\b", low):
        kind = "thesis"
    elif re.search(r"\b(technical report|report)\b", low) and not re.search(r"\d+\(\d+\)", raw):
        kind = "report"
    elif re.search(r"\bin\s+.+\(eds?\.?\)", low):
        kind = "chapter"
    elif re.search(r"\d+\s*\(\d+\)|\bvol\.|\bjournal\b", low) or (doi and not _PUBLISHER.search(after)):
        kind = "article"
    elif url and not doi:
        kind = "web"
    elif _PUBLISHER.search(after) or im:
        kind = "book"
    else:
        kind = "article"
    container = None
    if kind == "chapter":
        cm = re.search(r"\(eds?\.?\),?\s*(.+?)(?:\s*\(pp\.|\.\s|$)", after, re.IGNORECASE)
        container = cm.group(1).strip(" .") if cm else None
    elif kind == "book":
        seg = re.split(r"\.\s", after)[0].strip(" .")
        container = seg.split(":")[-1].strip() if seg else None
    elif after:
        container = re.split(r",\s*\d|\.\s|$", after)[0].strip(" .,") or None
    return Ref(id=str(index), authors=authors, year=year, title=title or None, container=container, kind=kind,
               doi=doi, isbn=im.group(1).strip() if im else None, pmid=pm.group(1) if pm else None,
               arxiv=clean_arxiv(am.group(1)) if am else None, url=url, parsed_by="script")


# --------------------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------------------

def scrub(text: str) -> str:
    """The report never uses the three accusing words nor the phrase 'not retracted',
    even when a record's own title contains them."""
    return FORBIDDEN.sub("[term removed]", text)


def cell(text: str) -> str:
    return scrub(" ".join(str(text).split()).replace("|", "\\|"))


def probe(f: Fetcher, today: str) -> str:
    url = "https://api.crossref.org/works/" + doi_path(PROBE_DOI)
    r = f.get(url, use_cache=False)
    short = "api.crossref.org/works/" + PROBE_DOI
    if r.kind == OK and isinstance(r.json(), dict):
        n = crossref_notices(((r.json().get("message") or {}).get("updated-by")) or [])
        if any(x["status"] == "retracted" for x in n):
            return f"probe {short}: answered (HTTP 200; the record carries its retraction notice, so the Stands path works)"
        return f"probe {short}: answered (HTTP 200) but the record shows no retraction notice, so the Stands path could not be self-tested"
    return f"probe {short}: {r.kind}" + (f" ({r.detail})" if r.detail else "")


def reach_line(f: Fetcher, probe_text: str) -> str:
    ok = [h for h, v in sorted(f.reach.items()) if v["live"] or v["cached"]]
    bad = [f"{h} ({', '.join(f'{k} x{n}' for k, n in v['fail'].items())})" for h, v in sorted(f.reach.items()) if v["fail"]]
    parts = [probe_text, "answered during this run: " + (", ".join(ok) if ok else "none")]
    cached_only = [h for h, v in f.reach.items() if v["cached"] and not v["live"]]
    if cached_only:
        parts.append("answered from the 7-day cache only: " + ", ".join(sorted(cached_only)))
    if bad:
        parts.append("failed: " + "; ".join(bad))
    if not f.email:
        parts.append("no contact address given, so requests carry no mailto (set --email or SOURCES_EMAIL)")
    return "Reach: " + "; ".join(parts) + "."


def render_md(results: list[Result], reach: str) -> str:
    lines = [reach, "", "| # | Reference as cited | Exists | Stands | Evidence |", "|---|---|---|---|---|"]
    for r in results:
        ev = "<br>".join(r.evidence) if r.evidence else "none"
        lines.append(f"| {cell(r.ref.id)} | {cell(r.ref.cited())} | {cell(r.exists)} | {cell(r.stands)} | {ev} |")
    lines.append("")
    cnc = [(r.ref.id, c) for r in results for c in r.could_not_check]
    if cnc:
        lines.append("Could not check:")
        lines += [scrub(f"- {i}: {c}") for i, c in cnc]
    else:
        lines.append("Could not check: nothing")
    lines += ["", "Texts for the Supports column:"]
    shown = 0
    out = "\n".join(lines) + "\n"
    for r in results:
        if r.text is None:
            continue
        shown += 1
        t = r.text
        oa = f"; open access: {t['oa_url']}" if t.get("oa_url") else ""
        if t.get("text"):
            # The source's own words, verbatim: not passed through scrub().
            out += f"\n[{scrub(r.ref.id)}] source: {scrub(t['source'])}{oa}\n{t['text']}\n"
        else:
            why = f" ({'; '.join(t['note'])})" if t.get("note") else ""
            out += f"\n[{scrub(r.ref.id)}] no abstract in Crossref or OpenAlex{why}{oa}\n"
    if not shown:
        out += "none (no reference was confirmed from a record that could be read)\n"
    return out


def render_json(results: list[Result]) -> str:
    """Everything is scrubbed except the source's own text, which stays verbatim."""
    data = [r.to_dict() for r in results]
    texts = [d.pop("text") for d in data]
    scrubbed = json.loads(scrub(json.dumps(data, ensure_ascii=False)))
    for d, t in zip(scrubbed, texts):
        d["text"] = t
    return json.dumps(scrubbed, ensure_ascii=False, indent=2) + "\n"


# --------------------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------------------

def load_refs(args) -> list[Ref]:
    if args.text:
        lines = [l for l in Path(args.text).read_text(encoding="utf-8").splitlines() if l.strip()]
        return [parse_text_line(l, i + 1) for i, l in enumerate(lines)]
    data = json.loads(Path(args.refs).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("references") or data.get("refs") or [data]
    return [Ref.from_dict(d, i + 1) for i, d in enumerate(data)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Check references against Crossref, DataCite, OpenAlex, Open Library and others.")
    ap.add_argument("refs", nargs="?", help="refs.json: a list of parsed references")
    ap.add_argument("--text", help="refs.txt: one reference per line, best-effort parser")
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--email", default=os.environ.get("SOURCES_EMAIL"), help="contact address for the User-Agent")
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--cache-file", help="cache path (default: check_cache.json beside this script)")
    ap.add_argument("--stands-from-record", action="store_true",
                    help="check Stands through the matched record's DOI when the citation had no identifier")
    ap.add_argument("--no-probe", action="store_true")
    ap.add_argument("--timeout", type=float, default=20.0)
    args = ap.parse_args(argv)
    if bool(args.refs) == bool(args.text):
        ap.error("give either refs.json or --text refs.txt")
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    refs = load_refs(args)
    cache = None if args.no_cache else Cache(Path(args.cache_file) if args.cache_file
                                             else Path(__file__).with_name("check_cache.json"))
    f = Fetcher(email=args.email, cache=cache, timeout=args.timeout)
    today = dt.date.today().isoformat()
    probe_text = "probe skipped" if args.no_probe else probe(f, today)
    ctx = Ctx(f, today, args.stands_from_record)
    results = [check_reference(r, ctx) for r in refs]
    if cache:
        cache.save()
    reach = reach_line(f, probe_text)
    if args.format == "json":
        print(scrub(reach), file=sys.stderr)
        sys.stdout.write(render_json(results))
    else:
        sys.stdout.write(render_md(results, scrub(reach)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
