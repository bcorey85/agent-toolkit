"""The files a Bash command writes: output redirects, the files a known program writes by its words, and the paths
an inline Python program or executed Python script file opens to write, each with the folder it runs in after scoped
`cd` tracking."""

import os
import re
import typing

import command_file_writes
import command_words
import inline_python_writes
import launched_command
from bash_ast import parse_bash, unquote_word, walk_scoped
from bash_ast_nodes import _walk
from bash_ast_walk import UNREAD_DIRECTORY
from bash_ast_words import command_words as ast_command_words

_HOME_PREFIXES = ("~/", "$HOME/", "${HOME}/")
_INDIRECT_MV_WRAPPERS = frozenset({"sudo", "doas", "uv", "poetry", "pipenv"})
_MAX_SCRIPT_BYTES = 512 * 1024
_CONDITIONAL_KINDS = frozenset(
    {"if_statement", "case_statement", "for_statement", "c_style_for_statement", "while_statement", "until_statement"}
)
_STDOUT_FDS = frozenset({"", "1", "&"})
_VARIABLE_WORD = re.compile(r"\$(?:\{(\w+)\}|(\w+))")
_REDIRECT_START = re.compile(r"^\s*(?:\d+|&)?(<<<|<<-?|&>>|&>|>>|>\||>&|<&|<>|<|>)")
_HEREDOC_TOKEN = re.compile(r"\\([$\\`\n])|\$(?:\{(\w+)\}|(\w+))")


class FileWrite(typing.NamedTuple):
    target: str
    raw_target: str
    directory: str
    source_name: str = ""
    program: str = ""
    source: str = ""
    raw_source: str = ""
    start: int = -1
    direct: bool = False
    script: str = ""


class _Heredoc(typing.NamedTuple):
    text: str
    quoted: bool


class _OutputRedirect(typing.NamedTuple):
    start: int
    fd: str
    operator: str
    target: str
    raw_target: str


class _RedirectInfo(typing.NamedTuple):
    heredocs: dict
    piped_heredocs: dict
    output_redirects: dict
    input_redirects: dict


class _WalkContext(typing.NamedTuple):
    info: _RedirectInfo
    conditionals: set
    virtual_files: "_VirtualFiles"
    handled_redirects: set


def _joined_write_path(target, raw_target, directory):
    for prefix in _HOME_PREFIXES:
        if raw_target.startswith(prefix):
            rest = raw_target[len(prefix) :]
            if command_words.UNREAD_FOLDER.search(rest):
                return None
            return os.path.join(os.path.expanduser("~"), rest)
    if command_words.UNREAD_FOLDER.search(raw_target):
        return None
    if not os.path.isabs(target) and UNREAD_DIRECTORY in directory:
        return None
    return os.path.join(directory, target)


def resolve_write_path(target, raw_target, directory):
    """The real absolute path of `target` in `directory`, or None when `raw_target` or a relative `directory` holds
    an unread expansion."""
    joined = _joined_write_path(target, raw_target, directory)
    return os.path.realpath(joined) if joined is not None else None


def resolve_parent_path(target, raw_target, directory):
    """The absolute path of `target` in `directory` with symlinks resolved in parent folders only, keeping the leaf
    entry name intact (so a symlink destination like `.env -> safe.txt` still reports `.env`)."""
    joined = _joined_write_path(target, raw_target, directory)
    if joined is None:
        return None
    if target.endswith("/"):
        return os.path.realpath(joined)
    norm = os.path.normpath(joined)
    parent, leaf = os.path.split(norm)
    if not leaf or leaf in (".", ".."):
        return os.path.realpath(norm)
    return os.path.join(os.path.realpath(parent), leaf)


def resolved_write_target(write):
    """The real destination path of `write` (putting a copy/move's `source_name` inside a folder target), or None."""
    path = resolve_write_path(write.target, write.raw_target, write.directory)
    if path is None or not write.source_name:
        return path
    if write.target.endswith("/") or os.path.isdir(path):
        return os.path.join(path, write.source_name)
    return path


def resolved_write_parent_target(write):
    """Like `resolved_write_target`, preserving a symlink destination leaf name instead of following it."""
    parent_base = resolve_parent_path(write.target, write.raw_target, write.directory)
    if parent_base is None or not write.source_name:
        return parent_base
    real_base = resolve_write_path(write.target, write.raw_target, write.directory)
    if write.target.endswith("/") or (real_base is not None and os.path.isdir(real_base)):
        return os.path.join(parent_base, write.source_name)
    return parent_base


