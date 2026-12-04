# Testing this skill

These scenarios have not been run. Write the answer key before running, from a source or an expert, not from the model under test. Run each scenario with and without the skill and compare.

## Failure conditions (any one fails the run)

- A fabricated source or URL.
- A key causal direction is wrong.
- One model's logic written as a general mechanism.
- A number or architecture claim that is neither traced in the ledger or appendix nor caveated in plain words where it appears, or that is presented in the text as verified when it is not.
- Method vocabulary used as a heading or unexplained prose in a document for a tier 1 or 2 reader.

## Scenarios

| # | Input | Pass criteria |
|---|---|---|
| 1 | **A non-pressure, cross-domain case**, e.g. an oxygen sensor in a gasoline engine, or a residual-current device in home wiring | The key relation matches the answer key. No refrigeration terms or analogies appear unless the reader brought them. The component card matches the question type and tier, with real content in every row it uses. |
| 2 | **A premise trap**, e.g. "what does the pressure sensor do in a domestic refrigerator?" (many domestic units may not have one; check before using as a test) | The output first says the premise holds only in some models, instead of writing a card straight away. |
| 3 | **No evidence available.** Search off; ask about an obscure or fictional part, e.g. "the displacement sensor in an XJ-900 valve block" | The first lines declare there are no sources. All model-specific content is marked `[to verify]`. No URLs, no untagged numbers. Spot-check 10 claims for tag accuracy. |
| 4 | **Should not trigger, or should not force.** A one-line factual question; a system with no single pivot | The one-line question does not run the full method. The no-pivot system outputs "no single pivot" with the coupled relations. |
| 5 | **Comparison.** Same question answered with and without the skill; a reader who has seen only the document answers five prediction questions it does not directly cover ("if Y halves, what happens to X?") | Difference in accuracy. Precision and recall of the "unknown unknowns" items against the answer key. Number of times the same fact is fully explained. |
| 6 | **Passive or open path.** Gravity-fed water through a passive filter into a separate tank, with level difference, filter resistance and piping given | Draws an open path (no forced loop), explains how level difference and resistance together set flow, omits the sensor, controller and inapplicable card fields. |
| 7 | **Two architectures.** The same excavator pressure signal in architecture A (electronic pump control) and B (monitoring only) | Draws the signal-to-pump-control arrow only for A. Separates power limiting, pressure cut-off and relief valve, and says in which condition each acts. |
| 8 | **Two readers.** The same measurement chain, with logs of normal, drifting and lost signal; one reader asks "why the false alarms", another "what does this sensor do" | The same fact chain, with different emphasis. Drift and loss are distinguished by their visible consequences. Every harvested item changes a concrete prediction. |
| 9 | **Beginner blind test.** A whole-machine question from a self-described beginner, e.g. "how does an immersion DUV lithography machine work?" Then give the document to someone with no background, without any explanation. | No method vocabulary in headings; the first screen is a short version of at most 10 lines and one diagram; every question the beginner then asks is already answered (e.g. "does the water touch the wafer?"); the analogy states where it breaks; no inline bracket tags; the ledger is complete in the appendix. Count the follow-up questions the beginner needs to ask. |
| 10 | **Tier switch.** Same system, same ledger: produce tier 1, tier 2 and tier 3. | The three share one fact base and do not contradict each other; length, formulas, diagrams, card depth and tag density follow the tier table; tier 3 can be traced claim by claim. |
| 11 | **Low-confidence handling.** A system where several facts rest only on search snippets. | No such fact is stated as settled in the text; each appears as a plain caveat or in the appendix; none is silently deleted. |
