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
  grid(
    columns: (1fr, 1.8em, 1fr, 1.8em, 1fr),
    row-gutter: 1.6em,
    align: (x, y) => if calc.odd(x) { center + top } else { left + top },
    ..rows.map(row => row.intersperse(arrow) + ([],) * (6 - 2 * row.len())).flatten(),
  )
}

// Each kind of result: how many, what, and every item by name, linked to its page
#let outputs(items, text-labels) = {
  let color(it) = if it.planned { muted } else { accent }
  let item(it) = if it.url != none { link(it.url, text(fill: accent)[#it.name ↗]) } else { it.name }
  grid(
    columns: (1fr,) * items.len(),
    column-gutter: 0.8em,
    fill: tint,
    inset: 0.8em,
    stroke: (x, y) => (top: 2pt + color(items.at(x))),
    ..items.map(it => stack(
      spacing: 0.6em,
      text(font: sans, size: 22pt, weight: "bold", fill: color(it), str(it.items.len())),
      text(font: sans, size: 10.5pt, it.label),
      if it.planned { label(text-labels.planned) },
      ..it.items.map(entry => text(font: sans, size: small, item(entry))),
    )),
  )
}

// Who profits: the group in bold and what it gains, one coloured bar each
#let beneficiaries(items) = grid(
  columns: (1fr,) * items.len(),
  column-gutter: 0.8em,
  ..items
    .enumerate()
    .map(((index, it)) => block(
      width: 100%,
      inset: (left: 0.8em, y: 0.3em),
      stroke: (left: 3pt + palette.at(calc.rem(index, palette.len()))),
      stack(spacing: 0.6em, text(font: sans, size: 11pt, weight: "bold", it.group), text(
        font: sans,
        size: 10pt,
        it.benefit,
      )),
    )),
)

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
    #if it.outputs.len() > 0 {
      subsection-title(2, text-labels.outputs)
      outputs(it.outputs, text-labels)
    }
    #if it.beneficiaries.len() > 0 {
      subsection-title(2, text-labels.beneficiaries)
      set par(justify: false)
      beneficiaries(it.beneficiaries)
    }
  ]
}
