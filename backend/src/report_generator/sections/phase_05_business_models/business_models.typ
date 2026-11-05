#import "/rendering/style.typ": *

#let potential-colors = (high: accent, medium: palette.at(2), low: muted)

#let mark(number) = numbering("A", number)

#let code-badge(code, radius: 0.95em, fill: palette.at(0), ink: white, stroke: none) = circle(
  radius: radius,
  fill: fill,
  stroke: stroke,
  align(center + horizon, text(font: sans, size: 11pt, weight: "bold", fill: ink, code)),
)

// Drawn, not a glyph: the bundled fonts lack ★
#let star(size: 0.9em) = box(baseline: 0.12em, polygon(
  fill: palette.at(2),
  ..range(10).map(index => {
    let radius = if calc.even(index) { size / 2 } else { size / 4.6 }
    let angle = -90deg + index * 36deg
    (size / 2 + radius * calc.cos(angle), size / 2 + radius * calc.sin(angle))
  }),
))

// One to three filled dots
#let dots(score) = box(stack(dir: ltr, spacing: 3pt, ..range(3).map(index => circle(
  radius: 3.5pt,
  fill: if index < score { accent } else { rule },
))))

#let name-of(model, categories) = categories.at(model.category - 1).name

// Score and rating
#let total(model, most, text-labels) = {
  let color = potential-colors.at(model.potential)
  [#text(font: sans, size: 13pt, weight: "bold", fill: color)[#model.score#text(size: small, weight: "regular", fill: muted)[/#str(most)]] #h(0.3em) #label(text-labels.potential.at(model.potential), fill: color)]
}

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

// One line per option
#let overview(models, categories, most, text-labels) = table(
  columns: (auto, 1.1fr, 1.4fr, auto),
  inset: (x: 0.5em, y: 0.65em),
  align: (x, y) => if x == 3 { right + horizon } else { left + horizon },
  stroke: (x, y) => (bottom: 0.4pt + rule),
  table.header([], label(text-labels.option), label(text-labels.money-flow), label(text-labels.potential-label)),
  ..models
    .map(model => (
      code-badge(mark(model.category), radius: 0.8em),
      text(font: sans, size: 11pt, weight: "bold")[#name-of(model, categories)#if model.best [#h(0.25em)#star()]],
      text(font: sans, size: 10pt)[#model.payer #h(0.2em) #text(fill: accent, weight: "bold")[→] #h(0.2em) #model.revenue],
      total(model, most, text-labels),
    ))
    .flatten(),
)

// One criterion with its reason and sources
#let reason(name, it, weight, text-labels) = (
  [#label(text-labels.criteria.at(name))#if weight > 1 [ #text(font: sans, size: small, weight: "bold", fill: accent)[×#weight]]],
  dots(it.score),
  [
    #it.why
    #if it.sources.len() > 0 {
      h(0.2em)
      it.sources.map(source => link(source.url, box(text(size: small, fill: accent)[#source.name ↗]))).join(text(fill: muted)[ · ])
    } else { text(size: small, fill: muted)[(#text-labels.unsourced)] }
  ],
)

// One option in full
#let assessment(model, categories, weights, most, text-labels) = block(
  width: 100%,
  breakable: false,
  inset: (y: 0.9em),
  stroke: (bottom: 0.4pt + rule),
  {
    set text(font: sans, size: 10pt)
    set par(justify: false, leading: 0.6em)
    grid(
      columns: (auto, 1fr, auto),
      column-gutter: 0.6em,
      align: horizon,
      code-badge(mark(model.category)),
      text(size: 12pt, weight: "bold")[#name-of(model, categories)#if model.best [#h(0.25em)#star()]],
      total(model, most, text-labels),
    )
    v(0.5em)
    text(size: 10.5pt, model.meaning)
    v(0.35em)
    [#label(text-labels.example-offer, fill: accent) #h(0.3em) #model.example_offer]
    v(0.6em)
    grid(
      columns: (auto, auto, 1fr),
      column-gutter: 0.9em,
      row-gutter: 0.75em,
      align: (left + top, left + top, left + top),
      ..weights.pairs().map(((name, weight)) => reason(name, model.at(name), weight, text-labels)).flatten(),
    )
    // the recommendation shows the best one's
    if not model.best {
      v(0.6em)
      text(fill: muted)[#label(text-labels.verdict) #h(0.3em) #model.verdict]
    }
  },
)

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
      let most = 3 * it.weights.values().sum(default: 0)
      subsection-title(5, text-labels.money)
      category-strip(it.categories, it.models.map(model => model.category))
      v(0.9em)
      overview(it.models, it.categories, most, text-labels)
      subsection-title(5, text-labels.assessment)
      for model in it.models.filter(model => model.best) {
        block(width: 100%, breakable: false, fill: tint, stroke: (left: 3pt + palette.at(2)), inset: (x: 1em, y: 0.8em))[
          #set text(font: sans, size: 10.5pt)
          #label(text-labels.recommendation, fill: palette.at(2)) \
          #v(0.2em)
          #star(size: 1em) #h(0.2em) #text(size: 12pt, weight: "bold", name-of(model, it.categories)) \
          #v(0.2em)
          #model.verdict
        ]
      }
      for model in it.models {
        assessment(model, it.categories, it.weights, most, text-labels)
      }
    }
  })
}
