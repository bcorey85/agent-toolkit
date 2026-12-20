"""Tests for gate_commands.py: Cargo and JS/TS package command derivation."""

import importlib.util
import json
import pathlib
import sys
import tempfile
import unittest

import toolkit_paths

sys.path.insert(0, str(toolkit_paths.LIB_DIR))
sys.path.insert(0, str(toolkit_paths.CODE_DIR))
import check_scope

module_spec = importlib.util.spec_from_file_location("gate_commands", toolkit_paths.CODE_DIR / "gate_commands.py")
gate_commands = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(gate_commands)

CLIPPY = "cargo clippy --all-targets -- -D warnings"
CRATE_MANIFEST = "--manifest-path crate/Cargo.toml"
CRATE_CLIPPY = f"cargo clippy --all-targets {CRATE_MANIFEST} -- -D warnings"


class GateCommandsTestCase(unittest.TestCase):
    def new_repo(self, repo_files):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        repo = pathlib.Path(folder.name)
        for name, text in repo_files.items():
            (repo / name).parent.mkdir(parents=True, exist_ok=True)
            (repo / name).write_text(text)
        return repo


class CargoCommandsTest(GateCommandsTestCase):
    def test_cargo_tests_are_the_test_target_binary_or_library_of_each_named_rust_file(self):
        repo = self.new_repo(
            {
                "crate/Cargo.toml": '[package]\nname = "crate"\n',
                "crate/src/lib.rs": "",
                "crate/tests/side_streams/main.rs": "",
                "crate/tests/common/.keep": "",
            }
        )
        cases = {
            "crate/tests/side_streams.rs": "cargo test --test side_streams",
            "crate/tests/side_streams/helper.rs": "cargo test --test side_streams",
            "crate/tests/common/mod.rs": "cargo test --tests",
            "crate/src/a/b.rs": "cargo test --lib --bins",
            "crate/src/bin/tool.rs": "cargo test --bin tool",
            "crate/benches/speed.rs": None,
        }
        for path, expected in cases.items():
            with self.subTest(path=path):
                wanted = [CRATE_CLIPPY] + ([f"{expected} {CRATE_MANIFEST}"] if expected else [])

                self.assertEqual(wanted, gate_commands.cargo_commands(repo, [path], derives_tests=True))

    def test_a_phase_that_lists_cargo_test_without_clippy_gets_a_scoped_clippy_first(self):
        repo = self.new_repo({"Cargo.toml": '[package]\nname = "root"\n', "src/lib.rs": ""})
        phase = "**File**: `src/a.rs`\n\n#### Automated Verification:\n\n- [ ] **Tests**: unit - `cargo test --lib`\n"

        commands = gate_commands.derive_gate_commands(repo, phase)

        self.assertEqual(["cargo clippy --lib --bins --tests -- -D warnings", "cargo test --lib"], commands)

    def helper_phase_commands(self, verification_line):
        repo = self.new_repo(
            {"crate/Cargo.toml": '[package]\nname = "crate"\n', "crate/src/lib.rs": "", "crate/tests/common/mod.rs": ""}
        )
        phase = f"**File**: `crate/tests/common/mod.rs`\n\n#### Automated Verification:\n\n{verification_line}\n"
        return gate_commands.derive_gate_commands(repo, phase)

    def test_listed_cargo_commands_behind_wrappers_and_after_a_cd_are_taken(self):
        nextest = "nice -n 19 env CARGO_BUILD_JOBS=4 cargo nextest run --lib -E 'test(orders_total)'"
        check = "taskset -c 0-5 nice -n 19 env CARGO_BUILD_JOBS=4 cargo check --all-targets"
        # A `cd` the phase's author wrote: the gate itself derives no `cd`.
        after_cd = "cd crate && cargo test --test orders"
        cases = [
            (
                "wrappers",
                f"- [ ] Orders total passes: `{nextest}`\n- [ ] Crate builds: `{check}`",
                [f"cargo clippy --tests {CRATE_MANIFEST} -- -D warnings", nextest, check],
            ),
            (
                "cd",
                f"- [ ] Orders test passes: `{after_cd}`",
                [f"cargo clippy --tests {CRATE_MANIFEST} -- -D warnings", after_cd],
            ),
        ]
        for label, verification_line, expected in cases:
            with self.subTest(label):
                commands = self.helper_phase_commands(verification_line)

                self.assertEqual(expected, [command for command in commands if "cargo" in command])

    def test_derived_cargo_commands_are_kept_when_the_listed_command_lists_no_cargo_run(self):
        listed = {
            "a grep for a todo": "git grep -n TODO -- crate/src",
            "a grep that only names cargo": "git grep -n cargo -- crate/src",
        }
        for label, command in listed.items():
            with self.subTest(label):
                commands = self.helper_phase_commands(f"- [ ] No stray text: `{command}`")

                self.assertIn(f"cargo test --tests {CRATE_MANIFEST}", commands)
                self.assertIn(CRATE_CLIPPY, commands)

    def test_cargo_commands_are_merged_per_crate_without_duplicates_and_never_run_a_whole_crate(self):
        repo_files = {}
        for crate in ("one", "two"):
            repo_files[f"{crate}/src/lib.rs"] = ""
            repo_files[f"{crate}/Cargo.toml"] = f'[package]\nname = "{crate}"\n'
        repo = self.new_repo(repo_files)
        paths = ["one/src/a.rs", "two/src/b.rs", "one/src/a.rs", "one/src/lib.rs", "one/Cargo.toml", "one/src/c.rs"]

        commands = gate_commands.cargo_commands(repo, paths, derives_tests=True)

        clippy = "cargo clippy --all-targets --manifest-path {}/Cargo.toml -- -D warnings"
        self.assertEqual(
            [
                clippy.format("one"),
                "cargo test --lib --bins --manifest-path one/Cargo.toml",
                clippy.format("two"),
                "cargo test --lib --bins --manifest-path two/Cargo.toml",
            ],
            commands,
        )

    def test_a_shared_test_helper_change_runs_only_clippy_and_the_all_targets_test(self):
        repo = self.new_repo(
            {"crate/Cargo.toml": '[package]\nname = "crate"\n', "crate/src/lib.rs": "", "crate/tests/common/mod.rs": ""}
        )
        paths = [
            "crate/tests/side_streams.rs",
            "crate/src/a.rs",
            "crate/tests/common/mod.rs",
            "crate/src/bin/tool.rs",
            "crate/tests/orders.rs",
        ]

        commands = gate_commands.cargo_commands(repo, paths, derives_tests=True)

        self.assertEqual([CRATE_CLIPPY, f"cargo test --tests {CRATE_MANIFEST}"], commands)

    def test_a_crate_with_no_library_runs_every_file_under_src_with_bins_once(self):
        repo = self.new_repo(
            {"tool/src/store/.keep": "", "tool/src/main.rs": "", "tool/Cargo.toml": '[package]\nname = "tool"\n'}
        )
        paths = ["tool/src/store/query.rs", "tool/src/store/mod.rs", "tool/src/main.rs"]

        commands = gate_commands.cargo_commands(repo, paths, derives_tests=True)

        self.assertEqual(
            [
                "cargo clippy --all-targets --manifest-path tool/Cargo.toml -- -D warnings",
                "cargo test --bins --manifest-path tool/Cargo.toml",
            ],
            commands,
        )

    def test_a_manifest_alone_or_a_file_outside_src_and_tests_gives_clippy_and_no_test(self):
        repo = self.new_repo({"Cargo.toml": '[package]\nname = "root-crate"\n', "src/.keep": ""})

        commands = gate_commands.cargo_commands(
            repo, ["Cargo.toml", "benches/speed.rs", "build.rs"], derives_tests=True
        )

        self.assertEqual([CLIPPY], commands)

    def test_scoped_clippy_lints_examples_benches_and_build_scripts_as_their_own_targets(self):
        repo = self.new_repo({"crate/Cargo.toml": '[package]\nname = "crate"\n', "crate/src/lib.rs": ""})
        cases = [
            (
                "a changed example and an example folder",
                ["crate/examples/demo.rs", "crate/examples/wide/main.rs"],
                f"cargo clippy --example demo --example wide {CRATE_MANIFEST} -- -D warnings",
            ),
            (
                "a helper folder of examples and benches",
                ["crate/examples/common/helpers.rs", "crate/benches/common/helpers.rs"],
                f"cargo clippy --examples --benches {CRATE_MANIFEST} -- -D warnings",
            ),
            (
                "a build script",
                ["crate/build.rs"],
                f"cargo clippy --lib --bins --tests {CRATE_MANIFEST} -- -D warnings",
            ),
        ]
        for name, paths, expected in cases:
            with self.subTest(name):
                self.assertEqual([expected], gate_commands.scoped_clippy_commands(repo, paths))

    def test_scoped_clippy_merges_the_targets_of_one_crate_into_one_run(self):
        repo = self.new_repo(
            {
                "crate/Cargo.toml": '[package]\nname = "crate"\n',
                "crate/src/lib.rs": "",
                "tool/Cargo.toml": '[package]\nname = "tool"\n',
            }
        )
        paths = [
            "crate/tests/orders.rs",
            "crate/src/a.rs",
            "crate/tests/orders.rs",
            "crate/src/b.rs",
            "crate/tests/side_streams.rs",
            "crate/src/bin/tool.rs",
            "tool/Cargo.toml",
            "notes.md",
        ]

        commands = gate_commands.scoped_clippy_commands(repo, paths)

        self.assertEqual(
            [
                "cargo clippy --test orders --lib --bins --tests --test side_streams --bin tool"
                f" {CRATE_MANIFEST} -- -D warnings",
                "cargo clippy --bins --tests --manifest-path tool/Cargo.toml -- -D warnings",
            ],
            commands,
        )

    def test_a_phase_that_lists_its_own_clippy_gets_no_derived_clippy(self):
        repo = self.new_repo({"crate/Cargo.toml": '[package]\nname = "crate"\n', "crate/src/lib.rs": ""})
        phase = (
            "**File**: `crate/tests/orders.rs`\n\n#### Automated Verification:\n\n"
            "- [ ] Orders lints clean: `cargo clippy --test orders -- -D warnings`\n"
            "- [ ] Orders test passes: `cargo test --test orders`\n"
        )

        commands = gate_commands.derive_gate_commands(repo, phase)

        self.assertEqual(["cargo clippy --test orders -- -D warnings", "cargo test --test orders"], commands)

    def test_a_quoted_cargo_clippy_in_a_listed_command_still_gets_the_scoped_clippy(self):
        repo = self.new_repo({"crate/Cargo.toml": '[package]\nname = "crate"\n', "crate/src/lib.rs": ""})
        phase = (
            "**File**: `crate/tests/orders.rs`\n\n#### Automated Verification:\n\n"
            "- [ ] Orders test passes: `cargo test --test orders -- 'cargo clippy'`\n"
        )

        commands = gate_commands.derive_gate_commands(repo, phase)

        self.assertIn(f"cargo clippy --test orders {CRATE_MANIFEST} -- -D warnings", commands)


