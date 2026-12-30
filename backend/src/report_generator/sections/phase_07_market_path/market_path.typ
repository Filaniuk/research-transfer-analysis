#import "/rendering/style.typ": *
#import "/sections/phase_06_competition/competition.typ": logo, logo-size

#let who(badge, name) = grid(columns: (logo-size, 1fr), column-gutter: 7pt, align: left + horizon, badge, name)

#let node-size = 24pt

#let node(number, current: false) = box(
  width: node-size,
  height: node-size,
  radius: node-size / 2,
  fill: if current { accent } else { white },
  stroke: 1.3pt + accent,
  align(center + horizon, text(
    size: calc.max(small, node-size * 0.42),
    weight: "bold",
    fill: if current { white } else { accent },
  )[#number]),
)

#let step-icons = ("shield", "flask", "handshake", "signpost", "euro", "growth")

#let step-icon(number, height) = image("/rendering/icons/" + step-icons.at(number - 1) + ".svg", height: height)

#let step-badge(number) = box(
  width: 18pt,
  height: 18pt,
  radius: 9pt,
  stroke: 1pt + accent,
  align(center + horizon, step-icon(number, 10pt)),
)

// key and head are the label names of the title and of the first column
#let listing(key, head, list, text-labels, steps: false) = if list.len() > 0 {
  let note = text-labels.at(key + "-note", default: none)
  let heads = (text-labels.at(head), ..if steps { (text-labels.col-offer, text-labels.col-steps) } else { (text-labels.col-does,) })
  subsection-title(7, text-labels.at(key))
  if note != none {
    text(fill: muted, note)
    v(0.5em)
  }
  grid(
    columns: if steps { (5.6cm, 1fr, 3.2cm) } else { (5.6cm, 1fr) },
    inset: (x, y) => (left: if x == 0 { 0pt } else { 0.5em }, right: 0.5em, y: 0.55em),
    stroke: (x, y) => if y == 0 { (bottom: 0.8pt + accent) } else if y < list.len() { (bottom: 0.5pt + rule) },
    align: left + horizon,
    grid.header(..heads.map(title => label(title))),
    ..list
      .map(it => (
        link(it.url, who(logo(it), [
          #text(weight: "bold")[#it.name~#text(size: small, fill: accent)[↗]] \
          #label(text-labels.entry-kinds.at(it.kind) + " · " + it.country)
          #if it.at("contact", default: false) [\ #label(text-labels.contact, fill: accent)]
        ])),
        it.does,
        ..if steps { (it.steps.map(step-badge).join(h(0.3em)),) },
      ).map(content => grid.cell(breakable: false, content)))
      .flatten(),
  )
}

#let state(here, text-labels) = if here.status != "" { block(
  width: 100%,
  above: 0.8em,
  below: 0em,
  fill: tint,
  radius: 3pt,
  stroke: (left: 2.5pt + accent),
  inset: (x: 0.9em, y: 0.7em),
  {
    label(text-labels.status)
    v(0.35em)
    text(size: 10.5pt, fill: ink, here.status)
    if here.source != "" {
      v(0.25em)
      text(size: small, fill: muted)[#text-labels.found-in: #if here.source.starts-with("http") {
        link(here.source, text(fill: accent)[#bare(here.source).split("/").first() ↗])
      } else { here.source.replace(", page ", ", " + text-labels.page + " ") }]
    }
  },
) }

// the line is the left edge of each step, the node sits on it
#let roadmap(it, text-labels) = {
  let steps = text-labels.path-steps
  if it.here.stage == 0 {
    state(it.here, text-labels)
    v(0.8em)
  }
  grid(
    columns: (node-size, 1fr),
    align: left + top,
    ..steps
      .enumerate()
      .map(((index, info)) => (
        place(right, dx: node-size / 2, node(index + 1, current: it.here.stage == index + 1)),
        grid.cell(
          stroke: if index < steps.len() - 1 { (left: 1.3pt + accent.lighten(55%)) },
          block(
            width: 100%,
            breakable: false,
            inset: (left: 1.6em, bottom: 1.1em),
            {
              block(below: 0.4em, text(size: 11.5pt, weight: "bold", fill: accent)[
                #box(baseline: 15%, step-icon(index + 1, 1em)) #h(0.2em) #info.title
              ])
              info.goal
              if it.here.stage == index + 1 { state(it.here, text-labels) }
            },
          ),
        ),
      ))
      .flatten(),
  )
}

#let market-path(it, institutions, text-labels) = {
  section-header(7, text-labels.market-path, text-labels.market-path-subtitle)
  explain(it.glossary, {
    set text(font: sans, size: 10pt)
    set par(justify: false)
    if institutions.len() > 0 {
      subsection-title(7, text-labels.present-partners)
      for institution in institutions [
        #text(weight: "bold", institution.name) \
      ]
    }
    subsection-title(7, text-labels.roadmap)
    roadmap(it, text-labels)
    listing("top-bodies", "col-body", it.bodies, text-labels, steps: true)
    listing("top-investors", "col-investor", it.investors, text-labels, steps: true)
    listing("top-companies", "col-company", it.companies, text-labels)
  })
}
