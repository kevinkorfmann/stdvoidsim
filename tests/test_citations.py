"""
Test cases for methods related to citations.
"""

from unittest import mock
import urllib.error

import stdvoidsim
import pytest


class mocked_response:
    """
    This exists solely to mock out the response from the
    urllib.request call so that we can test the bibtex
    retrieval. The enter and exit methods are for calling
    it as a context manager."""

    def __init__(self, code, text):
        self.code = code
        self.text = text

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        pass

    def read(self):
        return self.text

    def close(self):
        pass


class TestFetchBibtex:
    """
    Test the fetching of bibtex files."""

    def test_get_bibtex_success(self):
        # Tests a success
        citation = stdvoidsim.Citation(doi="DOI", author="Authors", year="2000")
        with mock.patch(
            "urllib.request.urlopen",
            return_value=mocked_response(code=200, text=b"test"),
            autospec=True,
        ):
            with mock.patch("urllib.request.Request", autospec=True):
                bib = citation.fetch_bibtex()
                assert bib == "test"

    def test_get_bibtex_bad_connection(self):
        # Tests an invalid URL
        # Asserts that it raises a value error.
        citation = stdvoidsim.Citation(doi="DOI", author="Authors", year="2000")
        with pytest.raises(ValueError):
            citation.fetch_bibtex()

    def test_get_bibtex_404(self):
        # Tests a 404.  The previous URL here, http://doi.org/url-does-not-exist,
        # started just not responding.
        citation = stdvoidsim.Citation(
            doi="http://github.com/popsim-consortium/this_is_not_a_repo",
            author="Authors",
            year="2000",
        )
        with pytest.raises(urllib.error.HTTPError):
            citation.fetch_bibtex()


class TestEverythingHappensForAReason:
    """
    Test that citations have a reason.
    """

    def test_reasons_for_engine_citations(self):
        for engine in stdvoidsim.all_engines():
            for citation in engine.citations:
                assert len(citation.reasons) > 0, (
                    f"No reason given for '{citation.author}' citation "
                    f"in engine {engine.id}"
                )

    def test_reason_for_genetic_map_citations(self):
        for genetic_map in stdvoidsim.all_genetic_maps():
            for citation in genetic_map.citations:
                assert len(citation.reasons) > 0, (
                    f"No reason given for '{citation.author}' citation "
                    f"in genetic map "
                    f"{genetic_map.species.id}/{genetic_map.id}"
                )

    def test_reason_for_model_citations(self):
        for model in stdvoidsim.all_demographic_models():
            for citation in model.citations:
                assert len(citation.reasons) > 0, (
                    f"No reason given for '{citation.author}' citation "
                    f"in model {model.id}"
                )

    def test_reason_for_dfe_citations(self):
        for dfe in stdvoidsim.all_dfes():
            for citation in dfe.citations:
                assert len(citation.reasons) > 0, (
                    f"No reason given for '{citation.author}' citation "
                    f"in dfe {dfe.id}"
                )


class TestBibtexWithoutDoi:
    """
    The sources of this catalog are mostly encyclopedia pages, which Crossref
    knows nothing about, so their bibtex is written without going online.
    """

    def test_no_request_for_url(self):
        citation = stdvoidsim.Citation(
            doi="https://en.wikipedia.org/wiki/Folklore",
            author="Wikipedia contributors",
            year=2024,
        )
        with mock.patch("urllib.request.urlopen", autospec=True) as mocked:
            bib = citation.fetch_bibtex()
        mocked.assert_not_called()
        assert bib.startswith("@misc{Wikipediacontributors2024,")
        assert "\\url{https://en.wikipedia.org/wiki/Folklore}" in bib
        assert bib.endswith("}\n")

    def test_whole_catalog_offline(self):
        # No citation of the catalog may need the network unless it is a DOI.
        with mock.patch("urllib.request.urlopen", autospec=True) as mocked:
            for species in stdvoidsim.all_species():
                citations = list(species.citations) + list(species.genome.citations)
                for model in species.demographic_models:
                    citations.extend(model.citations)
                for citation in citations:
                    if "doi.org" not in citation.doi:
                        assert citation.fetch_bibtex().startswith("@misc{")
        mocked.assert_not_called()


class TestCitedReasons:
    def test_shared_source_is_kept(self):
        # A source cited for the mutation rate and for something else is
        # still cited when the model brings its own mutation rate.
        from stdvoidsim import cli

        species = next(iter(stdvoidsim.all_species()))
        contig = species.get_contig(length=1000)
        model = stdvoidsim.PiecewiseConstantSize(species.population_size)
        model.mutation_rate = 1e-8
        shared = stdvoidsim.Citation(
            doi="https://en.wikipedia.org/wiki/Shared",
            author="Shared source",
            year=2020,
            reasons={stdvoidsim.CiteReason.MUT_RATE, stdvoidsim.CiteReason.GEN_TIME},
        )
        only_rate = stdvoidsim.Citation(
            doi="https://en.wikipedia.org/wiki/Only",
            author="Rate only source",
            year=2021,
            reasons={stdvoidsim.CiteReason.MUT_RATE},
        )
        with (
            mock.patch.object(cli, "get_citations", return_value=[shared, only_rate]),
            mock.patch.object(cli.logger, "warning") as warning,
        ):
            cli.write_citations(None, model, contig, species, None)
        text = warning.call_args[0][0]
        assert "Shared source" in text
        assert stdvoidsim.CiteReason.GEN_TIME in text
        assert stdvoidsim.CiteReason.MUT_RATE not in text
        assert "Rate only source" not in text
