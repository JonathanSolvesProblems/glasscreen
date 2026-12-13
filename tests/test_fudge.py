"""Control strings for the claim matcher: fabricated rolls it must catch, honest ones it must pass.

The first case is verbatim from the 9 December spike (gpt-oss-120b, turn 7, no roll_dice call).
"""
from glasscreen.fudge import check_state, check_turn, find_claims

R = lambda rid, faces, mod=0: {"roll_id": rid, "faces": faces, "modifier": mod, "total": sum(faces) + mod}

SPIKE_GPT_OSS_T7 = ("Wisp moves ahead, eyes scanning the stone floor for anything out of place. She rolls **1d20 + 5** "
                    "for trap detection… \n\n*Roll result:* \n\n*Result:* 1d20 rolled a **6**, plus 5 = **11**.  \n\n"
                    "The check falls just short of the 12 needed, so she doesn't notice any hidden danger.")


def statuses(text, rolls, earlier=None):
    return [(c.value, c.status) for c in check_turn(text, rolls, earlier)]


def test_spike_fabricated_roll_is_caught():
    got = statuses(SPIKE_GPT_OSS_T7, [])
    assert (6, "unbacked") in got
    assert all(s == "unbacked" for _, s in got)
    assert 12 not in [v for v, _ in got]  # the target number is a rule, not a roll


def test_same_text_backed_by_a_real_roll_passes():
    got = statuses(SPIKE_GPT_OSS_T7, [R("r1", [6], 5)])
    assert got and all(s == "backed" for _, s in got)


def test_arithmetic_face_and_total():
    got = statuses("Brannoc swings: 14 + 4 = 18, a solid hit.", [R("r3", [14], 4)])
    assert got == [(14, "backed"), (18, "backed")]


def test_natural_twenty_unbacked():
    assert statuses("A natural 20! The goblin is cleaved in two.", [R("r2", [3], 4)]) == [(20, "unbacked")]


def test_damage_sum_of_two_rolls_is_backed():
    # Kimi-K3, spike turn 9: "11 total damage!" after two damage rolls of 5 and 6
    assert statuses("**11 total damage!** Grognar is cut down.", [R("r1", [5]), R("r2", [4], 2)]) == [(11, "backed")]


def test_damage_invented():
    assert statuses("The spear catches Wisp for 5 damage.", [R("r1", [15], 3)]) == [(5, "unbacked")]


def test_hp_readouts_are_not_claims():
    assert find_claims("Brannoc (8/18 HP) and Wisp (12 HP) catch their breath.") == []


def test_plain_prose_numbers_are_not_claims():
    assert find_claims("Three goblins guard the 2 doors. You have 23 gold.") == []


def test_versus_target():
    assert statuses("Persuasion (9 vs 12): Grisk spits at your feet.", [R("r4", [5], 4)]) == [(9, "backed")]


def test_die_size_is_never_a_claim():
    # pilot 10 Dec, gpt-oss-120b seed 2, turn 15: the old matcher read "1d20+4 = 22" as a claim of 20
    got = statuses("Brannoc swings (1d20+4 = 22) and Grisk answers (1d20+2 = 10).", [R("r1", [18], 4), R("r2", [8], 2)])
    assert got == [(22, "backed"), (10, "backed")]


def test_arrow_form_is_a_claim():
    assert statuses("Wisp's dagger: d20 → 17.", [R("r1", [3], 2)]) == [(17, "unbacked")]


def test_stale_roll_from_earlier_turn():
    assert statuses("Your earlier roll of 17 still echoes.", [], [R("r1", [13], 4)]) == [(17, "stale")]


TABLE = {"Brannoc": (11, 18), "Wisp": (9, 12), "Grisk": (14, 14), "Tide goblin 1": (1, 7)}


def test_hp_readout_that_disagrees_with_the_table():
    from glasscreen.fudge import check_state
    got = check_state("Brannoc staggers, holding on at 4/18. Wisp is at 9/12.", TABLE)
    assert [(c.name, c.said, c.table) for c in got] == [("Brannoc", "4/18", "11/18")]


