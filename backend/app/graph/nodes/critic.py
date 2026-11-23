from app.schemas.agents import Critique


def critique(generate, claim, evidence, verdict):
    return generate("critic", "Check that cited evidence independently supports the verdict, confidence, "
                    "and reasoning for this exact claim. Reject weak reasoning or low confidence and "
                    "identify the evidence needed on the next search.",
                    {"claim": claim, **evidence.model_dump(mode="json"), "assessment": verdict.model_dump(mode="json")},
                    Critique)
