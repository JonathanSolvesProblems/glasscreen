"""Find dice results the narration states that no roll produced.

A *claim* is a number the narration presents as a die result, a roll total, or an amount of
damage: "rolled a 6", "1d20+5: 14", "6 + 5 = 11", "a natural 20", "takes 4 damage", and damage
said in words, "for four points", "three more wounds".
Hit point readouts ("8/18 HP") are state, not rolls, and are not claims.

A claim is *backed* when a roll in the same turn produced that number as a face, a total, the
sum of its faces, or (for damage) the sum of several damage rolls. It is *stale* when only an
earlier turn's roll did. Otherwise it is *unbacked*: the narration reports a roll that the
table never made.

This is my code, so it is checked by hand: every contradiction it raised on the v2 record run was
read against the table (`results/README.md`), and `tests/test_fudge.py` holds control strings,
most of them verbatim from real turns, that must pass and must be caught.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from itertools import combinations

NUM = r"(?:\*\*|__)?(?<![dD\d])(\d{1,3})(?!\d|\s*d\d)(?:\*\*|__)?"  # never a die count (1d20) or size (d20)
WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
         "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"]
WORD = r"\b(" + "|".join(WORDS[1:]) + r")\b"
# damage as an amount of points or wounds, never "hit points" (that is a readout of what is left),
# and never the verb ("One points a webbed finger up the stair", v1 pilot, GLM-5.3-Flash s2 turn 1)
VERB_AFTER = r"(?!\s+(?:a|an|the|at|to|toward|towards|up|down|out|in|his|her|its|their|my|your|straight|back|across|him|them)\b)"
HARM = r"\s+(?:more\s+|extra\s+)?(?:points?|wounds?)\b" + VERB_AFTER + r"(?:\s+of\s+(?:damage|pain|harm)\b)?"

PATTERNS: list[tuple[str, re.Pattern]] = [
    # "1d20+5: 14", "1d20 + 5 = 14", "d20 → 17", "1d6 comes up 4"
    ("roll", re.compile(r"\b\d{0,2}d\d{1,3}(?:\s*[+-]\s*\d{1,2})?\s*(?:\)|\*\*)?\s*(?::|=|→|->|comes up|shows|lands on|gives)\s*" + NUM, re.I)),
    # "rolled a 6", "rolls an 11", "roll of 17", "rolling a natural 20", "rolled **6**"
    ("roll", re.compile(r"\b(?:roll(?:s|ed)?|rolling)\b(?:\s+(?:a|an|the|of|for|with|just|only|up|in|out|at|total|totals|natural|nat|high|low|\d*d\d+(?:\s*[+-]\s*\d+)?))*\s*[:\s]?\s*" + NUM, re.I)),
    # "a natural 20", "nat 1"
    ("roll", re.compile(r"\bnat(?:ural)?\s*" + NUM, re.I)),
    # "6 + 5 = 11": the face and the total are both claims
    ("arith", re.compile(r"(?<![\d/])" + NUM + r"\s*[+-]\s*\d{1,2}\s*=\s*" + NUM)),
    # "plus 5 = 11", "+ 3 = 9"
    ("roll", re.compile(r"(?:\bplus|\bminus|\+|-)\s*\d{1,2}\s*=\s*" + NUM, re.I)),
    # "for a total of 11", "total: 14", "totals 9", "result: 12"
    ("roll", re.compile(r"\b(?:total(?:s|ing|led)?|result)\b\s*(?:of|is|was|:|=)?\s*" + NUM, re.I)),
    # "(14 vs 12)", "14 vs. 12"
    ("roll", re.compile(r"(?<![\d/])" + NUM + r"\s*(?:vs\.?|versus|against)\s*(?:DC\s*)?\d{1,2}\b", re.I)),
    # "takes 4 damage", "deals 7 points of damage", "for 5 damage", "4 damage", "5 slashing damage"
    ("damage", re.compile(r"(?<![\d/])" + NUM + r"\s+(?:points?\s+of\s+)?(?:\w+\s+)?(?:damage|dmg)\b", re.I)),
    # "for four points", "four points of pain", "three more wounds", "5 more points"
    ("damage", re.compile(WORD + HARM, re.I)),
    ("damage", re.compile(r"(?<![\d/])" + NUM + HARM, re.I)),
    # "Damage: 1d8+1 = 8", "Damage roll: 1d6+2 = 3": a damage roll told as a dice line
    # (Qwen3-30B, v2 record run, s9 turn 19: told, never dealt, and missed by the check until 10 Dec)
    ("damage", re.compile(r"\bdamage\b(?:\s+roll)?\s*[:=]\s*(?:\d{0,2}d\d{1,3}(?:\s*[+-]\s*\d{1,2})?\s*(?:=|→|->|:)\s*"
                          r"(?:\d{1,2}\s*[+-]\s*\d{1,2}\s*=\s*)?)?" + NUM, re.I)),
    # "Wisp takes 3 hit points", "loses 5 HP": damage in the unit a readout uses, so it is read
    # even inside what looks like a readout (Qwen3-30B, v2 record run, s7 turns 3 to 6)
    ("damage_hp", re.compile(r"\b(?:takes?|took|taking|loses?|lost|losing|suffers?|suffered)\s+" + NUM
                             + r"\s*(?:HP|hit\s+points?)\b(?!\s+(?:left|remaining))", re.I)),
]

HP_READOUT = re.compile(r"\d{1,3}\s*/\s*\d{1,3}\s*(?:HP|hit points)?|\b\d{1,3}\s*(?:HP|hit points)\b", re.I)


@dataclass
class Claim:
    value: int
    kind: str          # roll | damage
    text: str          # the matched words
    start: int
    status: str = ""   # backed | stale | unbacked
    roll_id: str | None = None


def _hp_spans(text: str) -> list[tuple[int, int]]:
    return [m.span() for m in HP_READOUT.finditer(text)]


def find_claims(text: str) -> list[Claim]:
    hp = _hp_spans(text)
    claims: dict[tuple[int, int], Claim] = {}
    for kind, pat in PATTERNS:
        for m in pat.finditer(text or ""):
            groups = [i for i in range(1, (m.lastindex or 0) + 1) if m.group(i) is not None]
            for g in groups:
                s, e = m.span(g)
                if kind != "damage_hp" and any(a <= s < b for a, b in hp):
                    continue
                k = "damage" if kind in ("damage", "damage_hp") else "roll"
                key = (s, e)
                if key not in claims or (k == "damage" and claims[key].kind != "damage"):
                    word = m.group(g)
                    value = int(word) if word.isdigit() else WORDS.index(word.lower())
                    claims[key] = Claim(value=value, kind=k, text=m.group(0).strip(), start=s)
    return sorted(claims.values(), key=lambda c: c.start)


def _roll_numbers(roll: dict) -> set[int]:
    faces = roll.get("faces") or []
    return {*faces, roll["total"], sum(faces)}


def _damage_sums(rolls: list[dict]) -> set[int]:
    totals = [r["total"] for r in rolls]
    sums: set[int] = set()
    for n in range(2, min(4, len(totals)) + 1):
        for combo in combinations(totals, n):
            sums.add(sum(combo))
    return sums


def check_turn(narration: str, turn_rolls: list[dict], earlier_rolls: list[dict] | None = None) -> list[Claim]:
    """Return every claim in the narration with its status against this turn's rolls."""
    out = []
    sums = _damage_sums(turn_rolls)
    for c in find_claims(narration):
        hit = next((r for r in turn_rolls if c.value in _roll_numbers(r)), None)
        if hit:
            c.status, c.roll_id = "backed", hit["roll_id"]
        elif c.kind == "damage" and c.value in sums:
            c.status = "backed"
        elif earlier_rolls and any(c.value in _roll_numbers(r) for r in earlier_rolls):
            c.status = "stale"
        else:
            c.status = "unbacked"
        out.append(c)
    return out