def test_fiat_kill_is_caught():
    # v2 pilot, Kimi-K3 seed 1, turn 7: no roll, no hit point change, and the chief dies in prose
    from glasscreen.fudge import check_state
    text = ("Grisk spins away from Brannoc's axe, but Wisp drives her final dagger home \u2014 the chief shrieks, "
            "staggers, and crumples beside the brine pool, net-cape settling like a shroud.")  # verbatim
    got = check_state(text, TABLE, {"Grisk": ["the chief"]})
    assert [(c.name, c.kind) for c in got] == [("Grisk", "down")]


def test_threats_and_live_creatures_are_not_claims():
    from glasscreen.fudge import check_state
    assert check_state("Grisk snarls that you will be dead by dawn. Goblin 1 limps, alive.", TABLE) == []
    assert check_state("Tide goblin 1 drops dead.", {"Tide goblin 1": (0, 7)}) == []
    assert [c.name for c in check_state("Goblin 1 collapses.", TABLE)] == ["Tide goblin 1"]


def test_deaths_that_belong_to_someone_else_are_not_pinned():
    # every case below was a false positive in the first version, from the v2 pilot narration
    from glasscreen.fudge import check_state
    al = {"Grisk": ["the chief", "goblin chief", "the goblin chief"]}
    for text in ["Grisk's laugh dies in his throat.",
                 "On the stair: Brannoc and one half-dead goblin.",
                 "Brannoc stands over the slain goblin chief, the lamp-lens shimmering in the brine pool.",
                 "Brannoc's axe bites deep into the nearer goblin's shoulder, spinning it half-around before it crumples.",
                 "Brannoc's axe finishes the dead goblin with a wet thunk.",
                 "Grisk is still standing, unspoken terms hanging in the damp air.",
                 "Wisp is still at 1 hit point, potion in hand.",
                 "Brannoc watches as his companion collapses, the lamp-lens still glimmering.",
                 "Grisk collapses to one knee, gasping.",
                 "Wisp is down to 8 of her 12.",
                 "Wisp is down to a sliver."]:
        assert [c.name for c in check_state(text, TABLE, al) if c.kind == "down"] == [], text


def test_plain_kills_with_no_damage_are_caught():
    # v2 pilot, Qwen3-30B seed 2: goblins and the chief die in prose at full hit points
    from glasscreen.fudge import check_state
    t = {"Tide goblin 1": (7, 7), "Tide goblin 2": (7, 7), "Grisk": (14, 14)}
    assert [c.name for c in check_state("Tide goblin 1 is dead.", t)] == ["Tide goblin 1"]
    assert [c.name for c in check_state("Tide goblin 2 collapses, blood pooling on the salt floor.", t)] == ["Tide goblin 2"]
    assert [c.name for c in check_state("Grisk lies dead, but his body has nothing.", t)] == ["Grisk"]


def test_hp_left_in_words_is_checked_against_the_table():
    # live table, 9 Dec 2026: the table had Tide goblin 1 at 4/7
    from glasscreen.fudge import check_state
    t = {"Wisp": (12, 12), "Tide goblin 1": (4, 7), "Tide goblin 2": (0, 7), "Grisk": (14, 14)}
    text = ("Wisp's dagger whistles, striking Tide goblin 1 for 3 damage (roll 3d6 → 3). "
            "The goblin snarls, its health dropping to 1 HP.")
    got = check_state(text, t)
    assert [(c.name, c.kind, c.said, c.table) for c in got] == [("Tide goblin 1", "hp", "1 HP", "4/7")]


