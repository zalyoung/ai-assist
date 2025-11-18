import re
from pathlib import Path

from astroid import nodes
from pylint.checkers import BaseChecker
from pylint.lint import PyLinter


class GraphQLSyntaxChecker(BaseChecker):
    name = "graphql-syntax-checker"
    msgs = {
        "W5004": (
            "GraphQL syntax error: %s",
            "graphql-syntax-error",
            "GraphQL file contains syntax errors such as mismatched brackets or braces.",
        )
    }

    def visit_module(self, node: nodes.Module) -> None:
        """Check GraphQL files when visiting Python modules that might load them."""
        graphql_dir = Path(
            "duo_workflow_service/tools/work_items/queries/graphql_queries"
        )
        if not graphql_dir.exists():
            return

        for graphql_file in graphql_dir.glob("*.graphql"):
            self._check_graphql_file(graphql_file, node)

    def _check_graphql_file(self, file_path: Path, node: nodes.Module) -> None:
        """Check a GraphQL file for syntax errors."""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()

            errors = self._validate_graphql_syntax(content)
            for error in errors:
                self.add_message(
                    "graphql-syntax-error",
                    args=(f"{file_path.name}: {error}",),
                    node=node,
                )
        except Exception as e:
            self.add_message(
                "graphql-syntax-error",
                args=(f"{file_path.name}: Failed to read file - {str(e)}",),
                node=node,
            )

    def _validate_graphql_syntax(self, content: str) -> list[str]:
        """Validate GraphQL syntax by checking for common errors."""
        errors = []

        # Check for balanced brackets and braces
        bracket_errors = self._check_balanced_delimiters(content)
        errors.extend(bracket_errors)

        # Check for basic GraphQL structure
        structure_errors = self._check_graphql_structure(content)
        errors.extend(structure_errors)

        return errors

    def _check_balanced_delimiters(self, content: str) -> list[str]:
        """Check if brackets, braces, and parentheses are balanced."""
        errors = []
        stack: list[tuple[str, int]] = []
        pairs = {"(": ")", "{": "}", "[": "]"}

        # Remove comments and strings to avoid false positives
        cleaned_content = re.sub(r"#.*", "", content)  # Remove comments
        cleaned_content = re.sub(
            r'"[^"]*"', '""', cleaned_content
        )  # Remove string contents

        for i, char in enumerate(cleaned_content):
            if char in pairs:
                stack.append((char, i))
            elif char in pairs.values():
                if not stack:
                    errors.append(
                        f"Unmatched closing delimiter '{char}' at position {i}"
                    )
                else:
                    opening, _ = stack.pop()
                    if pairs[opening] != char:
                        errors.append(
                            f"Mismatched delimiters: expected '{pairs[opening]}' but found '{char}' at position {i}"
                        )

        if stack:
            for opening, pos in stack:
                errors.append(f"Unclosed delimiter '{opening}' at position {pos}")

        return errors

    def _check_graphql_structure(self, content: str) -> list[str]:
        """Check for basic GraphQL structure requirements."""
        errors = []

        # Remove comments for structure checking
        cleaned_content = re.sub(r"#.*", "", content)

        # Check if file has query or mutation definition
        if not re.search(
            r"\b(query|mutation|subscription|fragment)\s+\w+", cleaned_content
        ):
            errors.append(
                "No valid GraphQL operation (query, mutation, subscription, or fragment) found"
            )

        # Check for common syntax issues
        # Unclosed strings
        if cleaned_content.count('"') % 2 != 0:
            errors.append("Unclosed string literal detected")

        # Check for invalid characters in operation names
        invalid_names = re.findall(
            r"\b(query|mutation|subscription)\s+([^\s({]+)", cleaned_content
        )
        for op_type, name in invalid_names:
            if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", name):
                errors.append(
                    f"Invalid {op_type} name '{name}' - must start with letter or underscore"
                )

        return errors


def register(linter: "PyLinter") -> None:
    linter.register_checker(GraphQLSyntaxChecker(linter))
