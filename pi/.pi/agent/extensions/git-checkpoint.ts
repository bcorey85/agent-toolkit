/**
 * Git Checkpoint Extension
 *
 * Creates a git stash checkpoint for each prompt so /fork can restore code state.
 * When forking, offers to restore code to that point in history.
 */

import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

export default function (pi: ExtensionAPI) {
	const checkpoints = new Map<string, Promise<string>>();

	// Keyed by the user message, the entry /fork names; taken before that prompt's first tool can change a file.
	pi.on("tool_call", async (_event, ctx) => {
		const prompt = ctx.sessionManager
			.getBranch()
			.findLast((entry) => entry.type === "message" && entry.message.role === "user");
		if (!prompt) {
			return;
		}

		// An empty ref (clean tree) is stored too, so a later tool call cannot take this prompt's checkpoint.
		if (!checkpoints.has(prompt.id)) {
			// Stored before the await, so a call made meanwhile waits for this stash and takes no second one.
			const stash = pi.exec("git", ["stash", "create"]);
			checkpoints.set(prompt.id, stash.then(({ stdout }) => stdout.trim()));
		}
		await checkpoints.get(prompt.id);
	});

	pi.on("session_before_fork", async (event, ctx) => {
		const ref = await checkpoints.get(event.entryId);
		if (!ref) return;

		if (!ctx.hasUI) {
			// In non-interactive mode, don't restore automatically
			return;
		}

		const choice = await ctx.ui.select("Restore code state?", [
			"Yes, restore code to that point",
			"No, keep current code",
		]);

		if (choice?.startsWith("Yes")) {
			const { code, stderr } = await pi.exec("git", ["stash", "apply", ref]);
			if (code !== 0) {
				ctx.ui.notify(`Code not restored: ${stderr.trim()}`, "error");
				return;
			}
			ctx.ui.notify("Code restored to checkpoint", "info");
		}
	});
}
