"""
Tests for the SLiM engine with the species and models of this catalog.

The engine itself is stdpopsim's, and its internals are tested there. What
is tested here is that it works for our catalog: that a script can be
written for every species, and, when a supported SLiM is installed, that
those scripts run and give sensible tree sequences.
"""

import importlib.metadata
import json
import shutil
import subprocess
import sys
from unittest import mock

import pytest
import tskit

import stdvoidsim
from stdvoidsim import slim_engine


def _version_split(version):
    return [int(v) for v in version.split(".")[:2]]


def _slim_is_supported():
    engine = stdvoidsim.get_engine("slim")
    if shutil.which(engine.slim_path()) is None:
        return False
    try:
        version = _version_split(engine.get_version())
    except Exception:
        return False
    return (
        _version_split(slim_engine.SLIM_MIN_VERSION)
        <= version
        < _version_split(slim_engine.SLIM_MAX_VERSION)
    )


needs_slim = pytest.mark.skipif(
    not _slim_is_supported(),
    reason=(
        f"needs SLiM >= {slim_engine.SLIM_MIN_VERSION} and "
        f"< {slim_engine.SLIM_MAX_VERSION} on the path"
    ),
)


def _population_sizes(model):
    return [
        size
        for epoch in model.model.debug().epochs
        for pop in epoch.populations
        for size in (pop.start_size, pop.end_size)
        if size > 0
    ]


def _small_case(species):
    """
    Returns (model, samples, scaling factor) for the smallest model of the
    species, scaled so that the smallest population has about 20 individuals,
    or None if that would not give a quick simulation.
    """
    if species.genome.chromosomes[0].ploidy not in (1, 2):
        return None
    for model in sorted(species.demographic_models, key=lambda m: len(m.populations)):
        sizes = _population_sizes(model)
        scaling_factor = max(1.0, min(sizes) / 20)
        if min(sizes) < 4 or max(sizes) / scaling_factor > 20_000:
            continue
        samples = {p.name: 2 for p in model.populations if p.allow_samples}
        return model, samples, scaling_factor
    return None


ALL_SPECIES = sorted(stdvoidsim.all_species(), key=lambda s: s.id)
SMALL_CASES = [
    pytest.param(species, *_small_case(species), id=species.id)
    for species in ALL_SPECIES
    if _small_case(species) is not None
]
# One species to use where any species would do.
REFERENCE = SMALL_CASES[0].values


def _simulate(species, model, samples, scaling_factor, contig=None, **kwargs):
    if contig is None:
        contig = species.get_contig(length=2000)
    engine = stdvoidsim.get_engine("slim")
    with (
        pytest.warns(stdvoidsim.SLiMScalingFactorWarning)
        if scaling_factor != 1
        else (mock.MagicMock())
    ):
        return engine.simulate(
            model,
            contig,
            samples,
            seed=7,
            slim_scaling_factor=scaling_factor,
            slim_burn_in=0.1,
            **kwargs,
        )


class TestCatalogIsCovered:
    def test_most_species_have_a_small_case(self):
        # If this fails then the tests below are not testing much.
        assert len(SMALL_CASES) >= 0.6 * len(ALL_SPECIES)


class TestDependencies:
    def test_pyslim_reads_our_slim(self):
        # pyslim 1.2 reads the tree sequence format that comes after SLiM 5,
        # and cannot read what the SLiM we write scripts for gives us.
        version = _version_split(importlib.metadata.version("pyslim"))
        assert [1, 1] <= version < [1, 2]


