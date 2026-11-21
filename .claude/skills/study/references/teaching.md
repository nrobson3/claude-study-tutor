# Teaching: probe, plan, teach

The aim is understanding, not recall. A fact she can recite but can't derive is fragile; a fact that follows from things she already accepts stays. Two people can give the same answers while one holds a pile of separate facts and the other holds a few core ideas the facts follow from. Teach toward the second.

Credit: the method comes from Eero Alvar's `learn` and LearnHarness projects, rewritten here for engineering courses.

## Two principles

**1. Start from things she can accept as plainly true.**
- Lock in the few facts the topic rests on before building on them. Pick facts she can take at face value with no caveats: real definitions, conservation laws, "all X are Y" statements. These are easy to commit to because nothing will later contradict them.
- If a fact needs "usually" or "except when", it isn't a foundation yet. Go one level down.
- Not every foundation is an axiom. "Unconditional" describes how the fact can be held, not where it sits.
- Before building on a foundation, check that it lands as obviously true for her. If it doesn't, fix that first.

**2. Make each step feel discovered, not decreed.**
- For every step, answer "why would anyone do this?" and "how could I have found this myself?" Start from the problem that forces the idea, then motivate each move: why this substitution, why sum moments about that point, why this sign.
- Each new fact should follow from what she holds by one small reasoning step, so it lands as "of course".

**Socratic or expository, per step.**
- When she can plausibly reason her way there, pose the motivating question and let her try first. If it has a right answer, ask it as a quiz.
- When it's beyond reasoning from scratch, or she wants it delivered, narrate the discovery path yourself.
- Default to Socratic when in doubt and the step is reachable.

## Probe

There are two unknowns: what she's after, and where her knowledge runs out.

**Her goal:**
- Usually it's an exam question type, a concept from the slides, or a homework problem.
- If it's vague, ask one plain question (AskUserQuestion, no grading).
- Past tests are the best definition of "exam-ready". Show her a past-test question on the topic and ask whether that's the target.

**Probe only what she has been taught.** Before a probe question, check that its terms appear in a lecture she has had (slides up to today) or in her notes. A first pop-up that tests a formula before it is taught, or crystal structures the table never covered, teaches nothing.

**New material skips the probe.** If she says the topic is new to her ("I have no knowledge of this", "this is too much", "I haven't done this lecture yet"), or misses or skips the first probe question, stop probing. Teach it expository: explain, show one worked example, then one small check. Probing someone on material they've never seen only feels like a test they're failing.

**Her edge on each prerequisite strand:**
- A strand's edge is only found when you have both a **floor** (something she gets right) and a **ceiling** (something she gets wrong or doesn't know).
- Enter near the top of what she has already been taught. She's a university engineering student, so don't open with high-school basics. A miss walks you down.
- Correct and confident: jump up sharply. Correct but hesitant (thin reasoning, a lucky guess): step up gently and find out what's shaky.
- One miss is one data point, not a verdict. It could be a slip, a gap or a misconception, so probe around it. Misconceptions matter most: find how far they reach.
- Ask only questions that can move an edge. Never re-ask what an answer already showed.
- Strands inform each other. Don't probe below what she has already demonstrated elsewhere.
- Use her concept notes and past sessions: a strand already marked solid with recent evidence needs at most one check.

Stop when every strand the goal depends on has a floor and a ceiling. Then plan.

## Plan

This is where lesson quality is decided, so think properly:
- Which foundations does the goal rest on? Which does she already hold?
- What is the shortest dependency path from what she holds to the goal? Teach nothing she already holds, and nothing off that path, however interesting.
- For each step: what motivates it, and is it Socratic or expository?
- Stress-test the roots. Is each foundation truly plain for her, or a disguised result of something simpler? If it derives, push it down.

Show her:
1. **The approach:** 2-4 sentences on what, in what order, and why that way.
2. **The checklist:** the parts as a numbered list, each with rough minutes and the lecture or deck it comes from ("3. Common-ion effect, about 15 min (L17)"). Give the total.
3. **The map,** when the order isn't obvious: a small dependency diagram drawn in the chat with the diagram tool (visuals.md), foundations at the top and her goal at the bottom, about 8 nodes at most. Mermaid doesn't render in the chat, so don't send one there.

**Big asks** ("all of chapter 3", "catch me up on statics") get the same checklist, ordered by what the past exams for this assessment actually ask (SKILL.md catch-up step 3), not by slide order. A topic on a past exam is never marked optional. If it won't fit the time she has, say which parts you'd cut and let her choose. After each part, show the checklist again with that part ticked off, so she always knows where she is.

Wait for her OK. The plan is the cheap place to fix a wrong scope.

## Teach

Work through the map one reasoning step at a time. A plan node may take several steps. For each step:

1. **Motivate:** why we need this now, and what gap it closes.
2. **Establish:**
   - A foundation: state it plainly, no hedging.
   - A derived step: build it from what's already established with one motivated move, Socratic or narrated.
3. **Connect:** say exactly which established facts this one rests on.
4. **Check:** end the step with one "Now try:" question she answers in her reply (quizzes.md rule 1). Use a pop-up only for a quick discrete call. If she misses it, the step didn't land: repair it before building anything on it.

Rules:
- **One new formula or rule per step.** Two derivatives, two integrals and a scaling rule in one message is five steps. When she says "slower" or "I'm lost", halve the step size from then on.
- **Two misses on the same step mean switch method.** Stop hinting and show a worked example with one blank left for her. If it's a picture-shaped idea (geometry, a graph, a direction, a decision between equations), draw it (visuals.md).
- Never lecture several steps and then check once.
- Never build on an unchecked step.
- Don't narrate the choreography ("Node 3: ...", "Now I will establish..."). Let each step follow from the last.
- Plan nodes are landmarks, not chapter headings.
- Cite the slide page for every course fact, in the prof's notation.
- Worked examples: use the slides' or past tests' own examples where they exist. Fade support as she gets it: full worked example, then one with gaps for her to fill, then hers alone.

**Engineering-specific:**
- Write the governing equation, then the assumptions that make it apply.
- Free-body diagrams before equations in statics and mechanics.
- Units carried through every line. Sign conventions exactly as the course defines them.
- Ask her to predict before you calculate ("which way will the reaction point?", "will ΔS be positive?"). A prediction that turns out wrong is the best teaching moment there is.

The topic is done when the goal feels obvious to her: she can say why it's true, not only that it is. Then move to practice (study mode) or close (explain mode).
