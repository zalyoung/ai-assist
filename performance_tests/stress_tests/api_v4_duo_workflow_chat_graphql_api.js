/*global __ENV : true */
/*
@endpoint: `POST /api/graphql`
@description: GraphQL endpoint to begin a Duo Agent workflow for Chat using k6 scenarios.
  This test can run both real LLM responses and mocked responses based on scenario configuration.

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
  Optionally, set `MOCKED_GOAL_FILE` to specify a custom goal file (default: goals/summarize_issue_check_implementation.txt)

  This ends up using workhorse to proxy requests to Rails. No other executor: https://handbook.gitlab.com/handbook/engineering/architecture/design-documents/duo_workflow/#from-the-gitlab-web-ui-without-a-separate-executor

@stressed_components: Duo Workflow Service, Postgres, Rails
*/

import createDuoWorkflowChatTest from "./lib/duo_workflow_chat_base.js";
// import { open } from 'k6/experimental/fs';
import { SharedArray } from 'k6/data';

// Test configuration - use env var to determine which test to run
const scenarioType = __ENV.SCENARIO_TYPE || 'mocked_llm';
const projectId = __ENV.AI_DUO_WORKFLOW_PROJECT_ID;
const gitlabURL = __ENV.ENVIRONMENT_URL || 'http://gdk.test:3000';
const goalFile = __ENV.MOCKED_GOAL_FILE || 'goals/summarize_issue_check_implementation.txt';
const loadScenario = __ENV.LOAD_SCENARIO || 'default';

let mockedGoalContent;
if (scenarioType === 'mocked_llm') {
  const data = new SharedArray('goals', function () {
    const rawContent = open(goalFile);
    const renderedContent = rawContent
        .replace(/\$\{projectId\}/g, projectId)
        .replace(/\$\{gitlabURL\}/g, gitlabURL);
    return [renderedContent];
  });

  mockedGoalContent = data[0];
}

const testConfigs = {
  real_llm: {
    goal: "I am new to this project. Could you read the project structure and explain it to me?",
    testName: "API - Duo Agent - Chat (Real LLM)",
    scenarioType: 'real_llm'
  },
  mocked_llm: {
    goal: mockedGoalContent,
    testName: "API - Duo Agent - Chat (Mocked Responses)",
    scenarioType: 'mocked_llm'
  }
};

// Get configuration for the selected scenario
const config = testConfigs[scenarioType];
if (!config) {
  throw new Error(`Unknown scenario type: ${scenarioType}. Valid options: real_llm, mocked_llm`);
}

const scenarios = {
  // Default: Moderate sustained load
  default: {
    sustain_40: {
      executor: 'constant-vus',
      vus: 40,
      duration: '5m',
      gracefulStop: '2m',
    },
  },

  single: {
    single: {
      executor: 'constant-vus',
      vus: 1,
      duration: '20s',
      gracefulStop: '5m',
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
      gracefulStop: '2m',
    },
  },

  // Sustained 50 concurrent workflows
  sustained_50: {
    sustained_load: {
      executor: 'constant-vus',
      vus: 50,
      duration: '10m',
      gracefulStop: '2m',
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
      gracefulStop: '2m',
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

export default createDuoWorkflowChatTest(config);
