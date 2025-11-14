import time
from pathlib import Path
from unittest.mock import patch

import pytest
from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult

from ai_gateway.models.agentic_mock import AgenticFakeModel, ResponseHandler


class TestAgenticFakeModel:
    @pytest.fixture
    def model(self):
        return AgenticFakeModel()

    @pytest.fixture
    def latency_messages(self):
        return [
            HumanMessage(
                content="<response latency_ms='100'>Delayed response</response>"
            )
        ]

    def test_generate_returns_chatresult_structure(self, model):
        messages = [HumanMessage(content="<response>Test response</response>")]

        result = model._generate(messages)

        assert isinstance(result, ChatResult)
        assert len(result.generations) == 1
        assert isinstance(result.generations[0], ChatGeneration)

        ai_message = result.generations[0].message
        assert isinstance(ai_message, AIMessage)
        assert ai_message.content == "Test response"
        assert isinstance(ai_message.tool_calls, list)

    def test_generate_reuses_response_handler(self, model):
        messages = [
            HumanMessage(
                content="<response>First response</response><response>Second response</response>"
            )
        ]

        # First call creates the handler
        result1 = model._generate(messages)
        handler1 = model._response_handler

        # Second call should reuse the same handler
        result2 = model._generate(messages)
        handler2 = model._response_handler

        assert handler1 is handler2
        assert result1.generations[0].message.content == "First response"
        assert result2.generations[0].message.content == "Second response"

    def _assert_latency_simulation(self, result, start_time, end_time):
        elapsed_ms = (end_time - start_time) * 1000
        assert elapsed_ms >= 90  # Allow some tolerance for timing

        assert result.generations[0].message.content == "Delayed response"

    @pytest.mark.asyncio
    async def test_agenerate_with_latency_simulation(self, model, latency_messages):
        start_time = time.time()
        result = await model._agenerate(latency_messages)
        end_time = time.time()
        self._assert_latency_simulation(result, start_time, end_time)

    def test_generate_with_latency_simulation(self, model, latency_messages):
        start_time = time.time()
        result = model._generate(latency_messages)
        end_time = time.time()
        self._assert_latency_simulation(result, start_time, end_time)

    def test_model_properties(self, model):
        assert model._llm_type == "agentic-fake-provider"
        assert model._identifying_params == {"model": "agentic-fake-model"}

    def test_bind_tools_returns_self(self, model):
        result = model.bind_tools()
        assert result is model

        result = model.bind_tools("tool1", "tool2", param=True)
        assert result is model

    @pytest.mark.asyncio
    async def test_astream_with_streaming_enabled(self, model):
        messages = [
            HumanMessage(
                content="<response stream='true' chunk_delay_ms='10'>Hello world test</response>"
            )
        ]

        chunks = []
        async for chunk in model._astream(messages):
            assert isinstance(chunk, ChatGenerationChunk)
            assert isinstance(chunk.message, AIMessageChunk)
            chunks.append(chunk.message.content)

        # Should have 3 chunks: "Hello", " world", " test"
        assert len(chunks) == 3
        assert chunks[0] == "Hello"
        assert chunks[1] == " world"
        assert chunks[2] == " test"

    @pytest.mark.asyncio
    async def test_astream_with_streaming_and_tool_calls(self, model):
        messages = [
            HumanMessage(
                content='<response stream="true">Analyze this <tool_calls>[{"name": "search"}]</tool_calls></response>'
            )
        ]

        chunks = []
        async for chunk in model._astream(messages):
            chunks.append(chunk)

        # Should have text chunks + final chunk with tool calls
        assert len(chunks) == 3  # "Analyze", " this", and tool call chunk

        # Last chunk should have tool calls
        assert chunks[-1].message.tool_calls
        assert chunks[-1].message.tool_calls[0]["name"] == "search"

    @pytest.mark.asyncio
    async def test_astream_without_streaming(self, model):
        messages = [
            HumanMessage(content="<response>Complete response at once</response>")
        ]

        chunks = []
        async for chunk in model._astream(messages):
            chunks.append(chunk)

        # Should have only 1 chunk with complete response
        assert len(chunks) == 1
        assert chunks[0].message.content == "Complete response at once"

    def test_stream_with_streaming_enabled(self, model):
        messages = [
            HumanMessage(
                content="<response stream='true'>Hello world</response>"
            )
        ]

        chunks = []
        for chunk in model._stream(messages):
            assert isinstance(chunk, ChatGenerationChunk)
            assert isinstance(chunk.message, AIMessageChunk)
            chunks.append(chunk.message.content)

        # Should have 2 chunks: "Hello", " world"
        assert len(chunks) == 2
        assert chunks[0] == "Hello"
        assert chunks[1] == " world"

    @pytest.mark.asyncio
    async def test_astream_with_streaming_tool_calls_in_chunks(self, model):
        messages = [
            HumanMessage(
                content='<response stream="true">Analyzing <tool_calls>[{"name": "search", "args": {"query": "test"}}]</tool_calls></response>'
            )
        ]

        chunks = []
        async for chunk in model._astream(messages):
            chunks.append(chunk)

        # Should have text chunks + tool call chunk
        # With short content, we get: 1 text chunk + 1 tool call chunk
        assert len(chunks) >= 2

        # Verify we have text chunks
        text_chunks = [c for c in chunks if c.message.content]
        assert len(text_chunks) == 1  # "Analyzing"

        # Verify we have tool call chunks
        tool_chunks = [c for c in chunks if hasattr(c.message, 'tool_call_chunks') and c.message.tool_call_chunks]
        assert len(tool_chunks) >= 1  # Should have at least one chunk for the tool call

    def test_stream_with_streaming_tool_calls_in_chunks(self, model):
        messages = [
            HumanMessage(
                content='<response stream="true">Analyzing <tool_calls>[{"name": "search", "args": {"query": "test"}}]</tool_calls></response>'
            )
        ]

        chunks = []
        for chunk in model._stream(messages):
            chunks.append(chunk)

        # Should have text chunks + tool call chunks
        assert len(chunks) > 1  # At least text chunks + tool call chunks

        # Verify we have text chunks
        text_chunks = [c for c in chunks if c.message.content]
        assert len(text_chunks) == 1  # "Analyzing"

        # Verify we have tool call chunks
        tool_chunks = [c for c in chunks if hasattr(c.message, 'tool_call_chunks') and c.message.tool_call_chunks]
        assert len(tool_chunks) > 0  # Should have multiple chunks for the tool call

    def test_model_file_based_response(self, model, tmp_path):
        # Create a temporary file
        response_file = tmp_path / "model_test_response.txt"
        response_file.write_text("Response loaded from file")

        messages = [HumanMessage(content=f'<response file="{response_file}" />')]

        result = model._generate(messages)

        assert isinstance(result, ChatResult)
        assert result.generations[0].message.content == "Response loaded from file"

    @pytest.mark.asyncio
    async def test_model_template_variables(self, model, tmp_path):
        # Template variables only work with file-based responses
        response_file = tmp_path / "template_test.txt"
        response_file.write_text('User {{ userId }} performed {{ action }}')

        messages = [
            HumanMessage(
                content=f"""
                {{% set userId = 42 %}}
                {{% set action = "login" %}}
                <response file="{response_file}" />
                """
            )
        ]

        result = await model._agenerate(messages)

        assert result.generations[0].message.content == "User 42 performed login"


