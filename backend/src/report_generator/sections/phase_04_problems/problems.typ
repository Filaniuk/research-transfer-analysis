#import "/rendering/style.typ": *

#let status-colors = (solved: palette.at(0), partial: palette.at(2), open: rgb("#b4483c"))
#let risk-color = palette.at(1)
#let risk-fill = risk-color.lighten(88%)
#let risk-stroke = (paint: risk-color, thickness: 1pt, dash: "dashed")

// Lays one row of areas along the shorter side; returns their rectangles and the space left
#let lay-row(row, x, y, width, height) = {
  let thickness = row.sum() / calc.min(width, height)
  let offset = 0.0
  let rects = ()
  for area in row {
    let length = area / thickness
    rects.push(if width >= height {
      (x: x, y: y + offset, width: thickness, height: length)
    } else {
      (x: x + offset, y: y, width: length, height: thickness)
    })
    offset += length
  }
  let rest = if width >= height {
    (x + thickness, y, width - thickness, height)
  } else {
    (x, y + thickness, width, height - thickness)
  }
  (rects, rest)
}

// Squarified treemap: one near-square rectangle in pt per weight, weights largest first
#let squarify(weights, width, height) = {
  let areas = weights.map(it => it / weights.sum() * width * height)
  let worst(row, side) = {
    let total = row.sum()
    calc.max(side * side * calc.max(..row) / (total * total), total * total / (side * side * calc.min(..row)))
  }
  let (x, y, w, h) = (0.0, 0.0, width, height)
  let (rects, row) = ((), ())
  for area in areas {
    if row.len() > 0 and worst(row + (area,), calc.min(w, h)) > worst(row, calc.min(w, h)) {
      let (laid, rest) = lay-row(row, x, y, w, h)
      rects += laid
      (x, y, w, h) = rest
      row = ()
    }
    row.push(area)
  }
  rects + lay-row(row, x, y, w, h).first()
}

// One tile, its title as large as fits; small tiles show only the mark
#let tile(r, item) = {
  let (width, height, inset) = (r.width * 1pt - 3pt, r.height * 1pt - 3pt, 5pt)
  let titled(size) = {
    set text(font: sans, fill: item.ink, hyphenate: true)
    set par(justify: false, leading: 0.4em)
    text(size: calc.min(12pt + 1.5pt * item.weight, 2 * size), weight: "bold", item.mark)
    linebreak()
    text(size: size, weight: "bold", item.title)
  }
  // a term with a footnote mark does not hyphenate
  let explained-words = item.title.split().filter(word => item.terms.any(term => word.contains(term)))
  let whole(size) = explained-words.all(word => {
    measure(text(font: sans, size: size, weight: "bold", word)).width + 0.6em.to-absolute() <= width - 2 * inset
  })
  let fits(size) = whole(size) and measure(block(width: width - 2 * inset, titled(size))).height <= height - 2 * inset
  let largest = small + 0.5pt * (item.weight - 1)
  let sizes = (largest, 9pt, 8.5pt, 8pt, 7.5pt, 7pt, 6.5pt, 6pt, 5.5pt).filter(size => size <= largest)
  let size = sizes.find(fits)
  place(dx: r.x * 1pt, dy: r.y * 1pt, box(
    width: width,
    height: height,
    fill: item.fill,
    stroke: item.stroke,
    radius: 3pt,
    inset: inset,
    clip: true,
    if size != none and r.width * 1pt > 1.2cm and r.height * 1pt > 1.2cm { titled(size) } else {
      text(font: sans, fill: item.ink, size: 12pt + 1.5pt * item.weight, weight: "bold", item.mark)
    },
  ))
}

// Problems and risks in two zones, each as wide as its total weight
#let problem-map(it, text-labels) = layout(size => {
  let height = 5.5cm
  let gap = 12pt
  let terms = it.glossary.map(entry => entry.term)
  let problems = it.problems.enumerate().map(((index, p)) => (
    weight: p.severity,
    mark: str(index + 1),
    title: p.title,
    terms: terms,
    fill: status-colors.at(p.status),
    ink: white,
    stroke: none,
  ))
  let risks = it.risks.enumerate().map(((index, r)) => (
    weight: r.severity,
    mark: numbering("A", index + 1),
    title: r.title,
    terms: terms,
    fill: risk-fill,
    ink: risk-color.darken(30%),
    stroke: risk-stroke,
  ))
  let zones = ((text-labels.current-problems, problems), (text-labels.risks, risks)).filter(zone => zone.at(1).len() > 0)
  let weight(items) = items.map(it => it.weight).sum()
  let total = zones.map(zone => weight(zone.at(1))).sum()
  let free = size.width - gap * (zones.len() - 1)
  let last = calc.max(free * weight(zones.last().at(1)) / total, measure(label(text-labels.risks)).width + 1pt)
  let widths = if zones.len() > 1 { (free - last, last) } else { (free,) }
  let draw(items, width) = {
    let order = range(items.len()).sorted(key: index => -items.at(index).weight)
    let rects = squarify(order.map(index => items.at(index).weight), width / 1pt, height / 1pt)
    order.zip(rects).map(((index, r)) => tile(r, items.at(index))).join()
  }
  grid(
    columns: widths,
    column-gutter: gap,
    row-gutter: 0.6em,
    ..zones.map(zone => label(zone.at(0))),
    ..zones.zip(widths).map(((zone, width)) => block(width: width, height: height, draw(zone.at(1), width))),
  )
})

