# Visuals

She learns a lot from pictures and asks for more of them. A picture drawn into the Obsidian note is easy to miss: draw more, and put them **in the chat**.

A wrong picture does more harm than none, so every picture is checked before she sees it.

## When to draw (without being asked)

Draw when any of these happens:
- She says she's confused, lost, or asks to go slower, or asks for a picture.
- The same step fails twice.
- The step is about geometry, direction or shape:
  - free-body diagrams, vectors and components, moments and lever arms;
  - tangent lines and slopes (e.g. the tangent to eˣ through the origin);
  - a function and its inverse reflected in y = x, or a restricted domain (sin on [−π/2, π/2] → arcsin);
  - asymptotes and limits (arctan's range, horizontal asymptotes);
  - related-rates set-ups (ladders, cones, a light beam).
- The step is a picture-shaped chemistry idea: an ICE table filling in, energy or reaction diagrams, Q-vs-K on a number line, shifts for T, P and V, a titration or buffer curve, the pH log scale.
- She has to choose between methods or equations with 3 or more branches ("weak acid, weak base, salt or buffer?", "which case of Ksp?", "% of sales or fixed $?"). Draw a decision tree.
- How parts link up: how the financial statements feed the plug; a case-analysis flow; the dependency map for a big plan.
- She asks the same question twice, or makes the same slip twice (practice.md "A repeat means...").

Skip it when one sentence or one equation already says it.

**Draw first, not last.** In the first sessions with the diagram tool, all five pictures came only after she asked or after the third slip. For the topics below, draw the picture the first time the topic comes up, before the first check.

## Standard pictures by course

Draw these the first time the topic appears in a session:

- **Chemistry 1302:**
  - an ICE table filling in row by row;
  - Q vs K on a number line, with the shift arrow;
  - the salt acid/base scale (Ka vs Kb of the ions, a tug of war);
  - a decision tree: strong acid, weak acid, weak base, salt or buffer, and the formula for each;
  - a titration curve with the buffer region and the equivalence point marked;
  - a redox ladder (which species is oxidized and which reduced, electrons flowing down);
  - a voltaic cell (anode, cathode, salt bridge, electron direction).
- **Materials 1021:**
  - a stress-strain curve with the yield point, UTS and fracture, plus elastic unloading to show the plastic strain that ductility measures;
  - BCC, FCC and HCP unit cells side by side;
  - edge vs screw dislocations (the extra half-plane, and Burgers vector vs line direction);
  - isostrain vs isostress composites (loaded along vs across the fibres);
  - a polymer chain-structure sorter (linear, branched, cross-linked, network → thermoplastic or thermoset).
- **Calculus 1412:**
  - a function and its inverse reflected in y = x, with the restricted domain shaded;
  - the tangent line through a point off the curve;
  - a related-rates set-up sketch;
  - asymptotes for arctan and for rational functions.
- **Statics 1022:**
  - a free-body diagram next to the real support, for every new support type;
  - the moment arm as the perpendicular distance;
  - 3D force components on axes.
- **Business 1299:**
  - how the income statement, retained earnings and the balance sheet feed the plug;
  - the whole-case answer flow.

## Which tool

Mermaid blocks and `![[...]]` embeds render only in Obsidian, never in the chat. Use these instead:

1. **Diagrams, decision trees, flows, number lines, simple sketches:** draw them in the chat with the app's diagram tool, `mcp__visualize__show_widget`, as SVG.
   - Call `mcp__visualize__read_me` once per session first; load both with ToolSearch if they're deferred.
   - Keep to about 8 boxes or 5-7 drawn elements, with short labels and one accent colour.
   - Write any math in labels in plain Unicode.
2. **Anything plotted or measured** (a function's graph, an FBD with angles, a titration curve, real data): use matplotlib, so the geometry is computed rather than eyeballed.
   - Run the check loop below.
   - Show the PNG in the chat with `SendUserFile` (`display: "render"`).
   - Embed it in the note at close.
3. **Neither tool available:** a markdown table, or a plain-text tree in a code block. Better than nothing; never send raw Mermaid code to the chat.

The lesson log copies only your text into the note. At close, list the session's PNGs in the summary as `![[viz-....png|500]]`. Widget diagrams stay in the chat. If one should be kept, redraw it as a PNG or a Mermaid block in the summary.

## The draw-and-check loop (matplotlib)

1. **Pick the one idea** the picture must show and list its elements, about 5-7 at most. Cut anything that isn't needed.
2. **Write the script** in the scratchpad, not the repo, and save the output to `viz/viz-<short-topic>-<YYYYMMDD-HHMMSS>.png`. The names must be unique because Obsidian finds embeds by file name.
   - Use a white background, dark strokes and at most one accent colour.
   - Use font size 12 or larger, with labels kept off the lines.
   - Use `ax.set_aspect("equal")` for geometry, and leave generous margins.
   - Write labels with mathtext (`r"$A_x$"`) or plain ASCII. Some Unicode glyphs fail in matplotlib's default font.
3. **Run it, then Read the PNG and look at it critically:**
   - Is every direction, angle, sign and position right? Re-derive the geometry if unsure.
   - Does it match the slides' convention (axes, moment sign, labels)?
   - Is anything overlapping, clipped or too small?
   - Would she get the idea from the picture alone?
4. **Fix it and re-render** until it's right. If you can't make a correct picture, drop it and explain in words.
5. **Send it to the chat** with `SendUserFile`, then introduce it in a sentence in your reply. Don't narrate every element.

For a widget diagram, apply the same checks to the SVG before you send it: right directions, right signs, the slides' labels, nothing overlapping.

## The standard to aim for

The model: a real beam next to its FBD, reactions in one accent colour, every force labelled, and nothing extra.

## Her own images

- If she sends a photo of her working or a textbook figure, read it carefully before replying.
- To mark one up (circling the error, adding an arrow), use matplotlib with `imshow`, run the same check loop, save the result to `viz/` and send it to the chat.
