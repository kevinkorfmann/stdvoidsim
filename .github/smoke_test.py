"""
Checks an installed stdvoidsim: run from outside the repository, so that it is
the installed package that is imported.
"""

import warnings

import stdvoidsim

warnings.simplefilter("ignore")
assert "site-packages" in stdvoidsim.__file__, stdvoidsim.__file__
species = sorted(stdvoidsim.all_species(), key=lambda s: s.id)
assert len(species) > 0
checked = 0
for sp in species:
    if sp.genome.chromosomes[0].ploidy != 2:
        continue
    model = min(sp.demographic_models, key=lambda m: len(m.populations))
    sizes = [
        size
        for epoch in model.model.debug().epochs
        for pop in epoch.populations
        for size in (pop.start_size, pop.end_size)
        if size > 0
    ]
    if min(sizes) < 100 or max(sizes) > 20 * min(sizes):
        continue
    samples = {p.name: 2 for p in model.populations if p.allow_samples}
    contig = sp.get_contig(length=2000)
    for engine, kwargs in [
        ("msprime", {}),
        ("slim", {"slim_scaling_factor": min(sizes) / 20, "slim_burn_in": 0.1}),
    ]:
        ts = stdvoidsim.get_engine(engine).simulate(
            model, contig, samples, seed=1, **kwargs
        )
        assert ts.num_samples == 4 * len(samples)
        assert all(tree.num_roots == 1 for tree in ts.trees())
    checked += 1
    if checked == 3:
        break
assert checked == 3
print("stdvoidsim", stdvoidsim.__version__, "works with msprime and SLiM")
