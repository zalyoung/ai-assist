# AGENTS.md

This file provides guidance to GitLab Duo when working with this repository.

## Architectural Overview

This repository contains two major services that power GitLab AI features:

**AI Gateway** (`ai_gateway/`) - FastAPI-based HTTP service providing:
- Code Suggestions (completions and generations)
- Duo Chat interactions
- Model proxying to Anthropic, OpenAI, Vertex AI
- Documentation search

**Duo Workflow Service** (`duo_workflow_service/`) - gRPC service providing:
- Agentic workflows (software development, pipeline fixing, CI conversion)
- LangGraph-based state management with GitLab checkpointing
- Tool execution with human-in-the-loop approval
- Multi-step autonomous task completion

### Dependency Injection Pattern

Both services use `dependency-injector` for IoC. **Critical constraint**: Never combine FastAPI's `Depends()` with Dependency Injector's `Provide[]` in async contexts - this creates threading issues. Instead:

```python
# ❌ WRONG - Creates threading issues
async def endpoint(
    factory: Factory = Depends(Provide[Container.factory])
):
    pass

# ✅ CORRECT - Use async_dependency_resolver.py
from ai_gateway.async_dependency_resolver import get_some_factory

async def endpoint(
    factory: Factory = Depends(get_some_factory)
):
    pass
```

See `ai_gateway/async_dependency_resolver.py` for the pattern and `lints/unsafe_dependency_resolution.py` for enforcement.

### Prompt System Architecture

The prompt system uses a three-tier resolution strategy:

1. **Model Selection** (`ai_gateway/model_selection/models.yml`) - Defines model families and default parameters
2. **Unit Primitives** (`ai_gateway/model_selection/unit_primitives.yml`) - Maps features to default models
3. **Prompt Definitions** (`ai_gateway/prompts/definitions/`) - Versioned Jinja2 templates organized by `{feature}/{family}/{version}.yml`

**Resolution flow**: Request → Model metadata → Family lookup → First matching folder in family list → Version file

Example: For `claude_sonnet_4` with family `["claude_4_5", "claude_3", "base"]`, the system checks:
- `prompts/definitions/chat/agent/claude_4_5/1.0.0.yml` (if exists, use this)
- `prompts/definitions/chat/agent/claude_3/1.0.0.yml` (fallback)
- `prompts/definitions/chat/agent/base/1.0.0.yml` (final fallback)

Prompts use Jinja2 templating and support `placeholder` for dynamic message injection (e.g., conversation history).

### LangGraph Layered Architecture

Duo Workflow Service enforces strict layering (validated by `lints/no_langgraph_langchain_imports.py`):

1. **LangGraph APIs** - External package providing graph primitives
2. **Components Layer** (`duo_workflow_service/agent_platform/{v1,experimental}/components/`) - Reusable graph building blocks (Agent, DeterministicStep, OneOff, HumanInput)
3. **Workflows Layer** (`duo_workflow_service/workflows/`) - Complete flows composed from components

**Enforcement**: Workflows cannot import from `langgraph` or `langchain` directly - they must use components.

Components define:
- `_outputs`: IOKey templates for state updates
- `_allowed_input_targets`: Valid input sources
- `attach()`: Graph construction logic
- `__entry_hook__()`: Entry node name

### Tool Security Model

Tools are categorized by privilege level in `duo_workflow_service/components/tools_registry.py`:

- `_DEFAULT_TOOLS` - Internal state management (always allowed)
- `_READ_ONLY_GITLAB_TOOLS` - Read GitLab resources (pre-approved)
- `_AGENT_PRIVILEGES["read_write_files"]` - File operations (requires approval)
- `_AGENT_PRIVILEGES["read_write_gitlab"]` - Modify GitLab resources (requires approval)
- `_AGENT_PRIVILEGES["use_git"]` - Git operations (requires approval)
- `_AGENT_PRIVILEGES["run_commands"]` - Shell execution (requires approval)

**Security requirement**: Adding tools to pre-approved lists requires AppSec review. All tool responses are automatically truncated (see `duo_workflow_service/tools/tool_output_manager.py`).

### Code Suggestions Processing Pipeline

Code suggestions use a multi-stage pipeline in `ai_gateway/code_suggestions/processing/`:

