"""Simulated keypad adapter. All inputs are synthetic."""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph


class Call(TypedDict, total=False):
    visit: str
    key: str
    simulate_timeout: bool
    prompt: str
    response: str
    route: str


def dial(state: Call):
    if state.get("simulate_timeout"):
        raise TimeoutError("Injected fault: mock gateway timed out before connecting")
    return {
        "prompt": "Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule."
    }


def classify(state: Call):
    route, reply = {
        "1": ("details", "Thank you for confirming."),
        "2": ("cancel", "Your visit is cancelled."),
        "3": ("details", "Let's find a different time."),
        "": ("retry", "No answer. Hold the slot for a retry."),
    }.get(state["key"], ("invalid", "That key isn't valid. Please choose 1, 2 or 3."))
    return {"route": route, "response": reply}


def ask(state: Call):
    return {
        "response": state["response"]
        + " What is the appliance problem, nearest landmark and preferred time?"
    }


def build():
    graph = StateGraph(Call)
    graph.add_node("mock_gateway", dial)
    graph.add_node("interpret_key", classify)
    graph.add_node("request_details", ask)
    graph.add_edge(START, "mock_gateway")
    graph.add_edge("mock_gateway", "interpret_key")
    graph.add_conditional_edges(
        "interpret_key",
        lambda s: s["route"],
        {"details": "request_details", "cancel": END, "invalid": END, "retry": END},
    )
    graph.add_edge("request_details", END)
    return graph.compile()
