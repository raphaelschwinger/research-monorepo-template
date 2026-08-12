"""Model definitions.

Keep models Hydra-instantiable (`_target_: research.models.<Class>`) and free
of training-loop logic, so the same model can be reused across studies and
swapped from a config override without touching code.
"""
