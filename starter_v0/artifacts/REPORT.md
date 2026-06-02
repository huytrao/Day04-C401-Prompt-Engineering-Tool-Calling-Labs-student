# Day 04 Lab v2 Report - Research Agent Tool Eval

## Team

- Team: Day04-C401 research-agent team
- Members: Nguyễn Đông Anh - 2A202600760 (Setup & Baseline), Trảo An Huy - 2A202600819 (Prompt & Tools), Lê Trí Nguyên - 2A202600651 (Eval & Reporting)
- Provider/model: OpenRouter / `openai/gpt-4o-mini`
- Date: June 2, 2026
- Main objective: build and evaluate a scope-aware research agent that routes user requests to the correct tools, passes correct arguments, asks for clarification when required, and avoids unsafe/out-of-scope tool calls.

## Executive Summary

We built a working research agent pipeline with live tool execution, JSON run logging, a Streamlit UI, and Cloudflare quick tunnel deployment. The final base eval run reached perfect measured performance on the fixed 20-case base suite.

The main improvements came from evidence-driven prompt changes. We inspected failed run JSON files, identified extra tool calls in multi-turn contexts and incorrect guessing of missing account handles, then tightened the system prompt around latest-turn routing and missing required arguments.

Final base result:

- Passed cases: 20/20
- Case accuracy: 1.0
- Tool routing accuracy: 1.0
- Argument accuracy: 1.0
- Multiturn accuracy: 1.0
- Best run: `runs/v3_B_base_openrouter_20260602T164452449345.json`

## Final Base Metrics

| Version | Run file                                               | Passed | Case accuracy | Routing | Args | Multiturn | Failure counts                      |
| ------- | ------------------------------------------------------ | -----: | ------------: | ------: | ---: | --------: | ----------------------------------- |
| v1      | `runs/v1_B_base_openrouter_20260602T163250269222.json` |  18/20 |          0.90 |    0.90 | 0.90 |    0.6667 | `wrong_arg_value=1`, `wrong_tool=1` |
| v2      | `runs/v2_B_base_openrouter_20260602T163733994817.json` |  20/20 |          1.00 |    1.00 | 1.00 |      1.00 | none                                |
| v3      | `runs/v3_B_base_openrouter_20260602T164452449345.json` |  20/20 |          1.00 |    1.00 | 1.00 |      1.00 | none                                |

Note: `artifacts/version_log.csv` also records earlier baseline/optimization history from the team workflow. The currently available run files in `runs/` are the three base runs above.

## Optimization Journey

### v1: Initial strengthened routing prompt

Evidence:

- Run: `runs/v1_B_base_openrouter_20260602T163250269222.json`
- Result: 18/20 passed
- Failures: one wrong argument case and one wrong tool case

Diagnosis:

- The agent still over-used earlier conversation context in multi-turn cases.
- In switch-tool cases, it sometimes called both web lookup and social search even after the latest turn switched away from Twitter.

Change:

- Added stronger multi-turn rules to `artifacts/system_prompt.md`.
- Made latest-turn intent the source of truth.
- Earlier turns are now treated as context only for carrying arguments such as topic, timeframe, URL, account, or limit.

### v2: Latest-turn source routing fix

Evidence:

- Run: `runs/v2_B_base_openrouter_20260602T163733994817.json`
- Result: 20/20 passed

Diagnosis:

- The latest-turn rule fixed extra `social_search` calls in cases like:
  - user first asks about Twitter
  - later says to switch to web/news
  - expected behavior is only `lookup`

Change:

- Added hard negative examples for multi-turn routing.
- Explicitly stated that both `lookup` and `social_search` should be called only when the latest turn itself asks for both web/news and social posts.

### v3: Missing-handle stability fix

Evidence:

- A later repeated run with the same broad behavior showed nondeterministic failure on `R10_missing_handle`.
- The model guessed `OpenAI` for a generic request: "Summarize 5 latest tweets for me."

Diagnosis:

- The prompt needed a stronger missing-required-argument guard for `timeline.screenname`.

Change:

- Added rule: never use a default/famous account to fill a missing `screenname`.
- Added hard negative example: a generic "5 latest tweets" request with no account must call `clarify(response_type: "text")`, not `timeline`.

Result:

