---
name: yb-search-wechat
description: Search WeChat 公众号 articles through 元宝搜索 (so.qq.com) with playwright-cli and list the results as `[date] account | title` plus URL. Runs a headed browser by default; if the site shows the login wall it stops and waits for the user to log in, then saves cookies locally so later searches reuse them without a second login. Use when the user asks to 搜微信文章 / 搜公众号 / 在元宝搜索里查某个关键词, or to list WeChat articles for a company or topic.
argument-hint: "<keyword>"
version: 0.1.0
allowed-tools:
  - Bash
  - AskUserQuestion
---

# yb-search-wechat

Search WeChat articles on 元宝搜索 and print a numbered result list. Requires `playwright-cli` on PATH.

## Run

```bash
python3 -I "${CLAUDE_SKILL_DIR}/scripts/yb_search.py" "<keyword>"
```

- The browser is **headed by default**. Pass `--headless` only if the user asks for no window.
- Output: `N. [date] account | title`, with the article URL on the next line.
- Run it from a scratch directory (it leaves a `.playwright-cli/` snapshot folder in the cwd).
- Several keywords: run the script once per keyword. The second and later runs are fast because the saved cookies load first.

## Login wall (exit code 3)

If the script exits with code **3**, 元宝搜索 wants a login. Do exactly this:

1. Leave the browser open. Tell the user to log in in the browser window, then **stop and wait**. Never log in for them, ask for passwords, or work around the wall.
2. When the user says they are logged in, run:

   ```bash
   python3 -I "${CLAUDE_SKILL_DIR}/scripts/yb_search.py" --after-login "<keyword>"
   ```

   This saves the cookies to `~/.cache/yb-search-wechat/state.json` (override the directory with `YB_SEARCH_HOME`), then searches. If it exits 3 again, the user is not logged in yet: wait again.

Later runs load that file before searching. If the saved cookies have expired the wall reappears, the stale file is deleted, and the same login steps apply.

## Notes

- The login wall is intermittent: the same keyword may load fine on one run and show the wall on the next. The script opens the keyword's result URL; if the wall (or an unrendered page) appears it retries once by typing the keyword into the page's search box, and only exits with code 3 if the wall survives that retry.
- Cookies live outside the repo. Never commit or print `state.json`.
- The result list can end with "已经到底啦"; that is the full result set for the keyword.
- Tests: `python3 -I -m unittest discover -s "${CLAUDE_SKILL_DIR}/tests"`.
