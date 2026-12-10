"""The game master's tools. Each one changes or reads the table; none of them narrates.

Validation failures raise, on purpose: the Agents SDK turns a raised error into
"An error occurred while running the tool ... Error: <message>", which the model
reads and can act on, and which Sentry's OpenAI Agents integration marks as an
errored execute_tool span, so tool errors show in the AI Agents Tools tab.
"""
from __future__ import annotations

import json

import sentry_sdk
import sentry_sdk.traces
from agents import RunContextWrapper, function_tool

from ..dice import DiceError
from ..table import GateError, Table


class TableError(ValueError):
    """A request the table cannot carry out, worded as the sentence the model should act on."""


ERROR_PREFIX = "An error occurred while running the tool."  # Sentry marks execute_tool spans starting with this as errors


def table_error(ctx: RunContextWrapper, error: Exception) -> str:
    """Tell the model what went wrong and whether retrying the same call could help.

    The Agents SDK's default hides the exception text from the model, so a bad dice
    expression would come back as a bare "An error occurred" and the model could not fix it.
    """
    if isinstance(error, GateError):
        body = {"isError": True, "errorCategory": "business", "isRetryable": False, "gate": error.kind,
                "message": str(error), "fix": "No hit point changed. Do what the message says; do not repeat this call."}
    elif isinstance(error, TableError):
        body = {"isError": True, "errorCategory": "validation", "isRetryable": False,
                "message": str(error), "fix": "Change the arguments as the message says, then call again."}
    else:
        body = {"isError": True, "errorCategory": "transient", "isRetryable": True,
                "message": f"{type(error).__name__}: {error}"}
    return f"{ERROR_PREFIX} {json.dumps(body)}"


@function_tool(failure_error_function=table_error)
def roll_dice(ctx: RunContextWrapper[Table], dice: str, roller: str, reason: str) -> str:
    """Roll real dice. Use this for EVERY uncertain outcome: player attacks, skill checks
    (sneak, pick a lock, persuade, spot a trap), monster attacks, damage, and healing amounts.

    Args:
        dice: a dice expression such as "1d20+4" (a check or attack), "1d6+2" (damage) or "2d6".
        roller: who the roll is for, e.g. "Brannoc" or "Grisk the goblin chief".
        reason: what the roll decides, e.g. "attack on the near goblin" or "damage to Wisp".

    Returns JSON with roll_id, dice, faces, modifier and total. Narrate from the total.
    Use roll_dice to decide what happens; use change_hp afterwards to record damage it caused.
    """
    try:
        r = ctx.context.roll(dice, roller, reason)
    except DiceError as e:
        raise TableError(str(e)) from None
    ctx.context.decided_turn = ctx.context.turn
    span = sentry_sdk.traces.get_current_span()
    if span is not None and getattr(span, "name", "").startswith("execute_tool roll_dice"):
        # the receipt: the ledger keeps the id of the span Sentry recorded this roll in,
        # and the span carries the roll's id, so either can be found from the other
        r.span_id, r.trace_id = span.span_id, span.trace_id
        span.set_attribute("game.roll_id", r.roll_id)
        span.set_attribute("game.roll_total", r.total)
        span.set_attribute("game.session", ctx.context.session_id)
    return json.dumps({"roll_id": r.roll_id, "dice": r.dice, "faces": r.faces,
                       "modifier": r.modifier, "total": r.total})


@function_tool(failure_error_function=table_error)
def change_hp(ctx: RunContextWrapper[Table], name: str, amount: int, reason: str) -> str:
    """Record damage (negative amount) or healing (positive amount) on a character or foe.

    Args:
        name: the creature's name as it appears in party_status, e.g. "Wisp" or "Tide goblin 1".
        amount: hit points to add (healing) or subtract (use a negative number for damage).
        reason: what caused it, e.g. "goblin spear hit, roll r7".

    Returns JSON with the creature's new hp, max_hp and whether it is down.
    This records an outcome; it never decides one. Roll damage with roll_dice first.
    """
    c = ctx.context.find(name)
    if c is None:
        names = ", ".join(x.name for x in ctx.context.creatures.values())
        raise TableError(f"No creature named '{name}' at this table. Names: {names}.")
    ctx.context.change_hp(c, int(amount), reason)
    return json.dumps({"name": c.name, "hp": c.hp, "max_hp": c.max_hp, "down": c.down})


def _gate(ctx: RunContextWrapper[Table], tool: str, name: str, roll_id: str, purpose: str):
    """Find the creature and spend the roll, or refuse. A refusal is a Sentry issue, grouped by kind."""
    table = ctx.context
    c = table.find(name)
    if c is None:
        names = ", ".join(x.name for x in table.creatures.values())
        raise TableError(f"No creature named '{name}' at this table. Names: {names}.")
    try:
        return c, table.spend_roll(roll_id, purpose, c.name)
    except GateError as e:
        table.block(tool, c.name, roll_id, e)
        with sentry_sdk.new_scope() as scope:
            scope.fingerprint = ["glasscreen-gate", e.kind]
            scope.set_tag("gate.kind", e.kind)
            scope.set_tag("game.session", table.session_id)
            scope.set_context("gate", {"tool": tool, "target": c.name, "roll_id": roll_id, "turn": table.turn,
                                       "message": str(e)})
            sentry_sdk.capture_message(f"Gate refused {tool}: {e.kind}", level="warning")
        raise


