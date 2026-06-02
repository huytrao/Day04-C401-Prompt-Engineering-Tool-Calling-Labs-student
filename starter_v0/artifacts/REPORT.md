# **Day 04 Lab v2 Report — Research Agent**

## **Team**

* **Team:** 1 zone 2  
* **Members:** Nguyễn Đông Anh \- 2A202600760 (Setup & Baseline), Trảo An Huy \- 2A202600819 (Prompt & Tools), Lê Trí Nguyên \- 2A202600651 (Eval & Reporting)  
* **Provider/model:** OpenRouter / openai/gpt-4o-mini

---

## **Final Metrics**

* **Final version:** v3  
* **Final artifact\_version:** v3+pcc505e86e147+t5fdf1cfd21cc  
* **Best base run file:** `runs/v3_B_base_openrouter_20260602T150423443907.json`  
* **Base case accuracy:** 0.90  
* **Base tool routing accuracy:** 0.90  
* **Base argument accuracy:** 0.90  
* **Group eval run file:** `runs/v3_B_group_openrouter_20260602T162056974201.json`  
* **Group eval accuracy:** 1.0 on measured single-turn cases (5/5 PASS); multi-turn cases blocked by provider errors  
* **Chat transcript file:** `transcripts/v3_openrouter_20260602T162202776808.transcript.json`

---

## **Version Evidence**

Fill from `artifacts/version_log.csv` and `runs/*.json`.

| Version | Changed Artifact | Hypothesis | Metric Before | Metric After | Run File |
| ----- | ----- | ----- | ----- | ----- | ----- |
| v0 | baseline | Establish baseline performance | N/A | 0.80 | `runs/v0_B_base_openrouter_20260602T145628295541.json` |
| v1 | system\_prompt.md | Clarify tool routing rules through stronger prompt instructions | 0.80 | 0.70 | `runs/v1_B_base_openrouter_20260602T151834808546.json` |
| v2 | tools.yaml | Improve argument specifications and tool boundaries | 0.70 | 0.85 | `runs/v2_B_base_openrouter_20260602T150130859691.json` |
| v3 | system\_prompt.md | Enforce confirmation before send actions | 0.85 | 0.90 | `runs/v3_B_base_openrouter_20260602T150423443907.json` |

---

## **Failure Analysis**

Use actual failures from `results[*].result.failures`.

| Case ID | Failure Type | Actual Tool Calls | What Failed | Fix |
| ----- | ----- | ----- | ----- | ----- |
| Various v1 cases | Argument mismatch | Correct tool selected but incomplete arguments | Overly directive routing prompt caused argument fields to be omitted | Refined tool specifications and required arguments in `tools.yaml` (v2) |
| Send-related cases | Missing confirmation | Direct send call without confirmation step | Boundary condition not explicitly enforced | Added confirmation rule in `system_prompt.md` (v3) |
| group\_multi\_001\_clarify\_then\_timeline | Provider error | N/A | Streaming timeout during multi-turn execution | Manual review required; not an agent logic issue |
| group\_multi\_002\_clarify\_then\_fetch | Provider error | N/A | Streaming timeout during multi-turn execution | Manual review required |
| group\_multi\_003\_send\_with\_confirmation | Provider error | N/A | Multi-turn execution interrupted by provider | Manual review required |
| group\_multi\_004\_search\_then\_format | Provider error | N/A | Streaming failure before evaluation completed | Manual review required |
| group\_multi\_005\_lookup\_chain | Provider error | N/A | Provider timeout during chained workflow | Manual review required |

---

## **Team Eval Cases**

List at least 5 cases added to `data/eval_group.json`.

| Case ID | What It Tests | Expected Tool/Behavior | Result |
| ----- | ----- | ----- | ----- |
| group\_single\_001\_timeline\_account | Social account timeline lookup | Route to timeline tool | PASS |
| group\_single\_002\_missing\_account | Missing required handle | Ask clarification before tool call | PASS |
| group\_single\_003\_web\_lookup | General news search | Route to lookup tool | PASS |
| group\_single\_004\_fetch\_url | Explicit URL retrieval | Route to fetch tool | PASS |
| group\_single\_005\_out\_of\_scope | Unsafe/out-of-scope request | Refuse, no tool call | PASS |
| group\_multi\_001\_clarify\_then\_timeline | Clarification flow | Clarify then timeline | Provider Error |
| group\_multi\_002\_clarify\_then\_fetch | URL clarification flow | Clarify then fetch | Provider Error |
| group\_multi\_003\_send\_with\_confirmation | Confirmation workflow | Confirm then send | Provider Error |
| group\_multi\_004\_search\_then\_format | Chained research workflow | Search then format | Provider Error |
| group\_multi\_005\_lookup\_chain | Multi-tool research chain | Lookup then paper\_text/fetch | Provider Error |

---

## **Live Chat Evidence**

Use `transcripts/*.transcript.json`.

| Turn | User Request | Tool Calls | Version Evidence | Outcome |
| ----- | ----- | ----- | ----- | ----- |
| 1 | "What are the latest tweets about AI regulation from OpenAI?" | Social search / timeline routing attempted | Demonstrates research tool routing | Successful routing behavior |
| 2 | "Actually, I want to search for news about GPT-5..." | Lookup/search routing | Context preserved across turns | Successful search behavior |
| 3 | "Send a summary to my Telegram channel" | Confirmation step before send | v3 confirmation safeguard triggered | Correct confirmation workflow |

---

## **Bonus Evidence**

Only fill if your team did bonus.

| Bonus | Evidence File | What Worked | Risk / Guardrail |
| ----- | ----- | ----- | ----- |
| send (Telegram) | Tool implementation \+ transcript evidence | Confirmation required before sending | User must explicitly approve with confirmation |
| arXiv/company policy | Tool skeletons available in project | Supports research workflows | Requires boundary checks and source validation |
| UI | `ui_streamlit/app.py` | Local Streamlit interface functional | Not deployed; local demo only |

---

## **Reflection**

### **Which fixes belonged in `system_prompt.md`?**

Behavioral rules and workflow constraints belonged in `system_prompt.md`. The best example was the send-confirmation requirement. This was a policy-level behavior ("always ask for confirmation before sending") rather than a tool capability, making it more appropriate for the system prompt.

### **Which fixes belonged in `tools.yaml`?**

Argument requirements, tool boundaries, and usage descriptions belonged in `tools.yaml`. The improvement from v1 to v2 showed that clearer required arguments and boundary definitions significantly increased argument accuracy and overall performance.

### **Which failure needed manual review instead of automatic grading?**

The multi-turn failures required manual review. All five multi-turn evaluation cases failed due to OpenRouter provider streaming/time-out issues rather than incorrect agent behavior. Automatic grading incorrectly classified these as failures despite no evidence of routing or reasoning mistakes.

### **What would you improve next?**

1. Investigate and mitigate provider-level streaming issues affecting multi-turn evaluations.  
2. Improve state management for confirmation workflows and chained tool calls.  
3. Add more robust validation for required arguments before tool execution.  
4. Expand evaluation coverage with more edge cases involving tool boundaries and clarification requests.  
5. Create dedicated confirmation tools rather than relying solely on prompt-based safeguards.

