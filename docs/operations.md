# Operations and Monitoring

Useful links to the ai-gateway [Runbook](https://gitlab.com/gitlab-com/runbooks/-/blob/master/docs/ai-gateway/README.md)

- [Service Overview](https://gitlab.com/gitlab-com/runbooks/-/blob/master/docs/ai-gateway/README.md#ai-gateway-service)
- [Monitoring and Alerting](https://gitlab.com/gitlab-com/runbooks/-/blob/master/docs/ai-gateway/README.md#monitoringalerting)
- [GCP Quotas usage and request process](https://gitlab.com/gitlab-com/runbooks/-/blob/master/docs/ai-gateway/README.md#gcp-quotas-usage)

## Duo Workflow Service

Useful links to the Duo Workflow Service [Runbook](https://gitlab.com/gitlab-com/runbooks/-/blob/master/docs/duo-workflow-svc/README.md)

### Dashboards

- [Service Overview Dashboard](https://dashboards.gitlab.net/d/duo-workflow-svc-main/duo-workflow-svc3a-overview?orgId=1&from=now-6h%2Fm&to=now%2Fm&timezone=utc&var-PROMETHEUS_DS=mimir-runway&var-environment=gprd) - Main service overview dashboard showing key metrics, request rates, error rates, and performance indicators for the Duo Workflow Service
- [Error Breakdown Dashboard](https://dashboards.gitlab.net/d/duo-workflow-svc-errors-breakdown/f26c27d?orgId=1&from=now-6h%2Fm&to=now%2Fm&timezone=utc&var-PROMETHEUS_DS=mimir-runway&var-environment=gprd&var-flow_type=$__all&var-grpc_method=$__all&var-lsp_version=$__all&var-gitlab_version=.*&var-client_type=$__all) - Detailed error analysis dashboard with breakdowns by flow type, gRPC method, LSP version, GitLab version, and client type
- [Log-Based Dashboard](https://dashboards.gitlab.net/d/3d9c7954-2669-4782-9206-b714c8a589fa/dws-logbased-dashboard?orgId=1&from=now-24h&to=now&timezone=utc&var-interval=5%20MINUTE&var-workflow=all&var-components=all&var-exclude_components=none&var-gitlab_realm=all&var-gitlab_version=all&var-gitlab_host_name=all&var-gcp_project_id=gitlab-runway-production&var-grpc_status_code=all&var-grpc_context_details=all) - Log-based metrics dashboard for analyzing workflow execution, component performance, and gRPC status across different GitLab realms and versions
