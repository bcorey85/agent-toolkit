/**
 * Confirm Destructive Actions Extension
 *
 * Prompts for confirmation before destructive session actions (clear, switch, branch).
 * Demonstrates how to cancel session events using the before_* events.
 */

import type { ExtensionAPI, SessionBeforeSwitchEvent } from "@earendil-works/pi-coding-agent";

export default function (pi: ExtensionAPI) {
	pi.on("session_before_switch", async (event: SessionBeforeSwitchEvent, ctx) => {
		if (!ctx.hasUI) return;

		const clearing = event.reason === "new";
		if (!clearing) {
			const hasMessages = ctx.sessionManager.getEntries().some(
				(entry) => entry.type === "message" && entry.message.role === "user",
			);
			if (!hasMessages) return;
		}

		const action = clearing ? "Clear" : "Switch";
		const warning = clearing
			? "This will delete all messages in the current session."
			: "You have messages in the current session. Switch anyway?";
		if (!(await ctx.ui.confirm(`${action} session?`, warning))) {
			ctx.ui.notify(`${action} cancelled`, "info");
			return { cancel: true };
		}
	});

	pi.on("session_before_fork", async (event, ctx) => {
		if (!ctx.hasUI) return;

		const choice = await ctx.ui.select(`Fork from entry ${event.entryId.slice(0, 8)}?`, [
			"Yes, create fork",
			"No, stay in current session",
		]);

		if (choice !== "Yes, create fork") {
			ctx.ui.notify("Fork cancelled", "info");
			return { cancel: true };
		}
	});
}
