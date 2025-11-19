/*global __ENV : true */
/*
@endpoint: `POST /api/v4/ai/duo_workflows/workflows`
@description: API endpoint to begin a Duo Agent workflow using REST API, then connect via WebSocket to receive messages.
 This test combines REST API workflow initiation with WebSocket-based message retrieval.
 It expects the GitLab instance to have a runner available to act as remote executor.

 For mocked responses, the Duo Workflow Service should be configured with:
 AIGW_MOCK_MODEL_RESPONSES=true
 AIGW_USE_AGENTIC_MOCK=true

 It uses WebSocket connections to receive LLM responses and has thresholds for establishing WebSocket
 connections and for WebSocket session duration.

 The test requires the following environment variables:
 - `ACCESS_TOKEN`: A personal access token with API scope
 - `AI_DUO_WORKFLOW_ROOT_NAMESPACE_ID`: The id of a namespace with Duo Agent Platform enabled
 - `AI_DUO_WORKFLOW_PROJECT_ID`: The id of a project in the above namespace

 Optionally, set `SCENARIO_TYPE=real_llm` for actual LLM responses, otherwise it uses mocked responses by default.

@stressed_components: Duo Workflow Service, Postgres, Rails
*/

import http from "k6/http";
import { check, group, sleep } from "k6";
import { connectWorkflowWebSocket, WORKFLOW_COMPLETE_TIMEOUT } from "./lib/duo_workflow_chat_base.js";

// Test configuration - use env var to determine which test to run
const scenarioType = __ENV.SCENARIO_TYPE || 'mocked_llm';
const gitlabURL = __ENV.ENVIRONMENT_URL || 'http://gdk.test:3000';
const goalFile = __ENV.MOCKED_GOAL_FILE || 'goals/summarize_issue_check_implementation.txt';
const loadScenario = __ENV.LOAD_SCENARIO || 'default';

const testConfigs = {
  real_llm: {
    goal: "I am new to this project. Could you read the project structure and explain it to me?",
    testName: "API - Duo Agent - Chat Remote Executor (Real LLM)",
    scenarioType: 'real_llm'
  },
  mocked_llm: {
    goal: `
{% set projectId = 1000001 %}

Test large file creation.
<responses>
<response latency_ms='2000' stream='true' chunk_delay_ms='50' file='performance_tests/stress_tests/fixtures/create_large_python_file_tool_call.txt' />
<response>File created successfully!</response>
</responses>
`,
//     goal: `
// {% set projectId = 1000001 %}

// Test file creation.
// <responses>
// <response latency_ms='2000' stream='true' chunk_delay_ms='50' file='performance_tests/stress_tests/fixtures/create_file_tool_call.txt' />
// <response>File created successfully!</response>
// </responses>
// `,
//     goal: `
// Test the software development workflow.

// <response>
//   Reading README.md file to understand the project.
//   <tool_calls>[{"name": "read_file", "args": {"file_path": "README.md"}}]</tool_calls>
// </response>
// <response>
// All done
// </response>
// `,
    testName: "API - Duo Agent - Chat Remote Executor (Mocked Responses)",
    scenarioType: 'mocked_llm'
  }
};

// Get configuration for the selected scenario
const config = testConfigs[scenarioType];
if (!config) {
  throw new Error(`Unknown scenario type: ${scenarioType}. Valid options: real_llm, mocked_llm`);
}

const GRACEFUL_STOP_DURATION = '1m';

