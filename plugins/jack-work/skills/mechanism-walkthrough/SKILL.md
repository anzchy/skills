---
name: mechanism-walkthrough
argument-hint: "[the system or part to explain, and who the reader is]"
version: 0.1.1
description: Explain how a physical system or product actually works by tracing its flows and the role of one component (a sensor, valve, chip, part) inside it, and deliberately surface the unknown unknowns: the key relations and hidden assumptions a newcomer would not know to ask about. Adapts length, vocabulary and evidence density to the reader (beginner, investor or customer, engineer). Use when the user asks "how does X work", "explain the principle", "what is this component for in the whole workflow", "what am I missing about how this system works", or is preparing a technical explanation for investors, customers or non-experts about a product that sits inside a larger system. Not for code or API explanations, one-line factual questions, summaries of a document the user already has, market sizing or competitor analysis.
---

# Mechanism Walkthrough

A method for explaining how something works so that the reader can answer questions they did not know to ask, in words that reader actually uses.

It came out of one conversation about air conditioners and pressure sensors. The reader started with "what does a pressure sensor do in an air conditioner?" and could not get a clear answer until one fact surfaced: **a refrigerant's boiling point depends on its pressure.** That one fact explained the loop, the two sensors, why winter still works at -5 °C, and why variable-speed control changes efficiency. Nobody had asked about boiling points. That is an unknown unknown, and finding it is the point of this skill.

## The one principle: rigorous inside, plain outside

The analysis is strict: evidence, conditions, edge cases, what would overturn a claim. The document the reader sees is plain: their words, their questions, one picture first. These are two layers, and the second must not be a dump of the first.

- **Working layer** (your notes, never shown as the main text): claim ledger, rejected candidates, what-would-overturn-it, loop-back log, prediction test, stage numbers.
- **Reader layer** (the main text): plain headings, an analogy, the answers to the questions a newcomer asks, natural-language caveats.
- **Appendix layer** (end of the document, or a companion file): the full ledger, sources, unread sources, the to-confirm list, and for engineers the working-layer items.

Rigour is not lowered by this split. Every claim is still traced in the ledger; it is only moved out of the reader's way. Nothing unverified may be presented as fact in the main text.

Two finished examples ship with the skill. `references/worked-example-hvac-zh.md` is the conversation this method came from: it predates the template and does not follow it, but its pace (one plain question per section, a picture early, almost no tags in the text) is the model for the reader layer at tier 1 and 2. `templates/lpu-gpgpu-prefill-decode.md` is a finished, checked output of the method (see "Template" below). Read them for tone and depth, and only if the target system is not a refrigeration loop or an AI-inference stack. Do not reuse their structure, numbers or analogies in another domain unless the reader brought them up.

## When to use

- The user wants to understand a product or component in context, not just its datasheet.
- A claim like "the sensor controls X" feels hollow: it names an effect but not the mechanism.
- Someone must explain a technical product to a non-expert (investor, customer, new teammate) and the explanation keeps missing the "why".
- The user says some version of "what am I missing?" about a physical system.

Do not use it for questions with a one-line factual answer, or when the user only wants a summary of a document they already have. It has been used on physical systems only; for business or software processes, treat it as untested.

## Reader tiers

Choose a tier in stage 1, state it lightly in one line, and let it set how much of the working layer reaches the page.

