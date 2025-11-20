# GraphQL Queries

This directory contains GraphQL query and mutation files used by the work items tools.

## Structure

Each GraphQL operation is stored in a separate `.graphql` file:

- `get_group_work_item.graphql` - Query to fetch a single work item from a group
- `get_project_work_item.graphql` - Query to fetch a single work item from a project
- `list_group_work_items.graphql` - Query to list work items in a group
- `list_project_work_items.graphql` - Query to list work items in a project
- `get_group_work_item_notes.graphql` - Query to fetch notes/comments for a group work item
- `get_project_work_item_notes.graphql` - Query to fetch notes/comments for a project work item
- `create_work_item.graphql` - Mutation to create a new work item
- `get_work_item_type_by_name.graphql` - Query to get work item type information
- `create_note.graphql` - Mutation to create a note/comment on a work item
- `update_work_item.graphql` - Mutation to update an existing work item

## Usage

The queries are automatically loaded by the `__init__.py` module and exported as Python constants:

```python
from duo_workflow_service.tools.work_items.queries.graphql_queries import (
    GET_GROUP_WORK_ITEM_QUERY,
    CREATE_WORK_ITEM_MUTATION,
    # ... etc
)
```

## Linting

GraphQL files in this directory are automatically validated by a custom pylint checker (`lints/graphql_syntax_checker.py`) that checks for:

- Balanced brackets, braces, and parentheses
- Valid GraphQL operation definitions (query, mutation, subscription, fragment)
- Proper string literal syntax
- Valid operation names

The linter runs as part of the standard `make lint-code` command.

## Adding New Queries

When adding a new GraphQL query or mutation:

1. Create a new `.graphql` file in this directory with a descriptive name
2. Add the query/mutation content following GraphQL syntax
3. Update `__init__.py` to load and export the new query:
   ```python
   NEW_QUERY = load_graphql_query("new_query.graphql")
   ```
4. Add the constant name to the `__all__` list in `__init__.py`
5. Run `make lint-code` to verify the syntax is correct
