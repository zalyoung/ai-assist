# Code Review Output Schema

This directory contains JSON schemas for structured code review outputs from the AgentComponent.

## Overview

The code review schema defines a structured format for agents to return code review results, including findings, recommendations, and quality assessments.

## Schema: code_review_tool (v1.0.0)

### Purpose

This schema is designed for agents that perform code review tasks. It provides a structured way to communicate:
- Summary of review findings
- Specific issues identified
- Recommendations for improvement
- Overall quality assessment

### Fields

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `summary` | string | Yes | A brief summary of the code review findings |
| `issues_found` | string | No | Detailed list of issues, bugs, or problems identified in the code |
| `recommendations` | string | No | Specific recommendations for improving the code quality |
| `overall_score` | string | No | Overall code quality score or rating (e.g., excellent, good, needs improvement, poor) |

### Usage Example

To use this schema in an AgentComponent:

```python
from duo_workflow_service.agent_platform.v1.components.agent import AgentComponent

code_review_agent = AgentComponent(
    name="code_reviewer",
    prompt_id="code_analysis/review",
    prompt_version="1.0.0",
    response_schema_id="analysis/code_review_output",
    response_schema_version="1.0.0",
    toolset=my_toolset,
)
```

### Example Output

When the agent completes its review, it will return a structured response like:

```json
{
  "summary": "The code is well-structured but has some performance concerns and missing error handling.",
  "issues_found": "1. Database queries in loop (lines 45-52) causing N+1 problem\n2. No error handling for API calls (line 78)\n3. Unused imports (lines 3, 7)",
  "recommendations": "1. Use bulk queries or eager loading to fix N+1 issue\n2. Add try-catch blocks around API calls\n3. Remove unused imports to improve code cleanliness",
  "overall_score": "good"
}
```

### Integration with Workflows

The structured output can be easily consumed by downstream components:

```python
# Access the review results in subsequent workflow steps
review_summary = state["context"]["code_reviewer"]["final_answer"]["summary"]
issues = state["context"]["code_reviewer"]["final_answer"]["issues_found"]
score = state["context"]["code_reviewer"]["final_answer"]["overall_score"]
```

## Best Practices

1. **Summary**: Keep it concise (1-3 sentences) highlighting the most important findings
2. **Issues Found**: List specific issues with line numbers or code references when possible
3. **Recommendations**: Provide actionable suggestions that developers can implement
4. **Overall Score**: Use consistent rating terminology across reviews (e.g., excellent, good, fair, poor)

## Versioning

- **v1.0.0** (Current): Initial release with basic code review fields

Future versions may include:
- Structured arrays for issues and recommendations
- Severity levels for issues
- Numeric scoring systems
- Code snippet references