| | Tier 1: beginner | Tier 2: investor, customer, product | Tier 3: engineer, due diligence |
|---|---|---|---|
| Signals | "零基础", "小白", "通俗", "给外行讲" | "I'm an investor", a pitch, product comparison, selection | "I'm an engineer", specs, failure modes, due diligence |
| Goal | A correct mental picture in five minutes | Mechanism, trade-offs, and the questions to ask an expert | A traceable causal chain with edge and failure analysis |
| Length (guide) | 1,200 to 2,200 Chinese characters, or about 800 to 1,400 English words | 2,500 to 4,000 characters | No cap; completeness and traceability win |
| Opening | One-page summary: at most 10 lines and one diagram of at most 6 nodes | The same, plus one line on what it means for the decision | Summary, variant and operating-condition statement, system diagram |
| Questions | 5 to 8 newcomer questions as sub-headings, each answered in the text | 4 to 6 mechanism and business questions | The architecture differences, edge cases and hidden assumptions |
| Analogy | Required: one anchor analogy plus where it breaks | Recommended, then move to real metrics | Optional |
| Formulas, numbers | No formula in the text (footnote or appendix). Three to five scale numbers | Key relation with a plain translation; one minimal set of illustrative numbers | Full formulas, units, reference basis, consistent worked numbers |
| Diagrams | 1 to 2, each at most 6 nodes | 2 to 3 | 2 to 4, including sequence and control loop |
| Component card | Single part: 3 plain rows. Whole machine: a 3-column division-of-labour table | Single part: 5 rows. Whole machine: 4-column table with the bottleneck | Single part: the full 8 fields. Whole machine: coupling and failure table |
| Knobs, disturbances, results | Fold into "what is hardest to control and how it is protected"; no matrix | Plain heading, the 3 or 4 most important trade-offs | Full lists and the knob-by-result matrix |
| Evidence in text | No bracket tags; natural-language caveats; at most light footnote markers | Natural-language caveats and light footnotes; ledger in the appendix | Inline `[source: X]` tags allowed in tables and key numbers; full ledger |

If the tier is not stated, infer it from the context: a general "how does X work" gets tier 1, a business setting gets tier 2, a technical review gets tier 3. If the user later asks for more depth, expand from the same ledger; do not start over.

## The method: seven stages

This is the order of **analysis**. The output template reorders it for the reader. Stages are not strictly one-way: stage 6 can send you back to stages 3 to 5.

Unknown unknowns are found in stages 4 to 6. Stage 7 collects and ranks them.

### 1. Orient: the reader, the system, the premise

Write down, in the user's own words:

- (a) the question they asked;
- (b) what they already believe (their current model, even if wrong);
- (c) what they will do with the answer (a decision, a pitch, a product choice).

Pick the reader tier (see above). Then frame the system in one sentence: what is moved, converted or controlled, and for whom. Name the **job**, not the hardware ("moves heat from where it is cold to where it is warm", not "has a compressor"). Name the boundary.

Check the premise. Does the component the reader asked about actually exist in this system, and in which variants? If it is only sometimes true, say so first.

If any of (a) to (c) is missing and the user is reachable, ask once. Otherwise state your assumption in one line at the top of the document.

**Questions map.** Draft the 5 to 8 questions a newcomer at this tier would ask first. Cover four angles:

- *Physical intuition or safety:* "Does the water actually touch the wafer? Won't it ruin the chip?"
- *Naive alternative:* "Why not use a brighter laser, or just a temperature sensor?"
- *Scale check:* "Does it really move that fast without spilling?"
- *Common confusion:* "Is it carving the silicon like an engraver, or taking a photo?"

You may anticipate these, but do not claim the user asked or believed them. In the text write "很多人第一反应会问……" or "a common first question is…", never "you asked". Questions the user really asked come first and are marked as theirs.

**Coverage rule:** every question on the map is answered directly in the main text, as a sub-heading or a call-out, not left to a Q&A at the end.

Output (working layer, plus one line at the top of the document): the reader's question, their starting model, the decision it feeds, the tier, a one-sentence purpose, the boundary, and the questions map.

### 2. Gather evidence before you explain

Decide where each kind of fact will come from: material the user gave you, sources you open in this session, or general textbook principle.

- If a search or fetch tool is available and the domain is not one you can derive from textbook physics, search before tracing the workflow. Prefer service manuals, standards, patents and textbooks over vendor blogs and reposted documents.
- Say which variant you are explaining (model, architecture, mode, operating condition). Facts about the physics belong to the whole class; facts about parts, thresholds and control logic belong to a variant.
- Keep a **claim ledger** in your working notes. Tag every architecture claim (what parts exist, where, who consumes the signal, which control strategy) and every number as one of: `[source: <name>]`, `[textbook principle]`, `[calculated]`, `[assumed]`, `[inferred]`, `[to verify]`.
- Cite only sources you actually opened in this session. Never write a URL from memory. Say which sources you could not open.
- If you have no source access, say so in the first lines and treat every variant-specific claim as `[to verify]`.

