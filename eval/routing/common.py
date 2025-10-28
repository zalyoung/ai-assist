from pathlib import Path
from typing import Any, Dict, List

import yaml
from joblib import Memory
from langchain_anthropic.chat_models import ChatAnthropic
from langchain_core.utils.function_calling import convert_to_openai_tool
from langsmith import Client
from structlog import get_logger

from duo_workflow_service.tools.duo_base_tool import DuoBaseTool
from eval.routing.schema import ToolRoutingEval

CHAT = ChatAnthropic(
    model_name="claude-sonnet-4-20250514",
    temperature=0,
    betas=["extended-cache-ttl-2025-04-11"],
    timeout=30,
    stop=None,
)

ls_client = Client()

# Create cache directory
memory = Memory(location="/tmp/cef/cache", verbose=0)

logger = get_logger("eval.routing.common")


def get_all_subclasses(cls):
    all_subclasses = set()

    for subclass in cls.__subclasses__():
        all_subclasses.add(subclass)
        all_subclasses.update(get_all_subclasses(subclass))

    return all_subclasses


def get_all_ops_tools() -> List[Dict[str, Any]]:
    tool_sepcs = []

    for subclass in get_all_subclasses(DuoBaseTool):
        # Check if the subclass has _execute method
        if hasattr(subclass, "_execute"):
            method = getattr(subclass, "_execute")

            # Check if it's not abstract
            if not getattr(method, "__isabstractmethod__", False):
                tool_sepcs.append(convert_to_openai_tool(subclass()))

    return sorted(tool_sepcs, key=lambda x: x["function"]["name"])


def load_routing_configs(base_dir: str = "config/routing") -> List[ToolRoutingEval]:
    config_path = Path(base_dir)
    configs = []
    yaml_files = list(config_path.glob("*.yaml")) + list(config_path.glob("*.yml"))

    for yaml_file in yaml_files:
        try:
            with open(yaml_file, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
                configs.append(ToolRoutingEval(**data))
                logger.debug(f"Successfully loaded: {yaml_file.name}")
        except Exception:
            logger.error(f"Failed to load file: {yaml_file.name}!")
            raise
    return sorted(configs, key=lambda x: x.tool_name)
