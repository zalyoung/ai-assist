from typing import Dict

from langsmith.evaluation import EvaluationResult
from langsmith.schemas import Example, Run
from structlog import get_logger

from eval.routing.common import CHAT

logger = get_logger("eval.routing.validator")


def validate_condition(operator, field_value, condition_value):
    """Validates if field_value satisfies the condition defined by operator and condition_value.

    Args:
        operator: The operator string (e.g., "equals", "greater_than", etc.).
        field_value: The actual value to test.
        condition_value: The value to compare against.

    Returns:
        bool: True if condition is satisfied, False otherwise.
    """

    validators = {
        "in": lambda x, y: x in y,
        "not_in": lambda x, y: x not in y,
        "equals": lambda x, y: x == y,
        "not_equals": lambda x, y: x != y,
        "greater_than": lambda x, y: x > y,
        "less_than": lambda x, y: x < y,
        "greater_than_or_equal": lambda x, y: x >= y,
        "less_than_or_equal": lambda x, y: x <= y,
        "contains": lambda x, y: y in x,
        "not_contains": lambda x, y: y not in x,
    }

    if operator not in validators:
        raise ValueError(f"Unknown operator: {operator}")

    try:
        return validators[operator](field_value, condition_value)
    except (TypeError, AttributeError):
        return False


def execute_routing(inputs: Dict):
    llm = CHAT.bind_tools(inputs["tools"])
    return llm.invoke(inputs["messages"])


def is_correct(run: Run, example: Example) -> EvaluationResult:
    expected_tool_name = (example.outputs or {})["tool"]["name"]
    expected_arg_rules = (example.outputs or {})["tool"]["input_rules"] or []
    tool_calls = (run.outputs or {}).get("tool_calls")

    if not tool_calls:
        logger.debug(f"tool_calls is empty: {tool_calls}")
        return EvaluationResult(key="is_correct", score=0.0)

    for tool_call in tool_calls:
        # Check tool name
        if tool_call["name"] != expected_tool_name:
            logger.debug(
                f"Tool name is not correct: {tool_call["name"]} vs expected: {expected_tool_name}"
            )
            return EvaluationResult(key="is_correct", score=0.0)

        # Check argument rules
        tool_args = tool_call["args"]
        for arg_rule in expected_arg_rules:
            arg_name = arg_rule["arg_name"]

            # Check if argument exists
            if arg_name not in tool_args:
                logger.debug(f"arg: {arg_name} not in tool_args: {tool_args}")
                return EvaluationResult(key="is_correct", score=0.0)

            if type(tool_args[arg_name]) is not type(arg_rule["value"]):
                logger.debug(
                    f"arg value type: {type(tool_args[arg_name])} not the same as expected: {type(arg_rule["value"])}"
                )

            # Validate argument condition
            if not validate_condition(
                operator=arg_rule["operator"],
                field_value=tool_args[arg_name],
                condition_value=arg_rule["value"],
            ):
                logger.debug(
                    f"validation not pass: current value: {tool_args[arg_name]} is not "
                    f"{arg_rule["operator"]} expected: {arg_rule["value"]}"
                    f"current type: {type(tool_args[arg_name])}, expected: {type(arg_rule["value"])}"
                )
                return EvaluationResult(key="is_correct", score=0.0)

    return EvaluationResult(key="is_correct", score=1.0)
