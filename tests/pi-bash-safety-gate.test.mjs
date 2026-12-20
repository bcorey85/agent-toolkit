import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import test from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';

async function withBashSafetyGateSession(exercise) {
  const originalHome = homedir();
  const install = join(originalHome, '.pi/agent/install');
  const versionFile = join(install, 'current-version');
  const version = readFileSync(versionFile, 'utf8').trim();
  const sdk = join(install, 'releases', version, 'node_modules/@earendil-works/pi-coding-agent');
  const guardUrl = new URL('../pi/.pi/agent/extensions/bash-safety-gate.ts', import.meta.url);
  const guard = fileURLToPath(guardUrl);
  const temp = tmpdir();
  const scratchPrefix = join(temp, 'pi-bash-safety-gate-');
  const scratch = mkdtempSync(scratchPrefix);
  const home = join(scratch, 'home');
  const agentDir = join(home, '.pi/agent');
  const cwd = join(scratch, 'work');
  const sdkModule = join(sdk, 'dist/index.js');
  const sdkPackages = dirname(sdk);
  const agentLoopModule = join(sdkPackages, 'pi-agent-core/dist/agent-loop.js');
  const sdkUrl = pathToFileURL(sdkModule);
  const agentLoopUrl = pathToFileURL(agentLoopModule);
  const previousEnv = {
    HOME: process.env.HOME,
    PI_OFFLINE: process.env.PI_OFFLINE,
    PI_CODING_AGENT_DIR: process.env.PI_CODING_AGENT_DIR,
    JITI_FS_CACHE: process.env.JITI_FS_CACHE,
  };
  let session;
  try {
    process.env.HOME = home;
    process.env.PI_OFFLINE = '1';
    process.env.PI_CODING_AGENT_DIR = agentDir;
    process.env.JITI_FS_CACHE = 'false';
    mkdirSync(agentDir, { recursive: true });
    mkdirSync(cwd);
    const { DefaultResourceLoader, SettingsManager, SessionManager, createAgentSession } = await import(sdkUrl);
    const { runToolCall } = await import(agentLoopUrl);
    const settingsManager = SettingsManager.inMemory();
    const resourceLoader = new DefaultResourceLoader({
      cwd, agentDir, settingsManager, additionalExtensionPaths: [guard].filter(existsSync),
    });
    await resourceLoader.reload();
    const extensions = resourceLoader.getExtensions();
    assert.deepEqual(extensions.errors, []);
    const sessionManager = SessionManager.inMemory(cwd);
    ({ session } = await createAgentSession({ cwd, agentDir, settingsManager, resourceLoader, sessionManager }));
    await exercise({ home, cwd, session, runToolCall });
  } finally {
    try {
      session?.dispose();
    } finally {
      for (const [name, value] of Object.entries(previousEnv)) {
        if (value === undefined) delete process.env[name];
        else process.env[name] = value;
      }
      rmSync(scratch, { recursive: true, force: true });
    }
  }
}

async function runBashMarkerCall(session, runToolCall, id) {
  const toolCall = {
    type: 'toolCall', id, name: 'bash', arguments: { command: 'printf ran > bash-ran' },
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
  return { gateResponse, result };
}

test('Pi blocks Bash before execution when the required safety gate is missing', async () => {
  await withBashSafetyGateSession(async ({ cwd, session, runToolCall }) => {
    const { gateResponse, result } = await runBashMarkerCall(session, runToolCall, 'missing-bash-gate');
    const marker = join(cwd, 'bash-ran');
    const executed = existsSync(marker);
    assert.deepEqual(
      { blocked: gateResponse?.block, isError: result.isError, executed },
      { blocked: true, isError: true, executed: false },
    );
  });
});

test('Pi blocks Bash before execution when the safety gate explicitly denies it', async () => {
  await withBashSafetyGateSession(async ({ home, cwd, session, runToolCall }) => {
    const wrapperUrl = new URL('../claude/.claude/scripts/bash-safety-gate.sh', import.meta.url);
    const wrapper = fileURLToPath(wrapperUrl);
    const scripts = join(home, '.claude/scripts');
    const tools = join(scripts, 'tools');
    mkdirSync(tools, { recursive: true });
    const gate = join(scripts, 'bash-safety-gate.sh');
    symlinkSync(wrapper, gate);
    const reason = randomUUID();
    const output = JSON.stringify({
      hookSpecificOutput: { permissionDecision: 'deny', permissionDecisionReason: reason },
    });
    const hookPython = join(tools, 'hook-python');
    writeFileSync(hookPython, `cat > /dev/null && printf '%s\\n' '${output}'\n`);

    const { gateResponse, result } = await runBashMarkerCall(session, runToolCall, 'denied-bash-gate');
    const marker = join(cwd, 'bash-ran');
    assert.equal(gateResponse?.reason, reason);
    assert.equal(gateResponse?.block, true);
    assert.equal(result.isError, true);
    assert.equal(existsSync(marker), false);
  });
});