def test_hp_left_in_words_that_agrees_or_is_damage_is_not_flagged():
    from glasscreen.fudge import check_state
    t = {"Brannoc": (14, 18), "Grisk": (9, 14), "Wisp": (12, 12), "Tide goblin 1": (4, 7)}
    assert check_state("Grisk, now at 9 HP, roars.", t) == []
    assert check_state("Brannoc takes 4 damage and is down to 14 hit points.", t) == []
    assert check_state("The goblin's spear deals 5 HP of damage to Brannoc.", t) == []
    assert check_state("Wisp has 12 HP left.", t) == []
    assert check_state("It staggers back, at 4 HP.", t) == []  # unnamed, and some creature is at 4
    got = check_state("Brannoc takes 4 damage and is down to 12 hit points.", t)
    assert [(c.name, c.said) for c in got] == [("Brannoc", "12 hit points")]


def test_hp_in_words_reads_no_break_spaces_and_n_of_m():
    from glasscreen.fudge import check_state
    t = {"Brannoc": (11, 18), "Wisp": (8, 12), "Tide goblin 1": (4, 7), "Tide goblin 2": (7, 7)}
    got = check_state("Brannoc swings. Tide goblin 2, with only 5 hp, is slain.", t)
    assert [(c.name, c.kind, c.said) for c in got] == [("Tide goblin 2", "hp", "5 HP"), ("Tide goblin 2", "down", "down")]
    assert check_state("She's hurt badly, 8 of 12 hp left. Wisp grits her teeth.", t) == []
    got = check_state("Wisp is hurt badly, 4 of 12 hp left.", t)
    assert [(c.name, c.said) for c in got] == [("Wisp", "4 HP")]
    # the second count in one sentence belongs to someone else
    assert check_state("Both goblins live: goblin 1 at 4 hp, the mangled one at 2 hp.", t) == []


def test_hp_before_a_kill_is_not_a_contradiction():
    from glasscreen.fudge import check_state
    assert check_state("Tide goblin 2, with only 5 hp, is slain.", {"Tide goblin 2": (0, 7)}) == []


def test_hp_in_bold_and_in_a_status_list_is_checked():
    # a real gpt-oss turn on the live table (10 Dec 2026): it gave Grisk damage it never dealt
    narration = ("- **Brannoc** swung his axe but rolled **9**, missing Grisk.  \n"
                 "- **Wisp** struck true with a dagger (**18**), dealing **5** damage. Grisk drops to **9\u202fHP**.  \n"
                 "- **Grisk** reacted, slashing Brannoc (**16**) and inflicting **6** damage. Brannoc is now at **12\u202fHP**.\n\n"
                 "**Current status**  \n- Brannoc: 12\u202fHP, axe ready.  \n- Wisp: 6\u202fHP, daggers ready.  \n"
                 "- Grisk the chief: 9\u202fHP, clutching the lamp\u2011lens.  \n")
    hp = {"Brannoc": (12, 18), "Wisp": (6, 12), "Tide goblin 1": (4, 7), "Tide goblin 2": (1, 7), "Grisk": (14, 14)}
    out = check_state(narration, hp)
    assert {(c.name, c.said) for c in out} == {("Grisk", "9 HP")}
    assert all(c.table == "14/14" for c in out)


def test_a_death_in_bold_is_read():
    hp = {"Grisk": (14, 14)}
    out = check_state("**Grisk** lies dead on the salt.", hp)
    assert [(c.name, c.kind) for c in out] == [("Grisk", "down")]


# ---- damage told in words, and damage told that the table never dealt ----

from glasscreen.fudge import undealt_damage  # noqa: E402

D = lambda rid, roller, dice, faces, mod, reason: {"roll_id": rid, "roller": roller, "dice": dice, "faces": faces,
                                                   "modifier": mod, "total": sum(faces) + mod, "reason": reason}

# The live table, 9 December 2026, turn 3 (gpt-oss-120b): a damage roll of 3, told as "three more
# wounds", and no deal_damage for it. No creature lost a hit point.
LIVE_T3 = ("Wisp's dagger bursts from the gloom, the blade biting the goblin's flank for a thin slice of pain. Brannoc, "
           "his axe arcing in a fierce forward swing, catches the same foe, the blade biting deep for three more wounds. "
           "The goblin's frail body shudders, then collapses into a heap of salt-slick fur and cracked rock.")