Output: the claim ledger. It becomes the appendix. See "Evidence layering" below for how it reaches the reader.

### 3. Trace the flows

Draw the minimal path that gets the job done in one clearly stated normal operating condition.

- For each node say what flows or changes: material, energy, or information. Draw the material or energy path first, then the information and control path as a separate line.
- Give every step a number. Name the state at each point and the law that governs the step.
- Say whether each path closes into a loop. Do not force a loop. Keep branches, storage, losses and delays only where they change the explanation.
- **Minimal numbers.** Use illustrative numbers only when three to five of them unlock the intuition (for example "-5 °C outdoor air against -15 °C refrigerant"). Label them as illustrative and name the variant. At tier 1, give a single sentence of scale instead of a multi-step table; never chain several assumed numbers in the text only to satisfy a checklist. At tier 3, give one consistent worked set so the key relation can be checked by arithmetic; if you cannot make a consistent set, say so instead of inventing one.

Ask here: what state is the thing in before and after each step? Where does the output really come from: does the system generate it or move it? What does the reader's current model predict about this path?

Output: a numbered path with the state at each point (a diagram, at most 6 nodes for the one-page summary, more in the body), and the numbers you will use.

### 4. Find the key relation (the pivot)

The pivot is a **relation**, not just a quantity: "`<variable>` is set by `<driver>`", where most readers assume the variable is fixed or directly settable. Example: boiling point is set by pressure.

Generate candidates from three places:

- The why-chain: start from the reader's question and ask "what would have to be true for this to make sense?" until you reach a law that is not specific to this product.
- Every quantity in the path that the reader would call a constant or a setpoint.
- Every quantity that appears in two or more steps.

Keep a candidate only if it passes all three:

1. **Explanatory power.** Stated in one sentence, it answers the reader's original question and at least two other "why is it built this way" questions.
2. **Counterfactual.** If the relation did not hold, a major part of the system would be unnecessary or would not work.
3. **It places the component.** The component measures, sets or protects this variable or its driver.

For each kept relation write, in the working notes: the operating conditions it applies in, what you would observe if it is right, what observation would overturn it, and at least one rejected candidate with the reason.

Then name the **binding limit** separately: the budget or envelope that makes the pivot matter (engine power, a temperature ceiling, a refractive index). The pivot explains behaviour; the limit says where behaviour stops. If nothing passes, write "no single pivot" and give the two or three coupled relations. Do not force one.

**Plain statement.** In the reader layer, the pivot becomes one plain sentence, its conditions become "this holds when…", and the limit becomes "the ceiling is…". The rejected candidates, the overturn test and the loop-back stay in the working notes (tier 3: appendix).

**Anchor analogy (tier 1 and 2).** Choose one analogy that maps the causal mechanism. See "Analogies" below.

**Checkpoint.** Answer the reader's original question in three plain sentences using only the pivot and the path. If you cannot, go back to stages 3 and 4. In the document these three sentences become the "in three steps" part of the one-page summary; never label them a checkpoint.

Ask here: which "constant" is really a function of something? Which two things must lie on opposite sides of a value for the system to work at all?

Output: the pivot relation, its conditions, the binding limit, the rejected candidates, one anchor analogy with its limits, and the three-sentence answer.

### 5. Place the component and classify the variables

**Choose the card by question type and tier.**

- **Type A, one component's role** ("what does a pressure sensor do in X?"): tier 1 uses a 3-row plain card (where it sits and what it does; what happens if it is wrong or missing; why it cannot just be swapped). Tier 2 uses 5 rows (where and what it measures; what it is used to work out or decide; consequence of a wrong reading; what it cannot see; why this one). Tier 3 uses the full 8 fields below.
- **Type B, a whole machine or several subsystems** ("how do the four parts work together?"): do not force the sensor card. Use a division-of-labour table with these columns: *what it is responsible for; what it is most afraid of or limited by; how it constrains the others; what you would see if it went wrong.* Add a coupling diagram. Leave out rows that do not apply (for example "if absent: no replacement").

The full card, for each job the component does (one per job, three at most; say which one the reader asked about):