1. **Pre-processing** (`pre/`) - Token counting, prefix analysis
2. **Prompt Building** (`base.py`) - Tree-sitter parsing for context extraction
3. **Model Invocation** - Via LiteLLM
4. **Post-processing** (`post/`) - Score filtering, truncation fixing, auxiliary word cleaning

Tree-sitter parsers (`prompts/parsers/`) extract:
- Function signatures
- Import statements
- Code blocks
- Comments
- Context for intelligent completion

### Middleware Chain

AI Gateway HTTP requests flow through (in order):
1. `RawContextMiddleware` - Starlette context initialization
2. `CORSMiddleware` - CORS handling
3. `AccessLogMiddleware` - Request logging
4. `DistributedTraceMiddleware` - Correlation IDs
5. `MiddlewareAuthentication` - JWT validation via cloud-connector
6. `FeatureFlagMiddleware` - Feature flag enforcement
7. `InternalEventMiddleware` - Event tracking
8. `UsageQuotaMiddleware` - Billing and rate limiting
9. `ModelConfigMiddleware` - Model metadata injection

Duo Workflow Service gRPC interceptors follow similar pattern (see `duo_workflow_service/interceptors/`).

### Checkpointing and State Management

Duo Workflow Service uses custom `GitLabWorkflow` checkpointer (`duo_workflow_service/checkpointer/gitlab_workflow.py`):
- Persists LangGraph state to GitLab API
- Enables workflow pause/resume
- Supports human-in-the-loop approvals
- Sends status updates via `Outbox` queue

State flows: LangGraph → Checkpointer → GitLab API → Executor → UI

### gRPC Contract

Protocol buffers in `contract/contract.proto` define:
- `ClientEvent` - Inbound messages (start, stop, action responses)
- `Action` - Outbound messages (tool requests, status updates)
- Bidirectional streaming for real-time interaction

Generate with `make gen-proto` (creates Python, Go, Ruby, Node clients).

### Custom Lints

Project enforces custom rules via Pylint plugins in `lints/`:
- `unsafe_dependency_resolution.py` - Prevents `Depends(Provide[...])` pattern
- `no_langgraph_langchain_imports.py` - Enforces layering in workflows
- `direct_environment_variable_reference.py` - Requires config-based env access
- `file_naming_for_tests.py` - Enforces test file naming conventions
- `optional_field_default.py` - Validates Pydantic field defaults

## Essential Commands

### Setup and Installation

```shell
# Install dependencies
poetry install

# Install with test dependencies
poetry install --with test

# Install with all dependencies (test, lint, eval)
poetry install --with test,lint,eval

# Activate virtualenv
poetry shell
# or manually: . ./.venv/bin/activate
```

### Running Services

```shell
# AI Gateway (HTTP on port 5052)
poetry run ai_gateway

# Duo Workflow Service (gRPC on port 50052)
poetry run duo-workflow-service

# With hot reload (AI Gateway only)
# Set AIGW_FASTAPI__RELOAD=true in .env

# Duo Workflow Service with auto-reload
make duo-workflow-service-reload
```

### Testing

```shell
# Run all tests (parallel)
make test

# Run specific test file (sequential for debugging)
poetry run pytest -vv -W default tests/path/to/test_file.py

# Run with coverage
make test-coverage

# Run integration tests (requires AI Gateway running)
export AI_GATEWAY_URL=http://localhost:5052
make test-integration

# Watch mode
make test-watch
```

### Linting and Formatting

```shell
# Run all linters
make lint

# Auto-fix formatting issues
make format

# Individual linters
make flake8
make check-black
make check-isort
make check-pylint
make check-mypy

# Show outstanding mypy warnings
make check-mypy TODO=true
```

### Protocol Buffers

```shell
# Generate all protobuf files (Python, Go, Ruby, Node)
make gen-proto

# Generate for specific language
make gen-proto-python
make gen-proto-go
make gen-proto-ruby
make gen-proto-node

# Clean generated files
make clean-proto
```

### Development Workflows

```shell
# Run with Docker Compose
make develop-local

# Validate model selection config
poetry run validate-model-selection-config

# Generate workflow documentation
make duo-workflow-docs

# List available tools (requires running service)
grpcurl -plaintext -d '{}' localhost:50052 DuoWorkflow/ListTools

# Enable LLM caching for development
# Add to .env: LLM_CACHE=true
# Cache stored in .llm_cache.db
```

