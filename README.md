# Natural Home Intelligence
Claude Code plugin for Dubai and UAE product research. Local Python 3.10+ and included Claude web tools. No paid API keys.
```
/plugin marketplace add abu-nuh-maliki/nh-scoper
/plugin install nh-scoper@natural-home
/reload-plugins
/nh-scoper:setup
/nh-scoper:discover
```
Alternatively launch from this checkout with `claude --plugin-dir .`. Use /nh-scoper:resume after interruption. See skills for all 18 explicit commands and GUIDE.md for operating rules. The director and researchers are Claude instructions. Python handles persistence, scores and finance. Output conversion and image availability depend on local tools. Keep research outside the repository. Run python -m unittest -v and claude plugin validate . for technical checks.

## 1.2.0
Install optional PDF and Excel dependencies into your environment with python -m pip install -r requirements.txt. Run python -m unittest -v for all tests including four report formats. See GUIDE.md for CLI examples. External queries are selected by Claude. Python cleans submitted URLs, groups candidate records, checks exclusions, normalises prices and produces the reports. No browser driver is required. The six synthetic benchmark cases test policy boundaries, not predicted commercial outcomes. Earlier products with plain text source entries need dated claim objects for full confidence.

For existing research, read INPUTS.md before recalculating. Older records without evidence areas, expected monthly sales or review details may be downgraded. Add only genuine supporting evidence. Normal plugin validation applies to this private distribution. No licence for public directory redistribution is supplied.

## Rate controls (1.2.1)
The plugin registers command hooks for WebSearch and WebFetch. They act only on agent types beginning with nh-scoper:. They require Python 3.10+ on the Claude Code PATH as python (on macOS, launch Claude with a Python virtual environment active if necessary). The director also requests one online researcher at a time. Other sessions receive no access decision. Hook and collector timing is shared in .nh-rate.sqlite in the configured data folder. No page content or raw URLs are written to the pacing database. Run python nh.py rate for pause times and cumulative 429 counts. Deferred Python URLs are stored alongside the corresponding batch as .pending.json. A paused agent hands outstanding lookups to the director. A 429 may still occur because external limits are outside the plugin's control.
