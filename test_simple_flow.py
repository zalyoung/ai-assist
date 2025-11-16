#!/usr/bin/env python3
"""
Simple test script to run the experimental flow.
"""
import asyncio
from duo_workflow_service.agent_platform.experimental.flows.flow_config import FlowConfig
from duo_workflow_service.agent_platform.experimental.flows import Flow

async def test_simple_flow():
    # Load the flow config
    config = FlowConfig.from_yaml_config("simple_test")

    print(f"Loaded flow config:")
    print(f"  Version: {config.version}")
    print(f"  Environment: {config.environment}")
    print(f"  Components: {[c['name'] for c in config.components]}")
    print(f"  Entry point: {config.flow.entry_point}")

    # Create the flow instance
    # Note: This is just testing config loading, not full execution
    # Full execution requires workflow_id, workflow_metadata, etc.

    return config

if __name__ == "__main__":
    config = asyncio.run(test_simple_flow())
    print("\n✅ Flow config loaded successfully!")
    print(f"\nTo use this flow, call it with workflow_definition='experimental/simple_test'")
