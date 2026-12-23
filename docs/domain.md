## Domain facts established so far
- Regiment option grammar: "Any [non-]<Keyword|Faction>", "[0-1] <Role>", "<Unit> (required)", "None".
  Roles (e.g. Forest Sentinel, Coven Matriarch) are faction-specific; a Hero note says it can
  join an eligible regiment in that role. Faction names are implicit keywords of that faction's units.
- Unique and Warmaster (Warmaster must be General) are not in the PDF.
- Lists also contain: General, Heroic Trait, Artefact, Battle Formation, Spell/Prayer/Manifestation
  Lore, Battle Tactic Cards, Faction Terrain, "General's Regiment" vs numbered regiments, drops, wounds.
- Printed list points are NOT consistent across exports. Verified: older Sigdex (glued "Name410")
  and the WH app include enhancement points in the line; newer Sigdex (v24) prints enhancements
  separately as "• Name (20)" and excludes them from the line. Rule: recompute
  base + Reinforced (doubles base) + enhancements from data; check the recomputed total against
  the header total; accept a printed line if it equals either figure and record which; warn if
  a list mixes them.
- Scourge of Aqshy variant markers: Sigdex suffix "Name (Scourge of Aqshy) (440)";
  WH app prefix "Scourge of Aqshy: Name (330)". Both -> variant "scourge-of-aqshy".
- List formats seen (3): Sigdex v21 glued ("Name410", "• Aspect - (10) Points"), Sigdex v24
  ("Name (320)", "• Name (20)", "Battle Tactic Cards: A, B", Wounds line, optional list name),
  WH app ("-----" separators, "Grand Alliance | Faction | Formation", "Battle Tactics Cards: A and B",
  no Wounds, enhancements without printed points). Drops == number of regiments (all 4 samples).
- Bullets: "• General" and "• Reinforced" are reserved; any other bullet is an enhancement whose
  type (Heroic Trait, Artefact, etc.) is looked up in enhancements.csv. 0-point enhancements
  print no number.
- Unit names in lists can differ from the PDF (e.g. "Kurnoth Scythes" vs "Greatscythes"). errors suggest closest match.
- Duplicate unit lines are separate entries; never merge them in the parser.
- Fixtures: tests/fixtures/real/Sample_Lists.txt holds 4 sample lists (2 old-data DoK/Sylvaneth, Sylvaneth v24,
  Fyreslayers app). Fyreslayers needs the full PDF, so its test is marked full_pdf and skipped in CI.
- Warhammer Legends pages/information in full_data.pdf consist of retired information and do not need to be scraped or saved. 
- Factions "Ironjawz" and "Kruleboyz" share the "Orruk Warclans" battletome.
- Universal Manifestation Lores are open to every faction and not tied to any specific faction. 