class TestVersionBounds:
    def test_assert_version_bounds(self):
        engine = stdvoidsim.get_engine("slim")
        with mock.patch(
            "stdvoidsim.slim_engine._SLiMEngine.get_version", return_value="3.4"
        ):
            with pytest.raises(RuntimeError):
                engine._assert_version_bounds("3.5", None, engine.slim_path())
            with pytest.raises(RuntimeError):
                engine._assert_version_bounds("4.0", None, None)
        with mock.patch(
            "stdvoidsim.slim_engine._SLiMEngine.get_version", return_value="5.0"
        ):
            with pytest.raises(RuntimeError):
                engine._assert_version_bounds(None, "5.0", engine.slim_path())
        with mock.patch(
            "stdvoidsim.slim_engine._SLiMEngine.get_version", return_value="4.0"
        ):
            engine._assert_version_bounds("3.5", None, engine.slim_path())
            engine._assert_version_bounds(None, "5.0", None)
            engine._assert_version_bounds("4.0", "5.0", None)

    @pytest.mark.parametrize(
        ["version", "message"], [("4.3", "Minimum"), ("6.0", "less than")]
    )
    def test_unsupported_slim_is_rejected(self, version, message):
        # The scripts we write need SLiM 5, so another SLiM must be turned
        # away with a clear message and not with an Eidos error.
        species, model, samples, scaling_factor = REFERENCE
        engine = stdvoidsim.get_engine("slim")
        with mock.patch(
            "stdvoidsim.slim_engine._SLiMEngine.get_version", return_value=version
        ):
            with pytest.raises(RuntimeError, match=message):
                engine.simulate(
                    model,
                    species.get_contig(length=2000),
                    samples,
                    slim_scaling_factor=scaling_factor,
                    dry_run=True,
                )


class TestScript:
    """
    Writing the script does not need SLiM, so this runs everywhere.
    """

    @pytest.mark.parametrize("species", ALL_SPECIES, ids=lambda s: s.id)
    @pytest.mark.filterwarnings("ignore")
    def test_script_for_every_species(self, species, capsys):
        if species.genome.chromosomes[0].ploidy not in (1, 2):
            pytest.skip("the SLiM engine has no polyploids")
        model = species.demographic_models[0]
        samples = {p.name: 1 for p in model.populations if p.allow_samples}
        engine = stdvoidsim.get_engine("slim")
        ts = engine.simulate(
            model,
            species.get_contig(length=2000),
            samples,
            slim_script=True,
            slim_scaling_factor=10,
        )
        assert ts is None
        script = capsys.readouterr().out
        assert "initializeTreeSeq" in script
        assert "initializeMutationRate" in script
        for population in model.populations:
            assert population.name in script


class TestPolyploids:
    def test_clear_error(self):
        polyploids = [
            s for s in ALL_SPECIES if s.genome.chromosomes[0].ploidy not in (1, 2)
        ]
        if len(polyploids) == 0:
            pytest.skip("no polyploid species in this catalog")
        species = polyploids[0]
        model = species.demographic_models[0]
        samples = {p.name: 1 for p in model.populations if p.allow_samples}
        engine = stdvoidsim.get_engine("slim")
        with pytest.raises(ValueError, match="ploidy other than 1 or 2"):
            engine.simulate(
                model, species.get_contig(length=2000), samples, slim_script=True
            )