| Field | Question |
|---|---|
| Where | Which step, which physical location? |
| Measures | What does it actually sense? |
| Infers | What does the controller derive from it, through what conversion and with which other inputs? |
| Decides | Which decision or actuator uses the reading? Say whether it is monitoring, an operator command, closed-loop control or independent protection. |
| If it reads wrong | What goes wrong, how fast, and would the system notice? |
| If it is absent | What does the system fall back on? |
| Blind to | What can it not see? |
| Why this and not | The nearest alternative, and what it would cost or lose |

The "Infers" row is where unknown unknowns hide. Keep "could be inferred" apart from "this controller does infer it"; the second needs evidence.

**The variables.** Sort every quantity in the path into **knobs** (what someone can set directly; say who), **disturbances** (what nobody in the system sets: load, weather, supply quality) and **results** (what follows from their balance). Most systems cannot set their key quantity directly. If the reader thinks a result is a knob, that is a pivot candidate. For a tier 3 reader add a knob-by-result matrix with the direction of each effect and "unclear" where you do not know.

In the reader layer these words are not used as headings (see "Reader-layer vocabulary").

Ask here: why are there two of something, and what does each see that the other cannot (they may also be redundant or cross-checking)? Which quantity can the controller only influence?

### 6. Stress the edges

Walk four cases and say what changes in each:

- **Regimes:** the two to four normal operating zones and what switches the system between them.
- **Extreme:** the hardest operating condition. What happens when the condition that makes it work is nearly gone?
- **Transient:** start-up, switch-over, defrost, fault recovery. How far do transients exceed steady-state values?
- **Failure:** what the protection logic exists to prevent. Every protective part points at a failure the reader has not imagined. Ask "what does this part prevent?" of every protective part.

The card covers the component failing; this stage covers the system failing and the guard parts that exist for it.

**Loop back.** If an edge case needs a variable or part that is not in the path, go back and add it, then re-check the pivot. In the document the result appears as a normal next step ("another difficulty follows…"), never as "added from a loop-back".

### 7. Harvest, check and deliver

**Harvest.** Collect what stages 3 to 6 turned up, plus the cross-cutting probes below. Write each item as: the prediction a newcomer would make → the relation or condition they would miss → what it changes for the reader's decision. An item counts only if it also has an evidence tag in the ledger. Rank by effect on the decision; there is no minimum. At tier 1 fold the items into the body answers or a short "three things people most often get wrong"; do not repeat earlier sections.

**Cross-cutting probes.** Ask after stage 6:

- Alternative: why this component and not a cheaper or more direct measurement?
- Role reversal: is there a mode that swaps the roles of two parts?
- Silent failure: if the reading drifts by 10 percent, does anything notice?
- Ranges: are there zones in the same system that differ by an order of magnitude?
- Shared budget: what limited quantity do several parts compete for?
- Units and reference: gauge or absolute, signed or unsigned, nominal or measured?
- Author's blind spots: what could you not establish? What would a field engineer say is missing?

**Split** universal principle from variant-specific detail.

**Assemble** the three layers (see the template). **Check:**

- The figures, text and summary agree on each key arrow, direction, unit and mode.
- Pick one situation not covered in the document, predict the behaviour from the pivot, and check it against a source or put it in the to-confirm list.
- Audit the ledger: every architecture claim and number is tagged; every cited source was opened in this session.
- Run the readability gate and the rigour gate in the checklist.

**Stop** when the reader's core question has a conditional answer, every key claim is traceable, and the remaining uncertainty and its effect are written down. If missing evidence would change the main conclusion, deliver a conditional version and name the single most decisive document to obtain.

If the ledger is not included in the document, close with one line offering to expand it ("如果想看完整的数据来源、推导或更深的工程边界，告诉我，我把核查台账展开。"). When the appendix is included, add no closing offer: it duplicates what the reader can already see, and the template has none.

## Evidence layering

- **Ledger, always.** Keep the full ledger through stages 2 to 7. At the end it goes to the appendix or a companion file (`<topic>-台账.md`).
- **Tier 3:** inline tags are allowed in tables and on key numbers.
- **Tier 1 and 2:** no inline bracket tags in the main text. Instead:
  - State the scope and "numbers are illustrative" once, at the top.
  - Where a claim is uncertain or variant-dependent, say so in plain words in the same sentence ("具体数值随机型而异", "这一点我没能核实").
  - A light origin marker in parentheses may follow a key number: （实测） measured, （厂商自述） the vendor's own claim, （推算） computed by you, （示意） an illustrative assumption. The template uses exactly these four.