class ScriptPackageCommandsTest(GateCommandsTestCase):
    def test_a_tsconfig_with_no_typecheck_script_runs_tsc_and_a_lint_script_runs_eslint(self):
        repo = self.new_repo(
            {
                "pnpm-lock.yaml": "",
                "pkg/package.json": json.dumps({"scripts": {"lint": "eslint ."}, "devDependencies": {"vitest": "1"}}),
                "pkg/tsconfig.json": "{}",
            }
        )
        phase = "**File**: `pkg/src/a.ts`\n"

        commands = gate_commands.derive_gate_commands(repo, phase)

        self.assertEqual(["pnpm -C pkg exec tsc --noEmit", "pnpm -C pkg exec eslint {files:.ts}"], commands[:2])


class PackageBinaryCommandTest(GateCommandsTestCase):
    def test_an_npm_package_in_a_subfolder_has_no_binary_command_but_pnpm_and_yarn_do(self):
        # `npm --prefix <dir> exec` runs the binary in the caller's folder, not <dir>.
        self.assertIsNone(gate_commands.package_binary_command("npm", "pkg", "tsc --noEmit"))
        self.assertEqual(
            "pnpm -C pkg exec tsc --noEmit", gate_commands.package_binary_command("pnpm", "pkg", "tsc --noEmit")
        )
        self.assertEqual(
            "yarn --cwd pkg run tsc --noEmit", gate_commands.package_binary_command("yarn", "pkg", "tsc --noEmit")
        )
        self.assertEqual("npm exec -- tsc --noEmit", gate_commands.package_binary_command("npm", "", "tsc --noEmit"))

    def test_an_npm_subfolder_package_runs_only_through_its_scripts(self):
        package_json = json.dumps(
            {"scripts": {"lint": "eslint .", "test": "vitest"}, "devDependencies": {"vitest": "1"}}
        )
        repo = self.new_repo({"pkg/package.json": package_json, "pkg/tsconfig.json": "{}", "pkg/src/a.ts": ""})

        commands = gate_commands.derive_gate_commands(repo, "**File**: `pkg/src/a.ts`\n")

        self.assertEqual([], [command for command in commands if " exec " in command])