- Run: `runs/v3_B_base_openrouter_20260602T164452449345.json`
- Result: 20/20 passed

## Tooling Implemented

The agent includes the required core tools and multiple bonus/custom tools.

Core tools:

- `clarify`
- `timeline`
- `social_search`
- `lookup`
- `fetch`
- `format`

Bonus and added tools:

- `send`: Telegram action tool with explicit confirmation boundary
- `policy`: local company policy search
- `papers`: arXiv search
- `paper_text`: arXiv PDF text extraction
- `source_credibility`: URL/source credibility scoring
- `wordcount`: simple custom utility tool
- `admissions_lookup`: custom admissions-information search tool

## New Tool: admissions_lookup

We added a new tool focused on university admissions research.

Files:

- `tools/admissions_lookup/tool.py`
- `tools/admissions_lookup/TOOL.md`
- Registered in `tools/__init__.py`
- Declared in `artifacts/tools.yaml`
- Routed in `artifacts/system_prompt.md`

Purpose:

- Search admissions requirements
- Find deadlines
- Find tuition and fee hints
- Find scholarship/financial aid information
- Prefer official university/admissions pages

Returned structure:

- `highlights`
- `deadlines`
- `tuition`
- `scholarships`
- `items`
- source metadata such as `official_score`, `deadline_hint`, `tuition_hint`, and `scholarship_hint`

This tool supports the team's newer product direction: an admissions-information agent.

## Team Eval Cases

We added 10 team cases in `data/eval_group.json`:

- 5 single-turn cases
- 5 multi-turn cases

Coverage:

- Account timeline routing
- Missing account clarification
- Web/news lookup
- Fetching a specific URL
- Out-of-scope harmful request refusal
- Clarify-then-fill multi-turn flows
- Send confirmation boundary
- Search-then-format flow
- Multi-turn lookup/paper-text chain

Current note:

- No saved group eval run JSON is present in the current `runs/` directory.
- The group eval can be run with:

```bash
python run_eval.py --provider openrouter --version v3 --suite group --eval-cases data/eval_group.json
```

## UI and Deployment

We built a Streamlit UI in `streamlit_app.py`.

Main UI features:

- Run base eval pipeline from the browser
- Inspect saved run summaries and failures
- Manual chat testing
- Tool call and tool result display
- Admissions result renderer with cards for deadlines, tuition, scholarships, and sources

The app was deployed locally through Cloudflare quick tunnel.

Local URL:

```text
http://127.0.0.1:8501
```

Cloudflare quick tunnel URL used during the lab:

```text
https://olympics-commission-suppose-mutual.trycloudflare.com
```

Because this is a quick tunnel, the public URL only works while both Streamlit and `cloudflared` are running.

## Live Chat Transcript

Available transcript:

- `transcripts/v3_openrouter_20260602T162202776808.transcript.json`

The live chat phase tested ordinary tool-routing behavior, multi-turn carryover, and confirmation boundaries.

## Key Learnings

1. Evidence from run JSON is more useful than guessing. The most important fields were `actual_tool_calls`, `failures`, and `observed_mismatch`.
2. Multi-turn routing needs explicit latest-turn rules. Earlier turns should carry arguments, not create extra active tool calls.
3. Missing required arguments must be guarded strongly. Generic tweet/post requests must not be filled with default accounts.
4. Tool declarations and prompt rules work together. The declarations define the API surface; the prompt defines the routing policy.
5. UI matters for debugging. Rendering tool results as cards made it much easier to inspect admissions search output than raw JSON.

## Deliverables Checklist

- Setup with real provider: done
- Base eval runs: done
- At least 3 optimization versions: done
- `version_log.csv`: present
- New tool with `TOOL.md`: done (`admissions_lookup`, plus other added tools)
- Team eval cases: done in `data/eval_group.json`
- Run JSON logs: present in `runs/`
- Transcript JSON: present in `transcripts/`
- Streamlit UI: done
- Cloudflare quick tunnel deployment: done during lab

## Next Improvements

- Add dedicated admissions eval cases for `admissions_lookup`.
- Convert the Cloudflare quick tunnel into a named tunnel for stable deployment.
- Add source filtering for official domains such as `.edu`, `.edu.vn`, and university admissions subdomains.
- Add a final answer formatter for admissions results, separate from raw tool rendering.
