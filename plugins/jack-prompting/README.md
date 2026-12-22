# jack-prompting

- Claude Code CLI: install with `/plugin install jack-prompting@jack-cheng-marketplace` and invoke `/jack-prompting:<skill> <request>`.
- Codex CLI on macOS: install with `codex plugin add jack-prompting@jack-cheng-marketplace` and invoke `$jack-prompting:<skill> <request>`.

See the [marketplace setup](../../README.md#install) before installing.

Skills that work on the prompt itself, before any code gets written.

## User-invoked

These skills run when you explicitly invoke them.

- **[iyow](./skills/iyow/SKILL.md)**: "In your own words" — restates what the user's goal is and what problem they are trying to solve, so a misread request is caught before any work begins.
- **[4q](./skills/4q/SKILL.md)**: a general thinking framework, 是什么 / 怎么样 / 为什么 / 怎么办 (what happened, how it stands with facts and opinions labelled apart, why, what to do). Covers problem analysis, news reading, current-affairs discussion, research, reporting to a manager, and nonviolent communication. The framework comes from C 计划's review of *Nonviolent Communication*.
