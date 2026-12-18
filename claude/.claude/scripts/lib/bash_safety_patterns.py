"""The patterns and program names the Bash safety gate's rules read: protected paths, credential files, scratch
folders, and the programs each rule family names."""

import re

FLAGS = re.IGNORECASE

PROTECTED = re.compile(
    r"\.zshrc|\.bashrc|\.bash_profile|\.zprofile|\.zshenv|/\.ssh/|/\.aws/|/\.kube/|/\.docker/config|\.gitconfig"
    r"|\.git-credentials|\.github/workflows|\.claude/settings\.json|/etc/|Library/LaunchAgents|\.git/hooks/",
    FLAGS,
)
PROTECTED_DOWNLOAD = re.compile(PROTECTED.pattern + r"|\.claude/scripts/|\.env\b", FLAGS)
CREDENTIAL_FILE = re.compile(
    r"\.aws/(credentials|config)|\.kube/config|\.docker/config\.json|\.boto|\.s3cfg|\.netrc|\.git-credentials"
    r"|\.npmrc|\.pypirc|\.gem/credentials|vault/password|1pass\.txt|github\.txt|\.(pem|key|p12|pfx)\b"
    r"|\.ssh/(id_(rsa|ed25519|ecdsa|dsa)|authorized_keys|config)|\.gnupg/|\.config/gcloud/"
    r"|\.azure/(accessTokens|azureProfile|msal_token_cache)|\.config/gh/hosts\.yml|\.env(rc|(\.[a-z]+)*)?\b"
    r"|(credentials|service[._]account|application_default_credentials)\.json|\.tfstate|\.vault-token|\.dev\.vars"
    r"|\.htpasswd|token\.json",
    FLAGS,
)
CREDENTIAL_FILE_EXAMPLE = re.compile(r"\.env(rc)?\.(example|sample|template|test|dist)\b", FLAGS)
HISTORY_FILE = re.compile(
    r"\.(bash_history|zsh_history|sh_history|python_history|node_repl_history|mysql_history|psql_history"
    r"|irb_history|rediscli_history)",
    FLAGS,
)
CREDENTIAL_CONTENT = re.compile(
    r"\bAKIA|(?<![A-Za-z0-9_-])sk-[a-zA-Z0-9]|PRIVATE KEY|password\s*[=:]|secret.?key\s*[=:]|api.?key\s*[=:]"
    r"|access.?token\s*[=:]|auth.?token\s*[=:]|BEGIN RSA|BEGIN EC|BEGIN OPENSSH|BEGIN DSA|BEGIN PGP",
    FLAGS,
)
SOURCE_TREE = re.compile(
    r"\b(src|frontend|backend|worker|app|lib|tests?|specs?|packages|services|components|node_modules|dist|build)/",
    FLAGS,
)
# Build and cache folders a recursive delete may name; the directory-emptying gate reads the same list.
SAFE_FOLDER_NAMES = (
    "node_modules",
    "dist",
    ".cache",
    "coverage",
    ".next",
    ".nuxt",
    ".turbo",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".tox",
)
RM_SAFE_NAMES = frozenset((*SAFE_FOLDER_NAMES, ".DS_Store"))
FIND_DELETE_SAFE_NAMES = frozenset(
    {"node_modules", ".cache", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".DS_Store"}
)
SCRATCH_ROOTS = ("/tmp/", "/private/tmp/")
SOURCE_SAFE = re.compile(r"\.(venv|virtualenv|env)/bin/activate|/virtualenvs/|nvm\.sh|\.cargo/env", FLAGS)
INLINE_SAFE = re.compile(
    r"import\s+(json|sys|os\.path|pathlib|re|math|hashlib|base64|urllib|collections|struct|platform|sysconfig|ast"
    r"|tomllib?|configparser|csv|io|textwrap|shutil|tempfile|glob|fnmatch|copy|pprint|inspect|importlib"
    r"|pkg_resources|packaging|setuptools|distutils)|JSON\.(parse|stringify)|require\(|console\.(log|error|warn|dir)"
    r"|process\.(version|arch|platform|cwd)|Buffer\.(from|alloc)",
    FLAGS,
)
LOCAL_URL = re.compile(r"https?://(localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\])(:[0-9]+)?(/|$|\s)", FLAGS)
SQL_DESTRUCTIVE = re.compile(
    r"(^|\|\||&&|;|\s\|\s)\s*\b(DROP\s+(TABLE|DATABASE|SCHEMA)|TRUNCATE\s+TABLE|DELETE\s+FROM\s+\S+\s*(;|$))",
    FLAGS | re.MULTILINE,
)
SENSITIVE_VARIABLE = re.compile(
    r"ANTHROPIC_|AWS_SECRET|AWS_SESSION|GITHUB_TOKEN|GH_TOKEN|NPM_TOKEN|PYPI_TOKEN|DATABASE_URL|_SECRET|_PASSWORD"
    r"|_KEY|_TOKEN|_CREDENTIAL",
    FLAGS,
)
SCRIPTED_WRITE = re.compile(
    r"\.write\b|write_text|write_bytes|writeFile|writeSync|appendFile|open\([^)]*,\s*['\"][^'\"]*[wax+]", FLAGS
)
# Calls that make an otherwise safe-looking inline script run commands, delete or send data.
INLINE_DANGER = re.compile(
    r"\bos\.(system|popen|exec\w*|spawn\w*|remove|unlink|rmdir|removedirs)\b|subprocess|child_process|\bexec(Sync|File)?\s*\("
    r"|\beval\s*\(|\.system\s*\(|\.popen\s*\(|shutil\.rmtree|\bsocket\b|urlopen|requests\.(post|put|patch|delete)|\bfetch\s*\(",
    FLAGS,
)
INTERPRETER = re.compile(r"^(python[0-9.]*|node|perl|ruby|php)$")
ANTHROPIC_VARIABLE = re.compile(r"^ANTHROPIC_(BASE_URL|AUTH_TOKEN|API_KEY)$", FLAGS)

