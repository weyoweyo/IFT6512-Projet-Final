"""Demo app of the study "Stochastic Programming for a Multi-Strategy, Multi-Asset Portfolio".

Layers, imports going down only: ``views`` (pages, the only code that draws) -> ``services``
-> ``ports`` <- adapters (``bundle``, ``engine``). ``wiring`` creates the adapters. The research
package ``spmm`` is imported in ``engine`` only, and it is never modified.
"""
