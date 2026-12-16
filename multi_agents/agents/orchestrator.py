import os
import time
import datetime
from langgraph.graph import StateGraph, END
# from langgraph.checkpoint.memory import MemorySaver
from .utils.views import print_agent_output
from ..memory.research import ResearchState
from .utils.utils import sanitize_filename
from .plan_review import (
    DEFAULT_MAX_PLAN_REVISIONS,
    route_human_feedback,
)
from .fact_review import (
    DEFAULT_MAX_FACT_CHECK_REVISIONS,
    MaxFactCheckRevisionsExceededError,
    route_fact_check,
)

# Import agent classes
from . import \
    WriterAgent, \
    EditorAgent, \
    PublisherAgent, \
    ResearchAgent, \
    HumanAgent, \
    FactCheckerAgent, \
    VisualizerAgent


class ChiefEditorAgent:
    """Agent responsible for managing and coordinating editing tasks."""

    def __init__(self, task: dict, websocket=None, stream_output=None, tone=None, headers=None):
        self.task = task
        self.websocket = websocket
        self.stream_output = stream_output
        self.headers = headers or {}
        self.tone = tone
        self.task_id = self._generate_task_id()
        self.output_dir = self._create_output_directory()

    def _generate_task_id(self):
        # Currently time based, but can be any unique identifier
        return int(time.time())

    def _create_output_directory(self):
        output_dir = "./outputs/" + \
            sanitize_filename(
                f"run_{self.task_id}_{self.task.get('query')[0:40].strip()}")

        os.makedirs(output_dir, exist_ok=True)
        return output_dir

    def _initialize_agents(self):
        return {
            "writer": WriterAgent(self.websocket, self.stream_output, self.headers),
            "editor": EditorAgent(self.websocket, self.stream_output, self.tone, self.headers),
            "research": ResearchAgent(self.websocket, self.stream_output, self.tone, self.headers),
            "publisher": PublisherAgent(self.output_dir, self.websocket, self.stream_output, self.headers),
            "human": HumanAgent(self.websocket, self.stream_output, self.headers),
            "fact_checker": FactCheckerAgent(self.websocket, self.stream_output, self.headers),
            "visualizer": VisualizerAgent(self.websocket, self.stream_output, self.headers)
        }

    def _create_workflow(self, agents):
        workflow = StateGraph(ResearchState)

        # Add nodes for each agent
        workflow.add_node("browser", agents["research"].run_initial_research)
        workflow.add_node("planner", agents["editor"].plan_research)
        workflow.add_node("researcher", agents["editor"].run_parallel_research)
        from .utils.plain_text_revision_router import make_guarded_writer_node
        workflow.add_node("writer", make_guarded_writer_node(agents["writer"]))
        async def checked_fact_checker(research_state):
            result = await agents["fact_checker"].run(research_state)
            # Every new audit invalidates the previous evidence verdict.
            return {
                **result,
                "evidence_verdict": "pending",
                "evidence_checked": 0,
                "evidence_findings": [],
            }

        workflow.add_node("fact_checker", checked_fact_checker)

        async def run_evidence_verifier(research_state):
            from .evidence_verifier import verify_evidence
            from .utils.evidence_gate import make_evidence_update

            result = await verify_evidence(research_state)

            # V1.0.2 evidence diagnostics:
            # Log status/reason, never API keys or evidence quotations.
            from urllib.parse import urlsplit

            before = research_state.get(
                "fact_check_revision_count", 0
            )

            if isinstance(result, dict):
                print(
                    "[EVIDENCE_DIAG] "
                    f"verdict={result.get('evidence_verdict')} "
                    f"checked={result.get('evidence_checked')} "
                    f"revision_before={before}",
                    flush=True,
                )

                findings = result.get("evidence_findings")
                if isinstance(findings, list):
                    for index, item in enumerate(findings, 1):
                        if not isinstance(item, dict):
                            continue

                        url = str(
                            item.get("evidence_url") or ""
                        )

                        try:
                            host = urlsplit(url).hostname or "-"
                        except ValueError:
                            host = "<invalid-url>"

                        claim = " ".join(
                            str(item.get("claim") or "").split()
                        )[:120]

                        reason = " ".join(
                            str(item.get("reason") or "").split()
                        )[:240]

                        print(
                            f"[EVIDENCE_DIAG] #{index} "
                            f"status={item.get('status')} "
                            f"host={host} "
                            f"claim={claim!r} "
                            f"reason={reason!r}",
                            flush=True,
                        )

            update = make_evidence_update(
                research_state, result
            )

            print(
                "[EVIDENCE_DIAG] revision_after="
                f"{update.get('fact_check_revision_count', before)}",
                flush=True,
            )

            return update

        workflow.add_node(
            "evidence_verifier", run_evidence_verifier
        )
        async def guarded_visualizer(research_state):
            from .utils.structured_fact_audit import (
                require_approved_audit,
            )
            require_approved_audit(research_state)
            from .utils.evidence_gate import require_approved_evidence
            require_approved_evidence(research_state)
            return await agents["visualizer"].run(research_state)

        workflow.add_node("visualizer", guarded_visualizer)
        from .utils.publisher_preflight import make_publisher_guard
        workflow.add_node(
            "publisher",
            make_publisher_guard(agents["publisher"]),
        )
        workflow.add_node("human", agents["human"].review_plan)

        # Add edges
        self._add_workflow_edges(workflow)

        return workflow

    def _add_workflow_edges(self, workflow):
        workflow.add_edge('browser', 'planner')
        workflow.add_edge('planner', 'human')
        workflow.add_edge('researcher', 'writer')
        workflow.add_edge('writer', 'fact_checker')
        workflow.add_edge('visualizer', 'publisher')
        workflow.set_entry_point("browser")
        workflow.add_edge('publisher', END)

        # Human loop: exact "no" approval (human agent) + bounded plan revisions
        # via plan_review.route_human_feedback (task.max_plan_revisions).
        workflow.add_conditional_edges(
            'human',
            self._route_human_feedback,
            {"accept": "researcher", "revise": "planner"},
        )

        # Fact-checker loop — bounded via task.max_fact_check_revisions
        workflow.add_conditional_edges(
            'fact_checker',
            self._route_fact_check,
            {"accept": "evidence_verifier", "revise": "writer"}
        )

        workflow.add_conditional_edges(
            'evidence_verifier',
            self._route_fact_check,
            {"accept": "visualizer", "revise": "writer"}
        )

    def _route_human_feedback(self, review):
        """Route human plan feedback; force-accept after max_plan_revisions.

        ``route_human_feedback`` raises when the configured ceiling is exceeded.
        For the graph edge we treat that as accept so the run proceeds to
        research instead of dying at LangGraph's default recursion_limit.
        """
        from .plan_review import MaxPlanRevisionsExceededError

        max_plan_revisions = self.task.get(
            "max_plan_revisions", DEFAULT_MAX_PLAN_REVISIONS)
        try:
            return route_human_feedback(review, max_plan_revisions)
        except MaxPlanRevisionsExceededError:
            return "accept"

    def _route_fact_check(self, state):
        """Fail closed when the revision ceiling is exceeded."""
        max_revisions = self.task.get(
            "max_fact_check_revisions",
            DEFAULT_MAX_FACT_CHECK_REVISIONS,
        )
        return route_fact_check(state, max_revisions)

    def init_research_team(self):
        """Initialize and create a workflow for the research team."""
        agents = self._initialize_agents()
        return self._create_workflow(agents)

    async def _log_research_start(self):
        message = f"Starting the research process for query '{self.task.get('query')}'..."
        if self.websocket and self.stream_output:
            await self.stream_output("logs", "starting_research", message, self.websocket)
        else:
            print_agent_output(message, "MASTER")

    async def run_research_task(self, task_id=None):
        """
        Run a research task with the initialized research team.

        Args:
            task_id (optional): The ID of the task to run.

        Returns:
            The result of the research task.
        """
        research_team = self.init_research_team()
        chain = research_team.compile()

        await self._log_research_start()

        config = {
            "configurable": {
                "thread_id": task_id,
                "thread_ts": datetime.datetime.utcnow()
            }
        }

        result = await chain.ainvoke({"task": self.task}, config=config)
        return result
