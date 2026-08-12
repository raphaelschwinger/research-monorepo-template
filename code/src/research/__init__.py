"""Experiment code for this research monorepo.

Layout:
    research.paths      locating the repo root, studies and document dirs
    research.plotting   shared matplotlib style + `save_figure` (writes provenance)
    research.tasks      runnable experiment entry points (Hydra `@hydra.main`)
    research.data       dataset / environment construction
    research.models     model definitions
    research.utils      logging, seeding, config helpers
"""

__version__ = "0.1.0"
