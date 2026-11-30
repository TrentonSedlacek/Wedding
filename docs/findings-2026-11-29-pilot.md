# Pilot, Lancaster County (Nov 29, 2026)

## Find

- 15 find agents (Sonnet) plus 2 critic rounds; 17 agents, 1.97M subagent tokens, 14.5 minutes. Workflow run wf_fcdd28ed-6e5; results in `data/sources/find-pilot.json`.
- 332 rows merged to 259 places (`data/candidates-pilot.csv`, `scripts/merge.py`). 246 of the 311 agent rows were in Lincoln.
- Zola's town pages (`scripts/zola.py`) gave 48 venues around the county; 8 of the 22 places are unknown to Zola.
- Of 97 places that say they host weddings, the directories plus Zola found 54, the category sweeps 78, both 35. Chapman estimate about 120, so roughly 80 percent found. The two sweeps are not independent, so read it as a floor on what was missed.
- The web search tool allows about 200 searches per workflow run, shared by all its agents. Round 2 of gap filling ran out: 3 of its 5 agents found nothing for that reason. Agents mostly read search snippets instead of pages, and small towns were often searched in combined queries despite instructions.
- Blocked or partial: The Knot and WeddingWire pages (403, snippets only); the City of Lincoln venue list (208 entries, only page 1 readable, pages 2 to 21 page through a form postback); outdoornebraska.gov (403); Peerspace (500).

## Details (stratified sample of 69)

- 14 detail agents of 5 venues each plus 7 blind re-reads; 21 agents, 2.01M subagent tokens, 8 minutes, 33 searches. Run wf_43e3ee76-45b; results in `data/sources/details-pilot.json`.
- 66 operating, 2 host no private events, 1 not found.
- Capacity: some figure for 50 of 66 (76 percent); seated dinner 22 (33 percent); only an unlabeled maximum for many (38 carry one).
- Prices: something stated for 38 of 66; enough for a total at a guest count for 14 (21 percent).
- Catering policy stated for 28 of 66. Ratings with a review count for 8 of 66 (12 percent): Google is not reachable and search snippets rarely show counts.
- 36 of 144 page loads failed.
- Blind re-reads (7 venues): every capacity number both readers found was identical (Marriott 760 banquet, 1,000 reception; Apothecary 300; Roca Berry Farm 400; Bowling Lake 112; Parkway Lanes 70). They differ in what they find: one reader found a figure the other missed in 3 of 7, catering policy differed in 3 of 7, and price items found differed widely (0 against 7; 5 against 14). One reading catches most capacities but misses many prices.