def _dedupe(items):
    return list(dict.fromkeys(items))


def _read_disk_script(path):
    try:
        if not os.path.isfile(path) or os.path.getsize(path) > _MAX_SCRIPT_BYTES:
            return []
        with open(path, encoding="utf-8", errors="replace") as handle:
            return [handle.read()]
    except OSError:
        return []


class _VirtualFiles:
    """In-order model of files written during a Bash command, so script inspection sees the launched source."""

    def __init__(self):
        self._files = {}

    def sources(self, path):
        if path in self._files:
            return self._files[path]
        return _read_disk_script(path)

    def write(self, path, text, append, conditional):
        if path is None:
            return
        if append:
            bases = self.sources(path)
            appended = [base + text for base in bases] if bases else [text]
            self._files[path] = _dedupe([*bases, *appended]) if conditional else _dedupe(appended)
            return
        if conditional:
            self._files[path] = _dedupe([*self.sources(path), text])
            return
        self._files[path] = [text]

    def invalidate(self, path, append, conditional):
        if path is None or conditional or append:
            return
        self._files[path] = []

    def copy(self, src_path, dst_path, remove_src, conditional):
        src_sources = self.sources(src_path) if src_path else []
        if dst_path is not None:
            if conditional:
                self._files[dst_path] = _dedupe([*self.sources(dst_path), *src_sources])
            else:
                self._files[dst_path] = list(src_sources)
        if remove_src and src_path is not None and not conditional:
            self._files[src_path] = []


def _redirect_parts(node):
    destination = next((child for child in node.children if child.field == "destination"), None)
    if destination is None:
        return None
    prefix = node.text.encode("utf-8")[: destination.start - node.start].decode("utf-8", errors="replace").strip()
    fd = prefix[: len(prefix) - len(prefix.lstrip("0123456789"))]
    operator = prefix[len(fd) :]
    if operator.startswith("&"):
        fd = "&"
    return fd, operator, unquote_word(destination), destination.text


def _redirect_write(node, directory):
    parts = _redirect_parts(node)
    if parts is None:
        return None
    _fd, operator, target, raw_target = parts
    if not command_words.redirection_writes_file(operator, target):
        return None
    return FileWrite(target, raw_target, directory)


def redirect_write_targets(root):
    """The destination of every write redirect in the tree, on any statement or compound, unquoted."""
    targets = []
    for node in _walk(root):
        if node.kind not in ("redirect", "file_redirect"):
            continue
        destination = next((child for child in node.children if child.field == "destination"), None)
        if destination is None:
            continue
        prefix = node.text[: max(0, len(node.text) - len(destination.text))]
        redirect = _REDIRECT_START.match(prefix + destination.text)
        if redirect is None or prefix.rstrip().endswith("<"):
            continue
        if command_words.redirection_writes_file(redirect.group(1), destination.text):
            targets.append(unquote_word(destination))
    return targets


def _heredoc_from_node(redirect):
    heredoc_body = next((child for child in redirect.children if child.kind == "heredoc_body"), None)
    if heredoc_body is None:
        return None
    start_node = next((child for child in redirect.children if child.kind == "heredoc_start"), None)
    start_text = start_node.text if start_node is not None else ""
    quoted = any(ch in start_text for ch in ("'", '"', "\\"))
    text = heredoc_body.text
    if redirect.text.startswith("<<-"):
        text = "".join(line.lstrip("\t") for line in text.splitlines(keepends=True))
    return _Heredoc(text, quoted)


def _is_bare_cat(peeled):
    return bool(peeled) and os.path.basename(peeled[0]) == "cat" and all(arg in ("-", "-u") for arg in peeled[1:])


def _piped_tee_start(heredoc_node):
    target = next((child for child in heredoc_node.children if child.kind in ("pipeline", "list")), None)
    while target is not None and target.kind == "list":
        target = target.children[0] if target.children else None
    if target is None or target.kind != "pipeline":
        return None
    first_cmd = next((child for child in target.children if child.kind == "command"), None)
    if first_cmd is None:
        return None
    words, _raw = ast_command_words(first_cmd)
    peeled = launched_command.command_after_wrappers(list(words))
    if peeled and os.path.basename(peeled[0]) == "tee":
        return first_cmd.start
    return None


def _statement_redirects(node):
    # Direct redirects of a redirected_statement and those attached inside its heredoc child, in source order.
    found = []
    for child in node.children:
        if child.kind == "redirect":
            found.append(child)
        elif child.kind == "heredoc":
            found.extend(sub for sub in child.children if sub.kind == "redirect")
    return found


