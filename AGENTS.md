# Repository instructions

Run python -m unittest discover -s tests -q and python scripts/audit_release.py for relevant changes. Keep the skill self-contained under skills/scf-mapping-translation. Preserve regulatory source text, SCF wording, hashes, AO ownership and the fixed ten-column single-sheet output. Never promote lexical candidates, approval flags or structural passes into a claim of semantic correctness.

Public fixtures must remain synthetic. Do not commit local-data, raw source archives, full glossary definitions, private regulations, account-specific links or credentials. Retain LICENSE and THIRD_PARTY_NOTICES.md. Do not silently alter the pinned methodology profile, score tiers or release vocabulary.

## ASCF phase one

- Read the [Persian ASCF guide](docs/ASCF.fa.md) and the bundled skill and references. Never edit upstream Core, silently enable ASCF, run Advanced or start bulk mapping. Limit an authorized pilot to 20 original requirements after tests and reference checks.
- Keep source files in ignored local storage. No paid API, external upload or invented reference controls/IDs. If a required source or layout is unavailable, report the gap; do not substitute fixtures for a pilot.
- The agent compares the complete English 2026.4 controls and AOs against each original obligation, records the minimum sufficient set, alternatives, evidence, STRM direction, independent SoR reasoning and residuals. No default intersection. Software validates structure only.
- Only metadata.profile.extension="ASCF" permits documented scores 1–4. Default remains 5–10. No Relationship carries no control, rationale or strength. Never use the Persian workbook to justify a decision.
- Checkpoint whole requirements in inventory order, one writer per state. Revalidate against all pinned inputs. Export exact parent ID and text per relation, Persian descriptions/notes and the unchanged ten-column reference layout. Reopen and verify the saved file.
- After edits run the suite, regenerate the manifest with python scripts/build_release.py --out local-data/check.zip, then run the public audit. Do not publish the archive or private outputs.
