# Epic: Refactor Flow Registry `experimental` Version to Inherit from `v1`

## Overview

This epic tracks the work required to eliminate code duplication between the Flow Registry `experimental` and `v1` versions by establishing a proper inheritance hierarchy. The `experimental` version should import and extend the stable `v1` codebase, only overriding classes and methods that are actively under development.

## Problem Statement

Currently, the `experimental` version of Flow Registry contains near-complete duplicates of code from the `v1` (stable) version. This duplication creates several issues:

1. **Maintenance Burden**: Bug fixes and improvements must be applied to both versions
2. **Inconsistency Risk**: Changes can easily diverge between versions, leading to unexpected behavior
3. **Code Bloat**: Unnecessary duplication increases codebase size and complexity
4. **Unclear Intent**: It's difficult to identify what's actually experimental vs. what's just copied from stable

### Current State

The directory structure shows extensive duplication:

```
duo_workflow_service/agent_platform/
├── v1/                          # Stable version
│   ├── components/
│   │   ├── base.py             # Duplicated
│   │   ├── agent/              # Duplicated (with minor differences)
│   │   ├── one_off/            # Duplicated
│   │   ├── deterministic_step/ # Duplicated
│   │   └── registry.py         # Duplicated
│   ├── flows/                  # Duplicated
│   ├── routers/                # Duplicated
│   ├── state/                  # Duplicated
│   └── ui_log/                 # Duplicated
└── experimental/                # Experimental version
    ├── components/
    │   ├── base.py             # DUPLICATE (identical to v1)
    │   ├── agent/              # DUPLICATE (only imports differ)
    │   ├── one_off/            # DUPLICATE
    │   ├── deterministic_step/ # DUPLICATE
    │   ├── human_input/        # NEW - experimental only
    │   └── registry.py         # DUPLICATE
    ├── flows/                  # DUPLICATE
    ├── routers/                # DUPLICATE
    ├── state/                  # DUPLICATE
    └── ui_log/                 # DUPLICATE
```

### Analysis of Differences

Based on code comparison, the differences between versions are minimal:

1. **Import paths**: Most files only differ in import statements (`v1` vs `experimental`)
2. **Supported environments**: `AgentComponent` has different `supported_environments` values
3. **New components**: `HumanInputComponent` exists only in experimental
4. **Otherwise identical**: Core logic, base classes, state management, routers, and UI logging are identical

## Desired End State

The `experimental` version should follow this architecture:

```python
# experimental/components/base.py
from duo_workflow_service.agent_platform.v1.components.base import (
    BaseComponent,
    EndComponent,
    RouterProtocol,
)

__all__ = ["BaseComponent", "EndComponent", "RouterProtocol"]
```

```python
# experimental/components/agent/component.py
from duo_workflow_service.agent_platform.v1.components.agent.component import (
    AgentComponent as V1AgentComponent
)

class AgentComponent(V1AgentComponent):
    """Experimental version with platform environment support."""
    
    supported_environments: ClassVar[tuple[str, ...]] = ("platform",)
```

```python
# experimental/components/human_input/component.py
# This is genuinely new - no v1 equivalent
from duo_workflow_service.agent_platform.v1.components.base import BaseComponent

class HumanInputComponent(BaseComponent):
    """New experimental component for human-in-the-loop interactions."""
    # ... implementation
```

## Benefits

1. **Single Source of Truth**: Bug fixes and improvements in `v1` automatically propagate to `experimental`
2. **Clear Experimental Intent**: Only files that exist in `experimental` represent actual experimental work
3. **Reduced Maintenance**: Changes only need to be made once in the stable version
4. **Easier Migration**: When experimental features stabilize, moving them to `v1` is straightforward
5. **Better Code Review**: Reviewers can immediately see what's experimental vs. inherited

## Scope of Work

### Phase 1: Establish Import Infrastructure

**Goal**: Set up the foundation for importing from `v1` without breaking existing functionality.

#### Tasks:
- [ ] Create import mapping strategy for state, routers, and base components
- [ ] Update `experimental/__init__.py` to re-export `v1` classes
- [ ] Ensure test infrastructure can handle the new import structure
- [ ] Document the inheritance pattern for future contributors

**Acceptance Criteria**:
- All `experimental` modules can import from `v1` without circular dependencies
- Existing tests continue to pass
- Documentation updated in `docs/flow_registry/contribution_guidelines.md`

### Phase 2: Refactor Core Infrastructure

**Goal**: Replace duplicated infrastructure code with imports from `v1`.

#### Tasks:
- [ ] Replace `experimental/state/base.py` with imports from `v1.state`
- [ ] Replace `experimental/components/base.py` with imports from `v1.components.base`
- [ ] Replace `experimental/routers/` with imports from `v1.routers`
- [ ] Replace `experimental/ui_log/` with imports from `v1.ui_log`
- [ ] Replace `experimental/flows/base.py` and `flow_config.py` with imports from `v1.flows`
- [ ] Update all internal imports in experimental components to use new structure

**Acceptance Criteria**:
- No duplicated infrastructure code remains
- All experimental flows execute correctly
- Test suite passes with 100% of previous coverage
- No performance regression

### Phase 3: Refactor Shared Components

**Goal**: Convert duplicated components to inherit from `v1` equivalents.

#### Tasks:
- [ ] Refactor `experimental/components/registry.py` to import from `v1`
- [ ] Refactor `experimental/components/one_off/` to inherit from `v1.components.one_off`
- [ ] Refactor `experimental/components/deterministic_step/` to inherit from `v1.components.deterministic_step`
- [ ] Update component tests to verify inheritance works correctly

