# Duo Workflow Service Dashboard Documentation

This document provides comprehensive documentation for the three primary dashboards used by the Agent Foundations team to monitor the Duo Workflow Service. This content is intended to be integrated into the [Duo Workflow Service Runbook](https://gitlab.com/gitlab-com/runbooks/-/blob/master/docs/duo-workflow-svc/README.md) in the Monitoring/Alerting section.

---

## Dashboards

The Duo Workflow Service team actively uses the following dashboards for monitoring service health, performance, and troubleshooting issues:

### Service Overview Dashboard

* **Dashboard**: [Duo Workflow Service Overview](https://dashboards.gitlab.net/d/duo-workflow-svc-main/duo-workflow-svc3a-overview)

**Purpose**: This is the primary dashboard for monitoring the overall health and performance of the Duo Workflow Service. It provides a comprehensive view of key service metrics and should be your first stop when investigating service issues.

**What it monitors**:
* Service-level indicators (SLIs) including Apdex and error rates
* Request rates and latency metrics
* Resource utilization (CPU, memory, instance count, concurrency)
* Workflow execution metrics and success rates
* LangGraph session performance
* Checkpoint operations and state management

**Key panels to watch**:
* **Apdex Score**: Indicates overall user satisfaction with service performance. Values below 0.95 may indicate performance degradation
* **Error Rate**: Shows the percentage of failed requests. Sustained increases warrant investigation
* **Request Rate**: Traffic patterns and volume trends
* **CPU/Memory Utilization**: Resource saturation indicators that may require scaling adjustments
* **Instance Count**: Current number of running service instances and autoscaling behavior
* **Workflow Success Rate**: Percentage of successfully completed workflows

**When to use this dashboard**:
* Daily health checks and service monitoring
* Initial investigation of alerts or reported issues
* Capacity planning and performance trend analysis
* Verifying service stability after deployments
* Identifying resource saturation or scaling needs

### Error Breakdown Dashboard

* **Dashboard**: [Duo Workflow Service Error Breakdown](https://dashboards.gitlab.net/d/duo-workflow-svc-errors-breakdown/f26c27d)

**Purpose**: This dashboard provides detailed analysis of errors occurring within the Duo Workflow Service, helping teams quickly identify error patterns, root causes, and affected components.

**What it monitors**:
* Error types and classifications
* Error rates by endpoint and operation
* Error distribution across workflow stages
* LLM provider errors and failures
* Executor communication errors
* Checkpoint and state management errors
* Error trends over time

**Key panels to watch**:
* **Error Type Distribution**: Breakdown of errors by category (e.g., LLM errors, executor errors, timeout errors)
* **Top Error Messages**: Most frequently occurring error messages
* **Error Rate by Endpoint**: Which API endpoints are experiencing the most errors
* **Error Trends**: Time-series view of error patterns to identify spikes or sustained issues
* **Provider-Specific Errors**: Errors from specific LLM providers (Anthropic, Vertex AI, etc.)

**When to use this dashboard**:
* Investigating elevated error rates from the Service Overview dashboard
* Troubleshooting specific user-reported issues
* Identifying patterns in service failures
* Determining if errors are related to specific providers or components
* Root cause analysis during incidents
* Validating error rate improvements after fixes

### Log-Based Dashboard

* **Dashboard**: [DWS Log-Based Dashboard](https://dashboards.gitlab.net/d/3d9c7954-2669-4782-9206-b714c8a589fa/dws-logbased-dashboard)

**Purpose**: This dashboard aggregates and visualizes metrics derived from service logs, providing insights into operational patterns, workflow behaviors, and detailed execution traces that complement metric-based monitoring.

**What it monitors**:
* Log volume and patterns
* Workflow execution traces and timelines
* Checkpoint creation and restoration events
* Billing event generation (staging)
* LangSmith trace correlation
* Service startup and shutdown events
* Detailed request/response logging patterns

**Key panels to watch**:
* **Log Volume by Severity**: Distribution of log levels (INFO, WARNING, ERROR, CRITICAL)
* **Workflow Execution Patterns**: Timing and sequencing of workflow stages
* **Checkpoint Operations**: Frequency and success of checkpoint saves/loads
* **Billing Events**: Token consumption and billing event generation (particularly useful in staging)
* **Logger-Specific Activity**: Activity from specific loggers like `workflow_checkpointer`, `langgraph`, etc.

**When to use this dashboard**:
* Deep-dive investigations requiring detailed execution traces
* Analyzing workflow behavior and execution patterns
* Troubleshooting checkpoint-related issues
* Verifying billing event generation in staging
* Correlating service behavior with specific log patterns
* Understanding the sequence of events leading to errors
* Investigating issues that don't surface clearly in metrics

---

## Dashboard Usage Guidelines

### Monitoring Workflow

1. **Start with the Service Overview Dashboard** for general health assessment
2. **Use the Error Breakdown Dashboard** when error rates are elevated or specific failures are reported
3. **Consult the Log-Based Dashboard** for detailed investigation and execution trace analysis

### Healthy vs. Problematic States

**Healthy indicators**:
* Apdex score consistently above 0.95
* Error rate below 1%
* Stable resource utilization with headroom for traffic spikes
* Successful workflow completion rates above 95%
* Consistent checkpoint operation success

**Problematic indicators**:
* Apdex score dropping below 0.90
* Error rate sustained above 5%
* CPU or memory utilization consistently above 80%
* Instance count at maximum with pending requests
* Increasing error trends in specific categories
* High volume of ERROR or CRITICAL level logs

### Time Range Recommendations

* **Real-time monitoring**: Last 15 minutes to 1 hour
* **Incident investigation**: Last 6-24 hours
* **Trend analysis**: Last 7-30 days
* **Capacity planning**: Last 30-90 days

---

## Integration with Existing Monitoring

These dashboards complement the existing monitoring infrastructure:

* **Alerts**: Prometheus alerts route to `g_duo_agent_platform_prometheus_alerts` in Slack
* **Sentry**: Error tracking alerts route to `g_duo_workflow_alerts` in Slack
* **Logs**: Available via [Cloud Logging](https://cloudlogging.app.goo.gl/5zAqZnsS2pdrgn4S8)
* **Traces**: Available via [LangSmith](https://smith.langchain.com/o/477de7ad-583e-47b6-a1c4-c4a0300e7aca/projects/p/a4e68128-258a-41eb-b766-9414684ce34d?timeModel=%7B%22duration%22%3A%227d%22%7D)

---

## Additional Resources

* [Duo Workflow Architecture Design Document](https://handbook.gitlab.com/handbook/engineering/architecture/design-documents/duo_workflow/)
* [Runway Monitoring Documentation](../runway/README.md#monitoringalerting)
* [Custom Metrics Catalog](../../metrics-catalog/services/duo-workflow-svc.jsonnet)
