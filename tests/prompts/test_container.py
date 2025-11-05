import sys
from pathlib import Path
from typing import cast

import pytest
from dependency_injector import containers, providers
from dependency_injector.providers import Factory
from pydantic import AnyUrl

from ai_gateway.config import ConfigModelLimits
from ai_gateway.model_metadata import create_model_metadata
from ai_gateway.model_selection.model_selection_config import ModelSelectionConfig, LLMDefinition
from ai_gateway.prompts import Prompt
from ai_gateway.prompts.config import ChatOpenAIParams, ModelClassProvider
from ai_gateway.prompts.registry import (
    LEGACY_MODEL_MAPPING,
    LocalPromptRegistry,
    feature_setting_for_prompt_id,
)


@pytest.fixture(scope="module")
def model_config():
    config = ModelSelectionConfig()
    return {
        "llm_definitions": config.get_llm_definitions(),
        "unit_primitive_config_map": config.get_unit_primitive_config_map(),
    }

@pytest.fixture(autouse=True, scope="module")
def patch_env():
    mp = pytest.MonkeyPatch()
    mp.setenv("OPENAI_API_KEY", "test-key")
    yield
    mp.undo()


@pytest.fixture(name="config_values")
def config_values_fixture(assets_dir):
    return {
        "custom_models": {"enabled": True, "disable_streaming": True},
        "self_signed_jwt": {
            "signing_key": open(assets_dir / "keys" / "signing_key.pem").read()
        },
        "amazon_q": {
            "region": "us-west-2",
        },
        "model_engine_limits": {
            "anthropic-chat": {
                "claude-3-7-sonnet-20250219": {
                    "input_tokens": 5,
                    "output_tokens": 10,
                    "concurrency": 15,
                }
            }
        },
    }


def check_family_directories(path: Path, prompt_id: str, model_config: dict) -> None:
    family_dirs = {f.parent.name for f in path.glob("*/*.yml")}
    
    feature_setting = feature_setting_for_prompt_id(prompt_id)
    
    _validate_selectable_models(
        feature_setting,
        model_config["llm_definitions"],
        model_config["unit_primitive_config_map"],
        family_dirs,
        path.name
    )


def _validate_selectable_models(
    feature_setting: str,
    llm_definitions: dict[str, LLMDefinition],
    unit_primitive_config_map: dict,
    family_dirs: set[str],
    path_name: str
) -> None:
    """Validate selectable models for a specific feature setting."""
    
    # Legacy family identifiers that don't require prompt directories
    IGNORED_FAMILIES = {"claude_3"}
    
    if feature_setting not in unit_primitive_config_map:
        return
    
    unit_primitive_config = unit_primitive_config_map[feature_setting]
    
    for selectable_model_id in unit_primitive_config.selectable_models:
        assert selectable_model_id in llm_definitions, (
            f"Selectable model '{selectable_model_id}' for feature '{feature_setting}' "
            f"is not defined in models.yml"
        )
        
        llm_def = llm_definitions[selectable_model_id]
        family_list = llm_def.family if llm_def.family else []
        
        # Skip validation if model has no family defined
        if not family_list:
            continue
        
        # Claude_3 model was introduced to ignore anthropic as base provider
        # TODO: remove the following base prompts to prevent adding this to ignore list
        relevant_families = [f for f in family_list if f not in IGNORED_FAMILIES]
        if not relevant_families:
            continue
        
        missing_families = [f for f in relevant_families if f not in family_dirs]
        assert not missing_families, (
            f"Selectable model '{selectable_model_id}' ({llm_def.name}) "
            f"for feature '{feature_setting}' is missing prompt directories for families: {missing_families}.\n"
            f"Expected all families {relevant_families} to have directories in '{path_name}'.\n"
            f"Available directories: {sorted(family_dirs)}"
        )