**Acceptance Criteria**:
- Components inherit from `v1` and only override what's necessary
- All component tests pass
- Component behavior remains unchanged

### Phase 4: Refactor Agent Component with Overrides

**Goal**: Convert `AgentComponent` to inherit from `v1` while preserving experimental differences.

#### Tasks:
- [ ] Create `experimental/components/agent/component.py` that inherits from `v1.components.agent.AgentComponent`
- [ ] Override only `supported_environments` class variable
- [ ] Verify all agent-related tests pass
- [ ] Remove duplicated node classes if they're identical to `v1`

**Acceptance Criteria**:
- `AgentComponent` inherits from `v1` with minimal overrides
- `supported_environments = ("platform",)` is the only difference
- All agent tests pass
- Node classes are shared unless there's a genuine difference

### Phase 5: Preserve Experimental-Only Features

**Goal**: Ensure genuinely experimental components remain in `experimental` only.

#### Tasks:
- [ ] Keep `experimental/components/human_input/` as experimental-only code
- [ ] Document which components are experimental-only vs. inherited
- [ ] Update contribution guidelines to clarify when to add to experimental vs. v1

**Acceptance Criteria**:
- `HumanInputComponent` remains in experimental with clear documentation
- Contribution guidelines explain the inheritance model
- Clear distinction between experimental features and inherited features

### Phase 6: Update Tests and Documentation

**Goal**: Ensure all tests and documentation reflect the new architecture.

#### Tasks:
- [ ] Update test imports to use new structure
- [ ] Remove duplicate test files where tests are identical
- [ ] Update `docs/flow_registry/experimental.md` to explain inheritance model
- [ ] Update `docs/flow_registry/contribution_guidelines.md` with new patterns
- [ ] Add examples of how to override `v1` components in experimental

**Acceptance Criteria**:
- All tests pass with new import structure
- Documentation clearly explains inheritance model
- Examples demonstrate how to extend `v1` components
- No duplicate test code remains

### Phase 7: Cleanup and Validation

**Goal**: Remove all duplicated code and validate the refactoring.

#### Tasks:
- [ ] Delete all duplicated files from `experimental/`
- [ ] Run full test suite to ensure no regressions
- [ ] Verify all experimental flows still work correctly
- [ ] Update CI/CD if needed to handle new structure
- [ ] Perform code review of final state

**Acceptance Criteria**:
- No duplicated code between `v1` and `experimental`
- All tests pass
- All flows execute correctly
- CI/CD pipeline succeeds
- Code review approved

## Technical Considerations

### Import Strategy

The refactoring should follow this pattern:

```python
# For identical code - direct import
from duo_workflow_service.agent_platform.v1.components.base import BaseComponent

# For code with minor differences - inheritance
from duo_workflow_service.agent_platform.v1.components.agent import AgentComponent as V1AgentComponent

class AgentComponent(V1AgentComponent):
    # Override only what's different
    supported_environments = ("platform",)
```

### Testing Strategy

1. **Preserve existing tests**: Don't delete tests, update imports
2. **Add inheritance tests**: Verify experimental components properly inherit from v1
3. **Integration tests**: Ensure flows work end-to-end with new structure
4. **Regression tests**: Validate no behavior changes

### Migration Path

This refactoring should be done incrementally:

1. Start with infrastructure (state, routers, base classes)
2. Move to shared components (one_off, deterministic_step)
3. Handle components with differences (agent)
4. Preserve experimental-only features (human_input)
5. Clean up and validate

### Rollback Plan

If issues arise:
1. Each phase should be a separate MR that can be reverted
2. Maintain feature flags if needed for gradual rollout
3. Keep comprehensive test coverage to catch regressions early

## Success Metrics

- **Code Reduction**: Eliminate ~90% of duplicated code in experimental
- **Maintainability**: Bug fixes in v1 automatically apply to experimental
- **Clarity**: Clear distinction between stable and experimental features
- **Test Coverage**: Maintain or improve current test coverage
- **Performance**: No performance degradation in flow execution

## Dependencies

- Understanding of Python inheritance and import system
- Familiarity with Flow Registry architecture
- Access to comprehensive test suite
- Coordination with ongoing experimental feature development

## Risks and Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Breaking experimental flows | High | Comprehensive testing at each phase |
| Circular import dependencies | Medium | Careful import structure planning |
| Test failures | Medium | Incremental changes with validation |
| Merge conflicts with ongoing work | Medium | Coordinate with team, use feature flags |
| Performance regression | Low | Benchmark before/after, monitor metrics |

## Timeline Estimate

- **Phase 1**: 2-3 days
- **Phase 2**: 3-5 days
- **Phase 3**: 3-4 days
- **Phase 4**: 2-3 days
- **Phase 5**: 1-2 days
- **Phase 6**: 2-3 days
- **Phase 7**: 1-2 days

**Total**: ~14-22 days (2-4 weeks depending on complexity and testing requirements)

## Related Documentation

- [Flow Registry Framework Documentation](docs/flow_registry/index.md)
- [Flow Registry v1 Documentation](docs/flow_registry/v1.md)
- [Flow Registry Experimental Documentation](docs/flow_registry/experimental.md)
- [Contribution Guidelines](docs/flow_registry/contribution_guidelines.md)

## Definition of Done

- [ ] All duplicated code removed from `experimental/`
- [ ] `experimental` imports from `v1` for all shared functionality
- [ ] Only genuinely experimental features remain in `experimental/`
- [ ] All tests pass with no regressions
- [ ] Documentation updated to reflect new architecture
- [ ] Code review completed and approved
- [ ] CI/CD pipeline succeeds
- [ ] Experimental flows execute correctly in all environments
