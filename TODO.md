## Milestone 1: One citation, end to end

*Done when: you hand it a claim + citation and get back a verdict with a quote.*

- [ ]  Look up papers and fetch abstracts/full text (Semantic Scholar / OpenAlex / arXiv), with API responses cached
- [ ]  Fixed pipeline: resolve → compare metadata → fetch → judge → structured verdict
- [ ]  ~20 hand-picked test citations covering each verdict type

## Milestone 2: Make it an agent

*Done when: traces show it taking different paths for easy and hard citations.*

- [ ]  Model controls the tool order and decides when to stop
- [ ]  Searching inside long papers returns passages, not whole papers
- [ ]  Step and token budgets; running out means abstain
- [ ]  Tool failures (timeouts, rate limits) reported back to the agent in a form it can act on
- [ ]  Code check that each evidence quote actually appears in the source
- [ ]  Test set grown to ~75

## Milestone 3: Whole documents

*Done when: you paste a paragraph with several citations and get a report.*

- [ ]  Pull claims and citations out of a document
- [ ]  Parallel investigators, results merged into one report
- [ ]  Simple Gradio demo

## Milestone 4: Measure and ship

*Done when: the README makes claims backed by numbers in the repo.*

- [ ]  Test set expanded to 200–300, with a held-out split
- [ ]  Compare closed-book vs fixed pipeline vs agent
- [ ]  Report detection recall, false alarms, abstention, grounding, cost, latency
- [ ]  README with results, a few explained failures, and limitations
- [ ]  Demo deployed on an HF Space