### Authentication Setup

```shell
# Authenticate with GCP (required for Vertex AI)
gcloud auth application-default login

# For development, disable auth in .env:
# AIGW_AUTH__BYPASS_EXTERNAL=true
# DUO_WORKFLOW_AUTH__ENABLED=false
```

### Debugging

```shell
# Enable debug logging in .env:
# AIGW_LOGGING__LEVEL=debug
# AIGW_LOGGING__TO_FILE=../modelgateway_debug.log
# DEBUG=1  # For Duo Workflow Service

# Mock model responses (no real LLM calls)
# AIGW_MOCK_MODEL_RESPONSES=true
# AIGW_USE_AGENTIC_MOCK=true  # For agentic workflows
```

## Key Patterns

### Adding a New Tool

1. Create tool class extending `DuoBaseTool` in `duo_workflow_service/tools/`
2. Define Pydantic input schema with Field descriptions
3. Implement `async def _execute()` (not `_arun`)
4. Add to appropriate privilege list in `tools_registry.py`
5. If executor interaction needed, update `contract/contract.proto` and run `make gen-proto`
6. Add to workflow tool lists in `duo_workflow_service/workflows/`

**Important**: Tool responses are auto-truncated. Put critical information first.

### Adding a New Prompt

1. Create version file: `ai_gateway/prompts/definitions/{feature}/{family}/{version}.yml`
2. Define model parameters, unit_primitives, prompt_template (system/user/placeholder)
3. Add model to `ai_gateway/model_selection/models.yml` if new
4. Update `unit_primitives.yml` if adding to selectable models
5. Use Jinja2 syntax for templating

### Adding a New Workflow

1. Create workflow class extending `AbstractWorkflow`
2. Implement `_compile()` to build LangGraph
3. Implement `get_workflow_state()` for initial state
4. Register in `duo_workflow_service/workflows/registry.py`
5. Create flow config YAML in `agent_platform/{v1,experimental}/flows/configs/`
6. Use components from components layer - no direct LangGraph imports

### Testing Patterns

- Use fixtures from `tests/conftest.py` for common mocks
- Mock at service boundaries, not internal implementation
- Avoid provider overriding (causes test/runtime divergence)
- Use `@pytest.mark.usefixtures` for unused fixture values
- Tests run in parallel by default - use `-vv` for sequential debugging

### Environment Configuration

Configuration uses Pydantic Settings with `AIGW_` prefix and `__` delimiter:
- `AIGW_LOGGING__LEVEL=debug`
- `AIGW_FASTAPI__RELOAD=true`
- `AIGW_GOOGLE_CLOUD_PLATFORM__PROJECT=my-project`

See `ai_gateway/config.py` for all options and `example.env` for template.

## Non-Obvious Relationships

**Prompt → Model → LiteLLM flow**: Requests carry `ModelMetadata` which resolves to a model definition, which has a `family` list. The prompt registry iterates the family to find the first matching prompt folder, falling back to `base`. This allows gradual model rollout without duplicating prompts.

**Outbox pattern**: Duo Workflow Service uses `Outbox` queue (`duo_workflow_service/executor/outbox.py`) to bridge async LangGraph execution with gRPC streaming. Tools and checkpointer push `Action` messages to outbox, which the gRPC handler yields to client.

**GitLab checkpointing**: Unlike standard LangGraph checkpointers, `GitLabWorkflow` persists state to GitLab API, enabling cross-session resume and status tracking in GitLab UI. Checkpoints include full conversation history and tool outputs.

**Tree-sitter context extraction**: Code suggestions don't just send raw prefix/suffix. Tree-sitter parsers (`ai_gateway/code_suggestions/prompts/parsers/`) extract semantic context (imports, function signatures, related code blocks) to build richer prompts. Language detection uses both filename extension and editor language ID.

**Middleware context propagation**: `starlette-context` provides request-scoped storage. Middleware layers populate context with auth, feature flags, model metadata, which downstream code accesses via `context["key"]`. This avoids passing data through every function.