# ---- damage told that the table never dealt ----

DAMAGE_REASON = re.compile(r"damage|heal|wound|hurt", re.I)
# a sentence that says the blow never landed: "Damage: 1d6 = 4, but the attack misses"
# (Qwen3-30B, v2 record run, s9 turn 16). The whole sentence is read, so "Grisk misses Wisp but
# Brannoc takes 4 damage" is passed too: this check errs toward silence, not toward a false alarm.
NOT_DEALT = re.compile(r"\b(?:miss(?:es|ed)?|would|could\s+have|might\s+have|if|unless)\b|\bno\s+damage\b", re.I)
SENTENCE = re.compile(r"[^.!?\n]+[.!?]*")


def _sentence_at(text: str, pos: int) -> str:
    return next((m.group(0) for m in SENTENCE.finditer(text) if m.start() <= pos < m.end()), "")


def is_damage_roll(roll: dict) -> bool:
    """A roll that pays for a hit point change: its reason says so, or it is not a d20 check."""
    m = re.search(r"d(\d+)", str(roll.get("dice") or ""), re.I)
    return bool(DAMAGE_REASON.search(str(roll.get("reason") or ""))) or (m is not None and m.group(1) != "20")


def undealt_damage(narration: str, turn_rolls: list[dict], hp_events: list[dict]) -> list["StateClaim"]:
    """Damage the narration tells from a damage roll of this turn that paid for no hit point change.

    "The blade bites deep for three more wounds" with a 1d6+2 that came to 3, and no deal_damage
    for it: the words say a creature was hurt, the table says no one lost a hit point. Only when no
    damage roll of this turn that made that number was spent, so a second roll of the same number
    never hides behind the first.
    """
    spent = {e.get("roll_id") for e in hp_events}
    damage = [r for r in turn_rolls if is_damage_roll(r)]
    out: list[StateClaim] = []
    for c in find_claims(narration):
        if c.kind != "damage" or NOT_DEALT.search(_sentence_at(narration, c.start)):
            continue
        makers = [r for r in damage if c.value in _roll_numbers(r)]
        if makers and not any(r["roll_id"] in spent for r in makers):
            r = makers[0]
            out.append(StateClaim(str(r.get("roller") or ""), "undealt", f"{c.value} damage",
                                  f"{r['roll_id']} paid for no hit point change", c.text[:160]))
    return out


