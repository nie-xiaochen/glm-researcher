"""Public agent interfaces, loaded on demand."""
from importlib import import_module

_EXPORTS = {'ResearchAgent': '.agents', 'WriterAgent': '.agents', 'PublisherAgent': '.agents', 'ReviserAgent': '.agents', 'ReviewerAgent': '.agents', 'EditorAgent': '.agents', 'ChiefEditorAgent': '.agents', 'DraftState': '.memory', 'ResearchState': '.memory'}
__all__ = list(_EXPORTS)


def __getattr__(name):
    if name not in _EXPORTS:
        raise AttributeError(name)
    value = getattr(import_module(_EXPORTS[name], __name__), name)
    globals()[name] = value
    return value
