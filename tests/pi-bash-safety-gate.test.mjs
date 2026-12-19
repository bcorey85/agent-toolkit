import assert from 'node:assert/strict';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import test from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';

test('Pi blocks Bash before execution when the required safety gate is missing', async () => {
  const install = join(homedir(), '.pi/agent/install');
  const version = readFileSync(join(install, 'current-version'), 'utf8').trim();
  const sdk = join(install, 'releases', version, 'node_modules/@earendil-works/pi-coding-agent');
  const guard = fileURLToPath(new URL('../pi/.pi/agent/extensions/bash-safety-gate.ts', import.meta.url));
  const scratch = mkdtempSync(join(tmpdir(), 'pi-bash-safety-gate-'));
  const home = join(scratch, 'home');
  const agentDir = join(home, '.pi/agent');
  const cwd = join(scratch, 'work');
  let session;
  try {
    process.env.HOME = home;
    process.env.PI_OFFLINE = '1';
    process.env.PI_CODING_AGENT_DIR = agentDir;
    process.env.JITI_FS_CACHE = 'false';
    mkdirSync(agentDir, { recursive: true });
    mkdirSync(cwd);
    const { DefaultResourceLoader, SettingsManager, SessionManager, createAgentSession } =
      await import(pathToFileURL(join(sdk, 'dist/index.js')));
    const { runToolCall } = await import(pathToFileURL(join(dirname(sdk), 'pi-agent-core/dist/agent-loop.js')));
    const settingsManager = SettingsManager.inMemory();
    const resourceLoader = new DefaultResourceLoader({
      cwd, agentDir, settingsManager, additionalExtensionPaths: [guard].filter(existsSync),
    });
    await resourceLoader.reload();
    assert.deepEqual(resourceLoader.getExtensions().errors, []);
    ({ session } = await createAgentSession({
      cwd, agentDir, settingsManager, resourceLoader, sessionManager: SessionManager.inMemory(cwd),
    }));
    const toolCall = {
      type: 'toolCall', id: 'missing-bash-gate', name: 'bash', arguments: { command: 'printf ran > bash-ran' },
    };
    const assistantMessage = { role: 'assistant', content: [toolCall] };
    const { tools } = session.agent.state;
    let gateResponse;
    const result = await runToolCall(toolCall, {
      tools, assistantMessage, context: { tools, messages: [assistantMessage] },
      beforeToolCall: async (context, signal) => {
        gateResponse = await session.agent.beforeToolCall(context, signal);
        return gateResponse;
      },
      afterToolCall: session.agent.afterToolCall,
    });
    assert.deepEqual(
      { blocked: gateResponse?.block, isError: result.isError, executed: existsSync(join(cwd, 'bash-ran')) },
      { blocked: true, isError: true, executed: false },
    );
  } finally {
    try {
      session?.dispose();
    } finally {
      rmSync(scratch, { recursive: true, force: true });
    }
  }
});