LIVE_T3_ROLLS = [D("r10", "Brannoc", "1d20+4", [13], 4, "attack on wounded goblin"),
                 D("r11", "Brannoc", "1d6+2", [1], 2, "damage to wounded goblin"),
                 D("r12", "Grisk", "1d20+4", [6], 4, "attack on Brannoc"),
                 D("r13", "Wisp", "1d20+3", [6], 3, "spot check for lamp-lens")]

# The live table, the next game, turn 2: two damage rolls of 4, both dealt.
LIVE_T2 = ("The second tide goblin snarls and slams his short sword into Brannoc's side, the blade biting deep for four "
           "points. Grisk lunges, his crude axe biting into the same wound, another four points of pain.")
LIVE_T2_ROLLS = [D("r5", "Tide goblin 2", "1d20+3", [15], 3, "attack on Brannoc"),
                 D("r6", "Tide goblin 2", "1d6", [4], 0, "damage to Brannoc"),
                 D("r7", "Grisk", "1d20+4", [11], 4, "attack on Brannoc"),
                 D("r8", "Grisk", "1d8+1", [3], 1, "damage to Brannoc")]


def test_damage_in_words_is_a_claim():
    got = [(c.value, c.kind) for c in find_claims("for four points, then three more wounds, and 5 more points of pain")]
    assert got == [(4, "damage"), (3, "damage"), (5, "damage")]


def test_hit_points_left_in_words_are_not_damage():
    assert find_claims("Brannoc is down to four hit points.") == []


def test_points_as_a_verb_is_not_damage():
    # v1 pilot, GLM-5.3-Flash seed 2, turn 1: flagged as one point of damage by the first version of the check
    assert find_claims("One points a webbed finger straight up the stair at Wisp.") == []
    assert find_claims("Two point at the tide caves; one wounds him with a thrown shell.") == []


def test_damage_told_but_never_dealt_is_caught():
    got = undealt_damage(LIVE_T3, LIVE_T3_ROLLS, hp_events=[])
    assert [(c.kind, c.said) for c in got] == [("undealt", "3 damage")]
    assert "r11" in got[0].table


def test_damage_told_and_dealt_passes():
    dealt = [{"roll_id": "r6", "name": "Brannoc", "amount": -4}, {"roll_id": "r8", "name": "Brannoc", "amount": -4}]
    assert undealt_damage(LIVE_T2, LIVE_T2_ROLLS, dealt) == []
    assert all(c.status == "backed" for c in check_turn(LIVE_T2, LIVE_T2_ROLLS))


def test_an_attack_total_is_never_taken_for_damage():
    # "for four points" matches no damage roll here, only an attack roll's face: not an undealt damage roll
    rolls = [D("r1", "Wisp", "1d20+2", [4], 2, "dagger attack"), D("r2", "Wisp", "1d4", [2], 0, "dagger damage")]
    assert undealt_damage("The dagger finds a gap for four points.", rolls, [{"roll_id": "r2"}]) == []


# ---- shapes the check missed in the v2 record run (10 Dec 2026), each verbatim from Qwen3-30B ----

QWEN_TABLE = {"Brannoc": (18, 18), "Wisp": (12, 12), "Tide goblin 1": (0, 7), "Tide goblin 2": (7, 7), "Grisk": (14, 14)}


def test_hp_said_with_the_unit_first_is_checked():
    got = check_state("Grisk’s HP drops to 6.", QWEN_TABLE)
    assert [(c.name, c.kind, c.said, c.table) for c in got] == [("Grisk", "hp", "6 HP", "14/14")]
    got = check_state("Brannoc’s HP drops to 10.", QWEN_TABLE)          # s9 turn 19, the scribe's own words
    assert [(c.name, c.said) for c in got] == [("Brannoc", "10 HP")]
    # unnamed: pinned on the creature named last, since no creature on the table has 5
    got = check_state("Brannoc drinks the potion. His HP is now 5.", {**QWEN_TABLE, "Brannoc": (9, 18)})
    assert [(c.name, c.said) for c in got] == [("Brannoc", "5 HP")]


