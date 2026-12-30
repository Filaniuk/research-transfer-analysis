#import "/rendering/style.typ": *

// Problem → Ansatz → Ziel, one phrase per box
#let logic(it, text-labels) = {
  let keys = ("problem", "approach", "goal")
  let cells = keys.map(key => [#label(text-labels.at(key)) \ #v(0.3em) #text(font: sans, size: 10.5pt, it.at(key))])
  set par(justify: false)
  grid(
    columns: (1fr, 1.8em, 1fr, 1.8em, 1fr),
    fill: (x, y) => if calc.even(x) { tint },
    stroke: (x, y) => if calc.even(x) { (top: 2pt + accent) },
    inset: (x, y) => if calc.even(x) { 0.8em } else { 0pt },
    align: (x, y) => if calc.even(x) { left + top } else { center + horizon },
    ..cells.intersperse(text(size: 14pt, fill: accent, "→")),
  )
}

// Numbered steps in order, three per row: number and title, one sentence, the technologies as small tags
#let steps(items, text-labels) = {
  let step(index, it) = {
    let color = palette.at(calc.rem(index, palette.len()))
    let number = box(circle(radius: 0.75em, fill: color, align(center + horizon, text(
      font: sans,
      weight: "bold",
      fill: white,
      str(index + 1),
    ))))
    let tag(name) = box(fill: color.lighten(88%), radius: 2pt, inset: (x: 0.45em, y: 0.3em), text(
      font: sans,
      size: small,
      fill: color.darken(25%),
      name,
    ))
    stack(
      spacing: 0.7em,
      grid(columns: (auto, 1fr), column-gutter: 0.5em, align: horizon, number, text(
        font: sans,
        size: 11pt,
        weight: "bold",
        it.title,
      )),
      text(font: sans, size: 10pt, it.text),
      if it.technologies.len() > 0 {
        label(text-labels.technologies)
        linebreak()
        it.technologies.map(tag).join(h(0.3em))
      },
    )
  }
  set par(justify: false, leading: 0.75em)
  let arrow = pad(top: 0.35em, text(size: 14pt, fill: accent, "→"))
  let rows = items.enumerate().map(((index, it)) => step(index, it)).chunks(3)
  let line(row) = block(breakable: false, grid(
    columns: (1fr, 1.8em, 1fr, 1.8em, 1fr),
    align: (x, y) => if calc.odd(x) { center + top } else { left + top },
    ..row.intersperse(arrow), ..([],) * (6 - 2 * row.len()),
  ))
  grid(row-gutter: 1.6em, ..rows.map(line))
}

// A numbered list per kind of result; publications full width below
#let outputs(items, text-labels) = {
  let entry(it) = {
    if it.url != none { link(it.url, text(fill: accent)[#it.name ↗]) } else { it.name }
    if it.about != "" [ – #it.about]
    if it.url == none { text(fill: muted)[ (#text-labels.no-link)] }
  }
  let kind(it) = block(width: 100%, breakable: it.kind == "publications", fill: tint, inset: 0.8em, stroke: (top: 2pt + accent))[
    #set par(justify: false)
    // '+': the sources show what was found, there may be more
    #label(text-labels.output-kinds.at(it.kind) + " · " + str(it.items.len()) + "+", fill: accent)
    #set text(font: sans, size: small)
    #enum(spacing: 0.55em, ..it.items.map(entry))
  ]
  grid(columns: (1fr, 1fr), gutter: 0.8em, ..items.filter(it => it.kind != "publications").map(kind))
  for it in items.filter(it => it.kind == "publications") { block(above: 0.8em, kind(it)) }
}

// One card per group of stakeholders; each gain on a ruled line behind a square in the card's colour
#let beneficiaries(items, text-labels) = {
  let color(index) = palette.at(calc.rem(index, palette.len()))
  let gain(benefit, fill) = block(width: 100%, inset: (top: 0.55em), stroke: (top: 0.5pt + rule), grid(
    columns: (auto, 1fr),
    column-gutter: 0.5em,
    pad(top: 0.3em, square(size: 0.42em, fill: fill)),
    text(font: sans, size: 10pt, benefit),
  ))
  set par(justify: false)
  block(breakable: false, grid(
    columns: (1fr,) * items.len(),
    column-gutter: 0.8em,
    fill: tint,
    inset: 0.8em,
    stroke: (x, y) => (top: 2pt + color(x)),
    ..items
      .enumerate()
      .map(((index, it)) => stack(
        spacing: 0.6em,
        label(text-labels.stakeholder-kinds.at(it.kind, default: ""), fill: color(index)),
        text(font: sans, size: 11pt, weight: "bold", it.group),
        ..it.benefits.map(benefit => gain(benefit, color(index))),
      )),
  ))
}

#let introduction(it, text-labels) = {
  section-header(2, text-labels.introduction, text-labels.introduction-subtitle)
  explain(it.glossary)[
    #block(width: 100%, fill: tint, stroke: (left: 3pt + accent), inset: (x: 1.1em, y: 0.9em))[
      #set par(justify: false)
      #text(size: 11.5pt, it.summary)
    ]
    #subsection-title(2, text-labels.logic)
    #logic(it.logic, text-labels)
    #subsection-title(2, text-labels.status)
    #text(font: sans, size: 10.5pt, it.status)
    #if it.steps.len() > 0 {
      subsection-title(2, text-labels.steps)
      steps(it.steps, text-labels)
    }
    #subsection-title(2, text-labels.outputs)
    #if it.outputs.len() > 0 { outputs(it.outputs, text-labels) } else {
      text(font: sans, size: 10pt, fill: muted, text-labels.no-outputs)
    }
    #if it.beneficiaries.len() > 0 {
      subsection-title(2, text-labels.beneficiaries)
      beneficiaries(it.beneficiaries, text-labels)
    }
  ]
}
