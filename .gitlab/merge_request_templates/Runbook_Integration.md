## What does this merge request do and why?

This merge request integrates Duo Workflow Service dashboard documentation from the ai-assist repository into the gitlab-com/runbooks repository.

The documentation covers three DAP (Duo Agent Platform) dashboards used by the Agent Foundations team:
1. Service Overview Dashboard
2. Error Breakdown Dashboard  
3. Log-Based Dashboard

This documentation was created in response to issue #1654 and provides comprehensive guidance on monitoring the Duo Workflow Service.

## Integration Steps for Runbooks Repository

Follow these steps to integrate the dashboard documentation into the `gitlab-com/runbooks` repository:

### Prerequisites

- Access to the `gitlab-com/runbooks` repository
- Permissions to create merge requests in the runbooks repository
- Familiarity with the runbooks repository structure

### Step 1: Create Directory Structure

In the `gitlab-com/runbooks` repository, create the directory structure for Duo Workflow Service documentation:

```shell
mkdir -p docs/duo-workflow-svc
```

### Step 2: Copy Documentation Content

Copy the content from `docs/duo_workflow_service_dashboards.md` in the ai-assist repository to `docs/duo-workflow-svc/README.md` in the runbooks repository.

You can do this by:

1. Opening the source file: `https://gitlab.com/gitlab-org/modelops/applied-ml/code-suggestions/ai-assist/-/blob/main/docs/duo_workflow_service_dashboards.md`
2. Copying the raw markdown content
3. Creating a new file at `docs/duo-workflow-svc/README.md` in the runbooks repository
4. Pasting the content

### Step 3: Adjust Links and References

Update any relative links in the documentation to work within the runbooks repository structure:

- Update references to `operations.md` to point to the correct location in runbooks
- Ensure all external dashboard URLs remain unchanged
- Verify all cross-references work correctly

### Step 4: Add Navigation Links

Update the runbooks repository's main navigation or index to include a link to the new Duo Workflow Service documentation:

- Add an entry in the main `README.md` or table of contents
- Follow the existing pattern for other service documentation
- Ensure the documentation is discoverable

### Step 5: Create Merge Request

Create a merge request in the `gitlab-com/runbooks` repository with:

**Title**: `Add Duo Workflow Service dashboard documentation`

**Description**: Include the following information:
- Reference to the original issue: `Closes https://gitlab.com/gitlab-org/modelops/applied-ml/code-suggestions/ai-assist/-/issues/1654`
- Summary of the three dashboards being documented
- Link to the source documentation in ai-assist repository
- Any relevant context about the Duo Workflow Service

**Labels**: Add appropriate labels such as:
- `~documentation`
- `~"group::ai framework"`
- `~duo-workflow-service`

### Step 6: Request Review

Request review from the following teams/individuals:

- **Agent Foundations Team**: Primary stakeholders for Duo Workflow Service
  - Tag team members via `@gitlab-org/modelops/applied-ml/code-suggestions/ai-assist`
  - Notify in Slack: `#g_agent_foundations`

- **SRE Team**: For operational documentation review
  - Tag relevant SRE team members
  - Notify in Slack: `#infrastructure-lounge`

- **Technical Writing**: For documentation quality review (optional but recommended)
  - Tag technical writers familiar with runbooks

### Step 7: Address Review Feedback

- Respond to all review comments
- Make necessary adjustments to the documentation
- Ensure all reviewers approve before merging

### Step 8: Merge and Verify

After approval:
1. Merge the MR to the runbooks repository
2. Verify the documentation is accessible at the expected URL
3. Test all dashboard links to ensure they work correctly
4. Update any related documentation that references these dashboards

## Post-Integration Tasks

After successfully integrating the documentation into the runbooks repository:

1. **Update ai-assist repository**: Add a reference in `docs/operations.md` pointing to the runbooks documentation
2. **Notify stakeholders**: Inform the Agent Foundations team that the documentation is now available in runbooks
3. **Close related issues**: Close issue #1654 and any related documentation issues
4. **Update team documentation**: Update any team wikis or internal docs with the new documentation location

## Troubleshooting

### Access Issues

If you don't have access to create the directory or merge request:
- Request access via an access request issue in the runbooks repository
- Contact the Infrastructure team in `#infrastructure-lounge`
- Reach out to your manager for assistance with permissions

### Merge Conflicts

If you encounter merge conflicts:
- Ensure you're working on the latest version of the main branch
- Resolve conflicts by preserving both the existing structure and new content
- Consult with the runbooks maintainers if unsure about conflict resolution

### Review Delays

If reviews are taking longer than expected:
- Follow up in the relevant Slack channels
- Tag reviewers directly in the MR
- Escalate to team leads if necessary for time-sensitive documentation

## Related Documentation

- [Duo Workflow Service Dashboards](../docs/duo_workflow_service_dashboards.md) - Source documentation
- [AI Gateway Runbook](https://gitlab.com/gitlab-com/runbooks/-/blob/master/docs/ai-gateway/README.md) - Similar service documentation
- [Runway Documentation](https://about.gitlab.com/handbook/engineering/infrastructure/platforms/tools/runway/) - Deployment platform

## Merge Request Checklist

- [ ] Directory structure created in runbooks repository
- [ ] Documentation content copied from ai-assist repository
- [ ] Links and references updated for runbooks structure
- [ ] Navigation links added to main runbooks index
- [ ] MR created with appropriate title and description
- [ ] Labels applied to MR
- [ ] Reviews requested from Agent Foundations team
- [ ] Reviews requested from SRE team
- [ ] All review feedback addressed
- [ ] Documentation verified after merge
- [ ] Related issues closed
- [ ] Stakeholders notified

/label ~"group::ai framework"
/label ~documentation
/label ~duo-workflow-service

/assign me
