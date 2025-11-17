import json

import pytest
from fastapi import Response

from ai_gateway.api.v1.proxy.request import track_billing_event


@pytest.mark.asyncio
async def test_track_billing_event(mock_request, billing_event_client):
    @track_billing_event
    async def dummy_func(*_args, **_kwargs):
        return Response(content=b'{"message": "success"}', status_code=200)

    await dummy_func(mock_request, billing_event_client=billing_event_client)

    billing_event_client.track_billing_event.assert_called_once_with(
        mock_request.user,
        event_type="ai_gateway_proxy_use",
        category="ai_gateway.api.v1.proxy.request",
        unit_of_measure="request",
        quantity=1,
        metadata=None,
    )


@pytest.mark.asyncio
async def test_track_billing_event_with_token_usage(mock_request, billing_event_client):
    @track_billing_event
    async def dummy_func(*_args, **_kwargs):
        response_body = {
            "model": "claude-3-5-sonnet-20241022",
            "usage": {
                "input_tokens": 100,
                "output_tokens": 50,
                "cache_creation_input_tokens": 0,
                "cache_read_input_tokens": 0,
            },
        }
        return Response(content=json.dumps(response_body).encode(), status_code=200)

    await dummy_func(mock_request, billing_event_client=billing_event_client)

    expected_metadata = {
        "llm_operations": [
            {
                "model_id": "claude-3-5-sonnet-20241022",
                "prompt_tokens": 100,
                "completion_tokens": 50,
                "total_tokens": 150,
            }
        ]
    }

    billing_event_client.track_billing_event.assert_called_once_with(
        mock_request.user,
        event_type="ai_gateway_proxy_use",
        category="ai_gateway.api.v1.proxy.request",
        unit_of_measure="request",
        quantity=1,
        metadata=expected_metadata,
    )


@pytest.mark.asyncio
async def test_track_billing_event_with_cache_tokens(
    mock_request, billing_event_client
):
    @track_billing_event
    async def dummy_func(*_args, **_kwargs):
        response_body = {
            "model": "claude-3-5-sonnet-20241022",
            "usage": {
                "input_tokens": 100,
                "output_tokens": 50,
                "cache_creation_input_tokens": 20,
                "cache_read_input_tokens": 30,
            },
        }
        return Response(content=json.dumps(response_body).encode(), status_code=200)

    await dummy_func(mock_request, billing_event_client=billing_event_client)

    expected_metadata = {
        "llm_operations": [
            {
                "model_id": "claude-3-5-sonnet-20241022",
                "prompt_tokens": 100,
                "completion_tokens": 50,
                "total_tokens": 150,
                "cache_creation_input_tokens": 20,
                "cache_read_input_tokens": 30,
            }
        ]
    }

    billing_event_client.track_billing_event.assert_called_once_with(
        mock_request.user,
        event_type="ai_gateway_proxy_use",
        category="ai_gateway.api.v1.proxy.request",
        unit_of_measure="request",
        quantity=1,
        metadata=expected_metadata,
    )


@pytest.mark.asyncio
async def test_track_billing_event_with_exception(mock_request, billing_event_client):
    @track_billing_event
    async def dummy_func(*_args, **_kwargs):
        raise ValueError

    with pytest.raises(ValueError):
        await dummy_func(mock_request, billing_event_client=billing_event_client)

    billing_event_client.track_billing_event.assert_not_called()


@pytest.mark.asyncio
async def test_track_billing_event_with_non_200_status(
    mock_request, billing_event_client
):
    @track_billing_event
    async def dummy_func(*_args, **_kwargs):
        response_body = {
            "model": "claude-3-5-sonnet-20241022",
            "usage": {
                "input_tokens": 100,
                "output_tokens": 50,
            },
        }
        return Response(content=json.dumps(response_body).encode(), status_code=400)

    await dummy_func(mock_request, billing_event_client=billing_event_client)

    # Should not include metadata for non-200 responses
    billing_event_client.track_billing_event.assert_called_once_with(
        mock_request.user,
        event_type="ai_gateway_proxy_use",
        category="ai_gateway.api.v1.proxy.request",
        unit_of_measure="request",
        quantity=1,
        metadata=None,
    )
