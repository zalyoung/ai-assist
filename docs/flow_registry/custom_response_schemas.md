# Custom Response Schemas for AgentComponent

This document explains how to use custom response schemas in `AgentComponent` to customize the structure of the final response returned by the agent.

## Overview

By default, `AgentComponent` uses a hardcoded `AgentFinalOutput` schema with a single `final_response` field. Custom response schemas allow you to define structured outputs with multiple fields, nested objects, arrays, and validation rules.

## Benefits

- **Structured Data**: Return complex, structured data instead of plain text
- **Type Safety**: Leverage Pydantic validation for response data
- **Flexibility**: Define different response structures for different use cases
- **Reusability**: Share schemas across multiple flows and components

## Defining Schemas

### File-Based Schemas

Schemas are stored as JSON files in `ai_gateway/schemas/definitions/` following this structure:

```
ai_gateway/schemas/definitions/
  {category}/
    {schema_id}/
      {family}/
        {version}.json
```

**Example**: `ai_gateway/schemas/definitions/analysis/code_review_output/base/1.0.0.json`

```json
{
  "title": "code_review_response_tool",
  "type": "object",
  "properties": {
    "summary": {
      "type": "string",
      "description": "Overall summary of the code review"
    },
    "issues_found": {
      "type": "array",
      "description": "List of issues found during the review",
      "items": {
        "type": "object",
        "properties": {
          "severity": {
            "type": "string",
            "description": "Severity level of the issue",
            "enum": ["critical", "major", "minor", "info"]
          },
          "description": {
            "type": "string",
            "description": "Description of the issue"
          },
          "file_path": {
            "type": "string",
            "description": "Path to the file containing the issue"
          },
          "line_number": {
            "type": "integer",
            "description": "Line number where the issue occurs"
          }
        },
        "required": ["severity", "description", "file_path"]
      }
    },
    "recommendations": {
      "type": "array",
      "description": "List of recommendations for improvement",
      "items": {
        "type": "string"
      }
    },
    "overall_score": {
      "type": "integer",
      "description": "Overall code quality score from 1 to 10"
    }
  },
  "required": ["summary", "issues_found", "overall_score"]
}
```

### Schema Fields

- **title**: The tool name that the LLM will use to call this response schema (required)
- **type**: Must be "object" for root schema
- **properties**: Object defining all fields in the response
- **required**: Array of required field names

### Supported Field Types

- **string**: Text fields
- **integer**: Whole numbers
- **number**: Floating-point numbers
- **boolean**: True/false values
- **array**: Lists of items
- **object**: Nested objects

## Using Custom Schemas in Flows

### Basic Usage

Add `response_schema_id` and optionally `response_schema_version` to your `AgentComponent` configuration:

```yaml
components:
  - type: AgentComponent
    name: code_reviewer
    prompt_id: "code_review/analyze"
    prompt_version: "^1.0.0"
    response_schema_id: "analysis/code_review_output"
    response_schema_version: "^1.0.0"
    toolset:
      tools: []
```

### Version Constraints

Schema versions follow the same constraint syntax as prompts:

- `"^1.0.0"`: Compatible with 1.x.x (recommended)
- `"1.0.0"`: Exact version
- `"~1.0.0"`: Compatible with 1.0.x
- `">=1.0.0"`: Any version >= 1.0.0

If `response_schema_version` is omitted, it defaults to `"^1.0.0"`.

### Inline Schemas

For flow-specific schemas that don't need to be shared, you can define them inline in the flow YAML:

```yaml
schemas:
  - schema_id: "my_local_schema"
    schema:
      title: "my_response_tool"
      type: "object"
      properties:
        result:
          type: "string"
          description: "The result of the operation"
        confidence:
          type: "number"
          description: "Confidence score from 0 to 1"
      required: ["result", "confidence"]

components:
  - type: AgentComponent
    name: my_agent
    prompt_id: "my/prompt"
    response_schema_id: "my_local_schema"
    # No response_schema_version means use inline schema
    toolset:
      tools: []
```

## Complete Example

### 1. Create the Schema File

`ai_gateway/schemas/definitions/analysis/code_review_output/base/1.0.0.json`:

```json
{
  "title": "code_review_response_tool",
  "type": "object",
  "properties": {
    "summary": {
      "type": "string",
      "description": "Overall summary of the code review"
    },
    "issues_found": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "severity": {
            "type": "string",
            "enum": ["critical", "major", "minor", "info"]
          },
          "description": {
            "type": "string"
          }
        },
        "required": ["severity", "description"]
      }
    },
    "overall_score": {
      "type": "integer"
    }
  },
  "required": ["summary", "issues_found", "overall_score"]
}
```

### 2. Configure the Flow

```yaml
name: code_review_flow
version: "1.0.0"

components:
  - type: AgentComponent
    name: reviewer
    prompt_id: "code_review/analyze"
    prompt_version: "^1.0.0"
    response_schema_id: "analysis/code_review_output"
    response_schema_version: "^1.0.0"
    toolset:
      tools:
        - read_file
        - list_directory
    inputs:
      - target: context
        subkeys: [code_to_review]
```

### 3. Agent Response

The LLM will use the `code_review_response_tool` to return structured data:

```json
{
  "summary": "The code is well-structured with minor issues",
  "issues_found": [
    {
      "severity": "minor",
      "description": "Missing docstring in function calculate_total",
      "file_path": "src/calculator.py",
      "line_number": 42
    }
  ],
  "recommendations": [
    "Add docstrings to all public functions",
    "Consider adding type hints"
  ],
  "overall_score": 8
}
```

## Best Practices

1. **Use Descriptive Titles**: The `title` field becomes the tool name, so make it clear and descriptive
2. **Add Field Descriptions**: Help the LLM understand what each field should contain
3. **Mark Required Fields**: Use the `required` array to enforce mandatory fields
4. **Version Your Schemas**: Use semantic versioning and maintain backward compatibility
5. **Validate Enums**: Use `enum` for fields with a fixed set of values
6. **Document Complex Schemas**: Add comments in your schema files explaining the structure

## Backward Compatibility

When `response_schema_id` is not provided, `AgentComponent` uses the default `AgentFinalOutput` schema:

```json
{
  "title": "final_response_tool",
  "type": "object",
  "properties": {
    "final_response": {
      "type": "string",
      "description": "The final response to the user to communicate work completion"
    }
  },
  "required": ["final_response"]
}
```

This ensures existing flows continue to work without modification.

## Troubleshooting

### Schema Not Found

**Error**: `Failed to load schema definition for 'my/schema'`

**Solution**: Verify the schema file exists at the correct path and the schema_id matches the directory structure.

### Validation Errors

**Error**: `raised validation error: ...`

**Solution**: Check that the LLM's response matches the schema structure and all required fields are present.

### Version Mismatch

**Error**: `No schema version found matching the query: ^2.0.0`

**Solution**: Ensure a compatible schema version exists or adjust the version constraint.

## Related Documentation

- [Flow Registry v1](./v1.md)
- [AgentComponent Documentation](./v1.md#agentcomponent)
- [Prompt Registry](../prompts/README.md)
