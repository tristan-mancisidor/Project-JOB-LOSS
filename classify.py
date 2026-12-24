"""The closed lists of Project JOB LOSS: fields, evidence tags, source kinds."""

CANONICAL_FIELDS = [
    "labor_market_data",
    "ai_layoffs",
    "entry_level_hiring",
    "occupations_and_exposure",
    "ai_capability_and_adoption",
    "new_jobs_and_counterevidence",
    "forecasts_and_commentary",
    "policy_and_law",
    "macro_economy",
]

# How strong an item is. A measured number, a company's claim and a forecast
# are not equal, so every search result shows its tag.
EVIDENCE_TAGS = {
    "measured": "a government survey counted it",
    "study": "researchers estimated it",
    "employer_claim": "a company said it",
    "forecast": "somebody predicts it",
    "commentary": "somebody gives a view, or repeats numbers",
}

SOURCE_KINDS = ["transcript", "article", "study", "data_release", "analyst_notes"]

