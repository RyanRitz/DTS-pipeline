"""
DTS Pipeline -- attribution_gp_dirt.py
======================================
Data + loader for the GP.Dirt.NonMaiden attribution twin.

Parity rule (memory: dts-scoring-attribution-parity): score.py's GP dirt branch
(score_gp_dirt) needs a matching attribution path, or every GP dirt horse ships
with "No standout attributes either way" and nothing errors. This module holds
ONLY the GP dirt feature->theme groups, the phrase pools and the coefficient
loader. The blend/rank logic lives in attribution.py
(_compute_attributions_gp_dirt -> _rank_contributions).

ISOLATION: these pools are consumed ONLY on the GP dirt path. attribution.py
layers them over the global pools into scoped maps (_GPD_SYN / _GPD_GRP) and
never merges them back, so every other sheet's comments are unchanged even
where GP dirt reuses a shared variable name.

Sign convention: "like" phrases show when coef * value is ABOVE the race
average, "fade" below. For NEGATIVE-coefficient variables (frontb_sard,
xLay90_gpds26, xSameTrackraces_keeod, xWoDays_gpdsc26; the age and work-rank
variables use the shared pools, which already assume a negative sign) the like
phrase describes the LOW value.

Keys are FRAME columns, i.e. after gp_dirt_vars.GP_DIRT_VAR_ALIASES is applied
(lrclass_avg3_gpd26). baseprob2 / Intercept are excluded upstream.
"""

GP_DIRT_FEATURE_GROUPS = {
    # speed / figures
    "xBRISPd":              "speed",
    "xSpdBest3_rn26":       "speed",
    "drf1_gpds26":          "speed",
    # class / earnings
    "xClsPar10_gpd26":      "class",
    "lrclass_avg3_gpd26":   "class",
    "ipurse1c":             "class",
    "iClmTag_gpdsc26":      "class",
    "xEPSfd_gpdsc26":       "class",
    "IEPS_LTTrack_gptnc26": "track",
    # form / trip
    "xSecMrgLR_gpd26":      "form",
    "xHBL3c":               "form",
    "xHBL4c":               "form",
    "xLpLR_gpdt26":         "pace",
    "xLay90_gpds26":        "form",
    "daysoff_dmrm":         "form",
    "frontb_sard":          "form",
    "xBlnk3_gpdsn26":       "form",
    # surface / distance / track record
    "iFDwp_gpdmc26":        "surface",
    "xDistWP_gpds26":       "distance",
    "distrecwp_dmrt26":     "distance",
    "xLRlike_gpdm26":       "distance",
    "xTrkWP_gpdsn26":       "track",
    "trkrecwp_dmrt26":      "track",
    "xSameTrackraces_keeod": "track",
    # post
    "rail_gpds26":          "post",
    # works
    "xWoStr3_gpd26":        "works",
    "xBullSince_gpdm26":    "works",
    "xWk30_gpdmc26":        "works",
    "xWoDays_gpdsc26":      "works",
    # jockey
    "xJky2yWP_gpd26":       "jockey",
    "xJkyDistErn_gpdm26":   "jockey",
    # trainer
    "xTrnDirtWP_gpdt26":    "trainer",
    "TrnCYw3_gpdmc26":      "trainer",
    "iKS12_gpdsn26":        "trainer",
    "xClmRep_gpdsc26":      "trainer",
    "xClm1stT_gpdmc26":     "trainer",
    "xLay4690T_gpdmc26":    "trainer",
}

