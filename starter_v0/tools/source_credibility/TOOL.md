---
name: source_credibility
description: Estimate credibility of a source URL based on domain type and known source categories.
args:
  url:
    type: string
    required: true
    description: The URL to evaluate.
  claim:
    type: string
    required: false
    description: Optional claim associated with the source.
returns:
  ok: boolean
  url: string
  domain: string
  score: integer
  rating: string
  notes: array
---

# source_credibility

Use this tool when the agent already has a URL and needs to estimate whether the source is strong, medium, weak, or unknown.

This tool does not verify whether a claim is true. It only provides a credibility signal based on the source domain.
