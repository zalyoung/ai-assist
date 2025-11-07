from typing import Optional, Tuple

from fastapi import Request
from gitlab_cloud_connector import CloudConnectorConfig
from starlette.datastructures import CommaSeparatedStrings

from ai_gateway.api.middleware import (
    X_GITLAB_HOST_NAME_HEADER,
    X_GITLAB_INSTANCE_ID_HEADER,
    X_GITLAB_REALM_HEADER,
    X_GITLAB_SAAS_DUO_PRO_NAMESPACE_IDS_HEADER,
)
from ai_gateway.tracking import (
    AIContext,
    SnowplowEventContext,
    create_ai_context_from_snowplow,
)


def get_snowplow_code_suggestion_context(
    req: Request,
    region: str,
    prefix: str,
    suffix: str,
    language: Optional[str] = "",
    global_user_id: Optional[str] = "",
    suggestion_source: Optional[str] = "network",
) -> SnowplowEventContext:
    language = language.lower() if language else ""
    # gitlab-rails 16.3+ sends an X-Gitlab-Realm header
    gitlab_realm = req.headers.get(X_GITLAB_REALM_HEADER, "").lower()
    # older versions don't serve code suggestions, so we read this from the IDE token claim
    if not gitlab_realm and req.user and req.user.claims:
        gitlab_realm = req.user.claims.gitlab_realm.lower()

    is_direct_connection = False
    if (
        req.user
        and req.user.claims
        and req.user.claims.issuer == CloudConnectorConfig().service_name
    ):
        is_direct_connection = True

    return SnowplowEventContext(
        gitlab_realm=gitlab_realm if gitlab_realm else "",
        gitlab_host_name=req.headers.get(X_GITLAB_HOST_NAME_HEADER, ""),
        gitlab_instance_id=req.headers.get(X_GITLAB_INSTANCE_ID_HEADER, ""),
        gitlab_global_user_id=global_user_id,
        gitlab_saas_duo_pro_namespace_ids=list(
            map(
                int,
                CommaSeparatedStrings(
                    req.headers.get(X_GITLAB_SAAS_DUO_PRO_NAMESPACE_IDS_HEADER, "")
                ),
            )
        ),
        language=language,
        prefix_length=len(prefix),
        suffix_length=len(suffix),
        suggestion_source=suggestion_source,
        is_direct_connection=is_direct_connection,
        region=region,
    )


def get_snowplow_code_suggestion_contexts(
    req: Request,
    region: str,
    prefix: str,
    suffix: str,
    language: Optional[str] = "",
    global_user_id: Optional[str] = "",
    suggestion_source: Optional[str] = "network",
    session_id: Optional[str] = None,
    workflow_id: Optional[str] = None,
    flow_type: Optional[str] = None,
    agent_name: Optional[str] = None,
    app_id: Optional[str] = None,
) -> Tuple[SnowplowEventContext, AIContext]:
    """Get both standard Snowplow context and AI context with duplicated values.

    Args:
        req: FastAPI request object
        region: AWS region
        prefix: Code prefix
        suffix: Code suffix
        language: Programming language
        global_user_id: GitLab global user ID
        suggestion_source: Source of the suggestion
        session_id: Session identifier from instance
        workflow_id: Globally unique session identifier
        flow_type: Type of DAP flow
        agent_name: Which agent within the flow is executing
        app_id: Application identifier

    Returns:
        Tuple of (SnowplowEventContext, AIContext) with duplicated values
    """
    snowplow_context = get_snowplow_code_suggestion_context(
        req=req,
        region=region,
        prefix=prefix,
        suffix=suffix,
        language=language,
        global_user_id=global_user_id,
        suggestion_source=suggestion_source,
    )

    ai_context = create_ai_context_from_snowplow(
        snowplow_context=snowplow_context,
        session_id=session_id,
        workflow_id=workflow_id,
        flow_type=flow_type,
        agent_name=agent_name,
        app_id=app_id,
    )

    return snowplow_context, ai_context
