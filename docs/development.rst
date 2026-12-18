.. _sec_development:

===========
Development
===========

``stdvoidsim`` is a fork of
`stdpopsim <https://github.com/popsim-consortium/stdpopsim>`__. The
simulation framework (species, genomes, contigs, engines, the command-line
interface) is stdpopsim's, apart from the name of the package, and
improvements to it belong upstream: see the
`stdpopsim developer documentation <https://popsim-consortium.github.io/stdpopsim-docs/stable/development.html>`__.
What is different here is the catalog.

.. _sec_development_installation:

************
Installation
************

Clone the repository and install the package with its development
dependencies, using `uv <https://docs.astral.sh/uv/>`__:

.. code-block:: console

    $ uv sync --all-extras

or with pip:

.. code-block:: console

    $ python -m pip install -e ".[dev,docs]"

Then run the tests:

.. code-block:: console

    $ python -m pytest tests

The tests of the SLiM engine need `SLiM <https://messerlab.org/slim/>`__,
version 5.0 or later and earlier than 6.0, and are skipped without it. If
the ``slim`` on your path is some other version, point the ``SLIM``
environment variable at the right one.

The code is formatted with ``black`` and checked with ``flake8``; both are
run by ``pre-commit`` (``pre-commit install`` sets it up for every commit).

The documentation is built with ``make -C docs``. The tutorial runs the
``stdvoidsim`` command, so the package has to be installed first.

***********
The catalog
***********

Each species is a directory in ``stdvoidsim/catalog``, named by the ID of the
species, with three files:

``genome_data.py``
    The names and lengths of the chromosomes.

``species.py``
    The species itself: its name, generation time and population size, and
    the mutation rate, recombination rate and ploidy of each chromosome.

``demographic_models.py``
    The demographic models, each written as a function that returns a
    :class:`.DemographicModel` and registered with
    ``_species.add_demographic_model``.

The species definitions are written by hand, one directory per species. The species are fictional, so their parameters are invented, but
they are meant to be plausible and to be consistent with each other.

Importing ``stdvoidsim`` imports every species, so a new directory is all that is
needed to add one.

.. _sec_development_demographic_model:

Adding a demographic model
==========================

A model is added to the ``demographic_models.py`` of its species, following
the ones that are there: write a function that returns a
:class:`.DemographicModel`, and pass its result to
``_species.add_demographic_model``. Times are in generations before the
present.

Leave out the ``mutation_rate`` of the model. In stdpopsim it records the
rate that a published model was fitted with, and it overrides the rate of
the species on the command line; these models were not fitted to anything,
so they use the rate of their species.

The tests in ``tests/test_models.py`` check every model of the catalog, and
``tests/test_slim_engine.py`` runs a model of every species with SLiM.

In stdpopsim every model is implemented a second time by someone else and
the two are compared. That quality control has not been done here, which
``stdvoidsim`` says in a warning whenever a model of the catalog is used on the
command line.

.. _sec_development_dfe_model:

Adding a DFE
============

The catalog has no distributions of fitness effects. One can be made with
:class:`.DFE` and added to a contig, as in the
:ref:`tutorial <sec_tute_selection>`, or added to a species with
``_species.add_dfe`` in a ``dfes.py`` file, as in stdpopsim.

.. _sec_development_naming_conventions:

Naming conventions
==================

Species
    The ID is the first three letters of each part of the name, capitalised:
    *Dagonus hydridae* is ``DagHyd``.

Demographic models
    ``{CamelCaseName}_{number of populations}{suffix}``, for example
    ``InnsmouthDecline_1M27``. In stdpopsim the suffix is the initial of the first
    author and the year of the publication; here it is a letter and a two- or three-digit number chosen for each species.

DFEs
    ``{CamelCaseName}_{suffix}``, with the same suffix as models.

*********
Releasing
*********

The version comes from the git tag. To release, add an entry to
``CHANGELOG.rst``, then tag the commit on ``main`` and push the tag:

.. code-block:: console

    $ git tag v0.2.0
    $ git push origin v0.2.0

The ``Publish to PyPI`` workflow builds the package and uploads it. Read
the Docs builds the documentation of the tag by itself.