**Internal events vs Snowplow**: The codebase is migrating from Snowplow to Internal Events. Both track usage but Internal Events integrate with GitLab analytics pipeline. Use `InternalEventsClient` for new tracking.

**Multi-worker Prometheus**: When running multiple workers (`WEB_CONCURRENCY > 1`), set `PROMETHEUS_MULTIPROC_DIR` to aggregate metrics. The directory must be cleared before startup.

**Streaming response handling**: Streaming uses Server-Sent Events (SSE) via `sse-starlette`. Code suggestions stream character-by-character; chat streams message chunks. Post-processing still applies to streamed content.

**Model limits enforcement**: `ConfigModelLimits` in `ai_gateway/config.py` defines per-model concurrency and token limits. Instrumentators track usage and enforce limits at runtime.

**Abuse detection sampling**: When enabled, `abuse_detection/detector.py` samples requests (default 10%) and checks for prompt injection patterns. Runs async to avoid blocking responses.

**Custom models vs GitLab models**: `custom_models.enabled` flag switches between GitLab-managed models (Vertex/Anthropic) and self-hosted models. Custom models use user-provided endpoints/API keys; GitLab models use ADC authentication.

**Workflow privilege escalation**: Workflows start with minimal tools. As execution progresses, agents can request additional privileges (e.g., `read_write_gitlab`). Human approval gates privilege grants unless pre-approved in workflow config.

**Language Server version gating**: Tools check `LanguageServerVersion` to determine client capabilities. Older clients don't support certain executor-based tools, so registry filters them out.

**MCP tools integration**: Model Context Protocol tools are dynamically injected at workflow start. They're added to a special `run_mcp_tools` privilege and converted to LangChain tools via `convert_mcp_tools_to_langchain_tool_classes()`.

**Prompt caching**: Anthropic prompt caching is enabled via `PromptCachingInterceptor`. System messages and tool definitions are marked as cacheable to reduce costs on repeated calls.

**Flow config schema versions**: Agent Platform flows support versioned configs (`v1`, `experimental`). The `flowConfigSchemaVersion` in requests determines which component registry to use.

**Graceful shutdown**: Duo Workflow Service uses signal handlers for `SIGTERM`/`SIGINT` with configurable grace period (`DUO_WORKFLOW_SHUTDOWN_GRACE_PERIOD_S`). In-flight workflows get time to checkpoint before termination.

## Essential Commands

### Development

```shell
# First-time setup
mise install  # or asdf install
poetry shell
poetry install
cp example.env .env
# Edit .env with ANTHROPIC_API_KEY
gcloud auth application-default login

# Start services
poetry run ai_gateway              # HTTP on :5052
poetry run duo-workflow-service    # gRPC on :50052

# Docker Compose (includes dependencies)
make develop-local
```

### Testing

```shell
make test                          # All tests, parallel
make test-coverage                 # With HTML coverage report
make test-watch                    # Watch mode
poetry run pytest -vv tests/path/to/test.py  # Single file, verbose
```

### Linting

```shell
make lint                          # All linters
make format                        # Auto-fix (black, isort, codespell, docformatter)
make check-mypy TODO=true          # Show outstanding type warnings
```

### Protocol Buffers

```shell
make gen-proto                     # Generate all (Python, Go, Ruby, Node)
make clean-proto                   # Clean generated files
```

### Workflow Development

```shell
make duo-workflow-docs             # Generate graph visualizations
grpcurl -plaintext -d '{}' localhost:50052 DuoWorkflow/ListTools  # List available tools
grpcurl -plaintext -d '{}' localhost:50052 DuoWorkflow/ListFlows  # List flows
```

### Model and Prompt Management

```shell
poetry run validate-model-selection-config  # Validate models.yml
scripts/update_prompt_version.sh            # Bump prompt versions
```

### Documentation

```shell
make lint-doc                      # Vale + markdownlint
make vale                          # Prose linting
make markdownlint                  # Markdown structure
```

### CI/CD

```shell
make test-coverage-ci              # Generate XML reports for CI
make lint-commit                   # Validate commit messages
```

### Troubleshooting

```shell
# Port conflict (JAMF on 50052)
PORT=50053 poetry run duo-workflow-service

# Dependency conflicts
poetry install --sync

# Clear LLM cache
rm .llm_cache.db

# View coverage report
open htmlcov/index.html
```
