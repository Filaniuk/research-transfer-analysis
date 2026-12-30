// Fixed report layout; all content comes as JSON through sys.inputs.report and is set as plain text.
// Paths starting with "/" resolve from the report_generator package, where each phase keeps its own block.
#import "/rendering/style.typ": *
#import "/sections/phase_01_overview/overview.typ": overview
#import "/sections/phase_02_introduction/introduction.typ": introduction
#import "/sections/phase_03_relevant_articles/relevant_articles.typ": relevant-articles
#import "/sections/phase_04_problems/problems.typ": problems
#import "/sections/phase_05_business_models/business_models.typ": business-evidence, business-models
#import "/sections/phase_06_competition/competition.typ": competition, evidence
#import "/sections/phase_07_market_path/market_path.typ": market-path

#let data = json(bytes(sys.inputs.report))
#let text-labels = labels.at(data.language)

#set document(title: data.overview.title)
#set text(font: serif, size: 9.5pt, fill: ink, lang: data.language)
#set par(justify: true, leading: 0.6em, spacing: 0.9em)
#set footnote.entry(separator: line(length: 25%, stroke: 0.5pt + rule), gap: 0.4em)
#show footnote.entry: set text(font: sans, size: small, fill: muted)
#set page(
  paper: "a4",
  margin: (x: 1.6cm, top: 1.5cm, bottom: 1.8cm),
  footer: context {
    set text(font: sans, size: small, weight: "regular", fill: muted.transparentize(40%))
    line(length: 100%, stroke: 0.4pt + rule)
    grid(
      columns: (1fr, auto),
      data.overview.title, [#text-labels.page #counter(page).display() #text-labels.of #counter(page).final().first()],
    )
  },
)

#let next-section() = {
  block(height: 50%, above: 0pt, below: 0pt, breakable: false)
  v(-50%)
}

#overview(data.overview, text-labels)

#if data.introduction != none {
  next-section()
  introduction(data.introduction, text-labels)
}

#if data.relevant_articles != none and data.relevant_articles.articles.len() > 0 {
  next-section()
  relevant-articles(data.relevant_articles, text-labels)
}

#if data.problems != none and data.problems.problems.len() + data.problems.risks.len() > 0 {
  next-section()
  problems(data.problems, text-labels)
}

#if data.business_models != none and data.business_models.asset != none {
  next-section()
  business-models(data.business_models, text-labels)
}

#if data.competition != none and data.competition.competitors.len() > 0 {
  next-section()
  competition(data.competition, data.overview.title, text-labels)
}

#if data.market_path != none and (data.market_path.bodies.len() + data.market_path.investors.len() + data.market_path.companies.len()) > 0 {
  next-section()
  market-path(data.market_path, data.overview.institutions, text-labels)
}

#if data.business_models != none and data.business_models.asset != none and data.business_models.models.len() > 0 {
  next-section()
  business-evidence(data.business_models, text-labels)
}

#if data.competition != none and data.competition.competitors.len() > 0 and data.competition.features.len() > 0 {
  next-section()
  evidence(data.competition, text-labels)
}
