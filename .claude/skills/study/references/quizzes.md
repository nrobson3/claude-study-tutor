# Check questions (quizzes)

Use a pop-up quiz for quick discrete calls with one right answer: probe questions, a run of recall checks, retests, and the choices she keeps flipping, such as buffer or not, acidic, neutral or basic, oxidized or reduced, BCC, FCC or HCP, isostrain or isostress. The check after a teaching step is usually a "Now try:" question in the chat (rule 1 below). Problems that need working go in the chat as free response (practice.md), not here.

## What she can see (read this first)

While a pop-up is open it covers the chat, so text you wrote earlier in the same turn is hidden until she has answered. Your reasoning (thinking) is never shown to her at all. In past sessions, explanations and re-teaches landed in exactly those two places, and she answered quiz after quiz without seeing why. So:

1. **Teaching ends its turn with a "Now try:" question in the chat.** Write the teaching step, then one short question she answers in her reply: a number, a word, or a letter from options listed in the text. Her reply is the check, so she never has to type "ok" or "read" just to move on (otherwise she types it again and again). Don't put a pop-up in the same turn as teaching she needs for it.
2. **Every pop-up stands on its own.** Put every number, formula and case fact it needs inside the question text. Never "the table above", "(1)" or "as shown earlier": she can't see them while it's open. The lesson-log hook rejects a pop-up that contains LaTeX or points "above", and you rewrite it.
3. **Every answer gets a visible verdict before the next pop-up, and the verdict is the first sentence of your next message,** before any "saved", "next part" or plan line. Answers that get a "saved" line and no verdict are the common failure.
   - **Right:** one line naming what made it right. In a run of quick checks with nothing new to teach, that line can open the next pop-up's question: "✓ B: ΔG < 0 is the test at constant T and P. Next: …". Otherwise write it as a short reply and end the turn.
   - **Wrong or "I don't know":** a visible re-teach of 2-4 lines in the chat, with the slide content (and citation) restated. Then stop. No pop-up in that turn.
4. **Never two pop-ups in a row** without a visible verdict between them.
5. **Only quiz what she has met.** Don't quiz a term, formula or rule that hasn't been taught in this session or shown in her notes. If a probe touches something new, a wrong answer or "I don't know" isn't a miss: don't log it.
6. **If she skips a pop-up, rejects it or types her answer in the chat instead,** ask the next questions in the chat as plain questions until she answers a pop-up again. Never re-ask the same pop-up.

## The convention (the lesson log depends on it)

Call `AskUserQuestion` with **one question per call**:

```json
{
  "questions": [{
    "question": "At constant T and P, which condition makes a reaction spontaneous?",
    "header": "Check",
    "multiSelect": false,
    "options": [
      {"label": "A", "description": "ΔH < 0"},
      {"label": "B", "description": "ΔG < 0"},
      {"label": "C", "description": "ΔS > 0"},
      {"label": "I don't know", "description": "No guessing: say so and we'll work it out"}
    ]
  }],
  "metadata": {"source": "quiz|B"}
}
```

- **Options:** labels are exactly `A`, `B`, `C` (up to three real options), plus a last option labelled exactly `I don't know`. Each claim goes in the `description`.
- **The key:** goes in `metadata.source` as `quiz|<label>`, decided **before** you ask. For multiSelect, join the labels with `;;`, as in `quiz|A;;C`. She doesn't see it. The lesson log hook grades her answer, writes ✓/✗ into the lesson note, and tells you the grade. Respond to that grade; don't re-grade.
- **Header:** `Probe` for probing, `Check` after a teaching step, `Recall` for retrieval.
- **Math: plain Unicode, never LaTeX, in `question` and `description`** (the same rule as the chat, see CLAUDE.md "Writing"). The pop-up shows `$\mathrm{CO_2}$` as raw code, and the hook rejects it.
  - Subscripts and superscripts: CO₂, H₂O, SO₄²⁻, x², 10⁻³, m/s².
  - Symbols: Δ, °, →, ⇌, ≤, ≥, ≠, ≈, ±, ×, ·, √, π, θ, μ, Σ, ∫.
  - Simple fractions inline: (a + b)/c, ½.
  - Example: "Which process has ΔS° < 0?" with option "2 SO₂(g) + O₂(g) → 2 SO₃(g)".
  - Too complex to write on a line or two of the question (a long derivation, a matrix)? Ask it in the chat as a free-response question instead.
- **The question text holds data, not teaching.** If the question has to explain the idea, the check tests nothing: teach first (rule 1 above).
- **Her answer:** she can type in "Other" or add a note. Treat what she writes as her reasoning: read it, and use it to decide the next question.
- Randomise which letter is correct. Don't let B (or any letter) become the usual answer.
- "I don't know" is information, not failure. Never treat it as wrong, and never shame a guess either.

## Writing options that don't give the answer away

Build the options so the right one can't be spotted without knowing the material:

1. **Bare claims only.** No reasons or "because" in any option. Reasoning goes in your reply after she answers. The usual tell is the correct option being longer and more specific because it carries its own justification.
2. **Start from the true statement and bend it.** Each wrong option is what someone holding one specific, real misconception would claim, written in the same structure, length and register. Which one she picks then tells you which misconception she has.
3. **Tempting, not tricky.** Every distractor is unambiguously wrong on the intended reading.
4. **No uneven formatting.** Bold nothing, or the parallel term in every option.
5. **Only one answer can be right, whatever the case.** Some choices depend on the case, where the slides say "ask whether…" or "use case information OR…". Two examples: whether an expense is a % of sales or a fixed $, and whether dividends follow last year's trend. Never quiz these as universal facts. Either:
   - put the deciding information in the question ("The case says utilities will rise to 2.5% of sales. How do you project utilities?"); or
   - quiz the deciding rule itself ("What decides whether an expense is projected as a % of sales?").

   If you notice afterwards that a question you asked was ambiguous, say so, don't count the miss, and don't log it as a misconception.

Read the finished set cold. If you can tell the answer without knowing the material, rewrite it from step 1.

## After she answers

Everything here is visible text in the chat (see "What she can see").

- **Correct:** confirm in one line, naming what made it right. Move on.
- **Wrong:**
  - Say so plainly.
  - Name the likely misconception: her pick and her note usually show it.
  - Repair the step in 2-4 visible lines, then end the turn. In a probe, probe around it next turn.
- **"I don't know":** for a probe, the ceiling is found. For a check, re-teach the step more simply (visible, then end the turn), and check it again next turn in a different form. Never move on to a new question first.
- **Free text in "Other":** grade it yourself against the key. Partial credit is fine; say exactly what was missing.
- **Retests** use the same kind of case as the miss. If she missed "adjust for seasonality", the retest needs a case where seasonality matters, not the default case where nothing changes.
