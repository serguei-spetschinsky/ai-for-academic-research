"""Tests for check.py. No network: the HTTP layer is replaced by canned responses.

Run: python test_check.py   (or python -m unittest test_check -v)
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check as C  # noqa: E402

TODAY = "2026-10-08"


class StubFetcher(C.Fetcher):
    """Canned responses keyed by URL prefix (longest prefix wins). Unmatched -> network error."""

    def __init__(self, canned=None, **kw):
        super().__init__(email="t@example.org", sleep=lambda s: None, pace=False, **kw)
        self.canned = canned or {}
        self.calls = []
        self.slept = []
        self.sleep = self.slept.append

    def _request(self, url, accept, max_bytes):
        self.calls.append(url)
        best = None
        for prefix, resp in self.canned.items():
            if url.startswith(prefix) and (best is None or len(prefix) > len(best)):
                best = prefix
        if best is None:
            return C.Raw(None, error=C.NETERR, detail="no canned response")
        resp = self.canned[best]
        if isinstance(resp, list):  # a sequence of responses, consumed in order
            resp = resp.pop(0) if len(resp) > 1 else resp[0]
        status, body = resp[0], resp[1]
        ra = resp[2] if len(resp) > 2 else None
        return C.Raw(status, body if isinstance(body, str) else json.dumps(body), ra)


def crossref_item(title, authors, year, container=None, typ="journal-article", doi="10.1/x", subtitle=None,
                  publisher=None, updated_by=None):
    m = {"DOI": doi, "title": [title], "author": [{"family": a} for a in authors], "type": typ,
         "issued": {"date-parts": [[year]]}}
    if container:
        m["container-title"] = [container]
    if subtitle:
        m["subtitle"] = [subtitle]
    if publisher:
        m["publisher"] = publisher
    if updated_by:
        m["updated-by"] = updated_by
    return m


def cr_doi(doi, item):
    return ("https://api.crossref.org/works/" + C.doi_path(doi), (200, {"message": item}))


def ctx_for(canned):
    return C.Ctx(StubFetcher(canned), TODAY)


EMPTY_SEARCHES = {
    "https://api.crossref.org/works?query": (200, {"message": {"items": []}}),
    "https://api.openalex.org/works?search": (200, {"results": []}),
    "https://api.semanticscholar.org/graph/v1/paper/search/match": (404, {"error": "Title match not found"}),
    "https://openlibrary.org/search.json": (200, {"docs": []}),
}


class TestNormaliser(unittest.TestCase):
    def test_diacritics_punctuation_case(self):
        self.assertEqual(C.norm("Éric Müller-Lyer, Jr."), "eric muller lyer jr")
        self.assertEqual(C.norm("Women's  Studies!"), "womens studies")

    def test_ampersand_and_article(self):
        self.assertEqual(C.norm("The Rise & Fall"), "rise and fall")
        self.assertEqual(C.norm("A Theory of Justice"), "theory of justice")
        self.assertEqual(C.norm("The"), "the")  # a lone article stays

    def test_particles(self):
        self.assertEqual(C.surname_tokens("van der Berg"), ["berg"])
        self.assertEqual(C.surname_tokens("de la Cruz"), ["cruz"])
        self.assertTrue(C.surname_match("van Dijk", "Teun A. van Dijk"))
        self.assertTrue(C.surname_match("Dijk", "van Dijk"))
        self.assertTrue(C.surname_match("García Márquez", "Márquez"))

    def test_transliteration_loose(self):
        self.assertTrue(C.surname_match("Muller", "Mueller"))
        self.assertTrue(C.surname_match("Johnson", "Jonson"))
        self.assertFalse(C.surname_match("Smith", "Jones"))
        self.assertFalse(C.surname_match("Tse", "Hyland"))


class TestTitleRule(unittest.TestCase):
    def test_equal_and_near(self):
        ok, score, how = C.title_compare("Metadiscourse in academic writing: a reappraisal",
                                         ["Metadiscourse in Academic Writing: A Reappraisal"])
        self.assertTrue(ok)
        self.assertEqual(how, "similarity")
        long_cited = "the effects of social media use on adolescent sleep quality and academic performance in europe"
        ok, score, _ = C.title_compare(long_cited, [long_cited.replace("europe", "asia")])
        self.assertTrue(ok, score)  # one word different in a long title: >= 0.9

    def test_below_threshold(self):
        ok, score, _ = C.title_compare("Social media use and sleep", ["Social media and mental health in teenagers"])
        self.assertFalse(ok)
        self.assertLess(score, 0.9)

    def test_chimeric_case_does_not_confirm(self):
        ok, score, _ = C.title_compare(
            "Stance and engagement in doctoral viva examinations",
            ["Stance and engagement: a model of interaction in academic discourse"])
        self.assertFalse(ok)
        self.assertLess(score, 0.9)

    def test_subtitle_missing_on_one_side(self):
        ok, _, how = C.title_compare("Genre analysis", ["Genre analysis: English in academic and research settings"])
        self.assertTrue(ok)
        self.assertEqual(how, "main title equal")
        ok, _, how = C.title_compare("Genre analysis: English in academic and research settings", ["Genre analysis"])
        self.assertTrue(ok)

    def test_both_subtitles_differing_does_not_confirm(self):
        ok, _, _ = C.title_compare("Power: a radical view", ["Power: its forms and its limits in modern societies"])
        self.assertFalse(ok)

    def test_different_volume_number_is_a_different_work(self):
        ok, _, _ = C.title_compare("Studies in the history of ideas, part 1", ["Studies in the history of ideas, part 2"])
        self.assertFalse(ok)

    def test_retracted_prefix_and_markup_stripped(self):
        self.assertEqual(C.clean_markup("RETRACTED: Ti<sub>3</sub>C<sub>2</sub> films"), "Ti3C2 films")


class TestAuthorsAndYear(unittest.TestCase):
    def rec(self, authors, year=2004, title="Metadiscourse in academic writing: a reappraisal"):
        return C.Record("Crossref", title, None, authors, [year], ["Applied Linguistics"], [], "journal-article",
                        "10.1093/applin/25.2.156", "https://doi.org/10.1093/applin/25.2.156")

    def ref(self, **kw):
        base = dict(id="1", authors=["Hyland", "Tse"], year=2004, title="Metadiscourse in academic writing: a reappraisal",
                    container="Applied Linguistics", kind="article")
        base.update(kw)
        return C.Ref(**base)

    def test_missing_coauthor_is_a_difference_never_a_failure(self):
        ev = C.evaluate(self.ref(), self.rec(["Hyland"]))
        self.assertTrue(ev.confirms())
        self.assertTrue(any("record lists only Hyland" in d and "Tse" in d for d in ev.differences), ev.differences)

    def test_first_author_absent_fails(self):
        ev = C.evaluate(self.ref(authors=["Swales"]), self.rec(["Hyland"]))
        self.assertFalse(ev.author_ok)
        self.assertFalse(ev.confirms())

    def test_year_within_one(self):
        ev = C.evaluate(self.ref(year=2005), self.rec(["Hyland"], 2004))
        self.assertTrue(ev.year_ok)
        self.assertTrue(any(d.startswith("year:") for d in ev.differences))
        ev = C.evaluate(self.ref(year=2003), self.rec(["Hyland"], 2004))
        self.assertTrue(ev.year_ok)
        ev = C.evaluate(self.ref(year=2006), self.rec(["Hyland"], 2004))
        self.assertFalse(ev.year_ok)
        self.assertFalse(ev.confirms())

    def test_container_difference_is_shown(self):
        ev = C.evaluate(self.ref(container="Journal of Pragmatics"), self.rec(["Hyland"]))
        self.assertTrue(ev.confirms())
        self.assertTrue(any(d.startswith("container:") for d in ev.differences))


class TestFlows(unittest.TestCase):
    def test_doi_confirmed_with_differences_and_stands_clean(self):
        doi = "10.1093/applin/25.2.156"
        item = crossref_item("Metadiscourse in Academic Writing: A Reappraisal", ["Hyland"], 2004,
                             "Applied Linguistics", doi=doi)
        canned = dict([cr_doi(doi, item)])
        canned["https://api.openalex.org/works/doi:"] = (200, {"id": "W1", "is_retracted": False})
        ref = C.Ref(id="1", authors=["Hyland", "Tse"], year=2004, title="Metadiscourse in academic writing: a reappraisal",
                    container="Applied Linguistics", kind="article", doi=doi)
        res = C.check_reference(ref, ctx_for(canned))
        self.assertEqual(res.verdict, "confirmed_with_differences")
        self.assertIn("record lists only Hyland", res.exists)
        self.assertEqual(res.stands, f"no notice recorded in Crossref and OpenAlex on {TODAY}")
        self.assertTrue(any(u.startswith("https://api.crossref.org/works/10.1093") for u in res.evidence))

    def test_identifier_points_elsewhere(self):
        doi = "10.5555/abc"
        item = crossref_item("Soil moisture dynamics in semi-arid grasslands", ["Okafor"], 2011, doi=doi)
        canned = dict([cr_doi(doi, item)])
        canned.update(EMPTY_SEARCHES)
        ref = C.Ref(id="2", authors=["Hyland"], year=2004, title="Metadiscourse in academic writing", kind="article",
                    doi=doi)
        res = C.check_reference(ref, ctx_for(canned))
        self.assertEqual(res.verdict, "identifier_points_elsewhere")
        self.assertIn("Soil moisture dynamics", res.exists)
        self.assertIn("Metadiscourse in academic writing", res.exists)
        self.assertEqual(res.stands, "not checked (not confirmed)")

    def test_identifier_does_not_resolve(self):
        doi = "10.9999/none"
        base = "https://api.crossref.org/works/" + C.doi_path(doi)
        canned = {base: (404, "Resource not found."),
                  "https://api.datacite.org/dois/": (404, {"errors": []}),
                  "https://doi.org/api/handles/": (404, {"responseCode": 100})}
        canned.update(EMPTY_SEARCHES)
        ref = C.Ref(id="3", authors=["X"], year=2020, title="Some title here", kind="article", doi=doi)
        res = C.check_reference(ref, ctx_for(canned))
        self.assertEqual(res.verdict, "identifier_does_not_resolve")
        self.assertIn("identifier does not resolve", res.exists)

    def test_datacite_fallback_resolves(self):
        doi = "10.5281/zenodo.1"
        canned = {"https://api.crossref.org/works/": (404, "Resource not found."),
                  "https://api.datacite.org/dois/": (200, {"data": {"attributes": {
                      "doi": doi, "titles": [{"title": "A dataset about things"}], "publicationYear": 2020,
                      "creators": [{"familyName": "Lee"}], "publisher": "Zenodo"}}})}
        canned["https://api.openalex.org/works/doi:"] = (404, {})
        ref = C.Ref(id="4", authors=["Lee"], year=2020, title="A dataset about things", kind="report", doi=doi)
        res = C.check_reference(ref, ctx_for(canned))
        self.assertEqual(res.verdict, "confirmed")
        self.assertIn("DataCite", res.exists)

    def test_not_the_book_for_a_crossref_book_review(self):
        review = crossref_item("Genre analysis: English in academic and research settings", ["Bhatia"], 1991,
                               "English for Specific Purposes", typ="book-review", doi="10.1/rev")
        canned = dict(EMPTY_SEARCHES)
        canned["https://api.crossref.org/works?query"] = (200, {"message": {"items": [review]}})
        ref = C.Ref(id="5", authors=["Swales"], year=1990, title="Genre analysis",
                    subtitle="English in academic and research settings", container="Cambridge University Press",
                    kind="book")
        res = C.check_reference(ref, ctx_for(canned))
        self.assertNotIn(res.verdict, ("confirmed", "confirmed_with_differences"))
        self.assertIn("not the book", res.exists)

    def test_book_confirmed_by_open_library(self):
        doc = {"key": "/works/OL1W", "title": "Genre analysis", "subtitle": "English in academic and research settings",
               "author_name": ["John Swales"], "first_publish_year": 1990, "publish_year": [1990, 1991, 2005],
               "publisher": ["Cambridge University Press"], "isbn": ["0521328691"]}
        canned = dict(EMPTY_SEARCHES)
        canned["https://openlibrary.org/search.json"] = (200, {"docs": [doc]})
        ref = C.Ref(id="6", authors=["Swales"], year=1990, title="Genre analysis",
                    subtitle="English in academic and research settings", container="Cambridge University Press",
                    kind="book")
        fetcher = StubFetcher(canned)
        res = C.check_reference(ref, C.Ctx(fetcher, TODAY))
        self.assertEqual(res.verdict, "confirmed")
        self.assertIn("Open Library", res.exists)
        self.assertEqual(res.stands, "not checked (no identifier)")
        self.assertTrue(fetcher.calls[0].startswith("https://openlibrary.org/search.json"))  # books: Open Library first
        # stopped at the first confirmed match; the only further call is the book-DOI search for Stands
        self.assertEqual(len(fetcher.calls), 2)
        self.assertTrue(fetcher.calls[1].startswith("https://api.crossref.org/works?query"))
        self.assertIn("no abstract in Crossref or OpenAlex", C.render_md([res], "Reach: x"))

    def test_not_found_names_the_nearest_record(self):
        other = crossref_item("Stance and engagement: a model of interaction in academic discourse", ["Hyland"], 2005,
                              "Discourse Studies", doi="10.1/near")
        canned = dict(EMPTY_SEARCHES)
        canned["https://api.crossref.org/works?query"] = (200, {"message": {"items": [other]}})
        ref = C.Ref(id="7", authors=["Hyland"], year=2005,
                    title="Stance and engagement in doctoral viva examinations", kind="article")
        res = C.check_reference(ref, ctx_for(canned))
        self.assertEqual(res.verdict, "not_found")
        self.assertIn("not found, nearest record named", res.exists)
        self.assertIn("a model of interaction", res.exists)
        self.assertIn("https://doi.org/10.1/near", res.exists)

    def test_rate_limit_is_never_not_found(self):
        canned = {"https://api.crossref.org/works?query": (429, "slow down"),
                  "https://api.openalex.org/works?search": (429, "slow down"),
                  "https://api.semanticscholar.org/": (429, "slow down")}
        ref = C.Ref(id="8", authors=["Hyland"], year=2005, title="Some real looking title", kind="article")
        res = C.check_reference(ref, ctx_for(canned))
        self.assertEqual(res.verdict, "rate_limited")
        self.assertNotIn("not found", res.exists)

    def test_network_error_is_its_own_outcome(self):
        ref = C.Ref(id="9", authors=["Hyland"], year=2005, title="Some real looking title", kind="article")
        res = C.check_reference(ref, ctx_for({}))
        self.assertEqual(res.verdict, "network_error")
        self.assertNotIn("not found", res.exists)

    def test_semantic_scholar_429_does_not_block_a_not_found(self):
        canned = dict(EMPTY_SEARCHES)
        canned["https://api.semanticscholar.org/graph/v1/paper/search/match"] = (429, "slow down")
        ref = C.Ref(id="10", authors=["Hyland"], year=2005, title="Some real looking title", kind="article")
        res = C.check_reference(ref, ctx_for(canned))
        self.assertEqual(res.verdict, "not_found")
        self.assertTrue(any("Semantic Scholar: rate-limited" in c for c in res.could_not_check))

    def test_thesis_without_url_cannot_be_checked(self):
        ref = C.Ref(id="11", authors=["Novak"], year=2019, title="A thesis on things", kind="thesis")
        res = C.check_reference(ref, ctx_for({}))
        self.assertEqual(res.verdict, "cannot_check")

    def test_web_page_title_compared(self):
        page = "<html><head><title>Guidance on source checking | Example University Library</title></head></html>"
        canned = {"https://example.org/guide": (200, page)}
        ref = C.Ref(id="12", authors=[], year=2022, title="Guidance on source checking", kind="web",
                    url="https://example.org/guide")
        res = C.check_reference(ref, ctx_for(canned))
        self.assertEqual(res.verdict, "confirmed_with_differences")
        blocked = {"https://example.org/guide": (200, "<title>Just a moment...</title>")}
        res = C.check_reference(ref, ctx_for(blocked))
        self.assertEqual(res.verdict, "cannot_check")
        gone = {"https://example.org/guide": (404, "")}
        self.assertEqual(C.check_reference(ref, ctx_for(gone)).verdict, "identifier_does_not_resolve")

    def test_isbn_checksum(self):
        self.assertTrue(C.isbn_valid("0-521-32869-1"))
        self.assertFalse(C.isbn_valid("0-521-32869-2"))
        ref = C.Ref(id="13", authors=["Swales"], year=1990, title="Genre analysis", kind="book", isbn="0-521-32869-2")
        res = C.check_reference(ref, ctx_for(dict(EMPTY_SEARCHES)))
        self.assertEqual(res.verdict, "identifier_does_not_resolve")


class TestStands(unittest.TestCase):
    NOTICE = {"DOI": "10.1016/s0140-6736(10)60175-4", "type": "retraction", "label": "Retraction",
              "source": "publisher", "updated": {"date-parts": [[2010, 2, 6]]}}

    def test_retraction_mapping(self):
        n = C.crossref_notices([self.NOTICE, {"type": "correction", "DOI": "10.1/c", "source": "publisher",
                                              "updated": {"date-parts": [[2011]]}},
                                {"type": "expression_of_concern", "DOI": "10.1/e", "updated": {"date-parts": [[2012, 5]]}},
                                {"type": "new_version", "DOI": "10.1/v"}])
        self.assertEqual([x["status"] for x in n], ["retracted", "corrected", "expression of concern"])
        self.assertEqual(n[0]["date"], "2010-02-06")
        self.assertEqual(n[2]["date"], "2012-05")

    def test_stands_from_stub_record(self):
        doi = "10.1016/S0140-6736(97)11096-0"
        item = crossref_item("RETRACTED: Ileal-lymphoid-nodular hyperplasia, non-specific colitis, and pervasive "
                             "developmental disorder in children", ["Wakefield"], 1998, "The Lancet", doi=doi,
                             updated_by=[self.NOTICE])
        canned = dict([cr_doi(doi, item)])
        canned["https://api.openalex.org/works/doi:"] = (200, {"is_retracted": True})
        ref = C.Ref(id="1", authors=["Wakefield"], year=1998, kind="article", doi=doi, container="The Lancet",
                    title="Ileal-lymphoid-nodular hyperplasia, non-specific colitis, and pervasive developmental "
                          "disorder in children")
        res = C.check_reference(ref, ctx_for(canned))
        self.assertEqual(res.verdict, "confirmed")  # the RETRACTED: prefix is not a title difference
        self.assertTrue(res.stands.startswith("retracted"), res.stands)
        self.assertIn("2010-02-06", res.stands)
        self.assertIn("https://doi.org/10.1016/s0140-6736(10)60175-4", res.stands)

    def test_no_notice_exact_string(self):
        self.assertEqual(C.stands_text([], False, ["Crossref", "OpenAlex"], [], TODAY),
                         f"no notice recorded in Crossref and OpenAlex on {TODAY}")
        partial = C.stands_text([], None, ["Crossref"], ["OpenAlex: rate-limited"], TODAY)
        self.assertNotEqual(partial, f"no notice recorded in Crossref and OpenAlex on {TODAY}")
        self.assertIn("OpenAlex: rate-limited", partial)

    def test_no_identifier_not_checked(self):
        rec = C.Record("Crossref", "T", doi="10.1/zzz")
        ctx = ctx_for({})
        ref = C.Ref(id="1", authors=["A"], title="T")
        tr = C.Trace(ctx.fetcher)
        self.assertEqual(C.stands_for_result(ctx, tr, ref, rec, "confirmed", None), "not checked (no identifier)")


class TestTextsAndBooks(unittest.TestCase):
    def test_rebuild_abstract_out_of_order_positions(self):
        inv = {"world.": [4], "Hello": [0], "again": [3], "big": [1, 5], "new": [2]}
        self.assertEqual(C.rebuild_abstract(inv), "Hello big new again world. big")
        self.assertIsNone(C.rebuild_abstract({}))
        self.assertIsNone(C.rebuild_abstract(None))

    def test_jats_strip(self):
        raw = ("<jats:title>Abstract</jats:title><jats:p>Studies of <jats:italic>stance</jats:italic> in "
               "H<jats:sub>2</jats:sub>O &amp; ice.</jats:p><jats:p>Second paragraph.</jats:p>")
        self.assertEqual(C.strip_jats(raw), "Abstract Studies of stance in H2O & ice. Second paragraph.")
        self.assertIsNone(C.strip_jats("  "))

    def test_source_text_prefers_openalex_then_crossref(self):
        doi = "10.1/abs"
        oa = {"abstract_inverted_index": {"Second": [1], "First": [0]}, "open_access": {"oa_url": "https://oa.example/x.pdf"}}
        canned = {C.openalex_doi_url(doi): (200, oa), "https://api.crossref.org/works/": (200, {"message": {
            "abstract": "<jats:p>From Crossref.</jats:p>"}})}
        tr = C.Trace(StubFetcher(canned))
        t = C.source_text(tr, doi)
        self.assertEqual(t["text"], "First Second")
        self.assertIn("OpenAlex", t["source"])
        self.assertEqual(t["oa_url"], "https://oa.example/x.pdf")
        canned[C.openalex_doi_url(doi)] = (200, {"abstract_inverted_index": None, "open_access": {"oa_url": None}})
        t = C.source_text(C.Trace(StubFetcher(canned)), doi)
        self.assertEqual(t["text"], "From Crossref.")
        self.assertIn("Crossref", t["source"])
        canned["https://api.crossref.org/works/"] = (200, {"message": {}})
        t = C.source_text(C.Trace(StubFetcher(canned)), doi)
        self.assertIsNone(t["text"])

    def test_texts_section_is_verbatim_and_complete(self):
        doi = "10.1093/applin/25.2.156"
        item = crossref_item("Metadiscourse in Academic Writing: A Reappraisal", ["Hyland"], 2004, "Applied Linguistics",
                             doi=doi)
        canned = dict([cr_doi(doi, item)])
        canned[C.openalex_doi_url(doi)] = (200, {"is_retracted": False, "open_access": {"oa_url": "https://oa.example/h.pdf"},
                                                 "abstract_inverted_index": {"invented": [1], "An": [0], "claim.": [2]}})
        ref = C.Ref(id="7", authors=["Hyland"], year=2004, title="Metadiscourse in academic writing: a reappraisal",
                    kind="article", doi=doi)
        ctx = ctx_for(canned)
        res = C.check_reference(ref, ctx)
        md = C.render_md([res], "Reach: x")
        self.assertIn("Texts for the Supports column:", md)
        self.assertIn("[7] source: OpenAlex abstract_inverted_index", md)
        self.assertIn("open access: https://oa.example/h.pdf", md)
        self.assertIn("An invented claim.", md)        # the source's own words are not altered
        self.assertEqual(json.loads(C.render_json([res]))[0]["text"]["text"], "An invented claim.")
        self.assertEqual(len([c for c in ctx.fetcher.calls if c.startswith("https://api.openalex.org/works/doi:")]), 1)

    def test_book_gets_its_doi_from_a_crossref_book_record(self):
        doc = {"key": "/works/OL2W", "title": "Wissenschaftliche Textkompetenz", "author_name": ["Ingrid Steinhoff"],
               "first_publish_year": 2007, "publisher": ["Max Niemeyer Verlag"]}
        bdoi = "10.1515/9783110973389"
        book = crossref_item("Wissenschaftliche Textkompetenz", ["Steinhoff"], 2012, typ="monograph", doi=bdoi,
                             publisher="Walter de Gruyter GmbH")
        article = crossref_item("Wissenschaftliche Textkompetenz", ["Steinhoff"], 2007, "Some Journal", doi="10.1/art")
        canned = dict(EMPTY_SEARCHES)
        canned["https://openlibrary.org/search.json"] = (200, {"docs": [doc]})
        canned["https://api.crossref.org/works?query"] = (200, {"message": {"items": [article, book]}})
        canned.update(dict([cr_doi(bdoi, book)]))
        canned["https://api.openalex.org/works/doi:"] = (200, {"is_retracted": False})
        ref = C.Ref(id="8", authors=["Steinhoff"], year=2007, title="Wissenschaftliche Textkompetenz",
                    container="Max Niemeyer Verlag", kind="book")
        res = C.check_reference(ref, ctx_for(canned))
        self.assertEqual(res.verdict, "confirmed")
        self.assertIn("Open Library", res.exists)
        self.assertTrue(res.stands.startswith(f"no notice recorded in Crossref and OpenAlex on {TODAY}"), res.stands)
        self.assertIn(bdoi, res.stands)
        self.assertNotIn("10.1/art", res.stands)     # the journal-article candidate is never used
        self.assertIn("title and first-author search", res.stands)

    def test_book_step_ignores_a_review_and_a_failed_title_rule(self):
        doc = {"key": "/works/OL3W", "title": "Genre analysis", "author_name": ["John Swales"], "first_publish_year": 1990,
               "publisher": ["Cambridge University Press"]}
        review = crossref_item("Genre analysis", ["Bhatia"], 1991, typ="book-review", doi="10.1/rev")
        other = crossref_item("Genre analysis in business communication textbooks", ["Swales"], 1990, typ="book",
                              doi="10.1/other")
        canned = dict(EMPTY_SEARCHES)
        canned["https://openlibrary.org/search.json"] = (200, {"docs": [doc]})
        canned["https://api.crossref.org/works?query"] = (200, {"message": {"items": [review, other]}})
        ref = C.Ref(id="9", authors=["Swales"], year=1990, title="Genre analysis", kind="book")
        res = C.check_reference(ref, ctx_for(canned))
        self.assertEqual(res.stands, "not checked (no identifier)")
        self.assertTrue(any("Stands for the book" in c for c in res.could_not_check))


class TestHttpLayer(unittest.TestCase):
    def test_429_retries_once_then_rate_limited(self):
        f = StubFetcher({"https://x.test/a": [(429, "", 2.0), (429, "", 2.0)]})
        r = f.get("https://x.test/a")
        self.assertEqual(r.kind, C.RATE)
        self.assertEqual(len(f.calls), 2)
        self.assertEqual(f.slept[0], 2.0)

    def test_429_then_ok(self):
        f = StubFetcher({"https://x.test/a": [(429, ""), (200, "{}")]})
        self.assertEqual(f.get("https://x.test/a").kind, C.OK)

    def test_kinds(self):
        f = StubFetcher({"https://x.test/404": (404, ""), "https://x.test/403": (403, ""),
                         "https://x.test/500": (500, "")})
        self.assertEqual(f.get("https://x.test/404").kind, C.NOTFOUND)
        self.assertEqual(f.get("https://x.test/403").kind, C.REFUSED)
        self.assertEqual(f.get("https://x.test/500").kind, C.NETERR)
        self.assertEqual(f.get("https://x.test/unknown").kind, C.NETERR)

    def test_dead_host_skipped_after_three(self):
        f = StubFetcher({})
        for _ in range(3):
            f.get("https://dead.test/x")
        before = len(f.calls)
        r = f.get("https://dead.test/y")
        self.assertEqual(r.kind, C.NETERR)
        self.assertEqual(len(f.calls), before)

    def test_user_agent(self):
        self.assertEqual(StubFetcher().user_agent, "hallucination-check/1.0 (mailto:t@example.org)")
        self.assertEqual(C.Fetcher().user_agent, "hallucination-check/1.0")

    def test_cache_hit_expiry_and_no_error_caching(self):
        with tempfile.TemporaryDirectory() as d:
            now = [1000.0]
            cache = C.Cache(Path(d) / "c.json", clock=lambda: now[0])
            f = StubFetcher({"https://x.test/ok": (200, "{}"), "https://x.test/nf": (404, ""),
                             "https://x.test/rl": (429, "")}, cache=cache)
            f.get("https://x.test/ok")
            f.get("https://x.test/ok")
            self.assertEqual(f.calls.count("https://x.test/ok"), 1)
            f.get("https://x.test/rl")
            self.assertNotIn("https://x.test/rl", cache.data)
            f.get("https://x.test/nf")
            now[0] += 2 * 86400
            self.assertIsNone(cache.get("https://x.test/nf"))       # 404s live one day
            self.assertIsNotNone(cache.get("https://x.test/ok"))    # successes live seven
            now[0] += 6 * 86400
            self.assertIsNone(cache.get("https://x.test/ok"))
            cache.save()
            self.assertTrue((Path(d) / "c.json").exists())


class TestParserAndOutput(unittest.TestCase):
    def test_text_parser(self):
        r = C.parse_text_line("1. Hyland, K., & Tse, P. (2004). Metadiscourse in academic writing: A reappraisal. "
                              "Applied Linguistics, 25(2), 156-177. https://doi.org/10.1093/applin/25.2.156", 1)
        self.assertEqual(r.parsed_by, "script")
        self.assertEqual(r.authors, ["Hyland", "Tse"])
        self.assertEqual(r.year, 2004)
        self.assertEqual(r.doi, "10.1093/applin/25.2.156")
        self.assertEqual(r.title, "Metadiscourse in academic writing: A reappraisal")
        self.assertEqual(r.kind, "article")
        b = C.parse_text_line("Swales, J. M. (1990). Genre analysis: English in academic and research settings. "
                              "Cambridge University Press.", 2)
        self.assertEqual(b.kind, "book")
        self.assertEqual(b.container, "Cambridge University Press")
        self.assertEqual(b.authors, ["Swales"])

    def test_doi_cleaning_keeps_balanced_parentheses(self):
        self.assertEqual(C.clean_doi("https://doi.org/10.1016/S0140-6736(97)11096-0."), "10.1016/S0140-6736(97)11096-0")
        self.assertEqual(C.clean_doi("doi:10.1/abc)."), "10.1/abc")

    def test_forbidden_strings_never_printed(self):
        doi = "10.1/odd"
        item = crossref_item("Fabricated results, hallucinated sources and invented data: not retracted", ["Odd"], 2020,
                             "Journal", doi=doi)
        canned = dict([cr_doi(doi, item)])
        canned["https://api.openalex.org/works/doi:"] = (200, {"is_retracted": False})
        ref = C.Ref(id="1", authors=["Odd"], year=2020, kind="article", doi=doi,
                    title="Fabricated results, hallucinated sources and invented data: not retracted")
        ctx = ctx_for(canned)
        res = C.check_reference(ref, ctx)
        md = C.render_md([res], C.reach_line(ctx.fetcher, "probe skipped"))
        js = C.render_json([res])
        for out in (md, js):
            for bad in ("fabricated", "hallucinated", "invented", "not retracted"):
                self.assertNotIn(bad, out.lower())
        self.assertIn("[term removed]", md)

    def test_markdown_layout(self):
        ctx = ctx_for({})
        ref = C.Ref(id="a1", authors=["Hyland"], year=2005, title="Some title", kind="article")
        res = C.check_reference(ref, ctx)
        md = C.render_md([res], C.reach_line(ctx.fetcher, "probe skipped"))
        lines = md.splitlines()
        self.assertTrue(lines[0].startswith("Reach:"))
        self.assertEqual(lines[2], "| # | Reference as cited | Exists | Stands | Evidence |")
        self.assertIn("Could not check:", md)
        self.assertNotIn("—", md)
        self.assertNotIn("not retracted", md.lower())

    def test_json_is_a_list(self):
        ctx = ctx_for({})
        res = C.check_reference(C.Ref(id="a1", authors=["H"], year=2005, title="Some title", kind="article"), ctx)
        data = json.loads(C.render_json([res]))
        self.assertIsInstance(data, list)
        self.assertEqual(data[0]["id"], "a1")
        for k in ("verdict", "exists", "stands", "evidence", "could_not_check"):
            self.assertIn(k, data[0])

    def test_ref_from_dict_tolerant(self):
        r = C.Ref.from_dict({"id": 3, "authors": "Hyland; Tse", "year": "2004", "title": "T", "doi": "doi:10.1/x."}, 1)
        self.assertEqual((r.id, r.authors, r.year, r.doi, r.kind), ("3", ["Hyland", "Tse"], 2004, "10.1/x", "article"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
