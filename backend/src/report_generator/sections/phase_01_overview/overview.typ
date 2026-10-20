#import "/rendering/style.typ": *

// Page 1: kicker, title, subtitle, KPI strip and the summary box.
#let overview(it, text-labels) = [
  #label(it.kicker, fill: accent)
  #v(0.5em)
  #block(below: 11pt)[
    #set text(font: sans, size: 26pt, weight: "bold")
    #set par(justify: false, leading: 0.3em)
    #it.title
  ]
  #text(font: sans, size: 12pt, fill: muted, it.subtitle)
  #v(0.2em)
  #line(length: 100%, stroke: 2pt + accent)

  #if it.kpis.len() > 0 {
    set par(justify: false)
    grid(
      columns: (1fr,) * it.kpis.len(),
      inset: (x: 0.7em, y: 0.9em),
      stroke: (x, y) => (y: 0.6pt + rule, left: if x > 0 { 0.6pt + rule }),
      ..it.kpis.map(kpi => stack(
        spacing: 0.5em,
        label(kpi.label),
        text(font: sans, size: 20pt, weight: "bold", kpi.value),
        text(font: sans, size: small, fill: muted, kpi.note),
      )),
    )
  }

  #v(1em)
  #block(width: 100%, fill: tint, stroke: (left: 3pt + accent, rest: 0.6pt + rule), inset: (x: 1.4em, y: 1.2em))[
    #label(text-labels.summary)
    #line(length: 100%, stroke: 0.4pt + rule)
    #set text(size: 10.5pt)
    #set par(justify: false)
    #for paragraph in it.summary [#rich(paragraph) #parbreak()]
  ]
]