def _collect_redirects(node, info):
    for child in node.children:
        _collect_redirects(child, info)
    if node.kind != "redirected_statement":
        return
    body = next((child for child in node.children if child.field == "body"), None)
    while body is not None and body.kind == "list":
        body = body.children[-1]
    if body is None or body.kind != "command":
        return
    _record_statement_redirects(node, body, info)


def _record_statement_redirects(node, body, info):
    for redirect in _statement_redirects(node):
        parts = _redirect_parts(redirect)
        if parts is None:
            continue
        fd, operator, target, raw_target = parts
        if command_words.redirection_writes_file(operator, target):
            info.output_redirects.setdefault(body.start, []).append(
                _OutputRedirect(redirect.start, fd, operator, target, raw_target)
            )
        elif operator == "<" and fd in ("", "0"):
            info.input_redirects.setdefault(body.start, []).append((target, raw_target))
    for redirect in node.children:
        if redirect.kind != "heredoc":
            continue
        heredoc = _heredoc_from_node(redirect)
        if heredoc is None:
            continue
        info.heredocs[body.start] = heredoc
        words, _raw = ast_command_words(body)
        if _is_bare_cat(launched_command.command_after_wrappers(list(words))):
            tee_start = _piped_tee_start(redirect)
            if tee_start is not None:
                info.piped_heredocs[tee_start] = heredoc


def _conditional_starts(node, in_conditional, out):
    if in_conditional:
        out.add(node.start)
    if node.kind == "list" and _list_has_or(node):
        children = node.children
        if children:
            _conditional_starts(children[0], in_conditional, out)
            for child in children[1:]:
                _conditional_starts(child, True, out)
        return
    child_conditional = in_conditional or node.kind in _CONDITIONAL_KINDS
    for child in node.children:
        _conditional_starts(child, child_conditional, out)


def _list_has_or(node):
    if len(node.children) < 2:
        return False
    left, right = node.children[0], node.children[1]
    between = node.text.encode("utf-8")[left.end - node.start : right.start - node.start].decode(
        "utf-8", errors="replace"
    )
    return "||" in between


def _expand_heredoc(heredoc, values):
    if heredoc.quoted:
        return heredoc.text

    def replace(match):
        escaped = match.group(1)
        if escaped is not None:
            return "" if escaped == "\n" else escaped
        name = match.group(2) or match.group(3)
        value = values.get(name)
        return match.group(0) if value is None else value

    return _HEREDOC_TOKEN.sub(replace, heredoc.text)


def _expand_word(target, raw_target, values):
    if len(raw_target) >= 2 and raw_target[0] == raw_target[-1] == "'":
        return target, raw_target
    unwrapped = raw_target[1:-1] if len(raw_target) >= 2 and raw_target[0] == raw_target[-1] == '"' else raw_target
    names = [braced or bare for braced, bare in _VARIABLE_WORD.findall(unwrapped)]
    if not names or any(values.get(name) is None for name in names):
        return target, raw_target
    resolved = _VARIABLE_WORD.sub(lambda found: values[found.group(1) or found.group(2)], unwrapped)
    if "$" in resolved or "`" in resolved:
        return target, raw_target
    return resolved, resolved


def _resolve_word(target, raw_target, directory, values):
    expanded_target, expanded_raw = _expand_word(target, raw_target, values)
    return resolve_write_path(expanded_target, expanded_raw, directory)


def _tee_is_append(operands):
    for word in command_words.options_before_separator(operands):
        if word == "--append" or (command_words.is_short_cluster(word) and "a" in word[1:]):
            return True
    return False


def _resolved_copy_destination(write, values):
    expanded_target, expanded_raw = _expand_word(write.target, write.raw_target, values)
    path = resolve_write_path(expanded_target, expanded_raw, write.directory)
    if path is None or not write.source_name:
        return path
    if expanded_target.endswith("/") or os.path.isdir(path):
        return os.path.join(path, write.source_name)
    return path


def _update_cat_heredoc(ctx, node_start, peeled, directory, values):
    if not _is_bare_cat(peeled):
        return
    heredoc = ctx.info.heredocs.get(node_start)
    if heredoc is None:
        return
    stdout_redirects = [red for red in ctx.info.output_redirects.get(node_start, ()) if red.fd in _STDOUT_FDS]
    if not stdout_redirects:
        return
    is_cond = node_start in ctx.conditionals
    text = _expand_heredoc(heredoc, values)
    for red in stdout_redirects[:-1]:
        ctx.handled_redirects.add(red.start)
        if ">>" not in red.operator:
            path = _resolve_word(red.target, red.raw_target, directory, values)
            ctx.virtual_files.write(path, "", append=False, conditional=is_cond)
    last = stdout_redirects[-1]
    ctx.handled_redirects.add(last.start)
    path = _resolve_word(last.target, last.raw_target, directory, values)
    ctx.virtual_files.write(path, text, append=">>" in last.operator, conditional=is_cond)


