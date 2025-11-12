import json
import random
from typing import Any, Optional, Type

import structlog
from gitlab_cloud_connector import GitLabUnitPrimitive
from pydantic import BaseModel, Field

from duo_workflow_service.tools.duo_base_tool import (
    DuoBaseTool,
    MergeRequestValidationResult,
    PipelineValidationResult,
)
from duo_workflow_service.tools.gitlab_resource_input import ProjectResourceInput
from duo_workflow_service.tools.merge_request import (
    MERGE_REQUEST_IDENTIFICATION_DESCRIPTION,
)
from duo_workflow_service.tools.tool_output_manager import TruncationConfig

log = structlog.stdlib.get_logger("workflow")

MAX_LOG_PAGES_FOR_PIPELINE = 20
MAX_LOG_TRACES_RETURNED = 20


class GetPipelineErrorsInput(ProjectResourceInput):
    merge_request_iid: Optional[int] = Field(
        default=None,
        description="The IID of the merge request. Required if URL is not provided.",
    )


class GetPipelineErrors(DuoBaseTool):
    name: str = "get_pipeline_errors"
    description: str = f"""Get the logs for failed jobs in a pipeline.
    You can use this tool by passing in a merge request to get the failing jobs in the
    latest pipeline. You can also use this tool by identifying a pipeline directly.
    This tool can be used when you have a project_id and merge_request_iid.
    This tool can be used when you have a merge request URL.
    This tool can be used when you have a pipeline URL.
    Be careful to differentiate between a pipeline_id and a job_id when using this tool

    {MERGE_REQUEST_IDENTIFICATION_DESCRIPTION}

    To identify a pipeline you must provide:
    - A GitLab URL like:
        - https://gitlab.com/namespace/project/-/pipelines/33
        - https://gitlab.com/group/subgroup/project/-/pipelines/42

    For example:
    - Given project_id 13 and merge_request_iid 9, the tool call would be:
        get_pipeline_errors(project_id=13, merge_request_iid=9)
    - Given a merge request URL https://gitlab.com/namespace/project/-/merge_requests/103, the tool call would be:
        get_pipeline_errors(url="https://gitlab.com/namespace/project/-/merge_requests/103")
    - Given a pipeline URL https://gitlab.com/namespace/project/-/pipelines/33, the tool call would be:
        get_pipeline_errors(url="https://gitlab.com/namespace/project/-/pipelines/33")
    """
    args_schema: Type[BaseModel] = GetPipelineErrorsInput  # type: ignore

    unit_primitive: GitLabUnitPrimitive = GitLabUnitPrimitive.ASK_MERGE_REQUEST
    truncation_config: TruncationConfig = Field(
        default_factory=lambda: TruncationConfig(
            max_bytes=200 * 1024,  # 200 KiB (~50k tokens)
            truncated_size=200 * 1024,  # 200 KiB (~50k tokens)
        )
    )

    async def _execute(  # pylint: disable=too-many-return-statements,too-many-branches
        self, **kwargs: Any
    ) -> str:
        url = kwargs.get("url", None)
        project_id = kwargs.get("project_id", None)
        merge_request_iid = kwargs.get("merge_request_iid", None)

        pipeline_id = None
        merge_request = None
        validation_result: Optional[
            MergeRequestValidationResult | PipelineValidationResult
        ] = None
        try:
            if url and "/-/pipelines/" in url:
                validation_result = self._validate_pipeline_url(url)

                if validation_result.errors:
                    return json.dumps({"error": "; ".join(validation_result.errors)})

                pipeline_id = validation_result.pipeline_iid
            else:
                validation_result = self._validate_merge_request_url(
                    url, project_id, merge_request_iid
                )

                if validation_result.errors:
                    return json.dumps({"error": "; ".join(validation_result.errors)})

                merge_request_response = await self.gitlab_client.aget(
                    path=f"/api/v4/projects/{validation_result.project_id}/merge_requests/"
                    f"{validation_result.merge_request_iid}",
                )

                if merge_request_response.status_code == 404:
                    return json.dumps(
                        {
                            "error": f"Merge request with iid {validation_result.merge_request_iid} not found"
                        }
                    )

                if not merge_request_response.is_success():
                    error_str = (
                        f"Failed to fetch merge request: status_code={merge_request_response.status_code}, "
                        f"response={merge_request_response.body}"
                    )
                    log.error(error_str)
                    return json.dumps({"error": error_str})

                merge_request = merge_request_response.body

                pipelines_response = await self.gitlab_client.aget(
                    path=f"/api/v4/projects/{validation_result.project_id}/merge_requests/"
                    f"{validation_result.merge_request_iid}/pipelines",
                )

                if not pipelines_response.is_success():
                    error_str = (
                        f"Failed to fetch pipelines: status_code={pipelines_response.status_code}, "
                        f"response={pipelines_response.body}"
                    )
                    log.error(error_str)
                    return json.dumps({"error": error_str})

                pipelines = pipelines_response.body

                if not isinstance(pipelines, list) or len(pipelines) == 0:
                    return json.dumps(
                        {
                            "error": f"No pipelines found for merge request iid {validation_result.merge_request_iid}"
                        }
                    )

                last_pipeline = pipelines[0]
                pipeline_id = last_pipeline["id"]

            failing_jobs = await self._get_failing_jobs(validation_result.project_id, pipeline_id)
            if len(failing_jobs) > MAX_LOG_TRACES_RETURNED:
                failing_jobs = random.sample(failing_jobs, MAX_LOG_TRACES_RETURNED)

            # Truncate logs: split truncation limit across logs returned:
            truncation_max_bytes_per_log = int((self.truncation_config.max_bytes / len(failing_jobs)) - 100)

            traces = "Failed Jobs:\n<jobs>\n"
            for job in failing_jobs:
                job_name = job["name"]
                job_id = job["id"]
                job_trace = await self._get_log_for_job_id(
                    validation_result.project_id, job_id  # type: ignore[arg-type]
                )
                job_trace = self._truncate_log_trace(job_trace, truncation_max_bytes_per_log)

                traces += (
                    f"<job>\n"
                    f"  <job_name>{job_name}</job_name>\n"
                    f"  <job_id>{job_id}</job_id>\n"
                    f"  <job_trace>{job_trace}</job_trace>\n"
                    f"</job>\n"
                )
            traces += "</jobs>\n"

            if merge_request:
                return json.dumps({"merge_request": merge_request, "traces": traces})

            return json.dumps({"pipeline_id": pipeline_id, "traces": traces})
        except Exception as e:
            return json.dumps({"error": str(e)})

    def _truncate_log_trace(self, log_trace: str, truncate_to_bytes: int) -> dict:
        encoded = log_trace.encode("utf-8")
        if len(encoded) <= truncate_to_bytes:
            return log_trace

        truncated_text = encoded[-truncate_to_bytes:].decode("utf-8", errors="ignore")
        return truncated_text

    async def _get_failing_jobs(self, project_id: str, pipeline_id: str) -> list[dict]:
        next_page = "1"
        page_count = 0
        failing_jobs: list[dict] = []
        while next_page and page_count < MAX_LOG_PAGES_FOR_PIPELINE:
            page_count += 1
            jobs_response = await self.gitlab_client.aget(
                path=f"/api/v4/projects/{project_id}/pipelines/{pipeline_id}"
                     f"/jobs?per_page=100&page={next_page}",
            )

            if not jobs_response.is_success():
                error_str = (
                    f"Failed to fetch jobs: status_code={jobs_response.status_code}, "
                    f"response={jobs_response.body}"
                )
                raise Exception(error_str)

            jobs = jobs_response.body
            if not isinstance(jobs, list):
                raise Exception(f"Failed to fetch jobs for pipeline {pipeline_id}: {jobs}")
            for job in jobs:
                if job["status"] == "failed":
                    failing_jobs.append(job)

            next_page = jobs_response.headers.get("X-Next-Page", "")

        return failing_jobs


    async def _get_log_for_job_id(self, project_id: str, job_id: str) -> str:
        try:
            trace_response = await self.gitlab_client.aget(
                path=f"/api/v4/projects/{project_id}/jobs/{job_id}/trace",
                parse_json=False,
            )
            if not trace_response.is_success():
                error_str = (
                    f"Failed to fetch job trace: status_code={trace_response.status_code}, "
                    f"response={trace_response.body}"
                )
                log.error(error_str)
                return f"Error fetching trace: {error_str}"

            return trace_response.body
        except Exception as e:
            return f"Error fetching trace: {str(e)}"

    def format_display_message(
        self, args: GetPipelineErrorsInput, _tool_response: Any = None
    ) -> str:
        if args.url:
            return f"Get pipeline error logs for {args.url}"
        return f"Get pipeline error logs for merge request !{args.merge_request_iid} in project {args.project_id}"
