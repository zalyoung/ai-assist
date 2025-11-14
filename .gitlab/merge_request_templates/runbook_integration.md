# Runbook Integration Guide

This template provides step-by-step instructions for integrating the Duo Workflow Service dashboard documentation into the `gitlab-com/runbooks` repository once the `duo-workflow-svc` runbook is created.

## Prerequisites

- Access to the `gitlab-com/runbooks` repository
- The `docs/duo-workflow-svc/README.md` file must be created in the runbooks repository
- Familiarity with the runbook structure and contribution guidelines

## Integration Steps

### Step 1: Locate the Runbook File

Navigate to the `gitlab-com/runbooks` repository and locate or create the file:

```
docs/duo-workflow-svc/README.md
```

### Step 2: Add Dashboard Documentation Section

Add the following section to the `docs/duo-workflow-svc/README.md` file. The placement should follow the existing runbook structure, typically after the "Service Overview" section and before or within a "Monitoring/Alerting" section.

### Step 3: Markdown Content to Add

Copy and paste the following markdown content into the appropriate location in the runbook:

```markdown
## Monitoring and Dashboards

The Duo Workflow Service provides comprehensive monitoring through multiple dashboards for observability and troubleshooting.

### Available Dashboards

#### Service Overview Dashboard

**URL:** [Service Overview Dashboard](https://dashboards.gitlab.net/d/runway-service/runway3a-runway-service-metrics?var-PROMETHEUS_DS=mimir-runway&var-environment=gprd&var-type=duo-workflow-svc)

Provides a high-level overview of service health and performance metrics including:

- Request rate and throughput
- Latency percentiles (P50, P95, P99)
- Error rates
- Resource utilization (CPU, memory)
- Active gRPC connections

**Use this dashboard for:**

- Daily health checks
- Performance monitoring
- Capacity planning
- Post-deployment verification

#### Error Breakdown Dashboard

**URL:** [Error Breakdown Dashboard](https://dashboards.gitlab.net/d/duo-workflow-errors/duo-workflow-error-breakdown)

Provides detailed analysis of errors by type, frequency, and impact including:

- Error categorization (authentication, LLM failures, timeouts, validation)
- Error frequency trends
- Top error messages
- Error distribution and impact analysis

**Use this dashboard for:**

- Incident investigation
- Error pattern identification
- Bug prioritization
- Post-deployment error monitoring

#### Log-based Dashboard

**URL:** [Log-based Dashboard](https://dashboards.gitlab.net/d/duo-workflow-logs/duo-workflow-log-analysis)

Aggregates and visualizes log data for detailed troubleshooting including:

- Log volume by severity level
- Recent error logs with context
- Workflow execution traces
- Performance timing information

**Use this dashboard for:**

- Deep-dive troubleshooting
- Tracing specific workflow executions
- Debugging integration issues
- Performance bottleneck analysis

### Quick Troubleshooting Guide

**High Error Rate:**

1. Check Error Breakdown Dashboard for common error types
2. Review Log-based Dashboard for recent error messages
3. Verify external dependencies (LLM provider, GitLab API)
4. Check Service Overview Dashboard for resource constraints

**Performance Degradation:**

1. Review latency percentiles on Service Overview Dashboard
2. Check for traffic spikes or increased request volume
3. Examine resource utilization metrics
4. Verify LLM provider response times

**Service Unavailability:**

1. Check Service Overview Dashboard for request rate drops
2. Verify deployment status in [deployment project](https://gitlab.com/gitlab-com/gl-infra/platform/runway/deployments/duo-workflow-svc)
3. Review Error Breakdown Dashboard for connection errors
4. Check Runway infrastructure status via `#f_runway` Slack

### Additional Resources

- [Duo Workflow Service Documentation](https://gitlab.com/gitlab-org/modelops/applied-ml/code-suggestions/ai-assist/-/blob/main/docs/duo_workflow_service.md)
- [Detailed Dashboard Documentation](https://gitlab.com/gitlab-org/modelops/applied-ml/code-suggestions/ai-assist/-/blob/main/docs/duo_workflow_service_dashboards.md)
- [Duo Workflow Troubleshooting Handbook](https://handbook.gitlab.com/handbook/engineering/development/data-science/ai-powered/duo-workflow/troubleshooting/)
- [LangSmith Production Logs](https://smith.langchain.com/o/477de7ad-583e-47b6-a1c4-c4a0300e7aca/projects/p/5409132b-2cf3-4df8-9f14-70204f90ed9b) (requires access)

For issues or questions, contact the Agent Foundations team via `#g_duo_workflow` Slack channel.
```

### Step 4: Update Cross-References

After adding the dashboard documentation to the runbook, update the following files in the `ai-assist` repository:

1. **docs/operations.md** - Update the note about the pending runbook to include the actual link:

   ```markdown
   ## Duo Workflow Service

   Useful links to the Duo Workflow Service [Runbook](https://gitlab.com/gitlab-com/runbooks/-/blob/master/docs/duo-workflow-svc/README.md)

   Dashboard links for monitoring:

   - [Service Overview Dashboard](https://dashboards.gitlab.net/d/runway-service/runway3a-runway-service-metrics?var-PROMETHEUS_DS=mimir-runway&var-environment=gprd&var-type=duo-workflow-svc)
   - [Error Breakdown Dashboard](https://dashboards.gitlab.net/d/duo-workflow-errors/duo-workflow-error-breakdown)
   - [Log-based Dashboard](https://dashboards.gitlab.net/d/duo-workflow-logs/duo-workflow-log-analysis)
   ```

2. **docs/duo_workflow_service_dashboards.md** - Add a reference to the external runbook in the "Related Resources" section.

### Step 5: Verification

After integration, verify:

- [ ] All dashboard links are accessible and working
- [ ] The runbook follows the established structure and style
- [ ] Cross-references between repositories are correct
- [ ] The documentation is discoverable from the main runbook index
- [ ] All Slack channels and contact information are accurate

### Step 6: Announcement

Once the integration is complete, announce the availability of the dashboard documentation:

- Post in `#g_duo_workflow` Slack channel
- Update any relevant handbook pages
- Notify the Agent Foundations team
- Consider adding to team onboarding materials

## Notes

- The dashboard URLs in this template use production environment parameters (`var-environment=gprd`)
- For staging dashboards, replace `gprd` with `gstg` in the URLs
- Ensure that the runbook repository's contribution guidelines are followed
- Consider adding screenshots or embedded dashboard panels if the runbook supports it

## Related Issues

- Original issue: [#1654 - Document DAP dashboards](https://gitlab.com/gitlab-org/modelops/applied-ml/code-suggestions/ai-assist/-/issues/1654)
- Related MR: [!3896 - Add Duo Workflow Service dashboards to operations.md](https://gitlab.com/gitlab-org/modelops/applied-ml/code-suggestions/ai-assist/-/merge_requests/3896)

## Contact

For questions about this integration:

- Agent Foundations team: `#g_duo_workflow` on Slack
- Runbook maintainers: `#f_runway` on Slack
