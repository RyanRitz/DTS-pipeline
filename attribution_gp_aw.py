"""
DTS Pipeline -- attribution_gp_aw.py
====================================
Data + loader for the GP.AllWeather.NonMaiden (Tapeta) attribution twin.

Parity rule (memory: dts-scoring-attribution-parity): score.py's GP all-weather
overlay (score_gp_aw, inside score._score_dirt_gp) needs a matching attribution
path, or every GP Tapeta horse ships with the fallback family's reasons for a
model that no longer scores it. This module holds ONLY the GP AW feature->theme
groups, the phrase pools and the coefficient loader; the rank logic lives in
attribution.py (_compute_attributions_gp_aw -> _rank_contributions).

ISOLATION: consumed ONLY on the GP AW path. attribution.py layers these over the
global pools into scoped maps (_GPA_SYN / _GPA_GRP) and never merges them back.

Shared-name variables reuse the GP dirt phrase pools verbatim (same variable,
same meaning). The two route-switched copies of GP dirt variables
(xLpLRr_gpa26 = xLpLR_gpdt26, xHBL3cR_gpa26 = xHBL3c) borrow those pools too.

Segment switches: six variables are exactly 0 outside their segment, and every
race is all-sprint or all-route, so a switched variable contributes the same 0
to every horse in an off-segment race and can never surface as a like/fade.

Sign convention: "like" shows when coef * value is above the race average.
xWoDays_gpdsc26 (negative coef) uses the GP dirt pool, which already describes
the LOW value; iwork1_kmd26 and lrclass_avg3_alt use the shared global pools.
"""
try:
    from attribution_gp_dirt import GP_DIRT_SYNONYMS as _GPD
except Exception:                      # pragma: no cover
    _GPD = {}

GP_AW_FEATURE_GROUPS = {
    "xBRISPd":           "speed",
    "drf1_gpds26":       "speed",
    "xSpdAWBest_gpa26":  "surface",
    "xSpdLikeA2s_gpa26": "surface",
    "xFDwps_gpa26":      "surface",
    "qspS_gpa26":        "pace",
    "xLpLRr_gpa26":      "pace",
    "xHBL3cR_gpa26":     "form",
    "xDistWP_gpds26":    "distance",
    "xWoDays_gpdsc26":   "works",
    "xJky2yWP_gpd26":    "jockey",
    "xTrnRte_gpar26":    "trainer",
    "xEPSturf3R_gpa26":  "class",
}

_BORROW = {   # AW frame column -> GP dirt pool key
    "xBRISPd": "xBRISPd", "drf1_gpds26": "drf1_gpds26",
    "xDistWP_gpds26": "xDistWP_gpds26", "xJky2yWP_gpd26": "xJky2yWP_gpd26",
    "xWoDays_gpdsc26": "xWoDays_gpdsc26",
    "xLpLRr_gpa26": "xLpLR_gpdt26", "xHBL3cR_gpa26": "xHBL3c",
}

# feature -> ([like phrases], [fade phrases]); {SUBJ} he/she, {POSS} his/her, {OBJ} him/her
GP_AW_SYNONYMS = {k: _GPD[v] for k, v in _BORROW.items() if v in _GPD}
GP_AW_SYNONYMS.update({
    "xSpdAWBest_gpa26": (
        ["Best synthetic figure tops these", "Has run fast on Tapeta before",
         "Synthetic speed stands out"],
        ["Synthetic figures trail this field", "Best Tapeta number is light",
         "Hasn't run fast on the synthetic"],
    ),
    "xSpdLikeA2s_gpa26": (
        ["Recent synthetic sprint figures stand out", "Fast in short synthetic races",
         "Tapeta sprint numbers fit well"],
        ["Synthetic sprint figures trail these", "Slow in recent Tapeta sprints",
         "Short synthetic races haven't produced figures"],
    ),
    "xFDwps_gpa26": (
        ["Consistent on fast main tracks", "Hits the board on fast surfaces",
         "Fast-track record is solid"],
        ["Seldom hits the board on fast tracks", "Fast-surface record is thin",
         "Fast-track form lags these"],
    ),
    "qspS_gpa26": (
        ["Owns sprint early speed", "Quick from the gate in sprints",
         "Should be close early in this sprint"],
        ["Lacks early speed for a sprint", "Usually slow away in sprints",
         "May be outrun early at this trip"],
    ),
    "xTrnRte_gpar26": (
        ["Trainer wins at a strong rate in routes", "Barn excels going long",
         "Trainer's route numbers stand out"],
        ["Trainer's route win rate lags", "Barn struggles going long",
         "Trainer's route numbers trail these"],
    ),
    "xEPSturf3R_gpa26": (
        ["Has earned well on turf", "Turf earnings show quality",
         "Grass money says {SUBJ} belongs"],
        ["Turf earnings are light", "Hasn't earned much on grass",
         "Turf record shows little money"],
    ),
})


def load_gp_aw_attr_betas(coeff_dir):
    """Load coef_gp_aw_2026_core.csv via score_gp_aw's own loader so attribution
    parses the betas exactly as scoring does. {} if the file isn't present."""
    try:
        from score_gp_aw import load_gp_aw_betas
        return load_gp_aw_betas(coeff_dir)
    except Exception:
        return {}
