"""Discover local allocator plugins without importing them."""
from pathlib import Path
from importlib import import_module


def available_algorithms():
    return sorted(p.stem for p in Path(__file__).parent.glob('alg_*.py')
                  if p.stem.isidentifier())


def load_algorithm(name):
    if name not in available_algorithms():
        raise ValueError(f'Unknown algorithm: {name}')
    cls = import_module(f'allocation_algorithm.{name}').Allocator
    if not all(callable(getattr(cls, method, None)) for method in
               ('allocate', 'update', 'plan', 'complete')):
        raise TypeError(f'{name} does not implement the allocator interface')
    return cls
