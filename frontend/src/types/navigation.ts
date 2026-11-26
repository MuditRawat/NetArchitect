import type { BackendScenarioPreset } from '../api/client';

export type PageId =
  | 'overview'
  | 'scenario-planner'
  | 'topology'
  | 'routing'
  | 'ip-subnetting'
  | 'device-configs'
  | 'decision-reports'
  | 'testing';

export type ScenarioPreset = BackendScenarioPreset;
