#import "/rendering/style.typ": *

#let icon(name) = box(baseline: 18%, image("/rendering/icons/" + name + ".svg", height: 1.05em))

#let contact(icon-name, url, shown, max) = link(url, box(text(fill: accent)[#icon(icon-name)#h(0.35em)#fit(shown, max)]))

// page, else email, else LinkedIn
#let reach(it, prefix: none, max: 30) = if it.page != none {
  link(it.page, text(fill: accent)[#if prefix != none [#prefix ]#bare(it.page).split("/").first() ↗])
} else if it.email != none {
  contact("email", "mailto:" + it.email, it.email, max)
} else if it.at("linkedin", default: none) != none {
  contact("linkedin", it.linkedin, bare(it.linkedin).replace(regex("^[a-z]{2}\.linkedin"), "linkedin"), max)
}

#let heading-row(title) = block(sticky: true, {
  v(1.4em)
  label(title)
  v(-0.3em)
  line(length: 100%, stroke: 0.6pt + accent)
})

#let rows(items) = grid(
  columns: (1.9fr, 1fr),
  inset: (x, y) => (left: if x == 1 { 1em } else { 0pt }, y: 0.65em),
  stroke: (x, y) => if y < items.len() - 1 { (bottom: 0.4pt + rule) },
  align: left + top,
  ..items.map(((about, reach)) => (block(breakable: false, about), block(breakable: false, reach))).flatten(),
)

#let people(title, list, text-labels) = if list.len() > 0 {
  heading-row(title + " · " + str(list.len()))
  set text(font: sans, size: 10pt)
  rows(list.map(it => {
    let about = (it.position, it.institution).filter(part => part != none)
    let name = text(weight: "bold", size: 11pt, it.name)
    (
      stack(spacing: 0.4em, name, if about.len() > 0 { text(fill: muted, about.join(" · ")) } else { hide[x] }),
      reach(it, prefix: text-labels.staff-page),
    )
  }))
}

#let institutions(title, list, partners, text-labels) = if list.len() > 0 {
  heading-row(title + " · " + str(list.len() + partners.len()))
  set text(font: sans, size: 10pt)
  rows(list.map(it => (
    stack(spacing: 0.4em, ..(
      [#text(weight: "bold", size: 11pt, it.name)#if it.role != "partner" [ #h(0.4em)#label(text-labels.at(it.role), fill: accent)]],
      ..it.units.map(unit => text(fill: muted)[– #unit]),
    )),
    reach(it),
  )))
  if partners.len() > 0 {
    v(0.65em)
    label(text-labels.partners + " · " + str(partners.len()))
    v(-0.2em)
    par(justify: false, partners.join(" · "))
  }
}

#let overview(it, text-labels) = [
  #label(if it.period != none [#text-labels.kicker · #it.period] else { text-labels.kicker }, fill: accent)
  #v(0.5em)
  #block(below: 11pt)[
    #set text(font: sans, size: 26pt, weight: "bold")
    #set par(justify: false, leading: 0.3em)
    #it.title
  ]
  #line(length: 100%, stroke: 2pt + accent)

  #set par(justify: false)
  #let members = it.leads.len() + it.researchers.len()
  #let units = it.institutions.map(institution => institution.units.len()).sum(default: 0)
  #let tiles = (
    ..it.kpis.map(kpi => (kpi.label, kpi.value)),
    if members > 0 { (text-labels.people, str(members) + "+") },
    if it.institutions.len() > 0 { (text-labels.institution-count, str(it.institutions.len() + it.partners.len()) + "+") },
    if units > 0 { (text-labels.unit-count, str(units) + "+") },
  ).filter(tile => tile != none)
  #let tiles = tiles.slice(0, calc.min(4, tiles.len()))
  #if tiles.len() > 0 {
    grid(
      columns: (1fr,) * tiles.len(),
      align: center,
      inset: (x: 0.7em, y: 1em),
      stroke: (x, y) => (y: 0.6pt + rule, left: if x > 0 { 0.6pt + rule }),
      ..tiles.map(((name, value)) => stack(spacing: 0.9em, label(name), text(font: sans, size: 17pt, weight: "bold", value))),
    )
  }

  #if it.website != none {
    heading-row(text-labels.website)
    link(it.website, text(font: sans, size: 10pt, fill: accent, fit(bare(it.website), 90)))
  }
  #people(text-labels.leads, it.leads, text-labels)
  #people(text-labels.researchers, it.researchers, text-labels)
  #institutions(text-labels.institutions, it.institutions, it.partners, text-labels)
]