- **Low-confidence content is not silently dropped and not stated as fact.** Downgrade it to one plain "待确认" sentence, or move it to the appendix. Anything the reader could mistake for settled that is not must carry a plain caveat where it appears.
- **Working-layer items stay out of the main text at tier 1 and 2:** rejected candidates, what-would-overturn-it, loop-back log, prediction test, stage numbers, the premise-check boilerplate. They live in the appendix at tier 3.

## Reader-layer vocabulary

The method's own words are scaffolding. Do not use these as headings or unexplained prose in a document for a reader: *pivot, binding limit, knobs, disturbances, results, claim ledger, component card, regime, transient, harvest, loop-back, checkpoint, unknown unknowns, Stage N, "this skill"*. Do not leave English field names in a Chinese document.

Turn every heading into a plain question or a takeaway in the reader's domain. `references/plain-language.md` has a table of replacements. Examples: "Knobs, disturbances, results" becomes "哪些参数能直接调，哪些只能靠配合？"; "binding limit" becomes "做到头会卡在哪".

## Analogies

- **When:** required at tier 1, recommended at tier 2, whenever you introduce the system's core job, a counter-intuitive key relation, or an abstract control trade-off (what can be tuned and what cannot).
- **How to choose:** map the causal mechanism, not the surface look. Test: does the analogy still behave correctly when you change the driver? Good: "boiling point depends on pressure" through a pressure cooker, where water boils above 100 °C. Weak: "a lithography machine is like a printer", which hides the optics. Use one anchor analogy for the system, plus short micro-analogies only where needed.
- **Where it breaks (required):** after every anchor analogy, write one or two plain sentences on what the real system does differently, so the reader does not over-extend it. Example: "'拍照缩印' helps you see it is not engraving with a laser, but it differs from an ordinary camera in two ways: the light passes only through a narrow slit while wafer and pattern sweep past each other, and a chip is exposed dozens of times, each layer aligned within a few nanometres."

## Output template

Three layers. Short sections, a diagram per path, tables only where they help. Write the document in the user's language. Select sections by tier; do not pad. A complete instance is in `templates/` (see "Template" below).

```markdown
# <Plain title that answers the core question>

> Scope in one line: which example machine or variant this explains, and its boundary. Numbers build intuition; sources and open items are in the appendix.

## 一页读懂 / The short version     (at most 10 lines, plus ONE diagram of at most 6 nodes)
- One sentence, in an everyday analogy: what the system does.
- The one thing that matters most, in plain words (the key relation, no formula first).
- Diagram: the trunk only.
- In three steps: three plain sentences that answer the user's question.

## <Body: one plain question or takeaway per heading, following the questions map>
### 1. <The thing newcomers get wrong first, and the 3 or 4 words that must be defined>
### 2. <Why it has to work this way (anchor analogy + where it breaks)>
### 3. <Walk through it once: what happens from start to finish>
### 4. <How the parts divide the work and hold each other back (card by type and tier)>
### 5. <What can be adjusted directly, what cannot be avoided, and what protects it at the extremes>
### 6. <Three to five things people most often miss / "you might also ask">   (every question on the map is closed)
### 7. <What this means for your question or decision>   (only if the reader has a decision; labelled as judgement)

---
## Appendix: sources, what is general and what is model-specific, open items
- General principle versus model-specific table
- Formulas and worked numbers moved out of the body
- The claim ledger: sources opened, sources not opened, to-confirm list with who or what can confirm each
- Tier 3 only: rejected pivot candidates, what would overturn the key relation, prediction test, diagram check
```

Diagrams: prefer mermaid (`flowchart LR`, `sequenceDiagram`). Put labels in quotes and avoid semicolons in sequence messages. If a mermaid renderer is available, run it; if not, re-read each diagram against these rules and write "diagrams not render-checked" in the appendix.

## Template: a finished instance