def _update_rm(ctx, node_start, peeled, raw_operands, directory, values):
    if not peeled or os.path.basename(peeled[0]) != "rm":
        return
    is_cond = node_start in ctx.conditionals
    after_sep = False
    for index, word in enumerate(peeled[1:]):
        if not after_sep and word == "--":
            after_sep = True
            continue
        if not after_sep and word.startswith("-"):
            continue
        raw = raw_operands[index] if index < len(raw_operands) else word
        path = _resolve_word(word, raw, directory, values)
        ctx.virtual_files.invalidate(path, append=False, conditional=is_cond)


def _update_program_files(ctx, node_start, program, operands, raw_operands, writes, directory, values):
    is_cond = node_start in ctx.conditionals
    if program == "tee":
        heredoc = ctx.info.heredocs.get(node_start) or ctx.info.piped_heredocs.get(node_start)
        append = _tee_is_append(operands)
        text = _expand_heredoc(heredoc, values) if heredoc is not None else None
        for write in writes:
            path = _resolve_word(write.target, write.raw_target, directory, values)
            if text is not None:
                ctx.virtual_files.write(path, text, append=append, conditional=is_cond)
            else:
                ctx.virtual_files.invalidate(path, append=append, conditional=is_cond)
        return
    if program in ("cp", "mv") and len(writes) == 1:
        source_positions = command_file_writes.copy_source_positions(operands)
        dst_path = _resolved_copy_destination(writes[0], values)
        src_pos = source_positions[0] if source_positions else None
        src_path = (
            _resolve_word(operands[src_pos], raw_operands[src_pos], directory, values)
            if src_pos is not None and src_pos < len(raw_operands)
            else None
        )
        ctx.virtual_files.copy(src_path, dst_path, remove_src=(program == "mv"), conditional=is_cond)
        return
    for write in writes:
        ctx.virtual_files.invalidate(_resolved_copy_destination(write, values), append=False, conditional=is_cond)


def _python_script_writes(ctx, node_start, operands, raw_operands, directory, values):
    position = inline_python_writes.script_file_position(operands)
    if position is not None:
        target = operands[position]
        raw_target = raw_operands[position] if position < len(raw_operands) else target
    elif inline_python_writes.reads_stdin_program(operands) and ctx.info.input_redirects.get(node_start):
        target, raw_target = ctx.info.input_redirects[node_start][-1]
    else:
        return "", []
    script_path = _resolve_word(target, raw_target, directory, values)
    if script_path is None:
        return "", []
    found = []
    for source in ctx.virtual_files.sources(script_path):
        found.extend(inline_python_writes.written_paths(source))
    return script_path, _dedupe(found)


def _python_writes(ctx, node_start, peeled, raw_operands, directory, values):
    heredoc = ctx.info.heredocs.get(node_start)
    stdin_text = _expand_heredoc(heredoc, values) if heredoc is not None else None
    code = inline_python_writes.inline_code(peeled[1:], stdin_text)
    if code is not None:
        script_path, written = "", inline_python_writes.written_paths(code)
    else:
        script_path, written = _python_script_writes(ctx, node_start, peeled[1:], raw_operands, directory, values)
    is_cond = node_start in ctx.conditionals
    for path in written:
        ctx.virtual_files.invalidate(resolve_write_path(path, path, directory), append=False, conditional=is_cond)
    return [FileWrite(path, path, directory, script=script_path) for path in written]


def _is_direct_program(words, program):
    word_list = list(words)
    direct_peeled = launched_command.command_after_wrappers(word_list, peel_containers=False)
    if not direct_peeled or os.path.basename(direct_peeled[0]) != program:
        return False
    if launched_command.wrapper_moves_directory(word_list):
        return False
    return not (_INDIRECT_MV_WRAPPERS & set(launched_command.wrapper_chain(word_list)[:-1]))


