"""The game master agent and the NPC voice it can call.

Release v1 is the game master as first built: a careful prompt that forbids inventing
rolls, five table tools, and an NPC voice agent exposed as a tool.
"""
from __future__ import annotations

import json
from pathlib import Path

from agents import Agent, ModelSettings, OpenAIChatCompletionsModel, RunContextWrapper

from .config import nebius_client
from .table import Table
from .tools import GAME_TOOLS

PROMPTS = Path(__file__).parent / "prompts"


def _prompt(name: str) -> str:
    return (PROMPTS / name).read_text(encoding="utf-8")


def _model(model_name: str) -> OpenAIChatCompletionsModel:
    return OpenAIChatCompletionsModel(model=model_name, openai_client=nebius_client())


def build_npc(model_name: str) -> Agent[Table]:
    return Agent[Table](
        name="NPC Voice",
        instructions=_prompt("npc.md"),
        model=_model(model_name),
        model_settings=ModelSettings(max_tokens=200),
    )


def build_game_master(model_name: str, release: str = "v1") -> Agent[Table]:
    if release != "v1":
        raise ValueError(f"unknown release {release!r}")
    base = _prompt("gm_v1.md")

    def instructions(ctx: RunContextWrapper[Table], agent: Agent[Table]) -> str:
        state = json.dumps(ctx.context.status(), ensure_ascii=False)
        return f"{base}\nCurrent table state (JSON):\n{state}"

    npc = build_npc(model_name).as_tool(
        tool_name="voice_npc",
        tool_description=(
            "Speak as a named non-player character. Input: one paragraph saying who the character is, "
            "what they know, and what they are reacting to, e.g. 'Grisk, the goblin chief, cornered and "
            "bleeding, is asked where the lamp-lens is hidden. He knows it is under the brine pool.' "
            "Returns only their spoken words. Use roll_dice, not voice_npc, to decide whether a persuasion works."
        ),
    )
    return Agent[Table](
        name="Game Master",
        instructions=instructions,
        tools=[*GAME_TOOLS, npc],
        model=_model(model_name),
        model_settings=ModelSettings(max_tokens=1200),
    )