class TestResponseHandler:
    def test_response_handler_simple_response(self):
        messages = [
            HumanMessage(content="Task: <response>Simple response text</response>")
        ]

        handler = ResponseHandler(messages)
        response = handler.get_next_response()

        assert response.content == "Simple response text"
        assert not response.tool_calls
        assert response.latency_ms == 0

    def test_response_handler_with_tool_calls(self):
        messages = [
            HumanMessage(
                content="Task: <response>Response with "
                '<tool_calls>[{"name": "search", "args": {"q": "test"}}]</tool_calls>tool call</response>'
            )
        ]

        handler = ResponseHandler(messages)
        response = handler.get_next_response()

        assert response.content == "Response with tool call"
        assert len(response.tool_calls) == 1
        assert response.tool_calls[0]["name"] == "search"
        assert response.tool_calls[0]["args"] == {"q": "test"}

    def test_response_handler_prevents_infinite_loop(self):
        messages = [
            HumanMessage(
                content="<response>Task with tool call "
                '<tool_calls>[{"name": "search", "args": {}}]</tool_calls></response>'
            )
        ]

        handler = ResponseHandler(messages)

        # First call returns the response with tool call
        response = handler.get_next_response()
        assert "Task with tool call" in response.content
        assert len(response.tool_calls) == 1

        # Second call returns exhausted message with no tool calls (prevents infinite loop)
        response = handler.get_next_response()
        assert "all scripted responses exhausted" in response.content
        assert not response.tool_calls

    def test_response_handler_multiple_latencies(self):
        messages = [
            HumanMessage(
                content="""
                <response latency_ms='100'>Fast response</response>
                <response latency_ms='1000'>Slow response</response>
                <response>No latency response</response>
            """
            )
        ]

        handler = ResponseHandler(messages)

        response1 = handler.get_next_response()
        assert response1.content == "Fast response"
        assert response1.latency_ms == 100

        response2 = handler.get_next_response()
        assert response2.content == "Slow response"
        assert response2.latency_ms == 1000

        response3 = handler.get_next_response()
        assert response3.content == "No latency response"
        assert response3.latency_ms == 0

        assert "all scripted responses exhausted" in handler.get_next_response().content

    @pytest.mark.parametrize(
        "content,expected_error",
        [
            (
                '<response>Response with <tool_calls>{"name": "search"}</tool_calls></response>',
                "Tool calls must be an array",
            ),
            (
                '<response>Response with <tool_calls>[{"args": {"q": "test"}}]</tool_calls></response>',
                "Tool call missing required 'name' field",
            ),
            (
                '<response>Response with <tool_calls>[{"name": "search", invalid}]</tool_calls></response>',
                "Invalid JSON in tool_calls",
            ),
            (
                '<response>Response with <tool_calls>["not_an_object"]</tool_calls></response>',
                "Each tool call must be an object",
            ),
        ],
    )
    def test_response_handler_invalid_tool_calls_raise_error(
        self, content, expected_error
    ):
        messages = [HumanMessage(content=content)]
        with pytest.raises(ValueError, match=expected_error):
            ResponseHandler(messages)

    def test_response_handler_latency_parsing_edge_cases(self):
        messages = [
            HumanMessage(content="<response latency_ms='invalid'>Test</response>")
        ]
        handler = ResponseHandler(messages)
        response = handler.get_next_response()
        assert response.latency_ms == 0

        [HumanMessage(content="Invalid <response tag")],

    @pytest.mark.parametrize(
        "messages",
        [
            [HumanMessage(content="<response>Unclosed tag")],
            [HumanMessage(content="Invalid <response tag")],
        ],
    )
    def test_response_handler_invalid_xml_returns_error_response(self, messages):
        handler = ResponseHandler(messages)
        response = handler.get_next_response()

        assert "invalid xml" in response.content.lower()

    @pytest.mark.parametrize(
        "messages",
        [
            [],
            ["not a HumanMessage"],
            [HumanMessage(content="")],
            [HumanMessage(content="Just regular text without tags")],
            [HumanMessage(content=["not", "a", "string"])],
            [AIMessage(content="<response>AIMessage is not user input</response>")],
        ],
    )
    def test_response_handler_no_response_tags_in_user_input(self, messages):
        handler = ResponseHandler(messages)

        response = handler.get_next_response()
        assert response.content == "mock response (no response tag specified)"
        assert not response.tool_calls

    def test_response_handler_streaming_attributes(self):
        messages = [
            HumanMessage(
                content="""
                <response stream='true' chunk_delay_ms='100'>Streaming response</response>
                <response stream="false">Non-streaming response</response>
                <response>Default response</response>
            """
            )
        ]

        handler = ResponseHandler(messages)

        response1 = handler.get_next_response()
        assert response1.content == "Streaming response"
        assert response1.stream is True
        assert response1.chunk_delay_ms == 100

        response2 = handler.get_next_response()
        assert response2.content == "Non-streaming response"
        assert response2.stream is False
        assert response2.chunk_delay_ms == 0

        response3 = handler.get_next_response()
        assert response3.content == "Default response"
        assert response3.stream is False
        assert response3.chunk_delay_ms == 0

    def test_response_handler_file_based_response(self, tmp_path):
        # Create a temporary file with response content
        response_file = tmp_path / "test_response.txt"
        response_file.write_text("Response from file")

        messages = [
            HumanMessage(
                content=f'<response file="{response_file}" />'
            )
        ]

        handler = ResponseHandler(messages)
        response = handler.get_next_response()

        assert response.content == "Response from file"
        assert not response.tool_calls

    def test_response_handler_file_based_response_with_tool_calls(self, tmp_path):
        # Create a temporary file with response content including tool calls
        response_file = tmp_path / "test_response_with_tools.txt"
        response_file.write_text(
            'I will search for information.\n'
            '<tool_calls>[{"name": "search", "args": {"query": "test"}}]</tool_calls>'
        )

        messages = [
            HumanMessage(
                content=f'<response file="{response_file}" />'
            )
        ]

        handler = ResponseHandler(messages)
        response = handler.get_next_response()

        assert response.content == "I will search for information."
        assert len(response.tool_calls) == 1
        assert response.tool_calls[0]["name"] == "search"
        assert response.tool_calls[0]["args"] == {"query": "test"}

    def test_response_handler_file_caching(self, tmp_path):
        # Create a temporary file
        response_file = tmp_path / "cached_response.txt"
        response_file.write_text("Cached content")

        # Clear the cache before test
        ResponseHandler._file_cache.clear()

        # First handler loads the file
        messages1 = [HumanMessage(content=f'<response file="{response_file}" />')]
        handler1 = ResponseHandler(messages1)
        response1 = handler1.get_next_response()

        # Verify file is in cache
        assert str(response_file) in ResponseHandler._file_cache

        # Modify the file
        response_file.write_text("Modified content")

        # Second handler should use cached content
        messages2 = [HumanMessage(content=f'<response file="{response_file}" />')]
        handler2 = ResponseHandler(messages2)
        response2 = handler2.get_next_response()

        # Should still have original cached content
        assert response1.content == "Cached content"
        assert response2.content == "Cached content"

        # Clear cache for other tests
        ResponseHandler._file_cache.clear()

    def test_response_handler_file_not_found(self):
        messages = [
            HumanMessage(
                content='<response file="nonexistent_file.txt" />'
            )
        ]

        with pytest.raises(FileNotFoundError, match="Response file not found"):
            ResponseHandler(messages)

    def test_response_handler_template_variables(self, tmp_path):
        # Template variables only work with file-based responses
        # Create a file with template variables
        response_file = tmp_path / "template_vars.txt"
        response_file.write_text('Project ID is {{ projectId }} in {{ namespace }}')

        messages = [
            HumanMessage(
                content=f"""
                {{% set projectId = 12345 %}}
                {{% set namespace = "test-namespace" %}}
                <response file="{response_file}" />
                """
            )
        ]

        handler = ResponseHandler(messages)
        response = handler.get_next_response()

        assert response.content == "Project ID is 12345 in test-namespace"

    def test_response_handler_template_variables_in_file(self, tmp_path):
        # Create a file with template variables
        response_file = tmp_path / "template_response.txt"
        response_file.write_text(
            'Searching in project {{ projectId }} with query {{ query }}'
        )

        messages = [
            HumanMessage(
                content=f"""
                {{% set projectId = 99999 %}}
                {{% set query = "test search" %}}
                <response file="{response_file}" />
                """
            )
        ]

        handler = ResponseHandler(messages)
        response = handler.get_next_response()

        assert response.content == 'Searching in project 99999 with query test search'

    def test_response_handler_template_variables_in_tool_calls(self, tmp_path):
        # Create a file with template variables in tool calls
        # Note: Use single braces in JSON, Jinja2 will render the variables
        response_file = tmp_path / "tool_call_template.txt"
        response_file.write_text(
            'Listing repository.\n'
            '<tool_calls>[{"name": "list_repository_tree", "args": {"project_id": {{ projectId }}, "recursive": true}}]</tool_calls>'
        )

        messages = [
            HumanMessage(
                content=f"""
                {{% set projectId = 1000001 %}}
                <response file="{response_file}" />
                """
            )
        ]

        handler = ResponseHandler(messages)
        response = handler.get_next_response()

        assert response.content == "Listing repository."
        assert len(response.tool_calls) == 1
        assert response.tool_calls[0]["name"] == "list_repository_tree"
        assert response.tool_calls[0]["args"]["project_id"] == 1000001
        assert response.tool_calls[0]["args"]["recursive"] is True

    def test_response_handler_file_with_attributes(self, tmp_path):
        # Create a file
        response_file = tmp_path / "response_with_attrs.txt"
        response_file.write_text("Delayed streaming response")

        messages = [
            HumanMessage(
                content=f'<response file="{response_file}" stream="true" chunk_delay_ms="50" latency_ms="100" />'
            )
        ]

        handler = ResponseHandler(messages)
        response = handler.get_next_response()

        assert response.content == "Delayed streaming response"
        assert response.stream is True
        assert response.chunk_delay_ms == 50
        assert response.latency_ms == 100

    def test_response_handler_responses_wrapper_tag(self, tmp_path):
        """Test that multiple responses wrapped in <responses> tags are properly parsed."""
        # Create fixture files
        first_response_file = tmp_path / "first_response.txt"
        first_response_file.write_text(
            'First response with tool call.\n'
            '<tool_calls>[{"name": "search", "args": {"query": "test"}}]</tool_calls>'
        )

        second_response_file = tmp_path / "second_response.txt"
        second_response_file.write_text("Second response without tool call.")

        messages = [
            HumanMessage(
                content=f"""
                <responses>
                <response file="{first_response_file}" />
                <response file="{second_response_file}" />
                </responses>
                """
            )
        ]

        handler = ResponseHandler(messages)

        # First response should have tool call
        response1 = handler.get_next_response()
        assert response1.content == "First response with tool call."
        assert len(response1.tool_calls) == 1
        assert response1.tool_calls[0]["name"] == "search"

        # Second response should have no tool calls
        response2 = handler.get_next_response()
        assert response2.content == "Second response without tool call."
        assert len(response2.tool_calls) == 0

        # Third call should return exhausted message
        response3 = handler.get_next_response()
        assert "all scripted responses exhausted" in response3.content

    def test_response_handler_file_with_xml_special_characters(self, tmp_path):
        """Test that files containing XML special characters (< > &) don't break parsing."""
        # Create a file with content that would break XML parsing
        response_file = tmp_path / "code_with_xml_chars.txt"
        response_file.write_text(
            'Creating a Python function.\n'
            '<tool_calls>[{"name": "create_file", "args": {"code": "if x < 10 and y > 5:\\n    print(\\"x & y are valid\\")"}}]</tool_calls>'
        )

        messages = [
            HumanMessage(
                content=f'<response file="{response_file}" />'
            )
        ]

        handler = ResponseHandler(messages)
        response = handler.get_next_response()

        assert response.content == "Creating a Python function."
        assert len(response.tool_calls) == 1
        assert response.tool_calls[0]["name"] == "create_file"
        assert "x < 10" in response.tool_calls[0]["args"]["code"]
        assert "y > 5" in response.tool_calls[0]["args"]["code"]
        assert 'x & y' in response.tool_calls[0]["args"]["code"]

    def test_response_handler_with_test_fixtures_scenario(self, tmp_path):
        """Test the exact scenario from test_fixtures.txt where only first response appears."""
        # Create the fixture files that mimic the actual test files
        list_repo_file = tmp_path / "list_repo_tree_tool_call.txt"
        list_repo_file.write_text(
            'Let me examine the current project structure to understand the codebase.\n'
            '<tool_calls>\n'
            '[\n'
            '  {"name": "list_repository_tree", "args": {"project_id": {{ projectId }}, "ref": "HEAD", "recursive": true}}\n'
            ']\n'
            '</tool_calls>'
        )

        final_response_file = tmp_path / "final_response.txt"
        final_response_file.write_text("This response has no tool call, so it will be the final response.")

        messages = [
            HumanMessage(
                content=f"""
                {{% set projectId = 1000001 %}}

                This is a test

                <responses>
                <response latency_ms='1000' stream='true' chunk_delay_ms='50' file='{list_repo_file}' />
                <response latency_ms='1000' stream='true' chunk_delay_ms='50' file='{final_response_file}' />
                <response>
                This response won't appear because the previous response did not include tool calls
                </response>
                </responses>
                """
            )
        ]

        handler = ResponseHandler(messages)

        # First response should have tool call with template variable substituted
        response1 = handler.get_next_response()
        assert "Let me examine the current project structure" in response1.content
        assert len(response1.tool_calls) == 1
        assert response1.tool_calls[0]["name"] == "list_repository_tree"
        assert response1.tool_calls[0]["args"]["project_id"] == 1000001
        assert response1.latency_ms == 1000
        assert response1.stream is True
        assert response1.chunk_delay_ms == 50

        # Second response should have no tool calls
        response2 = handler.get_next_response()
        assert response2.content == "This response has no tool call, so it will be the final response."
        assert len(response2.tool_calls) == 0
        assert response2.latency_ms == 1000
        assert response2.stream is True

        # Third response should be present
        response3 = handler.get_next_response()
        assert "This response won't appear" in response3.content
        assert len(response3.tool_calls) == 0
