## Runbook Update: Duo Workflow Service Dashboard Documentation

### Summary

This merge request adds comprehensive documentation for the three primary dashboards used by the Agent Foundations team to monitor the Duo Workflow Service in the `gitlab-com/runbooks` repository.

### Target Repository

**Repository**: `gitlab-com/runbooks`  
**File to Update**: `docs/duo-workflow-svc/README.md`  
**Section**: `Monitoring/Alerting`

### Documentation Source

The dashboard documentation content is available in this repository at:
**File**: `docs/runbook_dashboard_documentation.md`

### Integration Instructions

1. **Open the target file** in the `gitlab-com/runbooks` repository:
   - Navigate to `docs/duo-workflow-svc/README.md`
   - Locate the `## Monitoring/Alerting` section (currently at the end of the file)

2. **Add the dashboard documentation** by inserting the following content after the existing Monitoring/Alerting section content:

   ```markdown
   ### Dashboards

   The Duo Workflow Service team actively uses the following dashboards for monitoring service health, performance, and troubleshooting issues:

   #### Service Overview Dashboard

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

   #### Error Breakdown Dashboard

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

   #### Log-Based Dashboard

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

   ### Dashboard Usage Guidelines

   #### Monitoring Workflow

   1. **Start with the Service Overview Dashboard** for general health assessment
   2. **Use the Error Breakdown Dashboard** when error rates are elevated or specific failures are reported
   3. **Consult the Log-Based Dashboard** for detailed investigation and execution trace analysis

   #### Healthy vs. Problematic States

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

   #### Time Range Recommendations

   * **Real-time monitoring**: Last 15 minutes to 1 hour
   * **Incident investigation**: Last 6-24 hours
   * **Trend analysis**: Last 7-30 days
   * **Capacity planning**: Last 30-90 days
   ```

3. **Verify formatting** matches the existing runbook style
4. **Test all dashboard links** to ensure they are accessible
5. **Review the content** for accuracy and completeness

### Dashboards Documented

1. **Service Overview Dashboard**: https://dashboards.gitlab.net/d/duo-workflow-svc-main/duo-workflow-svc3a-overview
2. **Error Breakdown Dashboard**: https://dashboards.gitlab.net/d/duo-workflow-svc-errors-breakdown/f26c27d
3. **Log-Based Dashboard**: https://dashboards.gitlab.net/d/3d9c7954-2669-4782-9206-b714c8a589fa/dws-logbased-dashboard

### Reviewer Checklist

- [ ] Dashboard links are correct and accessible
- [ ] Documentation follows the existing runbook formatting style
- [ ] Content is consistent with the AI Gateway runbook pattern
- [ ] All three dashboards are documented with appropriate detail
- [ ] Usage guidelines are clear and actionable
- [ ] Healthy vs. problematic state indicators are accurate
- [ ] Integration with existing monitoring tools is properly referenced
- [ ] No sensitive information is exposed in the documentation

### Related Issues

Closes: #1654

### Additional Context

This documentation was created to address issue #1654, which requested documentation of the three dashboards actively used by the Agent Foundations team. The documentation follows the pattern established in the AI Gateway runbook and provides practical guidance on when and how to use each dashboard for monitoring and troubleshooting the Duo Workflow Service.

The content has been prepared in the `ai-assist` repository at `docs/runbook_dashboard_documentation.md` and can be directly copied into the `gitlab-com/runbooks` repository as outlined in the integration instructions above.

---

/label ~"documentation" ~"runbook" ~"duo-workflow-service"
/assign @agent-foundations-team
