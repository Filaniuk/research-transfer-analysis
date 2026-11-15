#import "/rendering/style.typ": *

#let regions = ("europe", "us", "other")
#let region-flags = (europe: "eu", us: "us")
#let mark-size = 16pt
#let logo-size = 24pt

// Bundled flags are all drawn at 3:2
#let flag(code, height: 8pt) = if code != "" {
  box(baseline: 12%, stroke: 0.3pt + rule, image("/rendering/flags/" + code + ".svg", width: height * 1.5, height: height))
}

#let tick(paint) = box(width: 9pt, height: 7pt, {
  let stroke = (paint: paint, thickness: 1.7pt, cap: "round", join: "round")
  place(line(start: (0.8pt, 3.8pt), end: (3.5pt, 6.3pt), stroke: stroke))
  place(line(start: (3.5pt, 6.3pt), end: (8.4pt, 0.8pt), stroke: stroke))
})

#let mark(..args) = box(width: mark-size, height: mark-size, radius: mark-size / 2, ..args)
#let found-mark = mark(fill: accent, align(center + horizon, tick(white)))
#let unclear-mark = mark(
  stroke: (paint: muted, thickness: 0.8pt, dash: "dotted"),
  align(center + horizon, text(size: 9pt, weight: "bold", fill: muted)[?]),
)

#let initials(name) = {
  let letters = name.clusters().filter(it => it.match(regex("\w")) != none)
  upper(letters.slice(0, calc.min(2, letters.len())).join())
}

#let logo-box(content, fill: white) = box(
  width: logo-size,
  height: logo-size,
  radius: 4pt,
  clip: true,
  stroke: 0.5pt + rule,
  fill: fill,
  align(center + horizon, content),
)

// Logo at a fixed size, initials if none
#let logo(it) = logo-box(if it.logo != "" {
  image(bytes(it.logo), format: "svg", width: logo-size - 5pt, height: logo-size - 5pt, fit: "contain")
} else { text(size: 9pt, weight: "bold", fill: muted, initials(it.name)) })

