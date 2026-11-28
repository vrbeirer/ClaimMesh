from hashlib import sha256

from langgraph.graph import END, START, StateGraph

from app.graph.nodes.extractor import clean_post_text
from app.graph.state import GraphState
from app.schemas.agents import MAX_CLAIMS


MAX_RETRIES = 2


def build_graph(extract, research, verify, critique):
    graph = StateGraph(GraphState)

    def extract_node(state):
        return {"claims": extract(state["raw_text"]).claims, "final_output": []}

    def next_claim(state):
        index = len(state["final_output"])
        return {"current_claim": state["claims"][index], "retry_count": 0, "feedback": ""}

    def research_node(state):
        prior = state["research_results"].evidence if state["retry_count"] else []
        post = clean_post_text(state["raw_text"])
        account = state.get("account")
        scope = f"account:{account}" if account else f"public:{sha256(post.encode()).hexdigest()}"
        result = research(state["current_claim"], state["retry_count"], state["feedback"], prior, scope, post)
        if state["retry_count"]:
            by_url = {item.url: item for item in state["research_results"].evidence}
            by_url.update((item.url, item) for item in result.evidence)
            result = result.model_copy(update={"evidence": list(by_url.values())})
        return {"research_results": result}

    def verify_node(state):
        return {"verdict": verify(state["current_claim"], state["research_results"], state["feedback"])}

    def critic_node(state):
        decision = critique(state["current_claim"], state["research_results"], state["verdict"])
        return {"critique": decision}

    def after_critic(state):
        # The edge owns the cap even if the model approves on the last pass.
        if state["retry_count"] >= MAX_RETRIES:
            return "finalize"
        return "finalize" if state["critique"].approved else "retry"

    def retry(state):
        return {"retry_count": state["retry_count"] + 1, "feedback": state["critique"].feedback}

    def finalize(state):
        entry = state["verdict"].model_dump(mode="json", exclude={"reasoning"})
        if state["retry_count"] >= MAX_RETRIES and (not state["critique"].approved or not entry["sources"]):
            entry.update(verdict="unverified", confidence=0.0)
        entry.update(claim=state["current_claim"], retries_used=state["retry_count"])
        return {"final_output": [*state["final_output"], entry]}

    def after_claim(state):
        return "next_claim" if len(state["final_output"]) < len(state["claims"]) else END

    def start(state):
        return after_claim(state) if "claims" in state else "extractor"

    graph.add_node("extractor", extract_node)
    graph.add_node("next_claim", next_claim)
    graph.add_node("research", research_node)
    graph.add_node("verifier", verify_node)
    graph.add_node("critic", critic_node)
    graph.add_node("retry", retry)
    graph.add_node("finalize", finalize)
    graph.add_conditional_edges(START, start)
    graph.add_conditional_edges("extractor", after_claim)
    graph.add_edge("next_claim", "research")
    graph.add_edge("research", "verifier")
    graph.add_edge("verifier", "critic")
    graph.add_conditional_edges("critic", after_critic)
    graph.add_edge("retry", "research")
    graph.add_conditional_edges("finalize", after_claim)
    return graph.compile().with_config(recursion_limit=2 + MAX_CLAIMS * (5 + 4 * MAX_RETRIES))
