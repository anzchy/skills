# jack-prompting

- Claude Code CLI: install with `/plugin install jack-prompting@jack-cheng-marketplace` and invoke `/jack-prompting:iyow <request>`.
- Codex CLI on macOS: install with `codex plugin add jack-prompting@jack-cheng-marketplace` and invoke `$jack-prompting:iyow <request>`.

See the [marketplace setup](../../README.md#install) before installing.

Skills that work on the prompt itself, before any code gets written.

## User-invoked

The skill runs when you explicitly invoke it.

- **[iyow](./skills/iyow/SKILL.md)**: "In your own words" — restates what the user's goal is and what problem they are trying to solve, so a misread request is caught before any work begins.