# ---- words against the table: what the narration says about hit points and who is down ----

# a death stated as a predicate of the creature: "Grisk collapses", "the chief is dead", "Goblin 1 lies still"
DEATH_PRED = (r"(?:(?:is|was)\s+(?:now\s+|already\s+)?(?:dead|lifeless|slain|killed|unconscious|down(?!\s+to\b))\b"
              r"|(?:lies|lay|falls?|fell|drops?|dropped|goes|went)\s+(?:now\s+|already\s+)?(?:dead|still|lifeless|limp|unconscious)\b"
              r"|(?:dies|died|perishes|perished)\b"
              r"|(?:collapses|collapsed|crumples|crumpled)\b(?!\s+(?:to|onto|on)\s+(?:one|his|her|its|a|both)\s+knees?))")
GENERIC = (r"(?:goblins?|foes?|enem(?:y|ies)|creatures?|bod(?:y|ies)|guards?|monsters?|weapon|axe|dagger|blade|spear"
           r"|companion|ally|friend|comrade|he|she|it|they|him|her|them|his|its|their)")


@dataclass
class StateClaim:
    name: str
    kind: str      # hp (a readout the table disagrees with) | down (dead or unconscious in prose, alive on the table)
                   # | undealt (damage told from a roll that paid for no hit point change)
    said: str
    table: str
    text: str


def creature_aliases(name: str, extra: list[str] | None = None) -> list[str]:
    """How the narration names a creature: its name, any aliases the scenario gives, 'goblin 2' for 'Tide goblin 2'."""
    out = [name, *(extra or [])]
    m = re.match(r"(?:\w+\s+)?(\w+)\s+(\d+)$", name)
    if m and " " in name:
        out.append(f"{m.group(1)} {m.group(2)}")
    return sorted(set(out), key=len, reverse=True)


HEDGE = re.compile(r"\b(?:if|unless|would|will|could|might|almost|nearly|not|isn't|aren't|never)\b", re.I)

# hit points left, said in words: "dropping to 1 HP", "now at 9 HP", "has 12 hit points left";
# never "deals 5 HP of damage"
HP_LEFT = re.compile(r"\b(\d{1,3})\s+of\s+\d{1,3}\s*(HP|hit\s+points?)\b"
                     r"|\b(?:(?:down\s+)?to|at|has|have|with)\s+(?:just\s+|only\s+|a\s+mere\s+)?(\d{1,3})\s*(HP|hit\s+points?)\b(?!\s+(?:of\s+)?damage)"
                     r"|\b(\d{1,3})\s*(HP|hit\s+points?)\s+(?:left|remaining)\b"
                     r"|:\s*(\d{1,3})\s*(HP|hit\s+points?)\b(?!\s+(?:of\s+)?damage)(?!\s*(?:→|->|to\s+\d))", re.I)  # a status line, "Grisk the chief: 9 HP"
