import json
import os
from typing import Any, Dict, List, Optional

from google import genai
from google.genai import types

from app.config import get_settings


class GeminiAPIError(Exception):
    """Raised when Gemini is unconfigured or returns an API error."""

    def __init__(self, message: str, status_code: int = 503):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class GeminiClientService:
    """Wrapper around the official Google Gen AI SDK (`google-genai`)."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        settings = get_settings()
        self.api_key = (api_key if api_key is not None else settings.gemini_api_key or os.getenv("GEMINI_API_KEY", "")).strip()
        self.model = (model if model is not None else settings.gemini_model or os.getenv("GEMINI_MODEL", "gemini-3.8-flash")).strip()

    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key != "your_gemini_api_key_here")

    def _get_client(self) -> genai.Client:
        if not self.is_configured():
            raise GeminiAPIError(
                "GEMINI_API_KEY is not configured. Set a valid Gemini API key in backend/.env to run AI reasoning and tool selection.",
                status_code=503,
            )
        return genai.Client(api_key=self.api_key)

    def _candidate_models(self) -> List[str]:
        candidates = [self.model]
        for fallback in ("gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.5-flash"):
            if fallback not in candidates:
                candidates.append(fallback)
        return candidates

    def _call_with_fallback(self, client: genai.Client, contents: str, config: types.GenerateContentConfig):
        last_exc: Optional[Exception] = None
        for idx, model_name in enumerate(self._candidate_models()):
            try:
                return client.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=config,
                )
            except Exception as exc:
                last_exc = exc
                msg = str(exc)
                # Only fall back on transient 503 high-demand or unavailable model responses
                if idx < len(self._candidate_models()) - 1 and ("503" in msg or "UNAVAILABLE" in msg):
                    continue
                raise
        raise last_exc  # pragma: no cover

    def generate_json(
        self,
        system_instruction: str,
        prompt: str,
        temperature: float = 0.2,
    ) -> Dict[str, Any]:
        client = self._get_client()
        try:
            response = self._call_with_fallback(
                client,
                prompt,
                types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=temperature,
                    response_mime_type="application/json",
                ),
            )
            text = (response.text or "").strip()
            if not text:
                raise GeminiAPIError("Gemini returned an empty JSON response.", status_code=502)
            return json.loads(text)
        except GeminiAPIError:
            raise
        except json.JSONDecodeError as exc:
            raise GeminiAPIError(f"Gemini returned invalid JSON output: {exc}", status_code=502) from exc
        except Exception as exc:
            raise GeminiAPIError(f"Gemini API request failed: {exc}", status_code=502) from exc

    def generate_text(
        self,
        system_instruction: str,
        prompt: str,
        temperature: float = 0.4,
    ) -> str:
        client = self._get_client()
        try:
            response = self._call_with_fallback(
                client,
                prompt,
                types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=temperature,
                ),
            )
            text = (response.text or "").strip()
            if not text:
                raise GeminiAPIError("Gemini returned an empty text response.", status_code=502)
            return text
        except GeminiAPIError:
            raise
        except Exception as exc:
            raise GeminiAPIError(f"Gemini API request failed: {exc}", status_code=502) from exc

    def select_tool_call(
        self,
        system_instruction: str,
        prompt: str,
        function_declarations: List[Dict[str, Any]],
        temperature: float = 0.1,
    ) -> Dict[str, Any]:
        """Ask Gemini to choose a tool via native Gemini Function Calling."""
        client = self._get_client()
        try:
            declarations = [
                types.FunctionDeclaration(
                    name=decl["name"],
                    description=decl["description"],
                    parameters=decl["parameters"],
                )
                for decl in function_declarations
            ]
            tool = types.Tool(function_declarations=declarations)
            response = self._call_with_fallback(
                client,
                prompt,
                types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=temperature,
                    tools=[tool],
                    tool_config=types.ToolConfig(
                        function_calling_config=types.FunctionCallingConfig(
                            mode=types.FunctionCallingConfigMode.AUTO
                        )
                    ),
                ),
            )

            function_calls = []
            if response.function_calls:
                for fc in response.function_calls:
                    function_calls.append(
                        {
                            "name": fc.name,
                            "args": dict(fc.args) if fc.args else {},
                        }
                    )
            return {
                "function_calls": function_calls,
                "text": "" if function_calls else (response.text or "").strip(),
            }
        except GeminiAPIError:
            raise
        except Exception as exc:
            raise GeminiAPIError(f"Gemini function calling failed: {exc}", status_code=502) from exc
