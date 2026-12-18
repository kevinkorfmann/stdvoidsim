"""
Tests for the cache management code.
"""

import os
import pathlib
import tempfile
import tarfile

import appdirs
import pytest

import stdvoidsim
from stdvoidsim import utils
import tests


class TestSetCacheDir(tests.CacheWritingTest):
    """
    Tests the set_cache_dir function.
    """

    paths = ["/somefile", "/some/other/file/", "relative/path", "relative/path/"]

    def test_paths(self):
        for test in self.paths:
            stdvoidsim.set_cache_dir(test)
            assert stdvoidsim.get_cache_dir() == pathlib.Path(test)
            stdvoidsim.set_cache_dir(pathlib.Path(test))
            assert stdvoidsim.get_cache_dir() == pathlib.Path(test)

    def test_none(self):
        stdvoidsim.set_cache_dir(None)
        cache_dir = pathlib.Path(appdirs.user_cache_dir("stdvoidsim", "popgensims"))
        assert stdvoidsim.get_cache_dir() == cache_dir

    def test_environment_var(self):
        try:
            for test in self.paths:
                os.environ["STDVOIDSIM_CACHE"] = test
                stdvoidsim.set_cache_dir()
                assert stdvoidsim.get_cache_dir() == pathlib.Path(test)
        finally:
            os.environ.pop("STDVOIDSIM_CACHE")

    def test_inherited_environment_var(self):
        # STDPOPSIM_CACHE was the only name that worked up to 0.1; it is
        # still read, but our own name takes precedence.
        try:
            os.environ["STDPOPSIM_CACHE"] = "/old/path"
            stdvoidsim.set_cache_dir()
            assert stdvoidsim.get_cache_dir() == pathlib.Path("/old/path")
            os.environ["STDVOIDSIM_CACHE"] = "/new/path"
            stdvoidsim.set_cache_dir()
            assert stdvoidsim.get_cache_dir() == pathlib.Path("/new/path")
        finally:
            os.environ.pop("STDPOPSIM_CACHE")
            os.environ.pop("STDVOIDSIM_CACHE", None)


class TestCachedData(tests.CacheWritingTest):
    def test_caching(self):
        for extract in (True, False):
            with tempfile.TemporaryDirectory() as tmpdir:
                tmpdir = pathlib.Path(tmpdir)
                with utils.cd(tmpdir):
                    filename = "test.foo"
                    with open(filename, "w") as f:
                        print("foo", file=f)
                    tar = tmpdir / "test.tgz"
                    with tarfile.open(tar, "w:gz") as tf:
                        tf.add(filename)

                sha256 = utils.sha256(tar)
                cache = stdvoidsim.CachedData(
                    namespace="test",
                    url=tar.resolve().as_uri(),
                    sha256=sha256,
                    extract=extract,
                )
                assert not (cache.is_cached())
                assert not (cache.is_valid())
                cache.download()
                assert cache.is_cached()
                assert cache.is_valid()

                # try to download with incorrect checksum
                cache.sha256 = "1234"
                assert cache.is_cached()
                assert not (cache.is_valid())
                with pytest.raises(ValueError):
                    # checksum mismatch
                    cache.download()
                assert not (cache.is_cached())
                assert not (cache.is_valid())

                # fix the checksum and download again
                cache.sha256 = sha256
                cache.download()
                assert cache.is_cached()
                assert cache.is_valid()

    def test_multiple_threads_downloading(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = pathlib.Path(tmpdir)
            with utils.cd(tmpdir):
                filename = "test.foo"
                with open(filename, "w") as f:
                    print("foo", file=f)
                tar = tmpdir / "test.tgz"
                with tarfile.open(tar, "w:gz") as tf:
                    tf.add(filename)

            cache = stdvoidsim.CachedData(
                namespace="test",
                url=tar.resolve().as_uri(),
                sha256=utils.sha256(tar),
                extract=True,
            )
            cache.download()
            # Trick the download code into thinking there's several happening
            # concurrently
            cache.is_cached = lambda: False
            with pytest.warns(UserWarning, match="multiple processes downloading"):
                cache.download()