# feature -> ([like phrases], [fade phrases]); {SUBJ} he/she, {POSS} his/her, {OBJ} him/her
GP_DIRT_SYNONYMS = {
    # -- speed -------------------------------------------------------------
    "xBRISPd": (
        ["Prime Power tops these", "Overall rating stands out", "Rates among the best in here"],
        ["Prime Power trails the field", "Overall rating comes up short", "Rates below these"],
    ),
    "xSpdBest3_rn26": (
        ["Best recent figure tops these", "Fast lately against this field", "Recent numbers stand out"],
        ["Recent figures trail the field", "Hasn't run fast lately", "Last three numbers come up light"],
    ),
    "drf1_gpds26": (
        ["Strong figure last time", "Ran fast last out", "Last-race number fits"],
        ["Slow figure last time", "Last-race number is light", "Didn't run fast last out"],
    ),
    # -- class ---------------------------------------------------------------
    "xClsPar10_gpd26": (
        ["Has been facing better company", "Class of recent races stands out", "Comes out of tougher spots"],
        ["Has been facing weaker company", "Recent races were a cut below", "Steps up in class today"],
    ),
    "lrclass_avg3_gpd26": (
        ["Faced better in recent starts", "Recent class level tops these", "Drops in from stronger races"],
        ["Faced softer in recent starts", "Recent class level is light", "Moving up off easier races"],
    ),
    "ipurse1c": (
        ["Steps in off a good purse", "Last purse was class-appropriate", "Comes from a quality race"],
        ["Steps up off a soft purse", "Last purse was cheap", "Coming off a lesser race"],
    ),
    "iClmTag_gpdsc26": (
        ["Among the top tags in here", "Priced above most of the field", "Barn values {OBJ} highly"],
        ["One of the cheaper tags in here", "Priced below the field", "Barn values {OBJ} modestly"],
    ),
    "xEPSfd_gpdsc26": (
        ["Earns well on a fast track", "Fast-dirt bankroll stands out", "Money-maker on fast dirt"],
        ["Light earner on a fast track", "Fast-dirt bankroll is thin", "Hasn't earned much on fast dirt"],
    ),
    "IEPS_LTTrack_gptnc26": (
        ["Earns well over this track", "Gulfstream has been good to {OBJ}", "Bankroll is strong at this track"],
        ["Hasn't earned much here", "Light bankroll at this track", "Gulfstream hasn't been kind"],
    ),
    # -- form / trip ---------------------------------------------------------
    "xSecMrgLR_gpd26": (
        ["Last race was a strong one", "Came out of a decisive finish", "Good company in a well-run race"],
        ["Last race was bunched up", "Came out of a blanket finish", "Last-out field was close-knit"],
    ),
    "xHBL3c": (
        ["Beaten few rivals' worth of ground lately", "Recent finishes stack up", "Has been beating fields"],
        ["Recent finishes trail these", "Hasn't beaten many lately", "Been well beaten recently"],
    ),
    "xHBL4c": (
        ["Recent finishes stack up", "Has been beating fields", "Strong recent finishing record"],
        ["Recent finishes trail these", "Hasn't beaten many lately", "Been well beaten recently"],
    ),
    "xLpLR_gpdt26": (
        ["Strong late pace last out", "Finished fast last time", "Closing figure stands out"],
        ["Weak late pace last out", "Didn't finish fast last time", "Closing figure is light"],
    ),
    "xLay90_gpds26": (
        ["Racing regularly", "Fit off recent action", "No long layoff to overcome"],
        ["Back from a long layoff", "Off more than three months", "Has to shake off the rust"],
    ),
    "daysoff_dmrm": (
        ["Well-spaced recent starts", "Barn gives {OBJ} time between races", "Not being over-raced"],
        ["Racing on short rest", "Quick turnarounds lately", "Busy schedule of late"],
    ),
    "frontb_sard": (
        ["Races without front bandages", "Clean legs, no wraps", "No front wraps lately"],
        ["Wears front bandages", "Front wraps lately", "Bandaged up front"],
    ),
    "xBlnk3_gpdsn26": (
        ["Equipment change looks like a plus", "Blinkers move could help", "Gear change to like"],
        ["First-time blinkers a question", "Equipment change adds doubt", "Blinkers on is a wild card"],
    ),
    # -- surface / distance / track ------------------------------------------
    "iFDwp_gpdmc26": (
        ["Wins on a fast track", "Fast-dirt win rate stands out", "Likes a fast surface"],
        ["Light fast-dirt win rate", "Rarely wins on a fast track", "Fast-dirt record trails these"],
    ),
    "xDistWP_gpds26": (
        ["Hits the board at this distance", "Proven at the trip", "Distance record stands out"],
        ["Distance record is light", "Rarely threatens at this trip", "Unproven at the distance"],
    ),
    "distrecwp_dmrt26": (
        ["Proven at the trip", "Distance record stands out", "Hits the board at this distance"],
        ["Distance record is light", "Unproven at the distance", "Rarely threatens at this trip"],
    ),
    "xLRlike_gpdm26": (
        ["Last race was at a similar trip", "Comes in off a like distance", "Distance suits off the last start"],
        ["Changes distance today", "Last race was a different trip", "New distance off the last start"],
    ),
    "xTrkWP_gpdsn26": (
        ["Proven over this track", "Hits the board at Gulfstream", "Track record stands out"],
        ["Track record is light", "Rarely threatens at Gulfstream", "Hasn't done much here"],
    ),
    "trkrecwp_dmrt26": (
        ["Hits the board at Gulfstream", "Proven over this track", "Track record stands out"],
        ["Rarely threatens at Gulfstream", "Track record is light", "Hasn't done much here"],
    ),
    "xSameTrackraces_keeod": (
        ["Fresh face over this track", "Not over-raced here", "Few starts at this oval"],
        ["Lots of starts at this track", "Well-exposed over this oval", "Plenty of tries here already"],
    ),
    # -- post ------------------------------------------------------------------
    "rail_gpds26": (
        ["Breaks from the rail", "Inside draw in a sprint", "Rail post to like"],
        ["No rail edge today", "Away from the inside", "Draw doesn't help"],
    ),
    # -- works -----------------------------------------------------------------
    "xWoStr3_gpd26": (
        ["Works rank high among peers", "Recent drills stand out", "Top of the work sheet"],
        ["Works rank low among peers", "Recent drills are ordinary", "Back of the work sheet"],
    ),
    "xBullSince_gpdm26": (
        ["Bullet work since last race", "Clocked fastest of the morning lately", "Barn is happy with the works"],
        ["No bullets since last race", "Works lack a standout", "No sharp drill lately"],
    ),
    "xWk30_gpdmc26": (
        ["Active work tab this month", "Training steadily", "Plenty of recent works"],
        ["Light work tab this month", "Few recent works", "Training has been sparse"],
    ),
    "xWoDays_gpdsc26": (
        ["Worked recently", "Fresh work in the tab", "Training up to the race"],
        ["No recent work", "Long gap since last drill", "Work tab has gone quiet"],
    ),
    # -- jockey ----------------------------------------------------------------
    "xJky2yWP_gpd26": (
        ["Top-percentage rider", "Jockey keeps hitting the board", "Rider in strong form"],
        ["Low-percentage rider", "Jockey's numbers are thin", "Rider not hitting the board"],
    ),
    "xJkyDistErn_gpdm26": (
        ["Rider earns at this distance", "Pilot is money at the trip", "Right rider for this trip"],
        ["Rider light at this distance", "Pilot thin at the trip", "Jockey-distance combo a concern"],
    ),
    # -- trainer ---------------------------------------------------------------
    "xTrnDirtWP_gpdt26": (
        ["Barn wins on dirt", "Trainer's dirt record stands out", "Strong dirt barn"],
        ["Barn's dirt win rate is low", "Trainer's dirt record is light", "Dirt isn't the barn's strength"],
    ),
    "TrnCYw3_gpdmc26": (
        ["Barn winning plenty this year", "Trainer's year is strong", "Active, winning stable"],
        ["Barn short on wins this year", "Trainer's year is quiet", "Stable hasn't been winning"],
    ),
    "iKS12_gpdsn26": (
        ["Trainer excels with this angle", "Barn's key stats are strong", "Trainer wins in this spot"],
        ["Trainer's numbers in this spot are thin", "Barn's key stats are light", "Angle doesn't suit the barn"],
    ),
    "xClmRep_gpdsc26": (
        ["Barn wins with repeat claims", "Trainer's claim-repeater angle is live", "Strong angle for this barn"],
        ["Barn's claim-repeater angle is cold", "Angle hasn't worked for this trainer", "Trainer's angle trails rivals"],
    ),
    "xClm1stT_gpdmc26": (
        ["Barn wins first off the claim", "New-barn angle is live", "Trainer strikes off the claim"],
        ["Barn slow first off the claim", "New-barn angle is cold", "Trainer's off-claim record trails rivals"],
    ),
    "xLay4690T_gpdmc26": (
        ["Barn wins off a short break", "Trainer has these ready after time off", "Layoff angle suits this barn"],
        ["Barn slow off a short break", "Layoff angle is cold for this trainer", "Trainer's freshening record trails rivals"],
    ),
}


def load_gp_dirt_attr_betas(coeff_dir):
    """Load the nine GP dirt coefficient CSVs via score_gp_dirt's own loader, so
    attribution parses (and aliases) the betas exactly as scoring does.
    Returns {model_key: {column: beta}} or {} if the files aren't present."""
    try:
        from score_gp_dirt import load_gp_dirt_betas
        return load_gp_dirt_betas(coeff_dir)
    except Exception:
        return {}