Resolve bundled templates and references from the installed skill directory. Write
deliverables to the user's working directory.

`templates/lpu-gpgpu-prefill-decode.md` and `.html` are a complete, checked output of this method: a whole-machine question (how a GPU and an LPU split prefill and decode), written in Chinese for a beginner and for an investor-type reader. Treat it as the model for **shape**, not for content.

- **Copy the shape:** an opening note that says what the example is and how to read the number-origin markers; a short version with one small diagram; headings that are plain questions; a comparison table of what each part does, fears and holds back; one worked set of numbers with its assumptions stated; "what people most often get wrong"; a judgement section labelled as judgement, ending in the questions to ask a vendor; and an appendix (what is general and what is specific, the arithmetic, the claim ledger saying what was and was not opened, the open items).
- **Do not copy:** its numbers, its analogy (the encyclopedia), its mode names or its sources. They belong to that system.
- **HTML:** `templates/build_html.py` turns the Markdown into one self-contained page (sidebar contents, tables, inline SVG, no external dependency): `python3 -I "$SKILL_DIR/templates/build_html.py" <input.md> <output.html>` (with `SKILL_DIR` set to this skill directory). The three `fig` functions are specific to the example and are matched to the Markdown's `mermaid` blocks in order; for a new document rewrite them (a flow-box helper and a sequence-diagram helper are there to reuse). The Markdown stays the only source; regenerate the page after every edit.
- **Check by looking:** render the page in headless Chrome and read the screenshot before delivering. The example's figures were fixed this way (clipped labels, overlapping loop frames).

## Worked example (short)

**System:** a heat pump in heating mode. **Job:** move heat from where it is cold to where it is warm.

**Key relation:** refrigerant boiling point is set by pressure. Low pressure after the expansion valve puts the boiling point below the outdoor air, so refrigerant absorbs heat; high pressure after the compressor puts the condensing point above the room air, so it releases heat. **Limit:** the compressor's operating envelope; it is why very cold air makes heating harder.

**Anchor analogy:** a pressure cooker, where more pressure raises the boiling point. *Where it breaks:* a cooker is closed; the refrigerant circulates and is made to boil and condense in two different places on purpose.

**Questions a newcomer asks:** "It's cold outside, where does the heat come from?" "Why does a sensor matter?" "Is the machine making heat?" Each is answered in the body.

**Component card, tier 2 (low-pressure sensor):** sits on the compressor suction line and measures suction pressure; the controller turns it into the evaporating temperature and, with the suction temperature, into superheat, then adjusts the expansion valve; a wrong reading can let liquid reach the compressor or starve the evaporator, and a slow drift may go unnoticed; some designs use a coil temperature probe instead, which is cheaper but slower; it cannot tell whether the charge or a fan is the cause of a low reading.

**Unknown unknowns this surfaced:** boiling point is a function of pressure; the system moves heat rather than making it; a sensor reading is a proxy for a temperature; the condensing temperature cannot be set directly; the reversing valve swaps the roles of the two coils; the accumulator protects the compressor from liquid; lower outdoor temperature forces lower suction pressure and a higher compression ratio; how a frost cycle is triggered differs by model.

## Transfer: starting hypotheses for other domains

These are prompts for where to look first and what would overturn them, not answers. Verify each before presenting it. All current rows are pressure-sensor cases; the method is not limited to them.

| Domain | Likely key relation | Role of the component | What to check |
|---|---|---|---|
| Brake-by-wire | Hydraulic pressure sets braking torque; fluid boiling point limits safe temperature | Reads line pressure to command and verify braking | Brake fluid absorbs water, which lowers its boiling point; vapor lock |
| Hydraulic excavator | Pressure is set by load, and pressure times flow is power, limited by the engine | Pump outlet and pilot pressure feed pump and valve control in some architectures | A relief valve, not the sensor, limits the maximum pressure; the control architecture varies by model |
| Diesel particulate filter | Pressure drop across the filter reflects soot load and also depends on exhaust flow | Differential pressure estimates soot load | The same reading means different soot loads at different flows |
| Pump or water loop | Liquid vapor pressure: water boils at low pressure | Inlet and outlet pressure protect against cavitation | Cavitation damages the pump long before the flow visibly drops |
| Battery thermal management | Coolant or refrigerant saturation temperature sets cell cooling capacity | Loop pressure gives the cooling-loop state | Cell temperature, not loop pressure, is the real target |
| Gasoline direct injection | Rail pressure sets spray atomization | Rail pressure feedback to the engine controller | Fuel vapor pressure rises with temperature, so hot restarts differ |
| Immersion lithography (whole machine, type B) | Resolution depends on wavelength and numerical aperture; the liquid raises the aperture | Four parts that hold each other back: laser, lens, wafer stage, liquid | How the water layer is kept in place at speed and at the wafer edge |

