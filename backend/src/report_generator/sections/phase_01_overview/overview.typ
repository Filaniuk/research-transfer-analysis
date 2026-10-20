#import "/rendering/style.typ": *

#let icon(name) = box(baseline: 18%, image("/rendering/icons/" + name + ".svg", height: 1.05em))

// Visible, clickable address; long ones are shortened so they never wrap
#let contact(icon-name, url, shown, max) = {
  let shown = if shown.clusters().len() > max {
    shown.clusters().slice(0, max - 1).join().trim(regex("[-/._]+"), at: end) + "…"
  } else { shown }
  link(url, box(text(fill: accent)[#icon(icon-name)#h(0.35em)#shown]))
}

#let contacts(email, linkedin, max: 30) = (
  if email != none { contact("email", "mailto:" + email, email, max) },
  if linkedin != none {
    contact("linkedin", linkedin, linkedin.replace(regex("^https?://(www\.|[a-z]{2}\.)?"), "").trim("/", at: end), max)
  },
).filter(part => part != none)

#let heading-row(title) = {
  v(1.4em)
  label(title)
  v(-0.3em)
  line(length: 100%, stroke: 0.6pt + accent)
}

// People: one tinted card each, name bold, then institution, position, email, LinkedIn
#let people(title, leads) = if leads.len() > 0 {
  heading-row(title)
  grid(
    columns: (1fr, 1fr, 1fr),
    column-gutter: 0.8em,
    row-gutter: 0.8em,
    ..leads.map(lead => block(width: 100%, fill: tint, radius: 3pt, inset: 0.8em)[
      #set text(font: sans, size: 10pt)
      #stack(spacing: 0.5em, ..(
        text(weight: "bold", size: 11pt, lead.name),
        if lead.institution != none { text(lead.institution) },
        if lead.position != none { text(fill: muted, lead.position) },
        ..contacts(lead.email, lead.linkedin),
      ).filter(part => part != none))
    ]),
  )
}

// Institutions: one row each, coordinator marked
#let institutions(text-labels, items) = if items.len() > 0 {
  heading-row(text-labels.institutions)
  set text(font: sans, size: 10pt)
  table(
    columns: (2.2fr, 1.6fr, 1.8fr),
    inset: (x: 0.4em, y: 0.6em),
    align: left + horizon,
    stroke: (x, y) => (bottom: 0.4pt + rule),
    table.header(label("Institution"), label(text-labels.focus), label(text-labels.contact)),
    ..items
      .map(it => (
        [#text(weight: "bold", it.name)#if it.coordinator [ #h(0.3em)#label(text-labels.coordinator, fill: accent)]],
        text(fill: muted, it.description),
        stack(spacing: 0.4em, ..contacts(it.email, it.linkedin, max: 26)),
      ))
      .flatten(),
  )
}

// Page 1: kicker with period, title, subtitle, KPI strip, project leads and participating institutions.
#let overview(it, text-labels) = [
  #label(if it.period != none [#text-labels.kicker · #it.period] else { text-labels.kicker }, fill: accent)
  #v(0.5em)
  #block(below: 11pt)[
    #set text(font: sans, size: 26pt, weight: "bold")
    #set par(justify: false, leading: 0.3em)
    #it.title
  ]
  #text(font: sans, size: 12pt, fill: muted, it.subtitle)
  #v(0.2em)
  #line(length: 100%, stroke: 2pt + accent)

  #set par(justify: false)
  #if it.kpis.len() > 0 {
    grid(
      columns: (1fr,) * it.kpis.len(),
      align: center,
      inset: (x: 0.7em, y: 1em),
      stroke: (x, y) => (y: 0.6pt + rule, left: if x > 0 { 0.6pt + rule }),
      ..it.kpis.map(kpi => stack(spacing: 0.9em, label(kpi.label), text(font: sans, size: 17pt, weight: "bold", kpi.value))),
    )
  }

  #people(text-labels.leads, it.leads)
  #institutions(text-labels, it.institutions.sorted(key: it => not it.coordinator))
]
