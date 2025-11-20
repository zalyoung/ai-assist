# Duo Workflow Service Dashboards

This document provides comprehensive documentation for the three DAP (Duo Agent Platform) dashboards used by the Agent Foundations team to monitor the Duo Workflow Service.

## Overview

The Duo Workflow Service has three primary dashboards for monitoring service health, diagnosing errors, and analyzing log-based metrics. These dashboards are hosted on GitLab's Grafana instance at dashboards.gitlab.net and provide real-time visibility into the service's operational state.

## Service Overview Dashboard

**Dashboard URL**: [https://dashboards.gitlab.net/d/duo-workflow-svc-main/duo-workflow-svc3a-overview](https://dashboards.gitlab.net/d/duo-workflow-svc-main/duo-workflow-svc3a-overview)

### Purpose and Overview

The Service Overview Dashboard provides a high-level view of the Duo Workflow Service's operational health and performance. This is the primary dashboard for monitoring overall service status and should be the first place to check when investigating service issues or during routine health checks.

### Key Panels and Metrics

The dashboard includes the following key monitoring panels:

- **Request Rate**: Total number of requests per second to the service
- **Error Rate**: Percentage of requests resulting in errors
- **Response Time**: Latency metrics including p50, p95, and p99 percentiles
- **Throughput**: Number of successful requests processed
- **Resource Utilization**: CPU and memory usage across service instances
- **Saturation Metrics**: Service capacity utilization indicators
- **Apdex Score**: Application Performance Index measuring user satisfaction

### When to Use This Dashboard

Use the Service Overview Dashboard for:

- **Daily health checks**: Verify the service is operating within normal parameters
- **Incident response**: First dashboard to check when alerts fire or issues are reported
- **Performance monitoring**: Track service performance trends over time
- **Capacity planning**: Assess resource utilization and identify scaling needs
- **Post-deployment validation**: Confirm service health after deployments

### Time Range Recommendations

- **Real-time monitoring**: Last 15 minutes to 1 hour
- **Incident investigation**: Last 6-24 hours to capture the full incident timeline
- **Trend analysis**: Last 7-30 days for performance patterns
- **Capacity planning**: Last 30-90 days for long-term trends

### Interpreting Healthy vs Problematic States

**Healthy State Indicators**:
- Error rate below 1%
- Response times (p95) under 500ms
- CPU utilization below 70%
- Memory utilization stable and below 80%
- Apdex score above 0.9

**Problematic State Indicators**:
- Error rate above 5%
- Response times (p95) exceeding 1000ms
- CPU utilization consistently above 80%
- Memory utilization above 90% or showing upward trend
- Apdex score below 0.7
- Sudden drops in request rate (potential upstream issues)

## Error Breakdown Dashboard

**Dashboard URL**: [https://dashboards.gitlab.net/d/duo-workflow-svc-errors-breakdown/f26c27d](https://dashboards.gitlab.net/d/duo-workflow-svc-errors-breakdown/f26c27d)

### Purpose and Overview

The Error Breakdown Dashboard provides detailed analysis of errors occurring in the Duo Workflow Service. It categorizes errors by type, endpoint, status code, and other dimensions to help quickly identify and diagnose the root cause of issues.

### Key Panels and Metrics

The dashboard includes the following error analysis panels:

- **Error Rate by Type**: Breakdown of errors by category (4xx vs 5xx)
- **Error Rate by Endpoint**: Which API endpoints are experiencing errors
- **Error Rate by Status Code**: Specific HTTP status codes being returned
- **Top Error Messages**: Most frequent error messages from the application
- **Error Trends**: Time-series view of error patterns
- **Error Distribution**: Geographic or instance-level error distribution

### When to Use This Dashboard

Use the Error Breakdown Dashboard for:

- **Error investigation**: Deep dive into specific error patterns when error rates spike
- **Root cause analysis**: Identify which endpoints or error types are problematic
- **Debugging**: Correlate error messages with code changes or deployments
- **Quality assurance**: Monitor error patterns after feature releases
- **Client issue diagnosis**: Identify if errors are client-specific (4xx) or server-specific (5xx)

### Time Range Recommendations

- **Active incident**: Last 1-6 hours to focus on current error patterns
- **Post-incident analysis**: Last 24 hours to capture full incident scope
- **Pattern identification**: Last 7 days to identify recurring issues
- **Release validation**: Compare error rates before and after deployment windows

### Interpreting Healthy vs Problematic States

**Healthy State Indicators**:
- 4xx errors represent less than 2% of total requests (client errors)
- 5xx errors represent less than 0.5% of total requests (server errors)
- Error distribution is even across endpoints
- No single error message dominates the error logs
- Error trends are stable or declining

**Problematic State Indicators**:
- Sudden spike in 5xx errors (server-side issues)
- High concentration of errors on specific endpoints
- New error messages appearing after deployments
- Increasing error trends over time
- 4xx error rate above 5% (potential API misuse or documentation issues)

## Log-Based Dashboard

**Dashboard URL**: [https://dashboards.gitlab.net/d/3d9c7954-2669-4782-9206-b714c8a589fa/dws-logbased-dashboard](https://dashboards.gitlab.net/d/3d9c7954-2669-4782-9206-b714c8a589fa/dws-logbased-dashboard)

### Purpose and Overview

The Log-Based Dashboard provides insights derived from application logs, including structured log analysis, log volume metrics, and log-level distribution. This dashboard is particularly useful for identifying application-level issues that may not be immediately apparent from metrics alone.

### Key Panels and Metrics

The dashboard includes the following log analysis panels:

- **Log Volume**: Total number of log entries per time period
- **Log Level Distribution**: Breakdown by severity (DEBUG, INFO, WARN, ERROR, CRITICAL)
- **Error Log Messages**: Specific error messages from application logs
- **Warning Patterns**: Recurring warning messages that may indicate issues
- **Request Tracing**: Log-based request flow analysis
- **Performance Logs**: Application-level performance indicators from logs

### When to Use This Dashboard

Use the Log-Based Dashboard for:

- **Application debugging**: Investigate application-level issues not visible in metrics
- **Warning analysis**: Identify potential issues before they become critical
- **Request tracing**: Follow specific requests through the application
- **Performance investigation**: Analyze application-level performance bottlenecks
- **Anomaly detection**: Identify unusual log patterns or unexpected log messages
- **Correlation analysis**: Correlate log patterns with metric anomalies

### Time Range Recommendations

- **Real-time debugging**: Last 15-30 minutes for active investigation
- **Issue investigation**: Last 1-6 hours to capture relevant log context
- **Pattern analysis**: Last 24 hours to identify recurring log patterns
- **Historical analysis**: Last 7 days for trend identification

### Interpreting Healthy vs Problematic States

**Healthy State Indicators**:
- Log volume is stable and predictable
- ERROR logs represent less than 1% of total logs
- WARN logs represent less than 5% of total logs
- No unexpected log patterns or anomalies
- Log levels are appropriate for the environment (less DEBUG in production)

**Problematic State Indicators**:
- Sudden spike in log volume (potential issue or attack)
- ERROR logs above 5% of total volume
- Repeated error messages indicating systemic issues
- Unusual log patterns or unexpected log messages
- High volume of WARN logs indicating degraded performance
- Missing expected log entries (potential service disruption)

## Integration with Other Monitoring Systems

The Duo Workflow Service dashboards integrate with several monitoring and observability systems:

### Prometheus

- **Metrics Collection**: All dashboards use Prometheus as the primary metrics backend
- **Alerting**: Prometheus AlertManager triggers alerts based on dashboard metrics
- **Query Language**: Dashboards use PromQL for metric queries and aggregations
- **Data Retention**: Metrics are retained according to Prometheus retention policies

### Sentry

- **Error Tracking**: Application errors are sent to Sentry for detailed stack traces
- **Issue Grouping**: Sentry groups similar errors for easier analysis
- **Release Tracking**: Errors are correlated with specific releases
- **Integration**: Error dashboard links to Sentry for detailed error context

### Google Cloud Logging

- **Log Aggregation**: Application logs are sent to Google Cloud Logging
- **Log Analysis**: Log-based dashboard queries Cloud Logging for log data
- **Log Retention**: Logs are retained according to GCP retention policies
- **Search Capabilities**: Cloud Logging provides advanced log search and filtering

### LangSmith

- **LLM Observability**: LangSmith tracks LLM interactions and performance
- **Trace Analysis**: Detailed traces of LLM calls and responses
- **Cost Tracking**: Monitor LLM API usage and costs
- **Quality Metrics**: Track LLM response quality and accuracy

## Dashboard Access and Permissions

Access to these dashboards requires:

- GitLab team member account
- Access to dashboards.gitlab.net
- Appropriate permissions for the Duo Workflow Service monitoring

For access issues, contact the Agent Foundations team or Infrastructure team.

## Related Documentation

- [Duo Workflow Service Operations](operations.md)
- [Runway Deployment Documentation](https://about.gitlab.com/handbook/engineering/infrastructure/platforms/tools/runway/)
- [GitLab Runbooks](https://gitlab.com/gitlab-com/runbooks)
- [AI Gateway Monitoring](https://gitlab.com/gitlab-com/runbooks/-/blob/master/docs/ai-gateway/README.md#monitoringalerting)

## Support and Escalation

For issues with the Duo Workflow Service or these dashboards:

1. Check the Service Overview Dashboard for current service status
2. Review the Error Breakdown Dashboard for specific error patterns
3. Consult the Log-Based Dashboard for application-level details
4. Contact the Agent Foundations team via Slack: `#g_agent_foundations`
5. For infrastructure issues, contact SRE via `#infrastructure-lounge`
6. For urgent production issues, follow the incident management process
