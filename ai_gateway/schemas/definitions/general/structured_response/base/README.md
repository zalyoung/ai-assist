# Structured Response Schemas

This directory contains JSON schemas that define structured response formats for the AgentComponent.

## Overview

JSON schemas in this directory can be used to customize the output format of an AgentComponent by specifying `response_schema_id` and `response_schema_version` parameters. This allows agents to return structured data instead of the default free-form text response.

## Schema Structure

Each schema follows the JSON Schema Draft-07 specification and must include:

- `$schema`: Reference to the JSON Schema specification
- `title`: The tool name that will be used by the LLM (e.g., "structured_response_tool")
- `type`: Must be "object"
- `properties`: Object defining the fields in the response
- `required`: Array of required field names (optional)

### Example Schema

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "structured_response_tool",
  "type": "object",
  "properties": {
    "summary": {
      "type": "string",
      "description": "A brief summary of the response"
    },
    "details": {
      "type": "string",
      "description": "Detailed information about the response"
    }
  },
  "required": ["summary"]
}
```

## Directory Organization

Schemas are organized following this pattern:
```
ai_gateway/schemas/definitions/
  └── {category}/
      └── {schema_name}/
          └── {family}/
              └── {version}.json
```

For example:
- `general/structured_response/base/1.0.0.json`

Where:
- **category**: Broad categorization (e.g., "general", "code_analysis")
- **schema_name**: Specific schema identifier (e.g., "structured_response")
- **family**: Schema variant (e.g., "base", "extended")
- **version**: Semantic version (e.g., "1.0.0", "1.1.0")

## Versioning Conventions

- Use semantic versioning: `MAJOR.MINOR.PATCH`
- **MAJOR**: Breaking changes to the schema structure
- **MINOR**: Backward-compatible additions (new optional fields)
- **PATCH**: Bug fixes or documentation updates

## Creating New Schemas

1. Create the directory structure:
   ```bash
   mkdir -p ai_gateway/schemas/definitions/{category}/{schema_name}/{family}
   ```

2. Create a JSON schema file with version number:
   ```bash
   touch ai_gateway/schemas/definitions/{category}/{schema_name}/{family}/1.0.0.json
   ```

3. Define your schema following the structure above

4. Test your schema with the AgentComponent

## Using Schemas in AgentComponent

To use a custom schema in your AgentComponent configuration:

```python
from duo_workflow_service.agent_platform.v1.components.agent import AgentComponent

agent = AgentComponent(
    name="my_agent",
    prompt_id="chat/agent",
    prompt_version="1.0.0",
    response_schema_id="general/structured_response",
    response_schema_version="1.0.0",
    toolset=my_toolset,
)
```

### YAML Configuration Example

You can also configure custom schemas in YAML workflow definitions:

```yaml
components:
  - type: agent
    name: analysis_agent
    prompt_id: "workflow/analyzer"
    prompt_version: "1.0.0"
    response_schema_id: "general/structured_response"
    response_schema_version: "1.0.0"
    inputs:
      - "context:user_query"
      - "context:data_to_analyze"
    toolset:
      tools:
        - search_tool
        - data_processor
```

### How It Works

When `response_schema_id` is provided:
- The schema is loaded from the registry
- A Pydantic model is dynamically created from the schema
- The LLM uses this model instead of the default `AgentFinalOutput`
- The response is validated against the schema
- The structured output is stored in the workflow state

When `response_schema_id` is `None` (default):
- The default `AgentFinalOutput` model is used
- Response contains a single `final_response` string field

### Accessing Structured Output

After the agent completes, access the structured output from the workflow state:

```python
# For custom schema
summary = state["context"]["my_agent"]["final_answer"]["summary"]
details = state["context"]["my_agent"]["final_answer"]["details"]

# For default schema (no custom schema specified)
response = state["context"]["my_agent"]["final_answer"]  # Simple string
```

## Supported Field Types

The schema-to-Pydantic converter supports these JSON Schema types:
- `string` → `str`
- `integer` → `int`
- `number` → `float`
- `boolean` → `bool`
- `array` → `list`
- `object` → `dict`

## Best Practices

1. **Keep schemas simple**: Start with basic structures and evolve as needed
2. **Use descriptive field names**: Make it clear what each field represents
3. **Add descriptions**: Help the LLM understand what to put in each field
4. **Mark required fields**: Only require fields that are essential
5. **Version carefully**: Consider backward compatibility when updating schemas
6. **Test thoroughly**: Validate that the LLM can properly populate your schema

## Examples

### Analysis Result Schema

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "analysis_result_tool",
  "type": "object",
  "properties": {
    "findings": {
      "type": "string",
      "description": "Key findings from the analysis"
    },
    "confidence": {
      "type": "string",
      "description": "Confidence level: high, medium, or low"
    },
    "recommendations": {
      "type": "string",
      "description": "Recommended next steps"
    }
  },
  "required": ["findings", "confidence"]
}
```

### Code Review Schema

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "code_review_tool",
  "type": "object",
  "properties": {
    "overall_assessment": {
      "type": "string",
      "description": "Overall code quality assessment"
    },
    "issues_found": {
      "type": "string",
      "description": "List of issues identified"
    },
    "suggestions": {
      "type": "string",
      "description": "Improvement suggestions"
    },
    "approval_status": {
      "type": "string",
      "description": "Approved, needs changes, or rejected"
    }
  },
  "required": ["overall_assessment", "approval_status"]
}
```
