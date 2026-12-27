# Twiggy Genie Evaluations

This directory contains evaluation scripts, test cases and reports used to measure the correctness and reliability of Twiggy Genie.

## Evaluation Objectives

- Test restaurant and dish searches.
- Verify dietary preference enforcement.
- Verify allergen restrictions.
- Test cart operations and order confirmation.
- Validate order placement and tracking.
- Detect prompt injection attempts in restaurant descriptions.
- Measure agent performance and tool usage.

## Evaluation Dataset

The evaluation process uses sample user requests from:

`data/intents.json`

At least 25 sample intents will be executed end to end as required by the contest.

## Evaluation Metrics

The evaluation runner will report:

- Successful task completion rate.
- Dietary and allergen constraint violations.
- Average tool calls per task.
- Average response latency.
- Estimated API cost.

## Planned Files

```text
evaluations/
├── README.md
├── runner.py
├── metrics.py
└── reports/
```

The actual structure will be updated as evaluation functionality is implemented.

## Development Status

Evaluation scripts and automated reports have not yet been implemented.

They will be added after the commerce API, MCP tools and AI ordering workflow are ready for testing.