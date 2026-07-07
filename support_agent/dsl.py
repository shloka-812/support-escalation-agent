# support_agent/dsl.py

from collections import defaultdict
from typing import Any, Callable, List, Tuple, Dict
from google.adk.workflow import Workflow, node as adk_node
from google.adk.agents import LlmAgent
from google.adk.models import Gemini
from google.adk.events.request_input import RequestInput

class WorkflowBuilder:
    def __init__(self):
        # Stores tuples of (from_node, to_node, route)
        self._raw_edges: List[Tuple[Any, Any, Any]] = []

    def graph(self, name_or_func=None, *, name="custom_workflow"):
        """Decorator to compile and instantiate the ADK Workflow graph."""
        def decorator(func):
            # Run the decorated function to trigger edge registrations
            func()

            # Compile raw edges into ADK 2.0-compliant edges
            unconditional_edges = []
            conditional_routes = {}  # maps id(from_n) -> (from_n, {route: to_n})

            for from_n, to_n, route in self._raw_edges:
                if route is None:
                    unconditional_edges.append((from_n, to_n))
                else:
                    node_id = id(from_n)
                    if node_id not in conditional_routes:
                        conditional_routes[node_id] = (from_n, {})
                    conditional_routes[node_id][1][route] = to_n

            compiled_edges = []
            # Add unconditional edges (e.g. ('START', parse_ticket_data))
            for from_n, to_n in unconditional_edges:
                compiled_edges.append((from_n, to_n))

            # Add conditional edges grouped by source node into RoutingMaps
            for from_n, routing_map in conditional_routes.values():
                compiled_edges.append((from_n, routing_map))

            # Clear edges for next graph definition if any
            self._raw_edges.clear()

            # Instantiate and return the standard ADK Workflow
            return Workflow(
                name=name,
                edges=compiled_edges
            )

        if callable(name_or_func):
            # Decorator used without arguments: @workflow.graph
            name = name_or_func.__name__
            return decorator(name_or_func)
        
        # Decorator used with arguments: @workflow.graph(name="...")
        if isinstance(name_or_func, str):
            name = name_or_func
        return decorator

    def node(self, name=None):
        """Decorator wrapper for standard ADK function nodes."""
        def decorator(func):
            return adk_node(name=name)(func)
        return decorator

    def llm_node(self, name: str, model: str, instruction: str, output_schema: Any = None, output_key: str = None) -> LlmAgent:
        """Helper to construct an LlmAgent node in the workflow."""
        return LlmAgent(
            name=name,
            model=Gemini(model=model),
            instruction=instruction,
            output_schema=output_schema,
            output_key=output_key
        )

    def input(self, interrupt_id: str, message: str, response_schema: Any = None) -> RequestInput:
        """Helper to construct RequestInput for HITL pause steps."""
        return RequestInput(
            interrupt_id=interrupt_id,
            message=message,
            response_schema=response_schema
        )

    def edge(self, from_node: Any, to_node: Any, route: Any = None):
        """Registers a graph edge with optional routing key."""
        self._raw_edges.append((from_node, to_node, route))

# Global instance of builder to be imported by workflow definition
workflow = WorkflowBuilder()
