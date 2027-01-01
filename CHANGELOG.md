# Changelog

## Unreleased

- MCP server (`clinmatch-mcp`): the agent's commands as tools for other agents and MCP clients.
- `clinmatch plain`: eligibility criteria in plain words, with a meaning check on local-model rewrites.
- `match --carepath`: patients read with CarePath's CSV and FHIR readers (active conditions, latest LOINC labs).

All notable changes to this project, newest first.

## 2026-12-31

- CI: test dependencies, lint and README example formatting for the current ruff

## 2026-12-30

- Multi-trial matching: per-criterion met/not met/unknown with reasons, ICD-10 and SNOMED codes, unit conversion, site distance, doctor summaries, patient invitation text, funnel, top excluding criteria, equity by group, Excel export, masked summary, audit log, dashboard
- Easy start: a local web page for every command, and a double-click start file
- Licence: name the copyright holder
