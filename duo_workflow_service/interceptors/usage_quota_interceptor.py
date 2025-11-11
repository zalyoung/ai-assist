import os
from typing import Callable, Optional
from urllib.parse import urljoin

import grpc
import httpx
import structlog
from aiocache import SimpleMemoryCache, cached
from grpc.aio import ServerInterceptor, ServicerContext

from ai_gateway.instrumentators.usage_quota import (
    USAGE_QUOTA_CHECK_TOTAL,
    USAGE_QUOTA_CUSTOMERSDOT_LATENCY_SECONDS,
    USAGE_QUOTA_CUSTOMERSDOT_REQUESTS_TOTAL,
)
from lib.billing_events.context import UsageQuotaEventContext
from lib.feature_flags.context import FeatureFlag, current_feature_flag_context
from lib.internal_events.context import current_event_context


class UsageQuotaInterceptor(ServerInterceptor):
    def __init__(self):
        self._logger = structlog.stdlib.get_logger("usage_quota_interceptor")

    async def intercept_service(
        self,
        continuation: Callable,
        handler_call_details: grpc.HandlerCallDetails,
    ) -> grpc.RpcMethodHandler:
        """Intercept gRPC requests to enforce usage quota checks.

        Args:
            continuation: Function to call to continue processing the request
            handler_call_details: Details about the handler being invoked

        Returns:
            The RPC method handler, either the original or an abort handler
        """
        method = handler_call_details.method

        if FeatureFlag.USAGE_QUOTA_LEFT_CHECK not in current_feature_flag_context.get():
            return await continuation(handler_call_details)

        event_context = current_event_context.get()
        realm = getattr(event_context, "realm", "unknown")
        usage_quota_event_context = UsageQuotaEventContext.from_internal_event(
            event_context
        )

        try:
            has_usage_quota = await self.has_usage_quota_left(usage_quota_event_context)
        except httpx.HTTPError as e:
            self._logger.warning(
                "Usage quota check failed, allowing request (fail open)",
                error=str(e),
                realm=realm,
                method=method,
            )
            USAGE_QUOTA_CHECK_TOTAL.labels(result="fail_open", realm=realm).inc()
            return await continuation(handler_call_details)

        if not has_usage_quota:
            USAGE_QUOTA_CHECK_TOTAL.labels(result="deny", realm=realm).inc()
            self._logger.info(
                "Usage quota exceeded, denying request",
                realm=realm,
                method=method,
                instance_id=getattr(usage_quota_event_context, "instance_id", None),
            )
            return self._abort_handler(
                grpc.StatusCode.RESOURCE_EXHAUSTED,
                "Consumer does not have sufficient credits for this request. "
                "Error code: USAGE_QUOTA_EXCEEDED",
            )

        USAGE_QUOTA_CHECK_TOTAL.labels(result="allow", realm=realm).inc()
        return await continuation(handler_call_details)

    def _abort_handler(
        self,
        code: grpc.StatusCode,
        message: str,
        error_metadata: Optional[dict[str, str]] = None,
    ) -> grpc.RpcMethodHandler:
        """Create a handler that aborts with structured error metadata.

        This sets trailing metadata with structured error information that
        clients can parse to understand the error details.

        Args:
            code: gRPC status code to return
            message: Human-readable error message
            error_metadata: Key-value pairs to include in trailing metadata

        Returns:
            An RPC method handler that aborts the request with metadata
        """

        async def handler(_request: object, context: ServicerContext) -> object:
            # Set trailing metadata with structured error information
            if error_metadata:
                metadata_tuples = list(error_metadata.items())
                context.set_trailing_metadata(metadata_tuples)

            # Abort with status code and message
            await context.abort(code, message)
            return None

        return grpc.unary_unary_rpc_method_handler(handler)

    @cached(ttl=3600, cache=SimpleMemoryCache)
    async def has_usage_quota_left(self, context: UsageQuotaEventContext) -> bool:
        """Check if the consumer has usage quota left.

        This method is cached with a TTL of 1 hour to reduce load on CustomersDot.

        Args:
            context: Usage quota event context containing consumer information

        Returns:
            True if the consumer has sufficient credits, False otherwise

        Raises:
            httpx.HTTPError: If there's an error communicating with CustomersDot
        """
        realm = getattr(context, "realm", "unknown")
        params = context.model_dump(exclude_none=True, exclude_unset=True)
        # pylint: disable=direct-environment-variable-reference
        customer_portal_url: str = os.environ.get(
            "DUO_WORKFLOW_AUTH__OIDC_CUSTOMER_PORTAL_URL",
            "https://customers.gitlab.com",
        )
        # pylint: enable=direct-environment-variable-reference

        self._logger.info(f"Checking usage quota with {params}")

        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(1.0),
                limits=httpx.Limits(max_keepalive_connections=20, max_connections=100),
            ) as client:
                url = urljoin(customer_portal_url, "api/v1/consumers/resolve")

                with USAGE_QUOTA_CUSTOMERSDOT_LATENCY_SECONDS.labels(
                    realm=realm
                ).time():
                    response = await client.head(url, params=params)

                # The Customers Portal responds with two HTTP status codes:
                # - Payment Required (402):
                #     returned when the customer does not have enough credits
                #     or when the entitlement check fails.
                # - OK (200):
                #     returned when the customer has sufficient credits
                #     and the entitlement check passes.
                # For all other HTTP status codes, we raise an exception,
                # which causes the request to fail open.

                status = response.status_code

                if status == httpx.codes.PAYMENT_REQUIRED:
                    self._logger.info(event="Denied")
                    USAGE_QUOTA_CUSTOMERSDOT_REQUESTS_TOTAL.labels(
                        outcome="denied", status=str(status)
                    ).inc()
                    return False

                response.raise_for_status()

                self._logger.info(event="Success")
                USAGE_QUOTA_CUSTOMERSDOT_REQUESTS_TOTAL.labels(
                    outcome="success", status="200"
                ).inc()
                return True

        except httpx.TimeoutException as e:
            USAGE_QUOTA_CUSTOMERSDOT_REQUESTS_TOTAL.labels(
                outcome="timeout", status="timeout"
            ).inc()
            self._logger.warning(
                "Timeout checking usage quota with CustomersDot",
                error=str(e),
                realm=realm,
                timeout=1.0,
            )
            raise e
        except httpx.HTTPStatusError as e:
            USAGE_QUOTA_CUSTOMERSDOT_REQUESTS_TOTAL.labels(
                outcome="http_error", status=str(e.response.status_code)
            ).inc()
            self._logger.warning(
                "HTTP error checking usage quota with CustomersDot",
                error=str(e),
                realm=realm,
                status_code=e.response.status_code,
            )
            raise e
        except httpx.RequestError as e:
            USAGE_QUOTA_CUSTOMERSDOT_REQUESTS_TOTAL.labels(
                outcome="unexpected", status="client_error"
            ).inc()
            self._logger.warning(
                "Unexpected error checking usage quota with CustomersDot",
                error=str(e),
                realm=realm,
            )
            raise e