READERS = frozenset(
    [
        "cat",
        "head",
        "tail",
        "less",
        "more",
        "sort",
        "diff",
        "jq",
        "cut",
        "strings",
        "uniq",
        "nl",
        "tac",
        "rev",
        "od",
        "xxd",
        "hexdump",
        "grep",
        "rg",
        "egrep",
        "fgrep",
        "awk",
        "gawk",
        "mawk",
        "nawk",
        "sed",
        "gsed",
        "ack",
        "ag",
    ]
)
HISTORY_READERS = frozenset(["cat", "head", "tail", "less", "more", "sort", "grep", "rg", "strings", "diff"])
ENVIRON_READERS = frozenset(["cat", "head", "tail", "less", "more", "strings", "xxd", "od", "tac", "hexdump"])
SEARCHERS = frozenset(["grep", "egrep", "fgrep", "rg", "ack", "ag"])
AWKS = frozenset(["awk", "gawk", "mawk", "nawk"])
SEDS = frozenset({"sed", "gsed"})
NETWORK_TOOLS = frozenset(["curl", "wget", "nc", "ncat", "socat", "telnet", "ssh", "scp", "rsync", "fetch"])
SAFE_RUNS = frozenset(
    ["grep", "rg", "ack", "ag", "wc", "ls", "stat", "file", "head", "tail", "basename", "dirname", "echo"]
)
SAFE_FIND_EXEC = frozenset(
    ["wc", "grep", "rg", "ack", "ag", "cat", "head", "tail", "ls", "stat", "file", "basename", "dirname", "echo"]
)
DB_CLIENTS = frozenset(
    [
        "psql",
        "mysql",
        "mariadb",
        "sqlite3",
        "sqlite",
        "duckdb",
        "clickhouse-client",
        "cockroach",
        "sqlcmd",
        "mongosh",
        "mongo",
        "pgcli",
        "mycli",
        "litecli",
    ]
)
CONTAINER_RUNNERS = frozenset({"docker", "podman", "kubectl"})
DECLARATIONS = frozenset(["export", "declare", "typeset", "local", "readonly"])
RUNNERS_OF_HANDED_COMMANDS = frozenset(
    [
        "sh",
        "bash",
        "zsh",
        "dash",
        "ksh",
        "eval",
        "env",
        "exec",
        "su",
        "doas",
        "ssh",
        "watch",
        "setsid",
        "flock",
        "script",
        "parallel",
        "xargs",
        "find",
        "fish",
        "csh",
        "tcsh",
        "coproc",
    ]
)
# Programs that count as runners only when the reader saw them hand a command on: `uv run`, an alias definition, a
# git shell alias, zsh's precommands, nice, nohup, command and stdbuf: a permission rule written for the bare command
# matches none of them.
RUNNERS_WHEN_HANDING = frozenset(
    {"uv", "alias", "git", "nocorrect", "repeat", "-", "noglob", "builtin", "nice", "nohup", "command", "stdbuf"}
)