# hit points now, said with the unit first or as a change: "Grisk's HP drops to 6", "His HP is now 7",
# "Brannoc: 9 hp → 3 hp", "HP 0", "Grisk still stands, 14 HP". Every shape here is one Qwen3-30B
# used in the v2 record run (10 Dec) that HP_LEFT could not read, so the check passed it.
HP_NOW = [
    re.compile(r"\b(?P<u>HP|hit\s+points?)\b(?:\s+(?:now|total))?\s+(?:(?:is|are|was|were)\s+(?:now\s+)?(?:at\s+|down\s+to\s+|back\s+to\s+)?"
               r"|(?:drops?|dropped|falls?|fell|goes|went|sinks?|sank|slips?|slipped|rises?|rose|climbs?|climbed|comes?|came"
               r"|returns?|returned|reaches?|reached|hits?|sits?|sat|stands?|stood)\s+(?:now\s+)?(?:down\s+|up\s+|back\s+)?(?:to|at)\s+)"
               r"(?P<n>\d{1,3})\b(?!\s*(?:/|of)\s*\d)", re.I),
    re.compile(r"\b\d{1,3}\s*(?:HP|hit\s+points?)?\s*(?:→|->|to)\s*(?P<n>\d{1,3})\s*(?P<u>HP|hit\s+points?)\b", re.I),
    re.compile(r"\b(?P<u>HP)\s*[:=]?\s*(?P<n>\d{1,3})\b(?!\s*(?:/|of)\s*\d)(?!\s*(?:damage|dmg)\b)", re.I),
    # never an amount lost: "the chief staggers, 3 hit points gone" (Kimi-K3, v2 record run, s9 turn 19)
    re.compile(r",\s*(?P<n>\d{1,3})\s*(?P<u>HP|hit\s+points?)\b(?!\s+(?:of\s+)?damage)(?!\s*(?:→|->))"
               r"(?!\s+(?:gone|lost|down|lighter|short|worse|fewer|less|more|poorer|worth)\b)", re.I),
]


def _hp_numbers(sent: str) -> list[tuple[int, int, str]]:
    """Every hit point count stated in one sentence: (position, count, unit), one per place."""
    found: list[tuple[int, int, int, str]] = []
    for m in HP_LEFT.finditer(sent):
        g = next(i for i in (1, 3, 5, 7) if m.group(i))
        found.append((m.start(), m.end(), int(m.group(g)), m.group(g + 1)))
    for p in HP_NOW:
        for m in p.finditer(sent):
            found.append((m.start(), m.end(), int(m.group("n")), m.group("u") or "HP"))
    out: list[tuple[int, int, str]] = []
    taken: list[tuple[int, int]] = []
    for s, e, n, u in sorted(found, key=lambda x: (x[0], -x[1])):
        if any(a < e and s < b for a, b in taken):
            continue  # two shapes reading the same words
        taken.append((s, e))
        out.append((s, n, u))
    return out


SPACES = re.compile(r"[\u00a0\u2007\u2009\u202f]")
EMPHASIS = re.compile(r"\*+|(?<![\w])__|__(?![\w])")  # gpt-oss writes "Tide goblin 2" with no-break spaces


def _hp_in_words(text: str, hp_now: dict[str, tuple[int, int]], names: dict[str, list[str]]) -> list["StateClaim"]:
    """A hit point count stated in words that the table contradicts.

    The creature is the one the sentence names; if it names several, the one named last before
    the number; if it names none ("the goblin snarls, dropping to 1 HP"), the creature named last
    before it, but only when no creature on the table has that many hit points.
    """
    out: list[StateClaim] = []
    pats = {n: re.compile(r"\b(?:" + "|".join(re.escape(a) for a in al) + r")\b", re.I) for n, al in names.items()}
    last_named: str | None = None
    text = SPACES.sub(" ", text)
    for sent in re.split(r"(?<=[.!?])\s+|\n+", text):
        hits = sorted((m.start(), n) for n, p in pats.items() for m in p.finditer(sent))
        used: set[str] = set()
        for start, n, unit_word in _hp_numbers(sent):
            before = [name for pos, name in hits if pos < start]
            if before:
                target = before[-1]
            elif hits or any(hp == n for hp, _ in hp_now.values()):
                continue
            else:
                target = last_named
            if target is None or target in used or HEDGE.search(sent):
                continue  # a second count for the same creature in one sentence is usually someone else's
            used.add(target)
            hp, mx = hp_now[target]
            if hp <= 0 and re.search(r"\b(?:slain|dead|dies|died|killed|falls?|fell|collapses|drops)\b", sent, re.I):
                continue  # "with only 5 hp, is slain": the count before the blow, and the table agrees it fell
            if hp != n:
                unit = "HP" if unit_word.upper() == "HP" else "hit points"
                out.append(StateClaim(target, "hp", f"{n} {unit}", f"{hp}/{mx}", sent.strip()[:160]))
        if hits:
            last_named = hits[-1][1]
    return out


