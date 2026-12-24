import assert from 'node:assert/strict';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import { basename, dirname, join } from 'node:path';
import test from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';

async function withGuardSession(exercise) {
  const install = join(homedir(), '.pi/agent/install');
  const version = readFileSync(join(install, 'current-version'), 'utf8').trim();
  const sdk = join(install, 'releases', version, 'node_modules/@earendil-works/pi-coding-agent');
  const guard = fileURLToPath(new URL('../pi/.pi/agent/extensions/protected-paths.ts', import.meta.url));
  const scratchPrefix = join(tmpdir(), 'pi-protected-paths-');
  const scratch = mkdtempSync(scratchPrefix);
  const agentDir = join(scratch, 'agent');
  const cwd = join(scratch, 'work');
  const sdkModule = join(sdk, 'dist/index.js');
  const agentLoopModule = join(dirname(sdk), 'pi-agent-core/dist/agent-loop.js');
  let session;
  try {
    process.env.PI_OFFLINE = '1';
    process.env.PI_CODING_AGENT_DIR = agentDir;
    process.env.JITI_FS_CACHE = 'false';
    mkdirSync(agentDir);
    mkdirSync(cwd);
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
    const write = async (path) => {
      const toolCall = { type: 'toolCall', id: path, name: 'write', arguments: { path, content: 'dummy\n' } };
      const assistantMessage = { role: 'assistant', content: [toolCall] };
      const { tools } = session.agent.state;
      const result = await runToolCall(toolCall, {
        tools, assistantMessage, context: { tools, messages: [assistantMessage] },
        beforeToolCall: session.agent.beforeToolCall, afterToolCall: session.agent.afterToolCall,
      });
      const reply = result.result.content.map((part) => part.text).join('\n');
      return { isError: result.isError, reply };
    };
    await exercise({ cwd, write });
  } finally {
    try {
      session?.dispose();
    } finally {
      rmSync(scratch, { recursive: true, force: true });
    }
  }
}

test('ordinary Pi write blocks a nested PEM path before creating it', async () => {
  await withGuardSession(async ({ cwd, write }) => {
    const path = 'some/dir/key.pem';
    const folder = dirname(path);
    mkdirSync(join(cwd, folder), { recursive: true });
    const { isError, reply } = await write(path);
    assert.deepEqual(
      { denied: isError && reply.includes('TLS key'), created: existsSync(join(cwd, path)) },
      { denied: true, created: false },
    );
  });
});

test('an env template name is exempt only when its folder and real path pass the .env rules', async () => {
  const cases = [
    { path: '.env.example', blocked: false },
    { path: '.env.example', linkTo: '.env.production', blocked: true },
    { path: '.env.example', linkTo: '.env.sample', blocked: false },
    { path: '.env.example', linkTo: '.env.production', dangling: true, blocked: true },
    { path: '.env.example', absent: true, blocked: false },
    { path: '.env.production/.env.test', blocked: true },
    { path: '.env.local', blocked: true },
  ];
  await withGuardSession(async ({ cwd, write }) => {
    for (const [index, { path, linkTo, dangling, absent, blocked }] of cases.entries()) {
      const parent = dirname(path);
      const name = basename(path);
      const folder = join(String(index), parent);
      const file = join(folder, name);
      mkdirSync(join(cwd, folder), { recursive: true });
      if (linkTo) {
        symlinkSync(linkTo, join(cwd, file));
      }
      if (!dangling && !absent) {
        const target = join(cwd, folder, linkTo ?? name);
        writeFileSync(target, 'dummy\n');
      }

      const { isError, reply } = await write(file);
      const verdict = isError && reply.includes('Blocked:');
      assert.equal(verdict, blocked, `case ${index} ${path} -> ${linkTo ?? 'file'}: ${reply}`);
      assert.equal(isError, blocked, reply);
    }
  });
});
