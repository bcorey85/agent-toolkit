"""The gate and library functions bash_ast_bench.py compares between an old git ref and the working tree."""

# (module, function, argument kind) per decision probe; the probe is named `<module>.<function>`.
DECISION_PROBES = (
    ("wait_loop_gate", "wait_block_reason", "command"),
    ("wait_loop_gate", "kill_reason", "command"),
    ("wait_loop_gate", "starts_detached_job", "command"),
    ("rg_path_gate", "hanging_rg", "command"),
    ("rg_path_gate", "rewrite_hanging_rg", "command"),
    ("inline_interpreter_hint", "runs_stdin_code", "command"),
    ("inline_interpreter_hint", "runs_inline_code", "command"),
    ("pipe_shell_check", "pipes_into_shell", "command"),
    ("memory_cap_scope", "capped_command", "command"),
    ("memory_cap_scope", "uncapped_test_run", "command"),
    ("memory_cap_scope", "has_full_suite_step", "command"),
    ("check_scan", "command_check_scope", "command_cwd"),
    ("check_scan", "and_step_scopes", "command_cwd"),
    ("check_scan", "runs_whole_check", "command_cwd"),
    ("check_scope", "runs_tests", "command"),
    ("check_runners", "names_test_runner", "command"),
    ("masked_commit_pipelines", "masked_commit_answer", "command"),
    ("git_calls", "git_calls", "command_dot"),
    ("git_commit_calls", "git_commit_dirs", "commit_dirs"),
    ("directory_emptying_deletes", "rm_target_paths", "command_cwd"),
    ("bash_opened_paths", "bash_opened_paths", "command_cwd"),
    ("docker_run_names", "unnamed_docker_runs", "command_cwd"),
    ("land_lane_calls", "script_run_answer", "command_script"),
    ("deferred_push_check", "is_trigger", "command"),
    ("criteria_verdict", "has_pipe", "command"),
    ("suites_on_github", "may_run_locally", "command_cwd"),
)
# An old ref from before a probe was renamed has it only under this name; without it the probe is not compared.
FORMER_NAMES = {
    ("wait_loop_gate", "wait_block_reason"): "deny_reason",
    ("memory_cap_scope", "has_full_suite_step"): "foreground_full_suite",
    ("masked_commit_pipelines", "masked_commit_answer"): "has_masked_commit",
    ("land_lane_calls", "script_run_answer"): "runs_script",
}
SIDE_HOLD_PROBES = frozenset(
    {
        "git_calls.git_calls",
        "git_commit_calls.git_commit_dirs",
        "directory_emptying_deletes.rm_target_paths",
        "masked_commit_pipelines.masked_commit_answer",
        "land_lane_calls.script_run_answer",
    }
)