def test_container(mock_ai_gateway_container: containers.DeclarativeContainer, model_config):
    prompts = cast(providers.Container, mock_ai_gateway_container.pkg_prompts)
    registry = cast(LocalPromptRegistry, prompts.prompt_registry())

    assert registry.model_limits == ConfigModelLimits(
        {
            "anthropic-chat": {
                "claude-3-7-sonnet-20250219": {
                    "input_tokens": 5,
                    "output_tokens": 10,
                    "concurrency": 15,
                }
            }
        }
    )
    unit_primitive_config_map = model_config["unit_primitive_config_map"]
    prompts_dir = Path(
        sys.modules[LocalPromptRegistry.__module__].__file__ or ""
    ).parent
    prompts_definitions_dir = prompts_dir / "definitions"

    validated_prompt_ids = set()

    # Iterate over every file in the prompts definitions directory. Make sure
    # they're loaded into the registry and that the resulting Prompts are valid.
    for path in prompts_definitions_dir.glob("**"):
        versions = [version.stem for version in path.glob("*.yml")]

        if not versions:
            continue

        prompt_id_with_model_name = path.relative_to(prompts_definitions_dir)
        prompt_id = str(prompt_id_with_model_name.parent)
        model_name = prompt_id_with_model_name.name

        if prompt_id not in validated_prompt_ids:
            prompt_path = prompts_definitions_dir / prompt_id
            check_family_directories(prompt_path, prompt_id, model_config)
            validated_prompt_ids.add(prompt_id)

        # Check every existing version
        for version in versions:
            if model_name == "base":
                # Test that the legacy prompts where the version was tied to the model work with no model metadata
                if LEGACY_MODEL_MAPPING.get(prompt_id, {}).get(version, None):
                    model_metadata = None
                else:
                    # To be able to test `base` prompt versions that aren't tied to a specific model, we select an
                    # arbitrary model identifier that we know will fetch the `base` prompt
                    model_metadata = create_model_metadata(
                        {"provider": "gitlab", "identifier": "claude_sonnet_4_20250514"}
                    )
            else:
                model_metadata = create_model_metadata(
                    {
                        "name": str(model_name),
                        "endpoint": AnyUrl("http://localhost:4000"),
                        "provider": "gitlab",
                    }
                )
            prompt = registry.get(
                prompt_id,
                version,
                model_metadata=model_metadata,
            )
            assert isinstance(prompt, Prompt)
            assert prompt.model.disable_streaming

        # Check that at least one version is available and loads for each selectable model
        selectable_model_metadata = [
            create_model_metadata({"provider": "gitlab", "identifier": model})
            for model in unit_primitive_config_map[
                feature_setting_for_prompt_id(prompt_id)
            ].selectable_models
        ]
        for model in selectable_model_metadata:
            prompt = registry.get(
                prompt_id,
                "*",  # Grab the latest version
                model_metadata=model,
            )
            assert isinstance(prompt, Prompt)


def test_container_openai_model_factory_exists(
    mock_ai_gateway_container: containers.DeclarativeContainer,
):
    from langchain_openai import ChatOpenAI  # pylint: disable=import-outside-toplevel

    prompts = cast(providers.Container, mock_ai_gateway_container.pkg_prompts)
    registry = cast(LocalPromptRegistry, prompts.prompt_registry())

    # Test that the OpenAI provider is registered in the model_factory_mapping
    assert ModelClassProvider.OPENAI in registry.model_factories

    factory = registry.model_factories[ModelClassProvider.OPENAI]
    assert isinstance(factory, Factory)

    params = ChatOpenAIParams(
        temperature=1,
        max_tokens=1_028,
        max_retries=1,
        model_class_provider=ModelClassProvider.OPENAI,
    )
    model: ChatOpenAI = factory(
        model="gpt-4",
        **params.model_dump(exclude_none=True, exclude={"model_class_provider"}),
    )

    assert model.model_name == "gpt-4"
    assert model.temperature == 1.0
    assert model.max_tokens == 1_028
    assert model.max_retries == 1
    assert model.output_version == "responses/v1"