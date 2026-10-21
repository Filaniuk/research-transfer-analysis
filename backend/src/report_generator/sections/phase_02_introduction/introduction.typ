#import "/rendering/style.typ": *

#let figure-title(title) = block(above: 1.8em, below: 0.9em, label(title, fill: accent))

#let month(date) = {
  let (m, y) = date.split("/")
  int(y) * 12 + int(m) - 1
}

// Ausgangslage → Ansatz → Ziel → Stand, one phrase per box
#let logic(it, text-labels) = {
  let keys = ("situation", "approach", "goal", "status")
  let cells = keys.map(key => [#label(text-labels.at(key)) \ #v(0.3em) #text(font: sans, size: 10pt, it.at(key))])
  set par(justify: false)
  grid(
    columns: (1fr, 1.6em, 1fr, 1.6em, 1fr, 1.6em, 1fr),
    fill: (x, y) => if calc.even(x) { tint },
    stroke: (x, y) => if calc.even(x) { (top: 2pt + accent) },
    inset: (x, y) => if calc.even(x) { 0.8em } else { 0pt },
    align: (x, y) => if calc.even(x) { left + top } else { center + horizon },
    ..cells.intersperse(text(size: 14pt, fill: accent, "→")),
  )
}

// The duration as a bar, elapsed part in colour, milestones above in two rows
#let timeline(period, milestones, text-labels) = {
  let (start, end) = period.split(" – ")
  let span = calc.max(month(end) - month(start), 1)
  let at(date) = calc.clamp((month(date) - month(start)) / span, 0, 1)
  let today = datetime.today()
  let now = at(str(today.month()) + "/" + str(today.year()))
  let note(position, dy, body) = {
    let alignment = if position > 0.6 { top + right } else { top + left }
    let dx = if position > 0.6 { (position - 1) * 100% } else { position * 100% }
    place(alignment, dx: dx, dy: dy, text(font: sans, size: small, fill: muted, body))
  }
  set par(justify: false)
  block(width: 100%, height: 6.2em, {
    place(dy: 3.2em, line(length: 100%, stroke: 5pt + rule))
    place(dy: 3.2em, line(length: now * 100%, stroke: 5pt + accent))
    for (index, milestone) in milestones.enumerate() {
      let position = at(milestone.date)
      place(dx: position * 100% - 0.3em, dy: 2.9em, circle(radius: 0.3em, fill: white, stroke: 1.5pt + accent))
      note(position, if calc.even(index) { 0em } else { 1.3em }, [*#milestone.date* #milestone.text])
    }
    note(0, 4.1em, start)
    note(1, 4.1em, end)
    if 0.08 < now and now < 0.92 { note(now, 4.1em, text(fill: accent, text-labels.today)) }
  })
}

// Up to three columns like the project landscape: the area on top, its topics as coloured boxes
#let areas(items) = grid(
  columns: (1fr,) * items.len(),
  column-gutter: 1.2em,
  ..items
    .enumerate()
    .map(((index, area)) => stack(
      spacing: 0.5em,
      block(width: 100%, inset: (bottom: 0.4em), stroke: (bottom: 0.6pt + rule), label(area.title)),
      ..area.items.map(item => block(width: 100%, fill: palette.at(index), radius: 3pt, inset: 0.6em)[
        #set par(justify: false)
        #text(font: sans, size: 10pt, weight: "bold", fill: white, item)
      ]),
    )),
)

#let introduction(it, period, text-labels) = {
  section-header(2, text-labels.introduction, text-labels.introduction-subtitle)
  figure-title(text-labels.logic)
  logic(it.logic, text-labels)
  if period != none {
    figure-title(text-labels.timeline)
    timeline(period, it.milestones, text-labels)
  }
  if it.areas.len() > 0 {
    figure-title(text-labels.areas)
    areas(it.areas)
  }
  if it.sources.len() > 0 {
    v(1.8em)
    set text(font: sans, size: small, fill: muted)
    block(below: 0.6em, label(text-labels.sources))
    for (index, source) in it.sources.enumerate() {
      let shown = if source.starts-with("http") { link(source) } else { source }
      block(above: 0.45em, below: 0em)[\[#(index + 1)\] #shown]
    }
  }
}
