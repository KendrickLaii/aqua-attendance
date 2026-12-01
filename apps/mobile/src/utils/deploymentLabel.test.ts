import assert from 'node:assert/strict';
import test from 'node:test';
import { appVariant, deploymentLabel } from './deploymentLabel';

test('appVariant defaults to aqua', () => {
  assert.equal(appVariant(undefined), 'aqua');
  assert.equal(appVariant('cpa'), 'cpa');
  assert.equal(appVariant('aqua'), 'aqua');
});

test('deploymentLabel names the two live servers', () => {
  assert.equal(deploymentLabel('http://35.73.36.116/api', 'cpa'), 'CPA');
  assert.equal(deploymentLabel('http://57.180.114.85/api', 'aqua'), '補習社');
});

test('deploymentLabel prefers the host over the build variant', () => {
  assert.equal(deploymentLabel('http://35.73.36.116/api', 'aqua'), 'CPA');
  assert.equal(deploymentLabel('http://57.180.114.85/api', 'cpa'), '補習社');
});

test('deploymentLabel keeps local and the old UAT host distinct', () => {
  assert.equal(deploymentLabel('http://localhost:8000/api', 'cpa'), 'Development');
  assert.equal(deploymentLabel('http://10.0.2.2:8000/api'), 'Development');
  assert.equal(deploymentLabel('http://192.168.1.50:8000/api', 'aqua'), 'Development');
  assert.equal(deploymentLabel('http://3.114.114.143/api', 'cpa'), 'UAT');
});
