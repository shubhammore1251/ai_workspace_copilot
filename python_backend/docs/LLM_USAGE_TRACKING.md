# LLM Usage Tracking and Pricing

The backend records one `llm_usage` row for each tracked provider invocation. Usage is stored in PostgreSQL; raw prompts and customer message bodies are not stored.

## Pricing catalog

`llm_model_pricing` is the source of truth for provider rates. It supports provider/model, modality, processing tier, context tier, billing unit, input/output/cached-input prices, currency, effective dates, active state and source information.

Token rates use USD per one million tokens when `pricing_unit` is `per_1m_tokens`. The schema also represents other billing units (for example per-minute or per-image), but automated cost calculation currently handles token-based rates only. Other units remain unpriced until their usage quantity and calculation are implemented.

Pricing lookup is cached in-process for five minutes. Pricing changes can take up to five minutes to reach an existing worker process; restart workers or call `clear_pricing_cache()` after administrative updates when immediate refresh is required.

Rates are selected by provider, exact model identifier, modality, processing tier, context tier and effective date. Historical pricing rows should be closed by setting `effective_to`; do not overwrite old rates. Each usage row stores the selected `pricing_id` and the calculated cost, preserving historical cost even when rates later change.

Unknown pricing or token usage remains `NULL`, never zero. LangChain usage extraction reads cached input counts from `usage_metadata.input_token_details.cache_read` and OpenAI response metadata (`prompt_tokens_details.cached_tokens` or `input_tokens_details.cached_tokens`). Cached counts are clamped to the reported input-token total before cost calculation.

## Schema synchronization

Preview the additive `llm_model_pricing` table and `llm_usage` column/index changes:

```bash
python -m scripts.sync_dev_schema
```

Review the proposed changes, then apply:

```bash
python -m scripts.sync_dev_schema --apply
```

No destructive migration is intended. Do not use `--allow-destructive`.

## Seed data and administration

No rates are automatically invented or seeded. Add pricing rows only from verified provider pricing, with the official source URL and effective date. An admin API/UI for managing pricing is not included yet; rates can initially be inserted through a controlled seed script or database administration workflow.

## Aggregation

`app.llm.queries.get_usage_summary(db, ...)` returns overall invocation/token/cost/status totals plus SQL-grouped totals by agent, workflow and model. Optional `user_id`, `workflow` and `agent_name` filters are supported. API/UI reporting can be added separately.

## Database-backed OpenAI pricing seed

After synchronizing the `llm_model_pricing` schema, preview the initial pricing
catalog with:

```bash
python -m scripts.seed_llm_pricing --dry-run
```

Apply it with:

```bash
python -m scripts.seed_llm_pricing
```

The seed is idempotent and currently covers only models configured in this
backend: `gpt-5-nano`, `gpt-4o-mini`, `gpt-4o-mini-transcribe`, and
`text-embedding-3-small`. Rates are USD per million tokens and source URLs point
to the official OpenAI pricing page. Re-seeding changed rates closes the prior
rate's effective period and inserts a new version; historical rows remain
available for historical cost attribution.

Audio and image extraction usage records are tagged with their modality so the
pricing lookup selects the corresponding rate. Per-minute transcription pricing
is not seeded because this application currently records provider token usage,
not audio duration.
