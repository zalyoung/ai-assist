from pathlib import Path

import yaml

from eval.routing.schema import ToolRoutingEval


def test_yaml_configs_are_valid():
    """Test that all YAML files in config/routing can be loaded into ToolRoutingEval schema."""
    # Get the directory containing gitlab_blob_search.yml
    config_dir = Path("config/routing")

    # Find all .yml and .yaml files in the directory
    yaml_files = list(config_dir.glob("*.yml")) + list(config_dir.glob("*.yaml"))

    # Ensure we have at least one YAML file to test
    assert len(yaml_files) > 0, f"No YAML files found in {config_dir}"

    for yaml_file in yaml_files:
        with open(yaml_file, "r", encoding="utf-8") as f:
            yaml_content = yaml.safe_load(f)

        tool_routing_eval = ToolRoutingEval(**yaml_content)

        assert tool_routing_eval.tool_name is not None
        assert len(tool_routing_eval.configs) > 0
