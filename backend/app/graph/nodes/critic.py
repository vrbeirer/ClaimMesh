from app.schemas.agents import Critique


def critique(generate, claim, evidence, verdict):
    if not evidence.evidence:
        return Critique(approved=False, feedback="No usable sources found. Search official records with different terms.")
    if not verdict.sources:
        return Critique(approved=False, feedback="No retrieved source was cited. Search for a source that directly addresses the claim.")
    return generate("critic", "Check whether the cited excerpts justify the verdict and its confidence "
                    "for the exact claim. A cited authoritative account that establishes an incompatible "
                    "fact can justify false without explicitly denying the claim. Mere absence or a "
                    "different context is insufficient. Reject an unverified verdict if the supplied "
                    "evidence resolves the claim. When rejecting, explain what the verifier missed "
                    "or identify the evidence still needed.",
                    {"claim": claim, **evidence.model_dump(mode="json"), "assessment": verdict.model_dump(mode="json")},
                    Critique)