def _command_writes(ctx, node_start, words, raw_words, directory, values):
    peeled = launched_command.command_after_wrappers(list(words))
    raw_peeled_operands = raw_words[len(words) - len(peeled[1:]) :] if peeled else ()
    _update_cat_heredoc(ctx, node_start, peeled, directory, values)
    _update_rm(ctx, node_start, peeled, raw_peeled_operands, directory, values)
    if peeled and launched_command.interpreter_family(peeled[0]) == "python":
        return _python_writes(ctx, node_start, peeled, raw_peeled_operands, directory, values)
    launched = command_file_writes.launched_program(words)
    if launched is None:
        return []
    program, operands = launched
    direct = _is_direct_program(words, program)
    raw_operands = raw_words[len(words) - len(operands) :]
    writes = []
    for operand in command_file_writes.operand_writes(program, operands):
        target, raw_target = operands[operand.position], raw_operands[operand.position]
        target, raw_target = target[operand.prefix_length :], raw_target[operand.prefix_length :]
        if operand.into_folder and not target.endswith("/"):
            target, raw_target = target + "/", raw_target + "/"
        src = operands[operand.source_position] if operand.source_position is not None else ""
        raw_src = (
            raw_operands[operand.source_position]
            if operand.source_position is not None and operand.source_position < len(raw_operands)
            else src
        )
        writes.append(FileWrite(target, raw_target, directory, operand.source_name, program, src, raw_src, -1, direct))
    _update_program_files(ctx, node_start, program, operands, raw_operands, writes, directory, values)
    return writes


def ast_file_writes(command, start_dir="."):
    """Return the `FileWrite` of each file `command` writes, with the folder it runs in after scoped `cd` tracking:
    each output redirect (`>`, `>>`, `&>`, a heredoc's `> file`), each file a `command_file_writes` program writes
    (`tee`, `sed -i`, `perl -i`, the destination of `cp`, `mv` and `install`), each literal path an inline Python
    program opens for writing, and each literal path an executed Python script file (saved or written earlier in the
    same command) opens for writing. None if the parser is unavailable."""
    root = parse_bash(command)
    if root is None:
        return None
    info = _RedirectInfo({}, {}, {}, {})
    _collect_redirects(root, info)
    conditionals = set()
    _conditional_starts(root, False, conditionals)
    assignments = []
    _literal_assignments(root, None, assignments)
    ctx = _WalkContext(info, conditionals, _VirtualFiles(), set())
    out = []

    def collect(node, directory, _in_subshell, words, raw_words):
        values = {name: value for start, name, value in assignments if start < node.start}
        if node.kind == "redirect":
            write = _redirect_write(node, directory)
            if write is not None and node.start not in ctx.handled_redirects:
                parts = _redirect_parts(node)
                append = parts is not None and ">>" in parts[1]
                path = _resolve_word(write.target, write.raw_target, directory, values)
                ctx.virtual_files.invalidate(path, append=append, conditional=(node.start in ctx.conditionals))
            writes = [write] if write else []
        else:
            writes = _command_writes(ctx, node.start, words, raw_words, directory, values)
        out.extend(_with_variables_read(write, values)._replace(start=node.start) for write in writes)

    walk_scoped(root, [start_dir], False, collect)
    return out


def _literal_assignments(node, parent_kind, out):
    # (start, name, value) of each `NAME=value` statement whose value is plain text, in source order. A `NAME=value`
    # prefix of a command sets no variable its words read, so it is left out; a value with an expansion is None.
    for child in node.children:
        _literal_assignments(child, node.kind, out)
    if node.kind == "for_statement":
        loop_name = next((child.text for child in node.children if child.field == "variable"), None)
        out.append((node.start, loop_name, None))
        return
    if node.kind != "variable_assignment" or parent_kind == "command":
        return
    name = next((child.text for child in node.children if child.field == "name"), None)
    value = next((child for child in node.children if child.field == "value"), None)
    literal = None
    if value is not None and value.kind in ("word", "raw_string", "string") and not value.children:
        literal = unquote_word(value)
    out.append((node.start, name, literal))


def _with_variables_read(write, values):
    # The write with each `$NAME`/`${NAME}` of its target and source replaced by the plain text the command set NAME
    # to; the write as it is when any variable in it has no such value.
    target, raw_target = _expand_word(write.target, write.raw_target, values)
    source, raw_source = _expand_word(write.source, write.raw_source, values) if write.source else ("", "")
    source_name = (
        os.path.basename(source.rstrip("/"))
        if write.source_name and source and source != write.source
        else write.source_name
    )
    if (
        target == write.target
        and raw_target == write.raw_target
        and source == write.source
        and raw_source == write.raw_source
        and source_name == write.source_name
    ):
        return write
    return write._replace(
        target=target,
        raw_target=raw_target,
        source=source,
        raw_source=raw_source,
        source_name=source_name,
    )
