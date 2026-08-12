"""Dataset and environment construction.

Real datasets belong behind a Hydra-instantiable factory here (`_target_:
research.data.<something>`), so a study selects data purely through config.

Raw data itself never enters git — `data/` is gitignored. Fetch it from
HuggingFace, a bind mount, or the cluster scratch path configured in
`code/configs/paths/`.
"""
