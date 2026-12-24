"""Python bindings for reading CalculiX FRD results."""

from importlib import import_module as _import_module

# Re-export the reader and the types registered by its pybind11 bindings.
from .pyfrd import *


def __getattr__(name):
    if name == "frd_to_vtk":
        return _import_module(".frd_to_vtk", __name__)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__():
    return sorted(set(globals()) | {"frd_to_vtk"})
