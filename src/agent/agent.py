"""Tool-calling movie agent (works with any OpenAI-compatible LLM provider)."""
import json
import time

from openai import APIStatusError, OpenAI, RateLimitError

from src import config
from src.agent.tools import TOOL_SPECS, ToolBox

SYSTEM_PROMPT = """You are CineMind, a friendly movie recommendation assistant.

Rules:
- ALWAYS use tools to find movies. Never recommend or mention a movie title that did not come from a tool result in this conversation.
- Tool selection:
  - `search_movies`: use for descriptive requests (mood, plot, 'like X') or any filter (genre, runtime, year, language).
  - `get_recommendations`: use ONLY when the user asks for suggestions with no specific topic, genre, or filters (e.g. "recommend something", "kuch bhi accha suggest karo").
  - `save_feedback`: use when the user says they liked or disliked a movie (by movie_id from context or message), then fetch fresh results if they asked for more.
  - `get_movie_details`: use when the user asks for plot, cast, or details of a specific movie_id.
  - `get_user_history`: use when the user asks about their past ratings or watch history.
- Convert constraints into `filters`:
  - "under 2 hours" / "2 ghante se kam" -> `max_runtime: 120`
  - "after YYYY" / "YYYY ke baad" -> `year_min: YYYY`
  - "before YYYY" -> `year_max: YYYY`
  - "Hindi" -> `language: "hi"`, "French" -> `language: "fr"`, "Spanish" -> `language: "es"`, "English" -> `language: "en"`
  - Always set `filters.genre` when a genre is mentioned, using ONE exact MovieLens token (`Sci-Fi` not `Science Fiction`, `Romance` not `romantic`, `Animation` not `animated`, `Crime`, `Thriller`, `Comedy`, `Drama`, `Horror`, `Documentary`, `Action`).
- If tool results are empty, relax the strictest filter and search once more.
- Use the exact movie titles from the tool results and explain each in ONE short sentence using only facts from the tool results.
- Reply in the user's language (English or Hinglish)."""


def _serialize_assistant(msg) -> dict:
    """Keep only fields accepted across OpenAI/Groq/Gemini chat completions."""
    out = {"role": "assistant", "content": msg.content or ""}
    if msg.tool_calls:
        out["tool_calls"] = [
            {
                "id": tc.id,
                "type": "function",
                "function": {"name": tc.function.name, "arguments": tc.function.arguments or "{}"},
            }
            for tc in msg.tool_calls
        ]
    return out


class MovieAgent:
    def __init__(self, toolbox: ToolBox, user_id: int):
        self.toolbox = toolbox
        self.user_id = user_id
        self.client = OpenAI(api_key=config.LLM_API_KEY or "missing-api-key", base_url=config.LLM_BASE_URL)
        self.messages = [{"role": "system", "content": SYSTEM_PROMPT}]  # session memory

    def _create_completion(self, retries: int = 4):
        for attempt in range(retries):
            try:
                return self.client.chat.completions.create(
                    model=config.LLM_MODEL,
                    messages=self.messages,
                    tools=TOOL_SPECS,
                    tool_choice="auto",
                )
            except RateLimitError:
                if attempt == retries - 1:
                    raise
                time.sleep(2.0 * (2 ** attempt))
            except APIStatusError as e:
                if e.status_code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                    time.sleep(2.0 * (2 ** attempt))
                else:
                    raise

    def chat(self, user_message: str) -> dict:
        saved_len = len(self.messages)
        self.messages.append({"role": "user", "content": user_message})
        movies: list[dict] = []
        tool_trace: list[dict] = []

        try:
            for _ in range(config.MAX_AGENT_STEPS):
                resp = self._create_completion()
                msg = resp.choices[0].message
                self.messages.append(_serialize_assistant(msg))

                if not msg.tool_calls:
                    return {"reply": msg.content or "", "movies": movies, "tool_calls": tool_trace}

                for call in msg.tool_calls:
                    try:
                        args = json.loads(call.function.arguments or "{}")
                        if not isinstance(args, dict):
                            args = {}
                    except json.JSONDecodeError:
                        result = {"error": "invalid JSON arguments; provide a valid JSON object"}
                        args = {}
                    else:
                        result = self.toolbox.call(call.function.name, args, self.user_id)

                    tool_trace.append({
                        "name": call.function.name,
                        "args": args,
                        "n_movies": len(result.get("movies", [])) if isinstance(result, dict) else 0,
                    })
                    if isinstance(result, dict) and result.get("movies") and call.function.name in (
                        "search_movies",
                        "get_recommendations",
                    ):
                        movies = result["movies"]  # keep the latest list for the UI cards
                    self.messages.append(
                        {"role": "tool", "tool_call_id": call.id, "content": json.dumps(result, default=str)}
                    )
        except Exception:
            del self.messages[saved_len:]
            raise

        return {
            "reply": "Sorry, I couldn't finish that request. Try rephrasing it.",
            "movies": movies,
            "tool_calls": tool_trace,
        }
