# Evaluation plan

No quality or accuracy scores are claimed until measured. Before tuning, create a small consented and de-identified set of manually labelled resume/job pairs with match relevance, requirement evidence labels, duplicate groups, vacancy status, and extraction annotations.

Report precision@5 and recall@10 per query, ranking quality (NDCG@10), duplicate precision/recall, expired-vacancy precision/recall, field-level resume extraction F1, skill extraction F1, evidence attribution accuracy, unsupported-claim rate, and structured-output validation success. Report sample sizes, annotation guidelines, disagreement resolution, and confidence intervals.

The evaluation suite must cover positive/negative matches, seniority ambiguity, required skill gaps, misleading text, empty/bad PDFs, canonical URL duplicates, stale jobs, provider failures/429s, interrupted workflows, and prompt-injection content. Use deterministic fixtures and mocked providers in normal CI; live service tests are opt-in.