const scenarios = {
  // Default: Moderate sustained load
  default: {
    sustain_40: {
      executor: 'constant-vus',
      vus: 40,
      duration: '5m',
      gracefulStop: GRACEFUL_STOP_DURATION,
    },
  },

  single: {
    single: {
      executor: 'constant-vus',
      vus: 1,
      duration: '20s',
      gracefulStop: GRACEFUL_STOP_DURATION,
    },
  },


  // Production reproduction: Ramp from 12% to 86% over 8-9 minutes
  // Requires extreme_memory_stress_test.txt goal
  // Expected: 50 VUs × 138MB = 6.9GB (86% of 8GB)
  production_ramp: {
    production_pattern: {
      executor: 'ramping-vus',
      startVUs: 5,
      stages: [
        { duration: '1m', target: 5 },   // Baseline: ~12% (5 × 138MB = 690MB)
        { duration: '1m', target: 10 },  // 24% (1.4GB)
        { duration: '1m', target: 15 },  // 36% (2.1GB)
        { duration: '1m', target: 20 },  // 48% (2.8GB)
        { duration: '1m', target: 30 },  // 60% (4.1GB)
        { duration: '1m', target: 40 },  // 72% (5.5GB)
        { duration: '2m', target: 50 },  // 86% (6.9GB) - ramp to peak
        { duration: '5m', target: 50 },  // Hold at peak
        { duration: '2m', target: 0 },   // Ramp down
      ],
      gracefulStop: GRACEFUL_STOP_DURATION,
    },
  },

  // Sustained 50 concurrent workflows
  sustained_50: {
    sustained_load: {
      executor: 'constant-vus',
      vus: 50,
      duration: '10m',
      gracefulStop: GRACEFUL_STOP_DURATION,
    },
  },

  // Spike test: Sudden jump to 120% capacity
  spike: {
    spike_test: {
      executor: 'ramping-vus',
      startVUs: 5,
      stages: [
        { duration: '1m', target: 5 },
        { duration: '30s', target: 70 },  // Spike to 120% (9.7GB - will OOM)
        { duration: '2m', target: 70 },
        { duration: '1m', target: 5 },
      ],
      gracefulStop: GRACEFUL_STOP_DURATION,
    },
  },
};

// Select scenario based on env var or use default
export const options = {
  scenarios: scenarios[loadScenario] || scenarios.default,
};

// Commented out scenarios for reference
/*
export const options = {
  scenarios: {
    sustain_45_requests: {
      executor: 'constant-vus',
      vus: 40,
      duration: '5m',
      gracefulStop: '1m',
    },
    sustain: {
      executor: 'constant-arrival-rate',
      rate: 4,
      timeUnit: '1s',
      duration: '20s',
      preAllocatedVUs: 101,
      gracefulStop: '5m',
    },
    ramp_up: {
      executor: 'ramping-arrival-rate',
      startRate: 1,
      timeUnit: '1s',
      preAllocatedVUs: 1000,
      stages: [
        { target: 10, duration: '10m' },
        { target: 1, duration: '10m' },
      ],
      gracefulStop: '5m',
    },
    single: {
      executor: 'constant-vus',
      vus: 1,
      duration: '20s',
      gracefulStop: '5m',
    },
    s40: {
      executor: 'constant-vus',
      vus: 40,
      duration: '40s',
      gracefulStop: '1m',
    },
    s45: {
      executor: 'constant-vus',
      vus: 45,
      startTime: '1m',
      duration: '40s',
      gracefulStop: '1m',
    },
    s200: {
      executor: 'constant-vus',
      vus: 200,
      duration: '10m',
      gracefulStop: '1m',
    },
    ramp_30_to_60_5m: {
      executor: 'ramping-vus',
      startVUs: 30,
      stages: [
        { duration: '5m', target: 60 },
      ],
      gracefulStop: '5m',
    },
    ramp_60_to_100_5m: {
      executor: 'ramping-vus',
      startVUs: 60,
      stages: [
        { duration: '5m', target: 100 },
      ],
      gracefulStop: '5m',
    },
    ramp_190_to_300_5m: {
      executor: 'ramping-vus',
      startVUs: 190,
      stages: [
        { duration: '5m', target: 300 },
      ],
      gracefulStop: '5m',
    },
  },
};
*/


function logDebug(...args) {
  if (__ENV.DEBUG === 'true') {
    console.log(...args);
  }
}

function logError(...args) {
  console.error(...args);
}

