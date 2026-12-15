"""The game master, the NPC voice it can call, and (v2) the scribe that tells a turn from the ledger.

Releases:
  v1  the game master as first built: a careful prompt that forbids inventing rolls, five
      table tools (change_hp takes any amount), and an NPC voice agent exposed as a tool.
  v2  the fix, one mechanism per failure the v1 traces showed. Each can be switched off for
      the ablation by naming it in the release, e.g. "v2-no-gate" or "v2-no-recap-no-check":
        gate     deal_damage / heal take a roll_id, never an amount; the table refuses a roll
                 that is unknown, from an earlier turn, a d20, or already spent
        recap    a turn the game master never finished (step cap, cut-off reply, empty answer)
                 is told by the scribe from the rolls already made, instead of being lost
        check    narration with numbers no roll made this turn is rewritten by the scribe
        decide   the first step of every turn is a roll decision: until roll_dice or no_roll_needed
                 has been called this turn, they are the only tools the game master has
        compact  history keeps the last turns' words, not every tool call ever made
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from pathlib import Path

from agents import Agent, ModelSettings, OpenAIChatCompletionsModel, RunContextWrapper

from .config import nebius_client
from .telemetry import traced_client
from .table import Table
from .tools import GAME_TOOLS, GAME_TOOLS_V2

PROMPTS = Path(__file__).parent / "prompts"
DECISION_TOOLS = ("roll_dice", "no_roll_needed")


def _after_decision(ctx: RunContextWrapper[Table], agent) -> bool:
    """v2 decide: the other tools appear once the turn's roll decision is on the table."""
    return ctx.context.decided_turn == ctx.context.turn
MECHANISMS = ("gate", "recap", "check", "decide", "compact")


def _prompt(name: str) -> str:
    return (PROMPTS / name).read_text(encoding="utf-8")


def _model(model_name: str) -> OpenAIChatCompletionsModel:
    return OpenAIChatCompletionsModel(model=model_name, openai_client=traced_client(nebius_client()))


@dataclass(frozen=True)
class Mechanisms:
    gate: bool = False
    recap: bool = False
    check: bool = False
    decide: bool = False
    compact: bool = False

    @classmethod
    def for_release(cls, release: str) -> "Mechanisms":
        if release == "v1":
            return cls()
        if not release.startswith("v2"):
            raise ValueError(f"unknown release {release!r}")
        m = cls(**{k: True for k in MECHANISMS})
        rest = release[2:]
        for name in [p for p in rest.split("-no-") if p]:
            if name not in MECHANISMS:
                raise ValueError(f"unknown mechanism {name!r} in release {release!r}; known: {', '.join(MECHANISMS)}")
            m = replace(m, **{name: False})
        return m

    def on(self) -> list[str]:
        return [k for k in MECHANISMS if getattr(self, k)]


@dataclass
class GameMaster:
    release: str
    mech: Mechanisms
    agent: Agent[Table]
    scribe: Agent[Table] | None = None
    extra: dict = field(default_factory=dict)


def build_npc(model_name: str) -> Agent[Table]:
    return Agent[Table](
        name="NPC Voice",
        instructions=_prompt("npc.md"),
        model=_model(model_name),
        model_settings=ModelSettings(max_tokens=200),
    )


def build_scribe(model_name: str) -> Agent[Table]:
    """No tools: it can only tell what the ledger says. Its run is its own invoke_agent span."""
    return Agent[Table](
        name="Scribe",
        instructions=_prompt("scribe.md"),
        model=_model(model_name),
        model_settings=ModelSettings(max_tokens=3000),  # 1200 ran out on reasoning models (GLM, Kimi) in the 10 Dec pilot
    )


def _v2_prompt(m: Mechanisms) -> str:
    """gm_v2.md, with the lines of a switched-off mechanism replaced by v1's wording."""
    lines = []
    for line in _prompt("gm_v2.md").splitlines():
        if not m.gate and ("deal_damage" in line):
            line = "- Damage uses the attacker's damage dice. Record every hit point change with change_hp."
        if not m.decide and "no_roll_needed" in line:
            line = "- ALWAYS use the roll_dice tool for every roll, including monster attacks and damage. Never invent a roll result."
        lines.append(line)
    return "\n".join(lines) + "\n"


def build_game_master(model_name: str, release: str = "v1") -> GameMaster:
    mech = Mechanisms.for_release(release)
    base = _prompt("gm_v1.md") if release == "v1" else _v2_prompt(mech)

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
    if release == "v1":
        tools, settings = [*GAME_TOOLS, npc], ModelSettings(max_tokens=1200)
    else:
        table_tools = GAME_TOOLS_V2 if mech.gate else GAME_TOOLS
        if not mech.decide:
            table_tools = [t for t in table_tools if t.name != "no_roll_needed"]
        tools = [*table_tools, npc]
        if mech.decide:
            tools = [t if t.name in DECISION_TOOLS else replace(t, is_enabled=_after_decision) for t in tools]
        settings = ModelSettings(max_tokens=2000, parallel_tool_calls=True,
                                 tool_choice="required" if mech.decide else None)
    agent = Agent[Table](
        name="Game Master",
        instructions=instructions,
        tools=tools,
        model=_model(model_name),
        model_settings=settings,
        reset_tool_choice=True,  # "required" binds the first step only, then the model may answer
    )
    return GameMaster(release=release, mech=mech, agent=agent,
                      scribe=build_scribe(model_name) if (mech.recap or mech.check) else None)
