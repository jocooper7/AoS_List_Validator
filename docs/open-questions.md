## Open questions (do not guess)
- Exact General's Handbook rules (points cap, regiment size, duplicate limits, reinforcement
  limits, General requirement, Battle Tactic Card rules): need Handbook text with page citations.
- Which name is the renamed one for the Kurnoth Hunters units (PDF vs Sigdex)?
- Type and cost of Fyreslayers "Intense Fyrestream" (needs the Fyreslayers pages).
- Doc conflict (phase 1): `docs/domain.md` last bullet said the sample lists are in
  `tests/fixtures/lists/` and their test is marked `full_pdf`; CLAUDE.md now says real list
  exports live in `tests/fixtures/real/` with the `real_pdf` marker. Options: update domain.md
  in phase 6, or keep a separate lists folder. Not changed (outside phase 1).
- Marker overlap (phase 1): CI deselects `local_fixtures`, which no test uses yet; real-file
  tests now use `real_pdf` (auto-skipped when absent). Options: retire `local_fixtures`, or
  keep it for the list exports in phase 6.
- Phase 1 gate: full-PDF run report still needed (page types, unclassified pages, unclaimed
  lines, rows per faction, duplicate names). Any WARNING duplicate or unclaimed line found
  there gets its own question here.