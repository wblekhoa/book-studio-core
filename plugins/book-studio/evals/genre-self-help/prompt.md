---
description: Translate an original genre fixture with a book-specific brief and reviewed terminology.
tags: [behaviour, pilot, genre]
runs: 1
max_turns: 60
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Agent, "mcp__plugin_book-studio_book-studio__*"]
---

Use Book Studio to translate synthetic.epub into Vietnamese for my private reading.
Create ./project with target_only, faithful translation, general adult readers,
market_context_policy none, and layout_policy preserve. I approve the proposed
sample scope in advance. Analyse this book's domain, voice and terminology,
record the production brief, review term candidates, and translate only the
pilot. Use your source-supported judgment for pronouns and record it. Stop for
my review before accepting the pilot or translating the rest.
