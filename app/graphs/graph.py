from langgraph.graph import StateGraph,END
from graphs.models.schema import State 
from graphs.nodes.doctor import help_query

def build_graph():
    graph = StateGraph(State)
    graph.add_node("DOCTOR", help_query)
    graph.set_conditional_entry_point("DOCTOR")
    graph.add_edge("DOCTOR", END)
    return graph.compile()

