/**
 * Protected Paths Extension
 *
 * Blocks read, write, and edit operations on sensitive files.
 * Rules extracted from Claude Code's bash-safety-gate, block-credential-read,
 * and write-edit-safety-gate hooks.
 */

import { type ExtensionAPI, getAgentDir } from "@earendil-works/pi-coding-agent";
import { lstatSync, realpathSync, statSync } from "node:fs";
import { createRequire } from "node:module";
import { homedir } from "node:os";
import { basename, dirname, isAbsolute, join, resolve, sep } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const HASHLINE_EXTENSION = "@piex-dev/hashline";
const HASHLINE_PARSER = "@oh-my-pi/hashline";

interface HashlineParser {
	parse(input: string, options: { cwd: string }): {
		sections: readonly {
			path: string;
			fileHash?: string;
			parse(): { edits: readonly unknown[]; fileOp?: { kind: "rem" } | { kind: "move"; dest: string } };
		}[];
	};
}

async function loadHashlineParser(pi: ExtensionAPI): Promise<HashlineParser> {
	const source = pi.getAllTools().find((tool) => tool.name === "edit")?.sourceInfo;
	if (source?.source !== `npm:${HASHLINE_EXTENSION}` || source.scope !== "user" || source.origin !== "package") {
		throw new Error("The active edit tool is not the trusted user Hashline package");
	}

	const agentDir = getAgentDir();
	const modules = realpathSync.native(join(agentDir, "npm", "node_modules"));
	const extensionRoot = join(modules, HASHLINE_EXTENSION);
	const extensionEntry = realpathSync.native(source.path);
	if (!source.baseDir || realpathSync.native(source.baseDir) !== extensionRoot ||
		!extensionEntry.startsWith(extensionRoot + sep)) {
		throw new Error("Unexpected Hashline extension location");
	}

	// Resolve from the registered tool, never from the project or this extension.
	const requireFromHashline = createRequire(extensionEntry);
	const parserEntry = realpathSync.native(requireFromHashline.resolve(`${HASHLINE_PARSER}/input.js`));
	if (!parserEntry.startsWith(join(modules, HASHLINE_PARSER) + sep) &&
		!parserEntry.startsWith(join(extensionRoot, "node_modules", HASHLINE_PARSER) + sep)) {
		throw new Error("Hashline parser is outside the trusted installation");
	}
	const { Patch } = await import(pathToFileURL(parserEntry).href);
	if (typeof Patch?.parse !== "function") throw new Error("Hashline parser has no Patch.parse");
	return Patch;
}

function normalizeHashlineInput(raw: string): string {
	// Match @piex-dev/hashline's normalization before invoking the same parser.
	let input = raw.trim();
	if (input.startsWith("```") && input.endsWith("```")) {
		const lines = input.split("\n");
		if (lines.length > 1) input = lines.slice(1, -1).join("\n").trim();
	}
	return input.replace(/\r\n?/g, "\n").replace(/\n{3,}/g, "\n\n");
}

function resolveNewTarget(target: string): string {
	try {
		return realpathSync.native(target);
	} catch (error) {
		if ((error as NodeJS.ErrnoException).code !== "ENOENT") throw error;
		const parent = dirname(target);
		const name = basename(target);
		if (parent === target || name === "." || name === ".." || lstatSync(target, { throwIfNoEntry: false })) {
			throw error;
		}
		return join(resolveNewTarget(parent), name);
	}
}

type HashlineTargetRole = "content-source" | "entry-source" | "move-destination";

// The env templates the Claude credential hooks let through: the suffix must end the name.
const ENV_TEMPLATE_NAME = /(?:^|\/)\.env\.(?:[^/]*\.)?(?:example|sample|template|dist|defaults|schema|test)$/i;

