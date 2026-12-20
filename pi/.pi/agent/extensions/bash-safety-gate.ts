import { execFile } from "node:child_process";
import { homedir } from "node:os";
import { isAbsolute, join } from "node:path";
import type { ExtensionAPI, ExtensionContext, ToolCallEventResult } from "@earendil-works/pi-coding-agent";

const gateTimeoutMs = 25_000;
const rpcConfirmTimeoutMs = 25_000;
const maxOutputBytes = 64 * 1024;

interface GateOutput {
	stdout: Buffer;
	stderr: Buffer;
	status: number;
}

function runGate(input: string, { cwd, signal }: ExtensionContext): Promise<GateOutput> {
	signal?.throwIfAborted();
	const home = homedir();
	if (!isAbsolute(home)) throw new Error("The home directory is not absolute");
	const executable = join(home, ".claude/scripts/bash-safety-gate.sh");

	return new Promise((resolve, reject) => {
		let stdinComplete = false;
		const child = execFile(executable, [], {
			cwd,
			env: { ...process.env, CLAUDE_PROJECT_DIR: cwd },
			encoding: "buffer",
			maxBuffer: maxOutputBytes,
			killSignal: "SIGKILL",
		}, (error, stdout, stderr) => {
			cleanup();
			if (error && typeof error.code !== "number") {
				reject(error);
			} else if (!stdinComplete) {
				reject(new Error("Gate stdin did not complete"));
			} else {
				resolve({ stdout, stderr, status: error ? Number(error.code) : 0 });
			}
		});
		const stopGate = (error: Error) => {
			cleanup();
			reject(error);
			child.stdin?.destroy();
			child.stdout?.destroy();
			child.stderr?.destroy();
			child.kill("SIGKILL");
		};
		const onAbort = () => stopGate(new Error("Gate check cancelled"));
		const timer = setTimeout(() => stopGate(new Error("Gate timed out")), gateTimeoutMs);
		const cleanup = () => {
			clearTimeout(timer);
			signal?.removeEventListener("abort", onAbort);
		};
		signal?.addEventListener("abort", onAbort, { once: true });

		const stdin = child.stdin;
		if (!stdin) {
			stopGate(new Error("Gate stdin is unavailable"));
			return;
		}
		stdin.once("error", (error) => stopGate(new Error(`Gate stdin failed: ${error.message}`)));
		stdin.once("finish", () => {
			stdinComplete = true;
		});
		stdin.end(input);
	});
}

type GateDecision = { kind: "allow" } | { kind: "deny" | "ask" | "stop"; reason: string };

function readDecision({ stdout, stderr, status }: GateOutput): GateDecision {
	const text = new TextDecoder("utf-8", { fatal: true }).decode(stdout).trim();
	const diagnostic = stderr.toString("utf8").trim();
	const exitFailure: GateDecision | undefined = status !== 0
		? { kind: "deny", reason: diagnostic || `Bash safety gate exited with status ${status}` }
		: undefined;
	if (!text) return exitFailure ?? { kind: "allow" };

	const output: unknown = JSON.parse(text);
	if (!output || typeof output !== "object" || Array.isArray(output)) {
		throw new Error("Expected a gate response object");
	}
	if ("continue" in output) {
		if (typeof output.continue !== "boolean") throw new Error("Invalid gate continue flag");
		if (!output.continue) {
			const stopReason = "stopReason" in output ? output.stopReason : undefined;
			if (stopReason !== undefined && typeof stopReason !== "string") throw new Error("Invalid gate stop reason");
			return { kind: "stop", reason: stopReason || "Stopped by Bash safety gate" };
		}
	}

	let decision: unknown;
	let reason: unknown;
	if ("decision" in output) {
		if (output.decision === "block") decision = "deny";
		else if (output.decision === "approve") decision = "allow";
		else throw new Error("Invalid legacy gate decision");
	}
	if ("reason" in output) reason = output.reason;
	if ("hookSpecificOutput" in output) {
		const specific = output.hookSpecificOutput;
		if (!specific || typeof specific !== "object" || Array.isArray(specific)) {
			throw new Error("Expected a hookSpecificOutput object");
		}
		if ("permissionDecision" in specific) {
			if (decision !== undefined && decision !== specific.permissionDecision) {
				throw new Error("Conflicting Bash safety gate decisions");
			}
			decision = specific.permissionDecision;
		}
		if ("permissionDecisionReason" in specific) reason = specific.permissionDecisionReason;
	}
	if (decision !== "allow" && decision !== "deny" && decision !== "ask") {
		throw new Error("Missing or invalid gate permission decision");
	}
	if (reason !== undefined && typeof reason !== "string") throw new Error("Invalid gate permission reason");

	if (decision === "deny") return { kind: "deny", reason: reason || diagnostic || "Blocked by Bash safety gate" };
	if (exitFailure) return exitFailure;
	if (decision === "ask") return { kind: "ask", reason: reason || "Bash safety gate requires confirmation" };
	return { kind: "allow" };
}

export default function (pi: ExtensionAPI) {
	pi.on("tool_call", async ({ toolName, toolCallId, input }, ctx): Promise<ToolCallEventResult | undefined> => {
		if (toolName !== "bash") return;
		const command = input?.command;
		if (typeof command !== "string" || !command.trim() || command.includes("\0")) {
			return { block: true, reason: "Bash safety gate requires a valid command" };
		}

		try {
			const payload = JSON.stringify({
				session_id: ctx.sessionManager.getSessionId(),
				transcript_path: ctx.sessionManager.getSessionFile() ?? "",
				cwd: ctx.cwd,
				permission_mode: "default",
				hook_event_name: "PreToolUse",
				tool_name: "Bash",
				tool_use_id: toolCallId,
				tool_input: input,
			});
			const decision = readDecision(await runGate(payload, ctx));
			if (decision.kind === "stop") return { block: true, reason: decision.reason, terminate: true };
			if (decision.kind === "deny") return { block: true, reason: decision.reason };
			if (ctx.signal?.aborted) return { block: true, reason: "Bash safety gate check cancelled" };
			if (decision.kind === "allow") return;

			const refusal = { block: true, reason: `Bash command not approved: ${decision.reason}` };
			if (!ctx.hasUI || process.env.HERDR_HEADLESS === "1") return refusal;

			const timeout = ctx.mode === "rpc" ? rpcConfirmTimeoutMs : undefined;
			const approved = await ctx.ui.confirm("Allow Bash command?", decision.reason, { signal: ctx.signal, timeout });
			if (approved === true && !ctx.signal?.aborted) return;
			return refusal;
		} catch (error) {
			const detail = error instanceof Error ? error.message : String(error);
			return { block: true, reason: `Bash safety gate failed: ${detail}` };
		}
	});
}
