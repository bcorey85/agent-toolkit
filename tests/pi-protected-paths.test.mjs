import assert from 'node:assert/strict';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import test from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';

test('ordinary Pi write blocks a nested PEM path before creating it', async () => {
  const install = join(homedir(), '.pi/agent/install');
  const version = readFileSync(join(install, 'current-version'), 'utf8').trim();
  const sdk = join(install, 'releases', version, 'node_modules/@earendil-works/pi-coding-agent');
  const guard = fileURLToPath(new URL('../pi/.pi/agent/extensions/protected-paths.ts', import.meta.url));
  const scratchPrefix = join(tmpdir(), 'pi-protected-paths-');
  const scratch = mkdtempSync(scratchPrefix);
  const agentDir = join(scratch, 'agent');
  const cwd = join(scratch, 'work');
  const path = 'some/dir/key.pem';
  const targetDir = join(cwd, dirname(path));
  const sdkModule = join(sdk, 'dist/index.js');
  const agentLoopModule = join(dirname(sdk), 'pi-agent-core/dist/agent-loop.js');
  let session;
  try {
    process.env.PI_OFFLINE = '1';
    process.env.PI_CODING_AGENT_DIR = agentDir;
    process.env.JITI_FS_CACHE = 'false';
    mkdirSync(agentDir);
    mkdirSync(targetDir, { recursive: true });
    const { DefaultResourceLoader, SettingsManager, SessionManager, createAgentSession } =
      await import(pathToFileURL(sdkModule));
    const { runToolCall } = await import(pathToFileURL(agentLoopModule));
    const settingsManager = SettingsManager.inMemory();
    const resourceLoader = new DefaultResourceLoader({ cwd, agentDir, settingsManager, additionalExtensionPaths: [guard] });
    await resourceLoader.reload();
    assert.deepEqual(resourceLoader.getExtensions().errors, []);
    ({ session } = await createAgentSession({
      cwd, agentDir, settingsManager, resourceLoader, sessionManager: SessionManager.inMemory(cwd),
    }));
    const toolCall = { type: 'toolCall', id: 'pem-write', name: 'write', arguments: { path, content: 'dummy, not a key\n' } };
    const assistantMessage = { role: 'assistant', content: [toolCall] };
    const { tools } = session.agent.state;
    const result = await runToolCall(toolCall, {
      tools, assistantMessage, context: { tools, messages: [assistantMessage] },
      beforeToolCall: session.agent.beforeToolCall, afterToolCall: session.agent.afterToolCall,
    });
    const reply = result.result.content.map((part) => part.text).join('\n');
    assert.deepEqual(
      { denied: result.isError && reply.includes('TLS key'), created: existsSync(join(cwd, path)) },
      { denied: true, created: false },
    );
  } finally {
    try {
      session?.dispose();
    } finally {
      rmSync(scratch, { recursive: true, force: true });
    }
  }
});