class NestedPackageManagerTest(GateCommandsTestCase):
    def test_a_package_folders_lock_file_picks_its_manager_over_the_roots(self):
        package_json = json.dumps({"devDependencies": {"eslint": "9"}})
        repo = self.new_repo({"pkg/pnpm-lock.yaml": "", "pkg/package.json": package_json, "pkg/src/a.ts": ""})

        commands = gate_commands.derive_gate_commands(repo, "**File**: `pkg/src/a.ts`\n")

        self.assertEqual(["pnpm -C pkg exec eslint {files:.ts}"], commands)


class RootBinaryCommandsTest(GateCommandsTestCase):
    def test_a_root_package_runs_its_binaries_through_a_launcher_the_scope_reader_knows(self):
        package_json = json.dumps({"devDependencies": {"eslint": "9"}})
        cases = {
            "npm": ({}, ["npm exec -- tsc --noEmit", "npm exec -- eslint {files:.ts}"]),
            "pnpm": ({"pnpm-lock.yaml": ""}, ["pnpm exec tsc --noEmit", "pnpm exec eslint {files:.ts}"]),
            "yarn": ({"yarn.lock": ""}, ["yarn run tsc --noEmit", "yarn run eslint {files:.ts}"]),
        }
        for manager, (lock_files, wanted) in cases.items():
            with self.subTest(manager=manager):
                repo = self.new_repo(
                    {**lock_files, "package.json": package_json, "tsconfig.json": "{}", "src/a.ts": ""}
                )

                commands = gate_commands.derive_gate_commands(repo, "**File**: `src/a.ts`\n")

                self.assertEqual(wanted, commands)
                for command in commands:
                    self.assertTrue(check_scope.is_check(command), command)