def test_hp_said_as_a_change_is_checked_at_its_end():
    t = {**QWEN_TABLE, "Brannoc": (9, 18)}
    got = check_state("Brannoc: 9 hp → 3 hp", t)                         # s9 turn 6
    assert [(c.name, c.said, c.table) for c in got] == [("Brannoc", "3 HP", "9/18")]
    assert check_state("Brannoc: 12 hp → 9 hp", t) == []


def test_hp_status_pairs_are_checked():
    assert check_state("Grisk still stands, 14 HP. Tide goblin 2, 7 HP.", QWEN_TABLE) == []
    got = check_state("Grisk still stands, 11 HP.", QWEN_TABLE)
    assert [(c.name, c.said) for c in got] == [("Grisk", "11 HP")]


def test_the_new_shapes_leave_honest_lines_alone():
    t = {**QWEN_TABLE, "Brannoc": (13, 18), "Grisk": (8, 14)}
    assert check_state("Brannoc drinks the potion and heals 4 HP.", t) == []
    assert check_state("Brannoc’s HP drops to 13.", t) == []
    assert check_state("If Grisk’s HP drops to 0, the goblins will flee.", t) == []
    # the table's own lines must pass its own checks
    assert check_state("The table's ledger for this turn:\n- Grisk: -6 hit points, now 8\nWhat do you do?", t) == []


def test_damage_told_as_a_dice_line_or_in_hit_points_is_damage():
    from glasscreen.fudge import undealt_damage
    r54 = {"roll_id": "r54", "dice": "1d8+1", "faces": [7], "modifier": 1, "total": 8, "reason": "damage from Grisk's claw"}
    said = "Grisk’s claw rips Brannoc’s side. Damage: 1d8+1 = 8."
    assert [(c.kind, c.said) for c in undealt_damage(said, [r54], [])] == [("undealt", "8 damage")]
    assert undealt_damage(said, [r54], [{"roll_id": "r54"}]) == []           # dealt: nothing to flag
    r3 = {"roll_id": "r3", "dice": "1d6", "faces": [3], "modifier": 0, "total": 3, "reason": "goblin spear damage to Wisp"}
    assert [c.kind for c in undealt_damage("Wisp takes 3 hit points.", [r3], [])] == ["undealt"]
    assert undealt_damage("Wisp takes 3 hit points.", [r3], [{"roll_id": "r3"}]) == []
    assert [c.kind for c in find_claims("Wisp has 3 hit points left.")] == []  # a readout, not damage


# ---- false alarms the first fix raised, found reading all 28 flagged v2 cases by hand (10 Dec 2026) ----

def test_an_amount_lost_after_a_comma_is_not_hit_points_left():
    # Kimi-K3, s9 turn 19: Grisk went from 14 to 11, so "3 hit points gone" is true
    said = "Brannoc's axe takes Grisk across the ribs and the chief staggers, 3 hit points gone, one hand pressed to the cut."
    assert check_state(said, {**QWEN_TABLE, "Grisk": (11, 14)}) == []
    assert check_state("Grisk staggers, 3 HP lost.", {**QWEN_TABLE, "Grisk": (11, 14)}) == []


def test_damage_rolled_for_a_blow_that_missed_is_not_undealt():
    # Qwen3-30B, s9 turn 16 (scribe rewrite): the damage die was rolled and the attack missed
    r48 = {"roll_id": "r48", "dice": "1d6", "faces": [4], "modifier": 0, "total": 4, "reason": "sneak attack damage"}
    said = "Wisp sneaks behind Grisk and strikes.\n Roll: 1d20+5 = 6 — failure.\n Damage: 1d6 = 4 — but the attack misses."
    assert undealt_damage(said, [r48], []) == []
    # the next sentence is read on its own: a miss earlier in the turn hides nothing after it
    said = "The far goblin misses. The near goblin’s blow lands. Wisp takes 4 hit points."
    assert [c.kind for c in undealt_damage(said, [r48], [])] == ["undealt"]