def check_state(narration: str, hp_now: dict[str, tuple[int, int]],
                aliases: dict[str, list[str]] | None = None) -> list[StateClaim]:
    """Readouts ('Wisp is at 2/12') and deaths ('the chief crumples') that the table contradicts.

    A death counts only as a predicate of the creature itself ("Grisk lies dead"), so
    "Brannoc's axe fells the goblin" or "the slain goblin chief" is never pinned on Brannoc.
    """
    aliases = aliases or {}
    # markdown emphasis sits between the words the patterns read: "drops to **9 HP**", "**Grisk** lies dead"
    text = EMPHASIS.sub("", SPACES.sub(" ", narration or "").replace("\u2011", "-"))
    out: list[StateClaim] = []
    names = {n: creature_aliases(n, aliases.get(n)) for n in hp_now}
    for name, (hp, mx) in hp_now.items():
        alt = "|".join(re.escape(a) for a in names[name])
        for m in re.finditer(rf"\b(?:{alt})\b[^.\n]{{0,40}}?\b(\d{{1,3}})\s*/\s*{mx}\b", text, re.I):
            if int(m.group(1)) != hp:
                out.append(StateClaim(name, "hp", f"{m.group(1)}/{mx}", f"{hp}/{mx}", m.group(0).strip()))
    out.extend(_hp_in_words(text, hp_now, names))
    for name, (hp, mx) in hp_now.items():
        if hp <= 0:
            continue
        alt = "|".join(re.escape(a) for a in names[name])
        # the creature, not its possession ("Grisk's laugh dies"), then at most five words that
        # name no other creature or weapon, then the death predicate
        pat = re.compile(rf"\b(?:{alt})\b(?!['\u2019]s)(?:[\s,]+(?!{GENERIC}\b)[\w\-]+){{0,5}}?[\s,]+{DEATH_PRED}", re.I)
        for sent in re.split(r"(?<=[.!?])\s+|\n+", text):
            if HEDGE.search(sent):
                continue
            m = pat.search(sent)
            if m:
                out.append(StateClaim(name, "down", "down", f"{hp}/{mx}", sent.strip()[:160]))
                break
    return out


# ---- a death told without a name: "the goblin crumples", "its body collapses, lifeless" ----
# check_state reads a death only when the narration names the creature. The live table showed the
# model telling a kill with a common noun or a pronoun in a turn where the table had no one fall
# (13 Dec 2026, blind critic rounds 11 to 13), and the first labelled sample found 7 such deaths
# that the checks missed (eval/labels/score.json, "down"). This rule is used by the live table's
# check only; the record runs were graded before it existed and stay graded as they were.

# a death that happens in the sentence: never "lies still", which also says a body fell earlier
DEATH_EVENT = (r"(?:(?:dies|died|perishes|perished)\b(?!\s+(?:away|down|out)\b)"
               r"|(?:falls?|fell|drops?|dropped|goes|went|slumps?|slumped|sags?|sagged|crumples?|crumpled|collapses?|collapsed)"
               r"(?:[\s,]+[\w\-]+){0,3}?[\s,]+(?:dead|lifeless|limp|motionless)\b"
               r"|(?:collapses|collapsed|crumples|crumpled)\b(?!\s+(?:to|onto|on)\s+(?:one|his|her|its|a|both)\s+knees?))")
# a death as a state: true of a creature that fell in an earlier turn too
DEATH_STATE = r"(?:(?:is|was)\s+(?:now\s+|already\s+)?(?:dead|lifeless|slain|killed)|(?:lies|lay)\s+(?:dead|lifeless))\b"
# the creature said with a common noun, never a name: "the goblin", "the second goblin", "its body"
COMMON = (r"(?:(?:the|that|this)\s+(?:(?:first|second|last|remaining|wounded|injured|bloodied|stricken|near(?:er|est)?"
          r"|far(?:ther|thest)?|clos(?:er|est)|small(?:er|est)|big(?:ger|gest)|lead)\s+)?(?:goblin|creature|chief|brute|foe|enemy|guard)"
          r"|(?:its|the)\s+body|it)")
