from langchain_core.utils.function_calling import convert_to_openai_tool

from duo_workflow_service.tools.duo_base_tool import DuoBaseTool


def get_all_subclasses(cls):
    all_subclasses = set()

    for subclass in cls.__subclasses__():
        all_subclasses.add(subclass)
        all_subclasses.update(get_all_subclasses(subclass))

    return all_subclasses


def get_all_ops_tools(cls):
    tool_sepcs = []

    for subclass in get_all_subclasses(cls):
        # Check if the subclass has _execute method
        if hasattr(subclass, "_execute"):
            method = getattr(subclass, "_execute")

            # Check if it's not abstract
            if not getattr(method, "__isabstractmethod__", False):
                tool_sepcs.append(convert_to_openai_tool(subclass()))

    return tool_sepcs


tools = get_all_ops_tools(DuoBaseTool)

print(f"all tools: {[tool["function"]["name"] for tool in tools]}")
