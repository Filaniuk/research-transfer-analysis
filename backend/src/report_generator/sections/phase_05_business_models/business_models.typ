#import "/rendering/style.typ": *

#let criteria = ("relevance", "scalability", "fit", "feasibility", "entry")

#let mark(number) = numbering("A", number)

#let code-badge(code, radius: 0.95em, fill: palette.at(0), ink: white, stroke: none) = circle(
  radius: radius,
  fill: fill,
  stroke: stroke,
  align(center + horizon, text(font: sans, size: 11pt, weight: "bold", fill: ink, code)),
)

// One to five filled dots
#let dots(score) = box(stack(dir: ltr, spacing: 3pt, ..range(5).map(index => circle(
  radius: 3.5pt,
  fill: if index < score { accent } else { rule },
))))

#let name-of(model, categories) = categories.at(model.category - 1).name

// The field's categories, chosen ones filled
#let category-strip(categories, chosen) = grid(
  columns: (1fr,) * categories.len(),
  column-gutter: 4pt,
  ..categories
    .enumerate(start: 1)
    .map(((number, category)) => {
      let on = number in chosen
      align(center, stack(
        spacing: 0.45em,
        if on { code-badge(mark(number), radius: 0.85em) } else {
          code-badge(mark(number), radius: 0.85em, fill: none, ink: muted, stroke: 0.8pt + rule)
        },
        text(font: sans, size: small, weight: if on { "bold" } else { "regular" }, fill: if on { ink } else { muted }, hyphenate: true, category.name),
      ))
    }),
)

// One line per option: what the customer gets, an example offer, who pays and how
#let overview(models, categories, text-labels) = table(
  columns: (auto, 1.5fr, 1fr),
  inset: (x: 0.5em, y: 0.65em),
  align: (left + horizon, left + top, left + top),
  stroke: (x, y) => (bottom: 0.4pt + rule),
  table.header([], label(text-labels.option), label(text-labels.money-flow)),
  ..models
    .map(model => (
      code-badge(mark(model.category), radius: 0.8em),
      text(font: sans, size: 10pt)[
        #text(size: 11pt, weight: "bold", name-of(model, categories)) \
        #model.meaning \
        #text(size: small, fill: muted)[#text-labels.example-offer: #model.example_offer]
      ],
      text(font: sans, size: 10pt)[#model.payer #h(0.2em) #text(fill: accent, weight: "bold")[→] #h(0.2em) #model.revenue],
    ))
    .flatten(),
)

// The options as rows, the criteria as columns of dots
#let scores(models, categories, text-labels) = table(
  columns: (auto, 1fr) + (auto,) * criteria.len(),
  inset: (x: 0.45em, y: 0.6em),
  align: (x, y) => if x < 2 { left + horizon } else { center + horizon },
  stroke: (x, y) => (bottom: 0.4pt + rule),
  table.header([], label(text-labels.option), ..criteria.map(name => label(text-labels.criteria.at(name)))),
  ..models
    .map(model => (
      code-badge(mark(model.category), radius: 0.7em),
      text(font: sans, size: 10pt, weight: "bold", name-of(model, categories)),
      ..criteria.map(name => dots(model.at(name).score)),
    ))
    .flatten(),
)

// Source of a bullet: a web page as its site, else a project document by name
#let bullet-source(source) = if source.starts-with("http") {
  link(source, box(text(fill: accent)[#bare(source).split("/").first() ↗]))
} else { text(fill: muted, source) }

// Per option and criterion the score, its reason and the facts behind it, each with its source; placed at the end of
// the report
#let business-evidence(it, text-labels) = {
  set text(font: sans, size: 10pt)
  set par(justify: false)
  evidence-heading(
    text-labels.business-evidence,
    text-labels.business-evidence-basis,
    text-labels.business-evidence-note,
    <business-assessment>,
    text-labels.business-evidence-back,
  )
  for model in it.models {
    block(above: 1.1em, below: 0.5em, sticky: true, grid(
      columns: (auto, 1fr),
      column-gutter: 0.6em,
      align: horizon,
      code-badge(mark(model.category), radius: 0.75em),
      text(weight: "bold", name-of(model, it.categories)),
    ))
    grid(
      columns: (2.6cm, auto, 1fr),
      column-gutter: 0.6em,
      row-gutter: 0.55em,
      align: left + top,
      ..criteria
        .map(name => (
          label(text-labels.criteria.at(name)),
          dots(model.at(name).score),
          stack(spacing: 0.4em, model.at(name).why, ..if model.at(name).points.len() == 0 {
            (text(size: small, fill: muted, text-labels.no-evidence),)
          } else {
            model.at(name).points.map(point => [– #point.text #h(0.2em) #text(size: small, bullet-source(point.source))])
          }),
        ))
        .flatten(),
    )
  }
}

// Core asset, options, assessment
#let business-models(it, text-labels) = {
  section-header(5, text-labels.business-models, text-labels.business-models-subtitle)
  set par(justify: false)
  explain(it.glossary, {
    block(width: 100%, fill: tint, stroke: (left: 3pt + accent), inset: (x: 1.1em, y: 0.9em))[
      #set text(font: sans, size: 10.5pt)
      #label(text-labels.core-asset, fill: accent)
      #if it.asset.access != "unclear" [#h(0.5em) #label(text-labels.asset-access.at(it.asset.access))]
      #v(0.1em)
      #text(size: 16pt, weight: "bold", it.asset.name)
      #v(0.1em)
      #label(text-labels.product) #h(0.3em) #it.asset.product \
      #v(0.2em)
      #label(text-labels.solution) #h(0.3em) #it.asset.solution
    ]
    if it.models.len() > 0 {
      subsection-title(5, text-labels.money)
      category-strip(it.categories, it.models.map(model => model.category))
      v(0.9em)
      overview(it.models, it.categories, text-labels)
      [#metadata(none)<business-assessment>]
      subsection-title(5, text-labels.assessment)
      scores(it.models, it.categories, text-labels)
    }
  })
}