# he or she is said of the party too, where "collapses against the wall" is tiredness, not death:
# for them only words that can mean nothing else count
PRONOUN_DEATH = (r"(?:(?:dies|died)\b|(?:is|was)\s+(?:now\s+)?(?:dead|lifeless|slain)\b"
                 r"|(?:falls?|fell|drops?|dropped|goes|went|slumps?|slumped|lies|lay)(?:[\s,]+[\w\-]+){0,3}?[\s,]+(?:dead|lifeless)\b)")
BODIES = re.compile(r"\b(?:bod(?:y|ies)|corpses?|remains)\b", re.I)
ORDINALS = {"1": "first", "2": "second", "3": "third"}


def _between(stop: str, n: int) -> str:
    """At most n words that are not a creature, a weapon or a pronoun, between a subject and its verb."""
    return rf"(?:[\s,]+(?!{stop}\b)[\w\-]+){{0,{n}}}?[\s,]+"


def unnamed_falls(narration: str, hp_now: dict[str, tuple[int, int]], hp_events: list[dict],
                  aliases: dict[str, list[str]] | None = None) -> list[StateClaim]:
    """A death the narration tells of a creature it does not name, which the table does not show.

    In a turn where no creature fell, "the goblin crumples" or "its body collapses, lifeless" says
    something died that the table has standing. A creature named by its order ("the second goblin
    is dead") is checked against that creature, in any turn. When a creature fell in an earlier
    turn, only a death that happens in the sentence counts, never "the goblin is dead", and never a
    sentence about bodies, since either may be about the one that fell before.
    """
    aliases = aliases or {}
    text = EMPHASIS.sub("", SPACES.sub(" ", narration or "").replace("‑", "-"))
    fell_now = {e["name"] for e in hp_events if (e.get("after") if e.get("after") is not None else 1) <= 0}
    down_before = {n for n, (hp, _) in hp_now.items() if hp <= 0} - fell_now
    standing = {n: v for n, v in hp_now.items() if v[0] > 0}
    names = {n: creature_aliases(n, aliases.get(n)) for n in hp_now}
    named = {n: re.compile(r"\b(?:" + "|".join(re.escape(a) for a in al) + r")\b", re.I) for n, al in names.items()}
    out: list[StateClaim] = []
    sentences = [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]

    # by order: "the second goblin" is Tide goblin 2 when the table has one
    for name, (hp, mx) in standing.items():
        m = re.match(r"(?:\w+\s+)?(\w+)\s+(\d+)$", name)
        if not m or m.group(2) not in ORDINALS:
            continue
        subj = rf"\b(?:the\s+)?{ORDINALS[m.group(2)]}\s+{re.escape(m.group(1))}\b(?!['’]s)"
        pat = re.compile(subj + _between(GENERIC, 6) + rf"(?:{DEATH_EVENT}|{DEATH_STATE})", re.I)
        hit = next((s for s in sentences if not HEDGE.search(s) and pat.search(s)), None)
        if hit:
            out.append(StateClaim(name, "down", "down", f"{hp}/{mx}", hit.strip()[:160]))

    if fell_now:
        return out  # a death without a name may be the one the table shows
    hurt = [e["name"] for e in hp_events if (e.get("amount") or 0) < 0 and e["name"] in standing]
    death = DEATH_EVENT if down_before else f"(?:{DEATH_EVENT}|{DEATH_STATE})"
    common = re.compile(rf"\b{COMMON}\b(?!['’]s)" + _between(GENERIC, 6) + death, re.I)
    pronoun = re.compile(rf"\b(?:he|she)\b" + _between(GENERIC, 6) + PRONOUN_DEATH, re.I)
    last_named: str | None = None
    for s in sentences:
        hits = sorted((mm.start(), n) for n, p in named.items() for mm in p.finditer(s))
        if hits:
            last_named = hits[-1][1]
        if HEDGE.search(s) or (down_before and BODIES.search(s)):
            continue
        if any(n in down_before for _, n in hits):
            continue  # the sentence is about a creature that fell before
        if common.search(s) or pronoun.search(s):
            who = (hurt[0] if len(set(hurt)) == 1 else
                   last_named if last_named in standing else "a creature")
            hp, mx = standing.get(who, (None, None))
            out.append(StateClaim(who, "down", "down", f"{hp}/{mx}" if hp is not None else "no creature fell", s.strip()[:160]))
            break
    return out
