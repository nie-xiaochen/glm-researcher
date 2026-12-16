"""Command-line and programmatic research entry points."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import uuid

DEFAULT_TASK = Path(__file__).with_name("task.json")
EXAMPLE_TASK = Path(__file__).with_name("task.example.json")


def configure_environment():
    from dotenv import load_dotenv
    load_dotenv()
    if os.environ.get("MONOCLE_TRACING", "").strip().lower() in ("1", "true", "yes", "on"):
        _exporters = os.environ.get("MONOCLE_EXPORTERS", "").strip() or "file"
        _allowed = ("file", "console", "okahu", "s3", "blob", "gcs")
        _selected = [e.strip() for e in _exporters.split(",") if e.strip()]
        _unknown = [e for e in _selected if e not in _allowed]
        if _unknown:
            raise ValueError(
                f"MONOCLE_EXPORTERS has unknown exporter(s): {', '.join(_unknown)}. "
                f"Allowed: {', '.join(_allowed)}."
            )
        if "okahu" in _selected and not os.environ.get("OKAHU_API_KEY"):
            raise ValueError("Monocle 'okahu' exporter is selected but OKAHU_API_KEY is not set.")
        try:
            from monocle_apptrace import setup_monocle_telemetry
        except ImportError as exc:
            raise RuntimeError(
                "MONOCLE_TRACING is enabled but monocle_apptrace is not installed. "
                'Install the "monocle" extra: pip install -e ".[monocle]".'
            ) from exc
        setup_monocle_telemetry(workflow_name="gpt-researcher", monocle_exporters_list=_exporters)
    if os.environ.get("LANGCHAIN_API_KEY"):
        os.environ["LANGCHAIN_TRACING_V2"] = "true"


def open_task(path=None, query=None):
    """Load a task, apply environment overrides and validate the workflow contract."""
    path = Path(path) if path is not None else DEFAULT_TASK
    if not path.exists() and path == DEFAULT_TASK:
        path = EXAMPLE_TASK
    with path.open(encoding="utf-8") as stream:
        task = json.load(stream)
    if not isinstance(task, dict):
        raise ValueError("Task must be a JSON object")
    if query is not None:
        task["query"] = query
    if not isinstance(task.get("query"), str) or not task["query"].strip():
        raise ValueError("Task query must be non-empty")
    task["query"] = task["query"].strip()
    strategic = os.getenv("STRATEGIC_LLM")
    if strategic:
        task["model"] = strategic.split(":", 1)[-1]
    if not isinstance(task.get("model"), str) or not task["model"].strip():
        raise ValueError("Configure task.model or STRATEGIC_LLM")
    for key, default, minimum in (("max_sections", 3, 1),
                                  ("max_plan_revisions", 3, 0),
                                  ("max_draft_revisions", 3, 0),
                                  ("max_fact_check_revisions", 3, 0)):
        value = task.setdefault(key, default)
        if type(value) is not int or value < minimum:
            raise ValueError(f"{key} must be an integer >= {minimum}")
    formats = task.setdefault("publish_formats", {"markdown": True})
    if not isinstance(formats, dict) or formats.get("markdown") is not True:
        raise ValueError("publish_formats.markdown must be true for citation tracing")
    task.setdefault("source", "web")
    task.setdefault("include_human_feedback", False)
    task.setdefault("follow_guidelines", True)
    task.setdefault("guidelines", [])
    task.setdefault("verbose", True)
    return task


async def run_research_task(query, websocket=None, stream_output=None, tone=None,
                            headers=None, task_path=None):
    configure_environment()
    task = open_task(task_path, query=query)
    from multi_agents.agents import ChiefEditorAgent
    chief_editor = ChiefEditorAgent(task, websocket, stream_output, tone, headers)
    result = await chief_editor.run_research_task(task_id=str(uuid.uuid4()))
    if websocket and stream_output:
        await stream_output("logs", "research_report", result, websocket)
    return result


async def main(task_path=None, query=None):
    configure_environment()
    task = open_task(task_path, query=query)
    from multi_agents.agents import ChiefEditorAgent
    editor = ChiefEditorAgent(task)
    return await editor.run_research_task(task_id=str(uuid.uuid4()))


def cli():
    parser = argparse.ArgumentParser(description="Evidence-verified multi-agent research")
    parser.add_argument("--task", type=Path, help="JSON task configuration")
    parser.add_argument("--query", help="Override the research topic")
    args = parser.parse_args()
    asyncio.run(main(args.task, args.query))


if __name__ == "__main__":
    cli()
