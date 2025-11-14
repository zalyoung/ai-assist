# Operations

Useful links to the ai-gateway [Runbook](https://gitlab.com/gitlab-com/runbooks/-/blob/master/docs/ai-gateway/README.md)

- [Service Overview](https://gitlab.com/gitlab-com/runbooks/-/blob/master/docs/ai-gateway/README.md#ai-gateway-service)
- [Monitoring and Alerting](https://gitlab.com/gitlab-com/runbooks/-/blob/master/docs/ai-gateway/README.md#monitoringalerting)
- [GCP Quotas usage and request process](https://gitlab.com/gitlab-com/runbooks/-/blob/master/docs/ai-gateway/README.md#gcp-quotas-usage)

## Duo Workflow Service Dashboards

The Duo Workflow Service has three primary monitoring dashboards for operational visibility. For detailed documentation on each dashboard, see [Duo Workflow Service Dashboards](duo_workflow_service_dashboards.md).

### Service Overview Dashboard

The main service overview dashboard provides high-level health and performance metrics for the Duo Workflow Service.

**Dashboard URL**: [https://dashboards.gitlab.net/d/duo-workflow-svc-main/duo-workflow-svc3a-overview](https://dashboards.gitlab.net/d/duo-workflow-svc-main/duo-workflow-svc3a-overview)

Use this dashboard for daily health checks, incident response, and performance monitoring.

### Error Breakdown Dashboard

The error breakdown dashboard provides detailed analysis of errors by type, endpoint, and status code.

**Dashboard URL**: [https://dashboards.gitlab.net/d/duo-workflow-svc-errors-breakdown/f26c27d](https://dashboards.gitlab.net/d/duo-workflow-svc-errors-breakdown/f26c27d)

Use this dashboard for error investigation, root cause analysis, and debugging specific error patterns.

### Log-Based Dashboard

The log-based dashboard provides insights from application logs, including log volume, severity distribution, and log patterns.

**Dashboard URL**: [https://dashboards.gitlab.net/d/3d9c7954-2669-4782-9206-b714c8a589fa/dws-logbased-dashboard](https://dashboards.gitlab.net/d/3d9c7954-2669-4782-9206-b714c8a589fa/dws-logbased-dashboard)

Use this dashboard for application debugging, warning analysis, and request tracing.
