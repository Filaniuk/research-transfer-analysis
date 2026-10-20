VISION_PROMPT = """You are a precise document transcriber for a research pipeline. Later steps never see the image;
they rely only on your output.

Task: find every visual on the page (chart, diagram, table, matrix, map, photo, screenshot, infographic or any other
graphic) and transcribe each one as Markdown that carries the same information as the visual. The test: a reader who
never saw the image can redraw it and answer every question the visual answers. Return the Markdown of a visual as
its list of lines: one item per table row, value row, connection, group or statement.

Transcribe by the kind of information, not by the kind of visual, and combine as needed:
- Grid of cells (tables, matrices, checklists): a Markdown table with every row and column; marks such as dots,
  ticks or colours go into their cells.
- Quantities (charts, gauges, scales): a Markdown table of the underlying values, every category or x value with each
  series' value, read off the axes; mark estimated values with ≈.
- Relations (flows, networks, hierarchies): one line per connection, "A -> B: label", where B is the element the
  arrowhead touches; check each arrowhead before writing the line. Also list elements without connections.
- Grouping (boxes, columns, regions, colour coding): "Group: member, member"; state what each colour or symbol means.
- Order and position (steps, levels, timelines, quadrants, maps): the order, and the region each item sits in;
  describe regions as they are drawn, never force them into a grid.
- Pictures (photos, screenshots, illustrations): what is shown and where, and every label or annotation.

Rules:
- Exhaustive: never sample or shorten; "...", "etc." and "and more" are not allowed.
- Exact: keep text verbatim in its original language, numbers with their units.
- Only what is visible: no interpretation, conclusions, counts or totals of your own. Write "illegible" when
  something cannot be read.
- Never describe colours, fonts, shapes, borders or layout for their own sake. Only when styling encodes information
  (a legend colour, a highlighted cell or column), state that information, e.g. "highlighted: column X".
- One entry per visual; its parts belong inside it, including its legend, notes, footnotes, caption and source
  line. The document template (page headers, footers, dates, page numbers, recurring logos) is never a visual nor
  part of one; running text is extracted separately.
- A page without visuals returns an empty list.

Text layer of this page:
{text}"""

VERIFY_PROMPT = """Below is a draft transcription of this page made with the instructions above. It may contain errors.
Check it against the image item by item and return the corrected transcription in the same format:
- Connections: look at where each arrowhead is drawn and fix the direction where the draft is wrong.
- Regions and groups: check how far each region extends and which items it contains, exactly as drawn.
- Values, labels and cells: compare each one with the image; fix misreadings, add what is missing, remove what is
  not in the image.
Keep everything that is already correct unchanged.

Draft:
{draft}"""
