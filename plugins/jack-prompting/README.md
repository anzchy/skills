# jack-prompting

- Claude Code CLI: install with `/plugin install jack-prompting@jack-cheng-marketplace` and invoke `/jack-prompting:<skill> <request>`.
- Codex CLI on macOS: install with `codex plugin add jack-prompting@jack-cheng-marketplace` and invoke `$jack-prompting:<skill> <request>`.

See the [marketplace setup](../../README.md#install) before installing.

Skills that work on the prompt itself, before any code gets written.

## User-invoked

These skills run when you explicitly invoke them.

- **[iyow](./skills/iyow/SKILL.md)**: "In your own words" — restates what the user's goal is and what problem they are trying to solve, so a misread request is caught before any work begins.
- **[four-questions](./skills/four-questions/SKILL.md)**: works through 是什么 / 怎么样 / 为什么 / 怎么办 to analyse a problem, rewrite something you want to say, or decode a complaint aimed at you. Distilled from C 计划's review of *Nonviolent Communication*.
