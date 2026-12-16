"""Public agent interfaces, loaded on demand."""
from importlib import import_module

_EXPORTS = {'ResearchAgent': '.researcher', 'WriterAgent': '.writer', 'PublisherAgent': '.publisher', 'ReviserAgent': '.reviser', 'ReviewerAgent': '.reviewer', 'EditorAgent': '.editor', 'HumanAgent': '.human', 'FactCheckerAgent': '.fact_checker', 'VisualizerAgent': '.visualizer', 'ChiefEditorAgent': '.orchestrator'}
__all__ = list(_EXPORTS)


def __getattr__(name):
    if name not in _EXPORTS:
        raise AttributeError(name)
    value = getattr(import_module(_EXPORTS[name], __name__), name)
    globals()[name] = value
    return value