## Related concepts

This method composes established ideas (five whys, FMEA, control theory, theory of constraints, the Feynman test). They are built into the stages above. `references/related-concepts.md` has the full mapping. Do not name them in the deliverable.

## Rules

1. **Start from the reader's confusion, then write for the reader's level.** Restate the question in your own words, pick the tier, and ask what would have to be true for their question to make sense.
2. **Anticipate, do not attribute.** Predicting a newcomer's questions is required; saying the user asked or believed something they did not is forbidden. Mark the user's own questions as theirs.
3. **Plain words first, term second.** Define a technical term the first time it appears, then use it consistently. No method vocabulary in the deliverable.
4. **Every number and every architecture claim is traced in the ledger.** How it shows in the text follows the tier. Do not present remembered values as verified. Say which fluid, model or variant it belongs to.
5. **Separate universal from variant-specific.** The physics is universal; the sensor count, thresholds and control strategy are not. Do not write one model's logic as a general mechanism.
6. **Do not invent product claims.** If a statement depends on a specific product, mark it as a placeholder for the owner to fill in, or cite the source you opened.
7. **Never fabricate evidence.** No URLs from memory, no thresholds you cannot source, no attributed quotes from the user that they did not say.
8. **Do not force structure.** No forced loop, no forced single pivot, no minimum number of items, no card fields that do not apply.
9. **An analogy comes with its limit.** Never leave an analogy without saying where it breaks.
10. **Keep the working layer out of the reader's way.** Rejected candidates, overturn tests, loop-back logs and prediction tests are not main text at tier 1 or 2.
11. **Diagrams must be checked.** Render them if you can; otherwise say they were not render-checked.
12. **End with what to confirm,** naming who or what document can confirm each item.

## Checklist before delivering

### A. Readability gate (every tier)

- [ ] The reader tier is stated and the length, formulas, diagrams and card depth match it
- [ ] The first screen is a short version: at most 10 lines and one diagram of at most 6 nodes, answering the question in plain words
- [ ] No method vocabulary appears as a heading or unexplained prose; no English field names in a Chinese document; no "Stage N" or "this skill"
- [ ] Every question on the questions map is answered in the main text, not only in a Q&A
- [ ] The anchor analogy is followed by where it breaks; every term is explained on first use
- [ ] No inline bracket tags in the text at tier 1 or 2; uncertainty is stated in plain words where it occurs
- [ ] Headings are questions or takeaways a reader could have asked; sections end by leading into the next question
- [ ] No fact is explained in full more than twice; later sections point back

### B. Rigour gate (in the ledger and appendix)

- [ ] Scope names the variant, mode and operating condition
- [ ] A claim ledger exists; every architecture claim and number is tagged; every cited source was opened this session; unopened sources are listed
- [ ] A key relation with its conditions and what would overturn it, a binding limit, a rejected candidate, or "no single pivot" (kept in the working layer or tier 3 appendix)
- [ ] The three-sentence answer matches the one-page summary
- [ ] Card chosen by question type and tier; knobs, disturbances and results separated (matrix at tier 3)
- [ ] Regimes, extreme, transient and failure cases covered; any new variable was fed back into the path
- [ ] Harvested items are ranked by effect on the decision, with no padding
- [ ] Prediction test done on one situation the document does not cover
- [ ] Universal and model-specific content separated
- [ ] Diagrams rendered, or marked "not render-checked"
- [ ] The to-confirm list names who or what document can confirm each item

See `references/testing.md` for scenarios to test this skill, and `references/plain-language.md` for the replacements for the method's own vocabulary.