export default function () {
  const { goal, testName = "API - Duo Agent - Chat Remote Executor", scenarioType } = config;

  // Access token logic - For consistency with tests run via Gitlab Performance Tool, check AI_ACCESS_TOKEN
  // otherwise fall back to the token from ACCESS_TOKEN (used for most other performance tests)
  const access_token = __ENV.AI_ACCESS_TOKEN !== null && __ENV.AI_ACCESS_TOKEN !== undefined && __ENV.AI_ACCESS_TOKEN.trim() ? __ENV.AI_ACCESS_TOKEN : __ENV.ACCESS_TOKEN;

  // Add scenario type to group name if provided
  const groupName = scenarioType ? `${testName} [${scenarioType}]` : testName;

  group(groupName, function () {
    // Step 1: Create workflow via REST API
    let params = {
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${access_token}`,
      },
    };

    let body = {
      project_id: __ENV.AI_DUO_WORKFLOW_PROJECT_ID,
      goal: goal,
      start_workflow: true,
      workflow_definition: "software_development",
      allow_agent_to_request_user: false,
      pre_approved_agent_privileges: [1,2,3,4,5],
      agent_privileges: [1,2,3,4,5]
    };

    let response = http.post(
      `${__ENV.ENVIRONMENT_URL}/api/v4/ai/duo_workflows/workflows`,
      JSON.stringify(body),
      params
    );

    if (!check(response, {'is status 201': (r) => r.status === 201})){
      successRate.add(false);
      logError(response);
      return;
    }

    const checkOutput = check(response, {
      'verify that a workload id was provided for created job': (r) => r.json().workload.id !== undefined,
      'verify response has a created status': (r) => r.json().status == "created"
    });

    if (!checkOutput) {
      successRate.add(false);
      logError(response);
      return;
    }

    // Extract workflow ID from REST API response
    const workflowId = response.json().id;
    logDebug(`Created workflow with ID: ${workflowId}`);

    // Step 2: Poll workflow status until it's no longer in CREATED state
    const workflowGid = `gid://gitlab/Ai::DuoWorkflows::Workflow/${workflowId}`;
    const statusQuery = {
      query: `query getDuoWorkflowEvents($workflowId: AiDuoWorkflowsWorkflowID!) {
        duoWorkflowEvents(workflowId: $workflowId) {
          nodes {
            checkpoint
            errors
            workflowGoal
            workflowStatus
          }
        }
        duoWorkflowWorkflows(workflowId: $workflowId) {
          nodes {
            id
            status
          }
        }
      }`,
      variables: {
        workflowId: workflowGid
      }
    };

    let workflowReady = false;
    let pollAttempts = 0;
    const maxPollAttempts = 30;
    const pollInterval = 1000; // 1s between polls

    sleep(30); // It takes at least 30 seconds for a workflow to start running in a remote executor

    while (!workflowReady && pollAttempts < maxPollAttempts) {
      const statusResponse = http.post(
        `${__ENV.ENVIRONMENT_URL}/api/graphql`,
        JSON.stringify(statusQuery),
        params
      );

      if (statusResponse.status === 200) {
        const statusData = statusResponse.json();
        const workflows = statusData.data?.duoWorkflowWorkflows?.nodes;

        if (workflows && workflows.length > 0) {
          const currentStatus = workflows[0].status;
          logDebug(`Workflow status (attempt ${pollAttempts + 1}): ${currentStatus}`);

          if (currentStatus === 'RUNNING') {
            workflowReady = true;
            logDebug('Workflow is running, proceeding to WebSocket connection');
          }
        }
      }

      if (!workflowReady) {
        pollAttempts++;
        if (pollAttempts < maxPollAttempts) {
          sleep(pollInterval / 1000);
        }
      }
    }

    if (!workflowReady) {
      logError(`Workflow did not start after ${maxPollAttempts} attempts`);
      check(null, {
        'workflow started processing': () => false
      });
      return;
    }

    // Step 3: Connect to WebSocket to receive messages
    connectWorkflowWebSocket({
      workflowId: workflowId,
      goal: "",
      accessToken: access_token,
      workflowDefinition: "software_development",
      timeout: WORKFLOW_COMPLETE_TIMEOUT
    });
  });
}