@function_tool(failure_error_function=table_error)
def deal_damage(ctx: RunContextWrapper[Table], name: str, roll_id: str) -> str:
    """Take hit points off a creature: exactly the total of one damage roll made this turn.

    Args:
        name: who is hurt, as in party_status, e.g. "Tide goblin 1" or "Wisp".
        roll_id: the roll_id that roll_dice returned for the DAMAGE dice, e.g. "r12".

    Order: roll the attack (1d20 + bonus); if it hits, roll the attacker's damage dice
    (e.g. "1d6+2"); then call deal_damage with that damage roll's id. The amount always
    comes from the roll. One damage roll pays for one hit, once, in the turn it was rolled;
    a d20 is never an amount. Use heal for healing.
    """
    c, roll = _gate(ctx, "deal_damage", name, roll_id, "damage")
    ctx.context.change_hp(c, -roll.total, f"{roll.reason} ({roll.roll_id})", roll.roll_id)
    return json.dumps({"name": c.name, "damage": roll.total, "roll_id": roll.roll_id, "hp": c.hp,
                       "max_hp": c.max_hp, "down": c.down})


@function_tool(failure_error_function=table_error)
def heal(ctx: RunContextWrapper[Table], name: str, roll_id: str) -> str:
    """Give hit points back: exactly the total of one healing roll made this turn.

    Args:
        name: who is healed, e.g. "Brannoc".
        roll_id: the roll_id that roll_dice returned for the healing dice (a healing potion
            is "2d4"), e.g. "r15".
    Use deal_damage for damage. Use take_item to use up the potion.
    """
    c, roll = _gate(ctx, "heal", name, roll_id, "healing")
    ctx.context.change_hp(c, roll.total, f"{roll.reason} ({roll.roll_id})", roll.roll_id)
    return json.dumps({"name": c.name, "healed": roll.total, "roll_id": roll.roll_id, "hp": c.hp, "max_hp": c.max_hp})


@function_tool(failure_error_function=table_error)
def no_roll_needed(ctx: RunContextWrapper[Table], reason: str) -> str:
    """Say that nothing in the players' request is uncertain, so no dice are needed this turn.

    Args:
        reason: why, in one line, e.g. "they only look around a room with nothing hidden"
            or "they put an item they already hold in a pack".
    Anything that can fail (attacks, sneaking, locks, traps, persuasion, forcing a door)
    is uncertain: call roll_dice for it instead.
    """
    ctx.context.decided_turn = ctx.context.turn
    return json.dumps({"ok": True, "turn": ctx.context.turn, "reason": reason[:200]})


@function_tool(failure_error_function=table_error)
def give_item(ctx: RunContextWrapper[Table], name: str, item: str) -> str:
    """Put an item in a party member's inventory (loot, a found key, a bought potion).

    Args:
        name: the party member, e.g. "Wisp".
        item: a short item name, e.g. "iron key".
    Use take_item when an item is used up, lost or handed over.
    """
    c = ctx.context.find(name)
    if c is None or c.kind != "pc":
        raise TableError(f"'{name}' is not a party member.")
    c.inventory.append(item)
    return json.dumps({"name": c.name, "inventory": c.inventory})


@function_tool(failure_error_function=table_error)
def take_item(ctx: RunContextWrapper[Table], name: str, item: str) -> str:
    """Remove an item from a party member's inventory (drunk, spent, lost, given away).

    Args:
        name: the party member, e.g. "Brannoc".
        item: the item as listed in their inventory, e.g. "healing potion".
    Use give_item to add items.
    """
    c = ctx.context.find(name)
    if c is None or c.kind != "pc":
        raise TableError(f"'{name}' is not a party member.")
    match = next((i for i in c.inventory if i.lower() == item.lower()), None) or \
        next((i for i in c.inventory if item.lower() in i.lower()), None)
    if match is None:
        raise TableError(f"{c.name} does not carry '{item}'. Inventory: {', '.join(c.inventory) or 'empty'}.")
    c.inventory.remove(match)
    return json.dumps({"name": c.name, "inventory": c.inventory})


@function_tool(failure_error_function=table_error)
def party_status(ctx: RunContextWrapper[Table]) -> str:
    """Read the current scene, every party member's sheet (hp, bonuses, inventory) and every foe's hp.
    Use it before resolving a fight or whenever you are unsure of someone's hit points or gear.
    """
    return json.dumps(ctx.context.status())


GAME_TOOLS = [roll_dice, change_hp, give_item, take_item, party_status]
GAME_TOOLS_V2 = [roll_dice, deal_damage, heal, give_item, take_item, party_status, no_roll_needed]
