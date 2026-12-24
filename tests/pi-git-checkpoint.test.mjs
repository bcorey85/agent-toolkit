import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';

import gitCheckpoint from '../pi/.pi/agent/extensions/git-checkpoint.ts';

async function withCheckpointSession(exercise) {
  const scratchPrefix = join(tmpdir(), 'pi-git-checkpoint-');
  const cwd = mkdtempSync(scratchPrefix);
  const env = {
    PATH: process.env.PATH,
    HOME: cwd,
    GIT_CONFIG_NOSYSTEM: '1',
    GIT_AUTHOR_NAME: 'test',
    GIT_AUTHOR_EMAIL: 'test@example.com',
    GIT_COMMITTER_NAME: 'test',
    GIT_COMMITTER_EMAIL: 'test@example.com',
  };
  const git = (...args) => execFileSync('git', args, { cwd, env });
  const file = join(cwd, 'tracked.txt');
  const write = (text) => writeFileSync(file, text);
  try {
    git('init', '--quiet');
    write('committed\n');
    git('add', 'tracked.txt');
    git('commit', '--quiet', '-m', 'first');
    write('before the prompt\n');

    const handlers = new Map();
    const notices = [];
    const exec = async (command, args) => {
      const { status, stdout, stderr } = spawnSync(command, args, { cwd, env, encoding: 'utf8' });
      return { code: status, stdout, stderr };
    };
    gitCheckpoint({ on: (event, handler) => handlers.set(event, handler), exec });
    const ctx = {
      hasUI: true,
      sessionManager: { getBranch: () => [{ type: 'message', id: 'u1', message: { role: 'user' } }] },
      ui: {
        select: async (_title, options) => options.find((option) => option.startsWith('Yes')),
        notify: (_message, level) => notices.push(level),
      },
    };
    const fire = async (name, event = {}) => handlers.get(name)?.({ type: name, ...event }, ctx);

    await fire('tool_call');
    write('after the first tool\n');
    await fire('tool_call');
    await fire('agent_end');
    git('checkout', '--quiet', '--', 'tracked.txt');

    const fork = () => fire('session_before_fork', { entryId: 'u1' });
    const read = () => readFileSync(file, 'utf8');
    await exercise({ fork, write, read, notices });
  } finally {
    rmSync(cwd, { recursive: true, force: true });
  }
}

test('a fork restores the files as they were before the prompt ran its first tool', async () => {
  await withCheckpointSession(async ({ fork, read }) => {
    await fork();
    assert.equal(read(), 'before the prompt\n');
  });
});

test('a restore that git refuses is reported as an error, not as a success', async () => {
  await withCheckpointSession(async ({ fork, write, notices }) => {
    write('conflicting local edit\n');
    await fork();
    assert.deepEqual(notices, ['error']);
  });
});