class FolderFlagCommandsTest(GateCommandsTestCase):
    def test_a_pnpm_package_gets_its_folder_through_pnpm_dash_c(self):
        repo = self.new_repo(
            {
                "pnpm-lock.yaml": "",
                "pkg/package.json": json.dumps({"scripts": {"typecheck": "tsc"}, "devDependencies": {"eslint": "9"}}),
                "pkg/src/a.ts": "",
            }
        )

        commands = gate_commands.derive_gate_commands(repo, "**File**: `pkg/src/a.ts`\n")

        self.assertEqual(["pnpm -C pkg run typecheck", "pnpm -C pkg exec eslint {files:.ts}"], commands)

    def test_an_npm_or_yarn_package_gets_its_own_folder_flag(self):
        package_json = json.dumps({"scripts": {"typecheck": "tsc"}, "devDependencies": {"eslint": "9"}})
        cases = {
            "npm": ({}, ["npm --prefix pkg run typecheck"]),
            "yarn": ({"yarn.lock": ""}, ["yarn --cwd pkg run typecheck", "yarn --cwd pkg run eslint {files:.ts}"]),
        }
        for manager, (lock_files, wanted) in cases.items():
            with self.subTest(manager=manager):
                repo = self.new_repo({**lock_files, "pkg/package.json": package_json, "pkg/src/a.ts": ""})

                commands = gate_commands.derive_gate_commands(repo, "**File**: `pkg/src/a.ts`\n")

                self.assertEqual(wanted, commands)

    def test_no_derived_command_changes_directory_or_chains(self):
        repo = self.new_repo(
            {
                "pkg/package.json": json.dumps({"scripts": {"typecheck": "tsc"}, "devDependencies": {"vitest": "1"}}),
                "pkg/tsconfig.json": "{}",
                "pkg/src/a.ts": "",
                "pkg/src/a.test.ts": "",
                "crate/Cargo.toml": "",
                "crate/src/lib.rs": "",
            }
        )
        phase = "**File**: `pkg/src/a.ts`\n**File**: `crate/src/lib.rs`\n"

        commands = gate_commands.derive_gate_commands(repo, phase)

        self.assertEqual(
            [
                "npm --prefix pkg run typecheck",
                "cargo clippy --all-targets --manifest-path crate/Cargo.toml -- -D warnings",
                "cargo test --lib --bins --manifest-path crate/Cargo.toml",
            ],
            commands,
        )
        for command in commands:
            self.assertNotRegex(command, r"\bcd\b|&&|;", command)

    def test_cargo_commands_name_the_crate_with_a_manifest_path(self):
        repo = self.new_repo({"crate/Cargo.toml": "", "crate/src/lib.rs": ""})

        commands = gate_commands.cargo_commands(repo, ["crate/src/lib.rs"], derives_tests=True)

        self.assertEqual(
            [
                "cargo clippy --all-targets --manifest-path crate/Cargo.toml -- -D warnings",
                "cargo test --lib --bins --manifest-path crate/Cargo.toml",
            ],
            commands,
        )

    def test_a_diff_of_only_non_rust_files_under_a_crate_gives_no_cargo_command(self):
        repo = self.new_repo({"crate/Cargo.toml": "", "crate/scripts/tool.py": "", "crate/README.md": ""})

        commands = gate_commands.cargo_commands(repo, ["crate/scripts/tool.py", "crate/README.md"], derives_tests=True)

        self.assertEqual([], commands)

    def test_a_manifest_change_still_gives_the_crate_clippy(self):
        repo = self.new_repo({"crate/Cargo.toml": ""})

        commands = gate_commands.cargo_commands(repo, ["crate/Cargo.toml"], derives_tests=True)

        self.assertEqual(["cargo clippy --all-targets --manifest-path crate/Cargo.toml -- -D warnings"], commands)

    def test_listed_whole_suite_cargo_test_is_dropped_for_derived_scoped_commands(self):
        repo = self.new_repo({"Cargo.toml": "", "src/lib.rs": ""})
        section = "- **File**: `src/lib.rs`\n- [ ] Suite passes: `cargo test`\n"

        commands = gate_commands.derive_gate_commands(repo, section)

        self.assertNotIn("cargo test", commands)
        self.assertIn("cargo test --lib --bins", commands)


if __name__ == "__main__":
    unittest.main()