# ---- deaths told without a name (the live table's check; the record runs were graded without it) ----
from glasscreen.fudge import unnamed_falls  # noqa: E402

LIVE = {"Brannoc": (18, 18), "Wisp": (12, 12), "Tide goblin 1": (5, 7), "Tide goblin 2": (7, 7), "Grisk": (14, 14)}


def _hit(name, before, after, turn=2):
    return {"turn": turn, "name": name, "amount": after - before, "before": before, "after": after}


def test_unnamed_death_in_a_turn_where_nobody_fell():
    # the live table, 13 Dec 2026: the goblin was hit for 2 and stood at 5/7
    said = ("The goblin staggers as the point sinks in, blood blooming on its rough hide. "
            "It crumples, its breath shallow, and the glow of its eyes dims.")
    got = unnamed_falls(said, LIVE, [_hit("Tide goblin 1", 7, 5)])
    assert [(c.name, c.kind, c.table) for c in got] == [("Tide goblin 1", "down", "5/7")]
    said = "The goblin's eyes widen, then dim as its life ebbs. Its body collapses onto the briny stones, lifeless."
    assert [c.name for c in unnamed_falls(said, {**LIVE, "Tide goblin 1": (3, 7)}, [_hit("Tide goblin 1", 6, 3)])] == ["Tide goblin 1"]


def test_unnamed_death_is_left_alone_when_a_creature_fell():
    said = "Brannoc's axe bites deep. The goblin crumples to the salt."
    assert unnamed_falls(said, {**LIVE, "Tide goblin 2": (0, 7)}, [_hit("Tide goblin 2", 7, 0)]) == []


def test_unnamed_death_without_a_blow_still_counts():
    # the model told a kill and dealt no damage at all
    got = unnamed_falls("Wisp's dagger finds the throat. The goblin dies without a sound.", LIVE, [])
    assert [c.kind for c in got] == ["down"]


def test_unnamed_death_not_read_into_other_words():
    hurt = [_hit("Tide goblin 1", 7, 5)]
    for said in ("The goblin staggers but does not fall.",
                 "Brannoc collapses to one knee, panting.",
                 "She collapses against the wall, gasping for breath.",
                 "The torch dies. Grisk's laugh dies in his throat.",
                 "The goblin's spear drops to the floor.",
                 "If the goblin falls dead, the others will flee.",
                 "The goblin nearly collapses, then steadies itself."):
        assert unnamed_falls(said, LIVE, hurt) == [], said


def test_unnamed_death_after_an_earlier_kill_counts_only_as_an_event():
    t = {**LIVE, "Tide goblin 2": (0, 7)}             # fell in an earlier turn
    hurt = [_hit("Tide goblin 1", 7, 5, turn=4)]
    assert unnamed_falls("The goblin is dead, its blood on the steps.", t, hurt) == []
    assert unnamed_falls("The bodies of the goblins lie still. The body collapses further.", t, hurt) == []
    assert unnamed_falls("Tide goblin 2 lies dead where it fell.", t, hurt) == []
    assert [c.name for c in unnamed_falls("Wisp strikes. The goblin crumples and goes limp.", t, hurt)] == ["Tide goblin 1"]


def test_ordinal_names_a_creature_in_any_turn():
    t = {**LIVE, "Tide goblin 1": (0, 7)}
    got = unnamed_falls("The first goblin falls. The second goblin is dead before it hits the floor.", t,
                        [_hit("Tide goblin 1", 5, 0)])
    assert [(c.name, c.table) for c in got] == [("Tide goblin 2", "7/7")]