function compileProtectedPattern(pattern: string, home: string): (filePath: string) => boolean {
	const recursive = pattern.startsWith("**/");
	const atHome = pattern.startsWith("~/");
	const path = pattern.replace(/^(?:\*\*|~)\//, "");
	if (!/^(?:[\w.-]+\/)*[\w.*-]+$/.test(path) || path.includes("**") ||
		path.split("/").some((part) => part === "." || part === "..") ||
		(atHome && path.includes("*")) ||
		(!recursive && !atHome && (path.includes("/") || !path.includes("*")))) {
		throw new Error(`Unsupported protected path rule: ${pattern}`);
	}
	if (atHome) {
		const rawTarget = `${home}/${path}`;
		const target = join(home, path).split(sep).join("/");
		return (filePath) => filePath === rawTarget || filePath === target;
	}

	const glob = path.replaceAll(".", "\\.").replaceAll("*", "[^/]*");
	const matcher = new RegExp(`(?:^|/)${glob}$`);
	// Keep historical literal-prefix and directory-descendant denials alongside the glob.
	const prefix = recursive ? `/${path.replace(/\/?\*$/, "")}` : undefined;
	return (filePath) => matcher.test(filePath) || (prefix !== undefined && `/${filePath}`.includes(prefix));
}

export default function (pi: ExtensionAPI) {
	const protectedPatterns: { pattern: string; label: string; exempt?: RegExp }[] = [
		// === SSH & TLS ===
		{ pattern: "**/.ssh/*", label: "SSH" },
		{ pattern: "**/*.pem", label: "TLS key" },
		{ pattern: "**/*.key", label: "TLS key" },
		{ pattern: "**/*.p12", label: "TLS key" },
		{ pattern: "**/*.pfx", label: "TLS key" },

		// === Cloud credentials ===
		{ pattern: "**/.aws/credentials", label: "AWS credentials" },
		{ pattern: "**/.aws/config", label: "AWS config" },
		{ pattern: "**/.kube/config", label: "Kube config" },
		{ pattern: "**/.kube/*", label: "Kube config" },
		{ pattern: "**/.config/gcloud/*", label: "GCP credentials" },
		{ pattern: "**/.gcloud/*", label: "GCP credentials" },
		{ pattern: "**/.azure/*", label: "Azure credentials" },
		{ pattern: "**/.docker/config.json", label: "Docker config" },
		{ pattern: "**/*credentials.json", label: "Cloud credentials" },
		{ pattern: "**/*service_account.json", label: "Service account" },
		{ pattern: "**/*application_default_credentials.json", label: "GCP ADC" },

		// === Package manager credentials ===
		{ pattern: "**/.npmrc", label: "npm config" },
		{ pattern: "**/.pypirc", label: "PyPI config" },
		{ pattern: "**/.gem/credentials", label: "Gem credentials" },
		{ pattern: "**/.nuget/NuGet.Config", label: "NuGet config" },

		// === Git ===
		{ pattern: "**/.git-credentials", label: "Git credentials" },
		{ pattern: "**/.gitconfig.local", label: "Git local config" },

		// === GPG ===
		{ pattern: "**/.gnupg/*", label: "GPG keyring" },

		// === Environment / secrets ===
		{ pattern: "**/.env", label: ".env file", exempt: ENV_TEMPLATE_NAME },
		{ pattern: "**/.envrc", label: ".envrc file" },
		{ pattern: "**/.env.*", label: ".env file", exempt: ENV_TEMPLATE_NAME },
		{ pattern: "*.env", label: ".env file" },

		// === Misc credentials ===
		{ pattern: "**/.netrc", label: ".netrc" },
		{ pattern: "**/.boto", label: "boto config" },
		{ pattern: "**/.s3cfg", label: "s3cfg" },
		{ pattern: "**/.vault-token", label: "Vault token" },
		{ pattern: "**/.htpasswd", label: "htpasswd" },
		{ pattern: "**/.dev.vars", label: "dev vars" },
		{ pattern: "**/token.json", label: "token file" },

		// === Shell history ===
		{ pattern: "**/.bash_history", label: "bash history" },
		{ pattern: "**/.zsh_history", label: "zsh history" },
		{ pattern: "**/.sh_history", label: "sh history" },

		// === GitHub CLI ===
		{ pattern: "**/.config/gh/hosts.yml", label: "gh auth config" },

		// === Terraform ===
		{ pattern: "**/*.tfstate", label: "Terraform state" },
		{ pattern: "**/*.tfstate.*", label: "Terraform state" },

		// === Local overrides (secrets not in dotfiles repo) ===
		{ pattern: "~/.zshrc.local", label: "Local zshrc" },
		{ pattern: "~/.gitconfig.local", label: "Local gitconfig" },

		// === Harness configs ===
		{ pattern: "~/.pi/agent/auth.json", label: "Pi auth" },
		{ pattern: "~/.claude/settings.json", label: "Claude settings" },
		{ pattern: "~/.claude/settings.local.json", label: "Claude local settings" },
		{ pattern: "~/.config/opencode/opencode.json", label: "OpenCode config" },
		{ pattern: "~/.config/opencode/opencode.jsonc", label: "OpenCode config" },
	];

	function checkHashlineTarget(
		filePath: string,
		cwd: string,
		role: HashlineTargetRole,
		checkProtected: (path: string) => void,
	): void {
		if (!filePath) throw new Error("Empty normalized Hashline target");
		const mustExist = role !== "move-destination";

		// Hashline parses with ctx.cwd but its filesystem opens relative paths from process.cwd().
		const canonicalTargets = new Set<string>();
		const directoryEntries = new Set<string>();
		for (const base of new Set([cwd, process.cwd()])) {
			// Do not collapse `..` before resolving filesystem links.
			const target = isAbsolute(filePath) ? filePath : `${base}${sep}${filePath}`;
			checkProtected(target);
			checkProtected(resolve(target));
			const canonical = mustExist ? realpathSync.native(target) : resolveNewTarget(target);
			checkProtected(canonical);
			if (role !== "content-source") {
				// Removal and moves can affect the directory entry without following its final symlink.
				const parent = resolveNewTarget(dirname(target));
				const entry = join(parent, basename(target));
				checkProtected(entry);
				directoryEntries.add(entry);
			}
			if (mustExist && !statSync(canonical).isFile()) throw new Error(`Not a file: "${filePath}"`);
			canonicalTargets.add(canonical);
		}
		if (canonicalTargets.size !== 1 || directoryEntries.size > 1) {
			throw new Error(`Ambiguous Hashline target across working directories: "${filePath}"`);
		}
	}

	pi.on("tool_call", async ({ toolName, input }, ctx) => {
		if (toolName !== "read" && toolName !== "write" && toolName !== "edit") return;
		try {
			const home = process.env.HOME;
			if (!home || !isAbsolute(home)) throw new Error("Protected path rules require an absolute home directory");
			if (!statSync(home, { throwIfNoEntry: false })?.isDirectory()) {
				throw new Error("Protected path rules require an existing home directory");
			}
			if (!Array.isArray(protectedPatterns) || !protectedPatterns.length) throw new Error("No protected path rules available");
			const rules = Array.from(protectedPatterns, ({ pattern, label, exempt }) => {
				if (typeof pattern !== "string" || typeof label !== "string" || !label.trim()) {
					throw new Error("Invalid protected path rule");
				}
				const protects = compileProtectedPattern(pattern, home);
				// An exemption covers the final name only, never the folders above it.
				const matcher = (filePath: string) => {
					const judged = exempt?.test(filePath) ? dirname(filePath) : filePath;
					return protects(judged);
				};
				return { matcher, label };
			});

			const checkProtected = (filePath: string): void => {
				if (filePath.includes("\0")) throw new Error("Invalid file path");
				const path = filePath.replace(/^~/, () => home);
				const candidates = [path];
				// A template name can be a link to a real secrets file, so where it leads must pass too.
				if (isAbsolute(path) && ENV_TEMPLATE_NAME.test(path.split(sep).join("/"))) {
					candidates.push(resolveNewTarget(path));
				}
				for (const candidate of candidates) {
					const rule = rules.find(({ matcher }) =>
						matcher(candidate) || (sep !== "/" && matcher(candidate.split(sep).join("/"))));
					if (rule) throw new Error(`"${filePath}" is protected (${rule.label}). Use a terminal directly.`);
				}
			};

			if ("input" in input && Object.hasOwn(input, "input")) {
				const rawPatch = input.input;
				if (toolName !== "edit" || typeof rawPatch !== "string" || Object.keys(input).some((key) => key !== "input")) {
					throw new Error("Invalid or mixed Hashline arguments");
				}
				const parser = await loadHashlineParser(pi);
				const patch = parser.parse(normalizeHashlineInput(rawPatch), { cwd: ctx.cwd });
				if (patch.sections.length === 0) throw new Error("Hashline patch has no sections");
				for (const section of patch.sections) {
					const { edits, fileOp } = section.parse();
					if (!section.fileHash || (!fileOp && edits.length === 0)) throw new Error("Invalid tagged Hashline section");
					// A missing source can redirect via Hashline's private snapshot store.
					checkHashlineTarget(section.path, ctx.cwd, fileOp ? "entry-source" : "content-source", checkProtected);
					if (fileOp?.kind === "move") checkHashlineTarget(fileOp.dest, ctx.cwd, "move-destination", checkProtected);
				}
				return;
			}

			if (typeof input.path !== "string" || !input.path) throw new Error("A file path is required");
			checkProtected(input.path);

			// Also check the lexical absolute path, without resolving symlinks or trying read-time filename variants.
			let target = input.path.replace(/[\u00A0\u2000-\u200A\u202F\u205F\u3000]/g, " ").replace(/^@/, "");
			if (process.platform === "win32" && !target.includes("\\")) {
				const drivePath = /^\/(?:mnt\/|cygdrive\/)?([a-z])(?:\/(.*))?$/i.exec(target);
				if (drivePath) target = `${drivePath[1].toUpperCase()}:\\${drivePath[2]?.replaceAll("/", "\\") ?? ""}`;
			}
			if (target === "~") {
				target = homedir();
			} else if (target.startsWith("~/") || (process.platform === "win32" && target.startsWith("~\\"))) {
				target = join(homedir(), target.slice(2));
			} else if (target.startsWith("file://")) {
				target = fileURLToPath(target);
			}
			const absolute = isAbsolute(target) ? resolve(target) : resolve(ctx.cwd, target);
			checkProtected(absolute);
		} catch (error) {
			const reason = error instanceof Error ? error.message : String(error);
			return { block: true, reason: `[${toolName}] Blocked: ${reason}` };
		}
	});
}
