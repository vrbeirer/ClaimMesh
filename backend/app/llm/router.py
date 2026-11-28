import logging
import os
from time import monotonic

import groq
import instructor
from google import genai
from instructor.v2.core.errors import InstructorRetryException
from openai import APIError as OpenAIAPIError, OpenAI

from app.llm.messages import model_messages
from app.llm.primary import GroqCoolingDown, Primary

GEMINI_MODEL = "gemini-3.1-flash-lite"
OPENROUTER_MODEL = "inclusionai/ling-3.2-flash:free"
NVIDIA_MODEL = "nvidia/nemotron-3.5-bolt-e4b"


def redact_instructor_errors(record):
    if record.levelno >= logging.WARNING:
        # Provider errors can include generated text or the original request.
        record.msg = "Structured model response attempt failed"
        record.args = ()
        record.exc_info = None
        record.exc_text = None
    return True


logging.getLogger("instructor.v2.retry").addFilter(redact_instructor_errors)


class Router:
    def __init__(self):
        self.primary = Primary()
        self.backup = None
        self.last_resort = None
        self.nvidia = None
        self.gemini_cooldowns = {}
        self.openrouter_cooldowns = {}

    def generate(self, agent, prompt, payload, schema):
        try:
            return self.primary.generate(agent, prompt, payload, schema)
        except (groq.APIError, GroqCoolingDown, InstructorRetryException) as primary_error:
            failure = primary_error
            gemini_key = os.getenv("GEMINI_API_KEY")
            gemini_model = os.getenv(f"GEMINI_MODEL_{agent.upper()}") or os.getenv("GEMINI_MODEL") or GEMINI_MODEL
            openrouter_key = os.getenv("OPENROUTER_API_KEY")
            openrouter_model = os.getenv("OPENROUTER_MODEL") or OPENROUTER_MODEL
            nvidia_key = os.getenv("NVIDIA_API_KEY")
            messages = model_messages(prompt, payload)
            if gemini_key and monotonic() >= self.gemini_cooldowns.get(gemini_model, 0):
                try:
                    return self.generate_with_gemini(agent, schema, messages, gemini_key, gemini_model)
                except (genai.errors.APIError, InstructorRetryException) as exc:
                    failure = exc
                    cause = exc
                    while cause and not isinstance(cause, genai.errors.APIError):
                        cause = cause.__cause__
                    if not cause or cause.code in {429, 500, 502, 503, 504}:
                        self.gemini_cooldowns[gemini_model] = monotonic() + 30
                    logging.getLogger(__name__).warning("Gemini request failed agent=%s", agent)
            if openrouter_key:
                if openrouter_model.endswith(":free") or openrouter_model == "openrouter/free":
                    if monotonic() >= self.openrouter_cooldowns.get(openrouter_model, 0):
                        try:
                            return self.generate_with_openrouter(agent, schema, messages, openrouter_key, openrouter_model)
                        except (OpenAIAPIError, InstructorRetryException) as exc:
                            failure = exc
                            self.openrouter_cooldowns[openrouter_model] = monotonic() + 30
                            logging.getLogger(__name__).warning("OpenRouter request failed agent=%s", agent)
                else:
                    logging.getLogger(__name__).warning("OpenRouter skipped because its configured model is not a free variant")
            if nvidia_key:
                return self.generate_with_nvidia(agent, schema, messages, nvidia_key, os.getenv("NVIDIA_MODEL") or NVIDIA_MODEL)
            raise failure

    def generate_with_gemini(self, agent, schema, messages, key, model):
        if self.backup is None:
            self.backup = instructor.from_genai(
                genai.Client(api_key=key, http_options={"timeout": 10000}),
                mode=instructor.Mode.JSON,
            )
        logging.getLogger(__name__).info("LLM request provider=gemini agent=%s model=%s", agent, model)
        thinking = {"thinking_config": {"thinking_level": "MINIMAL"}} if model == GEMINI_MODEL else {}
        return self.backup.chat.completions.create(
            model=model, response_model=schema, max_retries=1, messages=messages,
            max_tokens=1024 if len(messages[-1]["content"]) < 500 else 2048,
            **thinking,
        )

    def generate_with_openrouter(self, agent, schema, messages, key, model):
        if self.last_resort is None:
            self.last_resort = instructor.from_openrouter(
                OpenAI(api_key=key, base_url="https://openrouter.ai/api/v1", max_retries=0, timeout=12),
                mode=instructor.Mode.JSON_SCHEMA,
            )
        logging.getLogger(__name__).info("LLM request provider=openrouter agent=%s model=%s", agent, model)
        return self.last_resort.chat.completions.create(
            model=model, response_model=schema, max_retries=1, messages=messages, max_tokens=2048,
            extra_body={"provider": {"require_parameters": True}},
        )

    def generate_with_nvidia(self, agent, schema, messages, key, model):
        if self.nvidia is None:
            self.nvidia = instructor.from_openai(
                OpenAI(api_key=key, base_url="https://integrate.api.nvidia.com/v1", max_retries=0, timeout=12),
                mode=instructor.Mode.JSON_SCHEMA,
            )
        logging.getLogger(__name__).info("LLM request provider=nvidia agent=%s model=%s", agent, model)
        return self.nvidia.chat.completions.create(
            model=model, response_model=schema, max_retries=1, messages=messages, max_tokens=2048,
        )