// One competitor
#let card(it, text-labels) = block(width: 100%, breakable: false, fill: tint, radius: 4pt, inset: (x: 1em, y: 0.85em), {
  set par(leading: 0.55em)
  grid(
    columns: (1fr, auto),
    column-gutter: 0.6em,
    align: (left + top, right + top),
    link(it.url, text(size: 12pt, weight: "bold")[#it.name #text(size: small, fill: accent)[↗]]),
    if it.founded > 0 [#label(text-labels.founded) #h(0.2em) #text(weight: "bold", str(it.founded))],
  )
  v(0.1em)
  label(it.business_model, fill: accent)
  if it.headquarters != "" {
    v(0.3em)
    [#label(text-labels.headquarters) #h(0.3em) #flag(it.flag) #h(0.15em) #it.headquarters]
  }
  v(0.35em)
  it.offer
  v(0.35em)
  [#label(text-labels.customers) #h(0.3em) #it.customers]
})

// Region title with its flag; never alone at the foot of a page
#let region-heading(region, count, text-labels) = block(above: 1.2em, below: 0.65em, sticky: true, {
  if region in region-flags {
    flag(region-flags.at(region), height: 10pt)
    h(0.45em)
  }
  text(size: 11pt, weight: "bold", text-labels.regions.at(region))
  h(0.35em)
  text(size: small, fill: muted)[(#count)]
})

#let who(badge, name) = grid(columns: (logo-size, 1fr), column-gutter: 7pt, align: left + horizon, badge, name)

// Rows: project, then competitors. Columns: the project's core features, then the market's. Tick: shown by a source.
#let matrix(it, title, text-labels) = {
  let count = it.features.len()
  let own = it.features.filter(feature => feature.kind == "asset").len()
  let groups = (("asset", own), ("market", count - own)).filter(((kind, span)) => span > 0)
  let divided(x) = 0 < own and own < count and x == own + 1
  let marks(checks) = range(1, count + 1).map(number => {
    if checks.any(check => check.feature == number) { found-mark } else { unclear-mark }
  })
  let head(body) = text(size: 8pt, fill: white, hyphenate: true, body)
  block(width: 100%, breakable: false, radius: 5pt, clip: true, stroke: 0.6pt + rule, table(
    columns: (3.1cm,) + (1fr,) * count,
    inset: (x: 3pt, y: 5pt),
    align: (x, y) => (if x == 0 { left } else { center }) + horizon,
    stroke: (x, y) => (
      top: if y > 2 { 0.4pt + rule },
      left: if divided(x) { 1.2pt + if y < 2 { white } else { rule } },
    ),
    fill: (x, y) => if y == 0 { accent.darken(30%) } else if y == 1 { accent } else if y == 2 {
      accent.lighten(88%)
    } else if calc.even(y) { tint },
    table.header(
      table.cell(rowspan: 2, align: left + bottom, head(text-labels.provider)),
      ..groups.map(((kind, span)) => table.cell(colspan: span, label(text-labels.feature-groups.at(kind), fill: white))),
      ..it.features.map(feature => head(feature.name)),
    ),
    who(
      logo-box(text(size: 9pt, weight: "bold", fill: white, initials(title)), fill: accent),
      text(weight: "bold", text-labels.this-project),
    ),
    ..marks(it.project),
    ..it
      .competitors
      .map(competitor => (
        who(logo(competitor), link(competitor.url, text(weight: "bold")[#competitor.name #text(size: small, fill: accent)[↗]])),
        ..marks(competitor.checks),
      ))
      .flatten(),
  ))
  v(0.4em)
  set text(size: small, fill: muted)
  let legend = ((found-mark, text-labels.named), (unclear-mark, text-labels.unclear))
  grid(
    columns: (auto, auto, 1.5em) * 2,
    column-gutter: 0.4em,
    align: horizon,
    ..legend.map(((mark, meaning)) => (scale(70%, reflow: true, mark), meaning, [])).flatten(),
  )
}

// Source of a quote: web page, or document and page
#let origin(check, text-labels) = if check.url != "" {
  link(check.url, text(fill: accent)[#fit(bare(check.url), 60)~↗])
} else if check.document != "" {
  text(fill: muted)[#check.document, #text-labels.page #check.page]
}

// Evidence of one matrix row: quote and source per tick. Not placed yet: kept for the list of sources.
#let proof(name, note, checks, features, text-labels) = {
  block(width: 100%, above: 1.1em, below: 0.5em, sticky: true)[
    #text(weight: "bold", name) #h(0.4em) #text(size: small, fill: muted, note)
  ]
  grid(
    columns: (auto, 3.3cm, 1fr),
    column-gutter: 0.6em,
    row-gutter: 0.6em,
    align: left + top,
    ..checks
      .map(check => (
        scale(60%, reflow: true, found-mark),
        text(size: small, weight: "bold", features.at(check.feature - 1).name),
        text(size: small)[„#check.quote“ #h(0.2em) #origin(check, text-labels)],
      ))
      .flatten(),
  )
}

// Competitors by region, then the matrix, never split across pages
#let competition(it, title, text-labels) = {
  section-header(6, text-labels.competition, text-labels.competition-subtitle)
  explain(it.glossary, {
    set text(font: sans, size: 10pt)
    set par(justify: false)
    subsection-title(6, text-labels.competitors)
    for region in regions {
      let group = it.competitors.filter(competitor => competitor.region == region)
      if group.len() > 0 {
        region-heading(region, group.len(), text-labels)
        grid(columns: (1fr, 1fr), gutter: 8pt, ..group.map(competitor => card(competitor, text-labels)))
      }
    }
    if it.features.len() > 0 {
      block(breakable: false, {
        subsection-title(6, text-labels.features)
        matrix(it, title, text-labels)
      })
    }
  })
}
