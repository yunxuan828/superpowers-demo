# Superpowers skill / subagent invocations (extracted from Claude Code `claude -p` stream-json logs)

Superpowers 7.0.2 (claude-plugins-official), commit 22f0b463e7a5e579904dd6211a520321035526f7.
Only top-level `Skill` and `Agent` tool calls are listed; subagent-internal calls are not visible in these logs.

## phase1
- Skill: superpowers:brainstorming
- Agent: Builder check of spec
- Skill: superpowers:writing-plans

## phase2
- Skill: superpowers:subagent-driven-development
- Agent: Implement Task 1: store operations
- Skill: superpowers:test-driven-development
- Skill: superpowers:requesting-code-review
- Agent: Review Task 1 (spec + quality)
- Agent: Implement Task 2: load and save
- Skill: superpowers:test-driven-development
- Agent: Review Task 2 (spec + quality)
- Agent: Implement Task 3: CLI add/list
- Skill: superpowers:test-driven-development
- Agent: Review Task 3 (spec + quality)
- Agent: Implement Task 4: remaining CLI
- Skill: superpowers:test-driven-development
- Agent: Review Task 4 (spec + quality)
- Agent: Final whole-branch code review
- Agent: Fix wave for final review
- Skill: superpowers:test-driven-development
- Agent: Scoped re-review of fix wave
- Skill: superpowers:verification-before-completion

## phase3
- Skill: superpowers:receiving-code-review
- Skill: superpowers:test-driven-development

## phase4

## phase5

