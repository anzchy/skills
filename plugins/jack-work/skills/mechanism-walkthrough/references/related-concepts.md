# Related concepts: how they map to the method

The method composes established ways of thinking. This file is background: use it to pick the right tool when a stage gets stuck. Do not name-drop these in a deliverable. The author did not verify the attribution or exact definition of each item; check before citing any of them publicly.

## What each concept changes in the stages

| Concept | Core idea | Where it lands | Note on overlap or limits |
|---|---|---|---|
| **Jobs to be done** | Ask what job the product was hired to do, not what it is | Stage 1: name the job, not the hardware | Only clarifies the reader's or user's task |
| **Function analysis** (FAST, TRIZ) | Break a system into functions, not parts | Stage 3: draw the main path by function first | More engineering-oriented than jobs to be done |
| **Systems thinking, stocks and flows** | Look at stocks, flows, feedback and delay | Stage 3: separate material, energy and information; mark real feedback, storage and delay | Leverage points can be rules, goals or information flows, not just a state variable |
| **Leverage points** (Meadows) | Find where a small push changes the system | Only when the task is how to intervene | Asks "where to intervene"; the pivot asks "how to understand". Do not use it to pick the pivot |
| **First principles** | Break down to irreducible facts and rebuild | Stage 4: derive the expected phenomenon from a physical relation, with stated assumptions | Gives general physics, not facts about a given model |
| **Theory of constraints** | Output is limited by the weakest link | Stage 4: the **binding limit**, stated separately | Not the same as the pivot: the pivot is the relation that explains behaviour, the limit is where behaviour stops |
| **Five whys** | Keep asking why until you reach a mechanism | Stage 4: the why-chain that generates pivot candidates | Stop at a mechanism you can check; allow several causal paths |
| **Cybernetics** | Sensor, controller, actuator as a loop with feedback | Stage 5: card fields and the knob, disturbance, result lists | Explains the control loop; does not decide whether this controller really uses the signal |
| **FMEA** | For each part ask "if it fails: local effect, system effect, protection" | Stage 5 card ("If it reads wrong", "If it is absent") and stage 6 failure case | Starts from the failure mode and goes forward |
| **Pre-mortem** | Assume the project failed and work back to the cause | Stage 6: start from an unexplained bad outcome and look for candidate causes | Starts from the outcome and goes backward; different from FMEA |
| **Chesterton's fence** | Do not remove it until you know why it is there | Stage 6: ask what each guard part prevents; also stage 5 "Why this and not" | A guard part may have several purposes; write each, with evidence |
| **Feynman technique** | Explain simply; where you stumble, you do not understand | Stage 4 checkpoint (three sentences) and stage 7 prediction test | A test, not an analysis method |
| **Circle of competence** | Know what you do and do not understand | Stage 2 and 7: shrink the claim where evidence or expertise is missing; the author's own blind spots | Same effect as marking claims `[to verify]` |
| **Fermi estimation** | Check plausibility by order of magnitude | Stage 3: a one-line sanity check of the illustrative numbers | Label an estimate as an estimate, not a measurement |
| **Socratic questioning** | Probe an idea with a sequence of questions | Built into the "Ask here" lines | The probes are, in effect, Socratic questions |
| **Known-unknown matrix** (Rumsfeld matrix, Johari window) | Sort things into known and unknown, by what you know about them | Stage 7: separate the reader's unknown unknowns from the author's own | It names the category; it does not say how to dig one out. Its origin and exact attribution were not checked |
| **Munger's latticework** | Apply several disciplines' core models to the same problem | Background only; the cross-checks in stages 4 to 6 already compare models | Not a step |

## Which stage reaches for which

| Stage | Concepts to reach for |
|---|---|
| 1. Orient | Jobs to be done, function analysis |
| 2. Gather evidence | Circle of competence |
| 3. Trace the flows | Systems thinking, function analysis, Fermi estimation |
| 4. Find the key relation | First principles, five whys, theory of constraints |
| 5. Place the component and classify the variables | Cybernetics, FMEA, Chesterton's fence |
| 6. Stress the edges | FMEA, pre-mortem, Chesterton's fence |
| 7. Harvest, check and deliver | Feynman technique, known-unknown matrix, Socratic questioning |

## What this method adds

- **Placing one component inside the whole workflow.** Most of the concepts above analyze a system or a failure. Few ask what one part senses, infers and decides, whether the controller actually uses it, and what it is blind to.
- **Concrete probes tied to stages.** The known-unknown matrix says the category exists; the "Ask here" lines and cross-cutting probes give you questions to find items in it.
- **An evidence discipline.** The claim ledger separates physics, architecture and numbers, and tags each.
