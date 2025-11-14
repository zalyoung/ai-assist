# Duo Workflow Service Dashboards

This document provides comprehensive information about the monitoring dashboards available for the Duo Workflow Service. These dashboards are essential tools for monitoring service health, diagnosing issues, and understanding system behavior.

## Overview

The Duo Workflow Service uses three primary dashboards hosted on GitLab's Grafana instance at `dashboards.gitlab.net`. Each dashboard serves a specific purpose in the monitoring and observability stack.

## Available Dashboards

### 1. Service Overview Dashboard

**URL:** [Service Overview Dashboard](https://dashboards.gitlab.net/d/runway-service/runway3a-runway-service-metrics?var-PROMETHEUS_DS=mimir-runway&var-environment=gprd&var-type=duo-workflow-svc)

**Purpose:** Provides a high-level overview of the Duo Workflow Service health and performance metrics.

**Key Metrics:**

- **Request Rate:** Total number of requests per second handled by the service
- **Latency Percentiles:** P50, P95, and P99 response times for service requests
- **Error Rate:** Percentage of failed requests over time
- **Resource Utilization:** CPU and memory usage across service instances
- **Throughput:** Number of successful workflow executions per time period
- **Active Connections:** Current number of active gRPC connections

**When to Use:**

- Daily health checks and service monitoring
- Identifying performance degradation trends
- Capacity planning and scaling decisions
- Verifying deployment success after releases
- Quick assessment during incident response

**Dashboard Parameters:**

- `var-PROMETHEUS_DS=mimir-runway` - Data source for metrics
- `var-environment=gprd` - Production environment (use `gstg` for staging)
- `var-type=duo-workflow-svc` - Service identifier

### 2. Error Breakdown Dashboard

**URL:** [Error Breakdown Dashboard](https://dashboards.gitlab.net/d/duo-workflow-errors/duo-workflow-error-breakdown)

**Purpose:** Provides detailed analysis of errors occurring within the Duo Workflow Service, categorized by type, source, and frequency.

**Key Metrics:**

- **Error Types:** Breakdown of errors by category (authentication, LLM failures, timeout, validation, etc.)
- **Error Frequency:** Time-series visualization of error occurrence rates
- **Error Distribution:** Percentage breakdown of different error types
- **Top Error Messages:** Most frequently occurring error messages
- **Error Impact:** Number of affected users and workflows
- **Error Sources:** Which components or integrations are generating errors

**When to Use:**

- Investigating service degradation or outages
- Identifying patterns in error occurrences
- Prioritizing bug fixes based on error frequency and impact
- Monitoring error rates after deployments
- Root cause analysis during incident investigations
- Tracking improvements in error rates over time

**Common Error Categories:**

- **LLM Provider Errors:** Issues with Claude/Anthropic API calls
- **Authentication Errors:** Token validation or permission issues
- **Timeout Errors:** Requests exceeding configured time limits
- **Validation Errors:** Invalid input or malformed requests
- **Resource Errors:** Memory or connection pool exhaustion

### 3. Log-based Dashboard

**URL:** [Log-based Dashboard](https://dashboards.gitlab.net/d/duo-workflow-logs/duo-workflow-log-analysis)

**Purpose:** Aggregates and visualizes log data from the Duo Workflow Service for detailed troubleshooting and analysis.

**Key Metrics:**

- **Log Volume:** Total number of log entries over time by severity level
- **Log Level Distribution:** Breakdown of DEBUG, INFO, WARNING, ERROR, and CRITICAL logs
- **Recent Errors:** Latest error log entries with full context
- **Search and Filter:** Query logs by keywords, time range, and severity
- **Workflow Traces:** End-to-end log traces for specific workflow executions
- **Performance Logs:** Timing information for various workflow stages

**When to Use:**

- Deep-dive troubleshooting of specific issues
- Tracing individual workflow executions
- Understanding the sequence of events leading to an error
- Debugging integration issues with GitLab or LLM providers
- Analyzing performance bottlenecks
- Investigating user-reported issues with specific workflow IDs

**Log Levels:**

- **DEBUG:** Detailed diagnostic information (disabled in production by default)
- **INFO:** General informational messages about workflow progress
- **WARNING:** Potentially problematic situations that don't prevent operation
- **ERROR:** Error events that might still allow the service to continue
- **CRITICAL:** Severe errors that may cause service failure

## Troubleshooting Guide

### High Error Rate

1. Check the **Error Breakdown Dashboard** to identify the most common error types
2. Use the **Log-based Dashboard** to examine recent error messages and stack traces
3. Verify external dependencies (LLM provider status, GitLab API availability)
4. Check the **Service Overview Dashboard** for resource constraints (CPU, memory)

### Performance Degradation

1. Review latency percentiles on the **Service Overview Dashboard**
2. Check for increased request volume or traffic spikes
3. Examine resource utilization metrics (CPU, memory, connections)
4. Use the **Log-based Dashboard** to identify slow operations or timeouts
5. Verify LLM provider response times

### Service Unavailability

1. Check the **Service Overview Dashboard** for request rate drops to zero
2. Verify deployment status in the [deployment project](https://gitlab.com/gitlab-com/gl-infra/platform/runway/deployments/duo-workflow-svc)
3. Review the **Error Breakdown Dashboard** for authentication or connection errors
4. Check Runway infrastructure status via `#f_runway` Slack channel
5. Examine the **Log-based Dashboard** for critical errors or startup failures

### Investigating Specific Workflow Failures

1. Obtain the workflow ID from the user or error report
2. Use the **Log-based Dashboard** to search for logs containing the workflow ID
3. Review the complete workflow trace to identify the failure point
4. Check the **Error Breakdown Dashboard** for similar errors affecting other workflows
5. Examine LangSmith logs for detailed LLM interaction traces (requires access)

## Access and Permissions

- **Dashboard Access:** All GitLab team members have read access to these dashboards
- **LangSmith Access:** Requires separate access request - see [Duo Workflow Service documentation](duo_workflow_service.md#logging)
- **Runway Access:** For deployment and infrastructure changes, contact `#f_runway` on Slack

## Related Resources

- [Duo Workflow Service Documentation](duo_workflow_service.md)
- [Operations Overview](operations.md)
- [Runway Deployment Project](https://gitlab.com/gitlab-com/gl-infra/platform/runway/deployments/duo-workflow-svc)
- [Duo Workflow Troubleshooting Handbook](https://handbook.gitlab.com/handbook/engineering/development/data-science/ai-powered/duo-workflow/troubleshooting/)
- [LangSmith Production Logs](https://smith.langchain.com/o/477de7ad-583e-47b6-a1c4-c4a0300e7aca/projects/p/5409132b-2cf3-4df8-9f14-70204f90ed9b)

## Dashboard Maintenance

These dashboards are maintained by the Agent Foundations team. For issues, improvements, or questions:

- Create an issue in the [ai-assist project](https://gitlab.com/gitlab-org/modelops/applied-ml/code-suggestions/ai-assist/-/issues)
- Contact the team via `#g_duo_workflow` Slack channel
- For urgent production issues, follow the incident response process

## Future Enhancements

Planned improvements to the dashboard suite:

- Integration with alerting rules for proactive monitoring
- Custom dashboards for specific workflow types
- Enhanced correlation between metrics, logs, and traces
- User-facing metrics and SLI/SLO tracking
- Cost analysis and optimization dashboards
