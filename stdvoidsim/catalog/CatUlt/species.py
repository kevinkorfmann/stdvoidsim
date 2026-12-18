"""
Species definition for Felis ultharensis (Cat of Ulthar).
Part of the stdvoidsim project -- a fictional species catalog.
"""

import stdvoidsim

from . import genome_data

# Fictional citations for stdvoidsim

_carter_et_al = stdvoidsim.Citation(
    author="Lovecraft, H.P.",
    year=1928,
    doi="https://en.wikipedia.org/wiki/Necronomicon",
    reasons={stdvoidsim.CiteReason.GEN_TIME, stdvoidsim.CiteReason.POP_SIZE},
)

_carter_genome_ref = stdvoidsim.Citation(
    author="Lovecraft, H.P.",
    year=1928,
    doi="https://en.wikipedia.org/wiki/Necronomicon",
    reasons={
        stdvoidsim.CiteReason.ASSEMBLY,
        stdvoidsim.CiteReason.MUT_RATE,
        stdvoidsim.CiteReason.REC_RATE,
    },
)

_genome_citations = [_carter_genome_ref]
_species_citations = [_carter_et_al, _carter_genome_ref]

# Chromosome-level mutation rate (~2e-8 per base per generation)
_overall_mutation_rate = 2e-8

# Chromosome-level recombination rate (~1.5e-8 per base per generation)
_overall_recombination_rate = 1.5e-8

_chromosome_names = list(genome_data.data["chromosomes"].keys())

_mutation_rate = {name: _overall_mutation_rate for name in _chromosome_names}

_recombination_rate = {name: _overall_recombination_rate for name in _chromosome_names}
# The extra-nuclear element is inherited from one parent and does not recombine.
_recombination_rate["dream_mitogenome"] = 0

# Ploidy of 2 for all chromosomes (diploid)
_ploidy = {name: 2 for name in _chromosome_names}
_ploidy["dream_mitogenome"] = 1

_genome = stdvoidsim.Genome.from_data(
    genome_data.data,
    recombination_rate=_recombination_rate,
    mutation_rate=_mutation_rate,
    ploidy=_ploidy,
    citations=_genome_citations,
)

_species = stdvoidsim.Species(
    id="CatUlt",
    ensembl_id="felis_ultharensis",
    name="Felis ultharensis",
    common_name="Cat of Ulthar",
    genome=_genome,
    generation_time=5,
    population_size=100000,
    ploidy=2,
    separate_sexes=True,
    citations=_species_citations,
)

stdvoidsim.register_species(_species)
