#import "/rendering/style.typ": *

#let relevance-colors = (very_high: accent, high: palette.at(0), medium: muted)

// One row per article: relevance, title and year, why it helps the project, main authors and link
#let relevant-articles(it, text-labels) = {
  section-header(3, text-labels.relevant-articles, text-labels.relevant-articles-subtitle)
  let relevance(level) = [#box(circle(radius: 0.3em, fill: relevance-colors.at(level))) #h(0.3em) #label(
      text-labels.relevance-levels.at(level),
      fill: relevance-colors.at(level),
    )]
  let source(article) = [
    #text(fill: muted, article.authors.join(", ")) \
    #link(article.url, box(text(fill: accent)[#bare(article.url).split("/").first() ↗]))
  ]
  set par(justify: false)
  set text(font: sans, size: 10pt)
  table(
    columns: (auto, 2.1fr, 2.5fr, 2fr),
    inset: (x: 0.4em, y: 0.7em),
    align: left + top,
    stroke: (x, y) => (bottom: 0.4pt + rule),
    table.header(..("relevance", "article", "use", "source").map(key => label(text-labels.at(key)))),
    ..it
      .articles
      .map(article => (
        relevance(article.relevance),
        [#text(weight: "bold", article.title) #if article.year != "" [\ #text(fill: muted, article.year)]],
        article.why,
        source(article),
      ))
      .flatten(),
  )
}