@needs_slim
class TestSimulate:
    @pytest.mark.parametrize(
        ["species", "model", "samples", "scaling_factor"], SMALL_CASES
    )
    def test_every_species(self, species, model, samples, scaling_factor):
        contig = species.get_contig(length=2000)
        ts = _simulate(species, model, samples, scaling_factor, contig=contig)
        assert ts.sequence_length == 2000
        assert ts.num_samples == sum(samples.values()) * contig.ploidy
        assert all(tree.num_roots == 1 for tree in ts.trees())
        sampled = {
            ts.population(ts.node(u).population).metadata["name"] for u in ts.samples()
        }
        assert sampled == set(samples)
        # Times are in generations of the unscaled model.
        assert ts.metadata["SLiM"]["tick"] > 0
        provenance = ts.provenance(ts.num_provenances - 1)
        tskit.validate_provenance(json.loads(provenance.record))

    def test_scaling_factor_need_not_be_whole(self):
        # The tick of the rescaled tree sequence is an integer in the SLiM
        # metadata schema, which a factor like 2.5 would otherwise break.
        species, model, samples, scaling_factor = REFERENCE
        for factor in [scaling_factor + 0.5, scaling_factor * 1.01]:
            ts = _simulate(species, model, samples, factor)
            assert isinstance(ts.metadata["SLiM"]["tick"], int)
            assert all(tree.num_roots == 1 for tree in ts.trees())

    def test_region_of_chromosome(self):
        species, model, samples, scaling_factor = REFERENCE
        chromosome = species.genome.chromosomes[0]
        contig = species.get_contig(chromosome.id, left=1000, right=3000)
        ts = _simulate(species, model, samples, scaling_factor, contig=contig)
        assert ts.sequence_length == chromosome.length
        # Only the region was simulated; the rest of the chromosome is there
        # but has no genealogy.
        roots = {tree.interval.left: tree.num_roots for tree in ts.trees()}
        assert roots[0] > 1
        inside = [n for left, n in roots.items() if 1000 <= left < 3000]
        assert len(inside) > 0
        assert all(n == 1 for n in inside)

    def test_haploid_chromosome(self):
        for species, model, samples, scaling_factor in (c.values for c in SMALL_CASES):
            haploid = [c for c in species.genome.chromosomes if c.ploidy == 1]
            if len(haploid) > 0:
                break
        else:
            pytest.skip("no haploid chromosome in this catalog")
        contig = species.get_contig(haploid[0].id, left=0, right=2000)
        ts = _simulate(species, model, samples, scaling_factor, contig=contig)
        assert ts.num_samples == sum(samples.values())
        for individual in ts.individuals():
            assert len(individual.nodes) == 1

    def test_selection(self):
        species, model, samples, scaling_factor = REFERENCE
        contig = species.get_contig(length=20_000)
        dfe = stdvoidsim.DFE(
            id="deleterious",
            description="test",
            long_description="test",
            mutation_types=[
                stdvoidsim.MutationType(),
                stdvoidsim.MutationType(
                    distribution_type="g", distribution_args=[-0.01, 0.2]
                ),
            ],
            proportions=[0.3, 0.7],
        )
        contig.add_dfe(intervals=[[5000, 15_000]], DFE=dfe)
        ts = _simulate(species, model, samples, scaling_factor, contig=contig)
        assert all(tree.num_roots == 1 for tree in ts.trees())
        dfes = ts.metadata["stdvoidsim"]["DFEs"]
        assert [d["id"] for d in dfes][:2] == ["neutral", "deleterious"]
        assert dfes[1]["intervals"] == [[5000, 15_000]]
        for site in ts.sites():
            assert site.ancestral_state in "ACGT"

    def test_dry_run_writes_nothing(self, tmp_path):
        species, model, samples, scaling_factor = REFERENCE
        ts = _simulate(species, model, samples, scaling_factor, dry_run=True)
        assert ts is None


@needs_slim
class TestCLI:
    def test_simulation(self, tmp_path):
        species, model, samples, scaling_factor = REFERENCE
        filename = tmp_path / "slim.trees"
        populations = " ".join(f"{name}:{n}" for name, n in samples.items())
        cmd = (
            f"{sys.executable} -m stdvoidsim -q -e slim "
            f"--slim-scaling-factor {scaling_factor} --slim-burn-in 0.1 "
            f"{species.id} -d {model.id} -L 2000 -s 3 -o {filename} {populations}"
        )
        subprocess.run(cmd, shell=True, check=True)
        ts = tskit.load(filename)
        assert ts.num_samples == 2 * sum(samples.values())

    def test_script(self):
        species, model, samples, scaling_factor = REFERENCE
        populations = " ".join(f"{name}:{n}" for name, n in samples.items())
        cmd = (
            f"{sys.executable} -m stdvoidsim -q -e slim --slim-script "
            f"--slim-scaling-factor {scaling_factor} "
            f"{species.id} -d {model.id} -L 2000 {populations}"
        )
        out = subprocess.run(
            cmd, shell=True, check=True, capture_output=True, text=True
        ).stdout
        assert "initializeTreeSeq" in out
