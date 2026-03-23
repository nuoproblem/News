# Discussion First Signal Design

**Goal:** Shift the briefing away from hardware-heavy and centralized-news-heavy content toward fresh, useful signals extracted from distributed discussion and personal expression.

## Product Direction

The brief should act more like a market-sensing layer than a news digest. It should prefer:

- comments and discussion threads
- user complaints, confusion, workarounds, and repeated opinions
- early practitioner signals
- patterns emerging across many personal voices

It should suppress:

- hardware-heavy topics that are hard for solo founders to enter
- centralized media restatements of already packaged news
- polished news summaries with little direct user sentiment

## Scoring Model

Introduce a Rotten-Tomatoes-style dual score for candidate stories:

- **Freshness score**: how recent and alive the topic is
- **Usefulness score**: how actionable and insight-dense it is for an individual builder

The final ranking should prefer items that are both fresh and useful, not just popular.

### Freshness inputs

- recency of the article/thread
- comment volume or discussion activity
- whether the source reflects live ongoing conversation

### Usefulness inputs

- direct user pain, confusion, requests, disagreement, workaround sharing
- first-hand experience and practitioner detail
- relevance to solo builders and small teams
- lower score for hardware/infrastructure-heavy material unless the discussion clearly reveals software/business opportunity

### Source preference

Boost:
- Hacker News posts with substantial comments
- GitHub issues/discussions with active comments
- discussion-oriented public sources

Downrank:
- centralized news RSS domains
- hardware-heavy items
- polished restatements with little commentary signal

## New Source

Add a GitHub issue/discussion-like collector using public GitHub issue search plus issue comments.

Why:
- public and available now
- rich in complaints, requests, bug reports, edge cases, user language
- close to real builder pain without needing Reddit approval

The collector should:
- search AI-related issues with active discussion
- fetch issue bodies and a few high-signal comments
- emit normalized records with comment count and discussion metadata

## Pipeline Changes

- ranking logic should use the new freshness/usefulness scores when selecting top stories
- synthesis input should include these scores and source-type hints
- final top stories should prefer discussion-derived evidence over media-style reposts

## Compatibility

- keep existing collectors
- keep RSS, but treat it as background input rather than default headliner material
- do not require database schema migration; store new scoring hints in metadata when possible

## Testing

Add tests for:

- hardware-heavy items get downranked versus discussion-heavy items
- centralized news domains get downranked
- high-comment discussion items get boosted
- GitHub issue collector parses body plus comments into normalized content