#let legend(text-labels) = {
  let swatch(fill, stroke: none) = box(width: 0.9em, height: 0.9em, radius: 2pt, fill: fill, stroke: stroke, baseline: 0.12em)
  set text(font: sans, size: small, fill: muted)
  for status in ("open", "partial", "solved") {
    swatch(status-colors.at(status))
    h(0.3em)
    text-labels.problem-status.at(status)
    h(1em)
  }
  swatch(risk-fill, stroke: risk-stroke)
  h(0.3em)
  text-labels.risk
}

#let badge(mark, fill, ink: white, stroke: none) = box(baseline: 0.25em, circle(
  radius: 0.7em,
  fill: fill,
  stroke: stroke,
  align(center + horizon, text(font: sans, size: small, weight: "bold", fill: ink, mark)),
))

// The document or page that shows the item
#let origin(it, text-labels) = if it.origin.starts-with("http") {
  link(it.origin, text(font: sans, size: small, fill: accent)[#text-labels.found-in: #bare(it.origin).split("/").first() ↗])
} else if it.origin != "" {
  // a file name has no spaces: it may break after each underscore
  text(font: sans, size: small, fill: muted)[#text-labels.found-in: #it.origin.replace("_", "_\u{200b}")]
}

// One row per item: what and where on the left, status and solution on the right
#let rows(heading, items, text-labels) = {
  let column(..parts) = stack(spacing: 0.9em, ..parts.pos().filter(part => part != none))
  let titled(badge, it) = grid(
    columns: (auto, 1fr),
    column-gutter: 0.6em,
    badge,
    column(
      text(font: sans, size: 11pt, weight: "bold", it.title),
      label([#text-labels.affects: #if it.affects != "" { it.affects } else { text-labels.whole-project }]),
      text(font: sans, size: 10pt, fill: muted, it.impact),
      origin(it, text-labels),
    ),
  )
  let line(name, body) = if body != "" [#label(name) #h(0.3em) #text(font: sans, size: 10pt, body)]
  let chip(approach) = box(fill: tint, radius: 2pt, inset: (x: 0.45em, y: 0.3em), text(
    font: sans,
    size: small,
    weight: "bold",
    fill: accent,
    approach,
  ))
  let source(it) = if it.url != none { link(it.url, box(text(font: sans, size: small, fill: accent)[#it.source ↗])) }
  let row((badge, it, state, lines)) = block(
    width: 100%,
    spacing: 0pt,
    inset: (y: 1.1em),
    stroke: (bottom: 0.4pt + rule),
    grid(
      columns: (1fr, 1.25fr),
      column-gutter: 1.6em,
      titled(badge, it),
      column(
        state,
        ..lines.map(((name, body)) => line(name, body)),
        if it.approach != "" or it.url != none [#if it.approach != "" { chip(it.approach) } #h(0.5em) #source(it)],
      ),
    ),
  )
  set par(justify: false, leading: 0.7em)
  // rows never split; the heading stays with the first row
  block(breakable: false, above: 1.8em, heading + row(items.first()))
  for item in items.slice(1) {
    block(breakable: false, spacing: 0pt, row(item))
  }
}

#let problems(it, text-labels) = {
  section-header(4, text-labels.problems, text-labels.problems-subtitle)
  set par(justify: false)
  explain(it.glossary, {
    problem-map(it, text-labels)
    v(0.4em)
    legend(text-labels)
    if it.problems.len() > 0 {
      rows(
        subsection-title(4, text-labels.current-problems),
        it
          .problems
          .enumerate()
          .map(((index, p)) => (
            badge(str(index + 1), status-colors.at(p.status)),
            p,
            [#label(text-labels.problem-status.at(p.status), fill: status-colors.at(p.status)) #if p.reason != "" [
                #h(0.2em) #text(font: sans, size: 10pt, fill: muted, p.reason)
              ]],
            ((text-labels.done, p.done), (text-labels.suggestion, p.suggestion)),
          )),
        text-labels,
      )
    }
    if it.risks.len() > 0 {
      rows(
        subsection-title(4, text-labels.risks),
        it
          .risks
          .enumerate()
          .map(((index, r)) => (
            badge(numbering("A", index + 1), risk-fill, ink: risk-color.darken(30%), stroke: risk-stroke),
            r,
            none,
            ((text-labels.prevention, r.suggestion),),
          )),
        text-labels,
      )
    }
  })
}
