#!/usr/bin/env python3
"""Script to sync foundational agents from GitLab AI Catalog.

Usage:
    python fetch_foundational_agents.py <gitlab_url> <gitlab_token> <foundational_agent_ids> [--output-path <path>]

Arguments:
    gitlab_url: GitLab GraphQL API URL (e.g., http://gdk.test:3000/api/graphql)
    gitlab_token: GitLab API token for authentication
    foundational_agent_ids: Comma-separated list of foundational agent IDs (e.g., "348,349,350")
    --output-path: Optional directory path to save YAML files. If not provided, prints to stdout.
"""

import argparse
import os
import sys
from typing import Any, Dict, List, Optional

import yaml
from requests import request

from ai_gateway.prompts import ModelConfig
from ai_gateway.prompts.config import ChatAnthropicParams, ModelClassProvider
from ai_gateway.prompts.config.base import InMemoryPromptConfig
from duo_workflow_service.agent_platform.v1.flows.flow_config import (
    FlowConfig,
    FlowConfigMetadata,
)

OPERATION_NAME = "aiCatalogAgent"
FETCH_AGENT_QUERY = """
query aiCatalogAgent($id: AiCatalogItemID!) {
    aiCatalogItem(id: $id) {
        createdAt
        itemType
        description
        name
        latestVersion {
            ...BaseAiCatalogAgentVersion
        }
    }
}

fragment BaseAiCatalogAgentVersion on AiCatalogAgentVersion {
    versionName
    systemPrompt
    userPrompt
    tools {
        nodes {
            name
        }
    }
}
"""


def graphql_request(
    url: str, token: str, query: str, variables: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Make a GraphQL request to the GitLab API."""
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    data = {
        "query": query,
        "variables": variables,
        "operationName": OPERATION_NAME,
    }

    response = request("POST", url, headers=headers, json=data, timeout=30)
    response.raise_for_status()
    return response.json()


def create_workflow_definition(agent_data: Dict[str, Any]) -> Dict[str, Any]:
    """Create a workflow definition from agent data using FlowConfig."""
    agent_name: str = agent_data["name"]
    agent_id: str = agent_name.lower().replace(" ", "_")
    prompt_id: str = f"{agent_id}_prompt"
    system_prompt: str = agent_data["latestVersion"]["systemPrompt"]
    toolset: List[str] = [
        t["name"] for t in agent_data["latestVersion"]["tools"]["nodes"]
    ]

    # Create the prompt configuration using InMemoryPromptConfig
    prompt_config = InMemoryPromptConfig(
        name=agent_name,
        prompt_id=prompt_id,
        model=ModelConfig(
            params=ChatAnthropicParams(
                model_class_provider=ModelClassProvider.ANTHROPIC,
                max_tokens=2000,
                max_retries=3,
            )
        ),
        prompt_template={
            "system": system_prompt,
            "user": "{{goal}}",
            "placeholder": "history",
        },
    )

    # Create the flow metadata
    flow_metadata = FlowConfigMetadata(entry_point=agent_id)

    # Create the FlowConfig instance
    flow_config = FlowConfig(
        version="v1",
        environment="chat-partial",
        components=[
            {
                "name": agent_id,
                "type": "AgentComponent",
                "prompt_id": prompt_id,
                "inputs": [
                    {"from": "context:goal", "as": "goal"},
                    {"from": "context:project_id", "as": "project_id"},
                ],
                "toolset": toolset,
                "ui_log_events": [],
            }
        ],
        prompts=[prompt_config],
        routers=[],
        flow=flow_metadata,
        name=agent_name,
        description=agent_data.get("description"),
    )

    # Convert to dict and add metadata for backward compatibility
    workflow_def: Dict[str, Any] = flow_config.model_dump(
        exclude_none=True, mode="json"
    )
    workflow_def["_metadata"] = {"agent_id": agent_id}

    return workflow_def


def fetch_foundational_agent(
    gitlab_url: str, gitlab_token: str, agent_id: int
) -> Dict[str, Any]:
    """Sync a single foundational agent and return its workflow definition."""
    variables: Dict[str, str] = {"id": f"gid://gitlab/Ai::Catalog::Item/{agent_id}"}

    response: Dict[str, Any] = graphql_request(
        f"{gitlab_url.rstrip('/')}/api/graphql",
        gitlab_token,
        FETCH_AGENT_QUERY,
        variables,
    )

    if "errors" in response:
        raise RuntimeError(response["errors"])

    agent_data: Dict[str, Any] = response["data"]["aiCatalogItem"]
    return create_workflow_definition(agent_data)


def save_workflow_to_file(workflow_def: Dict[str, Any], output_path: str) -> str:
    """Save a workflow definition to a YAML file."""
    # Remove metadata before saving
    metadata: Dict[str, Any] = workflow_def.pop("_metadata", {})
    agent_id: str = metadata["agent_id"]

    filename: str = f"{agent_id}.yml"
    filepath: str = os.path.join(output_path, filename)

    with open(filepath, "w") as f:
        yaml.dump(workflow_def, f, default_flow_style=False, sort_keys=False)
    return filepath


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Sync foundational agents from GitLab AI Catalog",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    parser.add_argument("gitlab_url", help="GitLab GraphQL API URL")
    parser.add_argument("gitlab_token", help="GitLab API token")
    parser.add_argument(
        "foundational_agent_ids", help="Comma-separated list of agent IDs"
    )
    parser.add_argument(
        "--output-path",
        help="Directory path to save YAML files. If not provided, prints to stdout.",
    )

    return parser.parse_args()


def fetch_agents() -> None:
    """Main function to parse arguments and sync foundational agents."""
    args: argparse.Namespace = parse_arguments()

    # Parse agent IDs
    try:
        agent_ids: List[int] = [
            int(id.strip()) for id in args.foundational_agent_ids.split(",")
        ]
    except ValueError:
        print(
            "Error: foundational_agent_ids must be comma-separated integers",
            file=sys.stderr,
        )
        sys.exit(1)

    # Validate output path if provided
    if args.output_path:
        if not os.path.exists(args.output_path):
            raise ValueError(
                f"Output path does not exist: {args.output_path}",
            )

    workflow_definitions: List[Dict[str, Any]] = [
        fetch_foundational_agent(args.gitlab_url, args.gitlab_token, agent_id)
        for agent_id in agent_ids
    ]

    if args.output_path:
        # Save to file
        saved_files: List[str] = [
            save_workflow_to_file(workflow_def, args.output_path)
            for workflow_def in workflow_definitions
        ]

        print(
            f"Successfully saved {len(saved_files)} workflow definition(s)",
            file=sys.stderr,
        )
    else:
        for workflow_def in workflow_definitions:
            print("-----")
            print(yaml.dump(workflow_def, default_flow_style=False, sort_keys=False))
