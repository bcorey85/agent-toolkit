"""The Bash safety gate's network rules: uploads, downloads to protected paths, raw sockets, DNS lookups that carry
data, and remote rsync."""

import re

from bash_call_operands import short_clusters, values_of_options
from bash_safety_patterns import LOCAL_URL, PROTECTED_DOWNLOAD
from handed_words import split_cluster
from launched_command import SHELL_INTERPRETERS

CURL_VALUE_LETTERS = "oduHFTxAbceEKrwXYyzCmQtU"
WGET_VALUE_LETTERS = "OoaePtTwQUlADIXRBY"
# Options whose value is a payload, header, referer or proxy: a URL there is not a place the request goes.
NON_DESTINATION_OPTION = re.compile(
    r"^(-[dFHexAbT]|--data.*|--form.*|--json|--header|--referer|--proxy|--user-agent|--cookie|--upload-file"
    r"|--post-data|--post-file)$"
)


def rsync_remote(call, _reading):
    if call.name != "rsync":
        return False
    for word in call.args:
        if "$" in word and ":" in word:
            return True
        if re.match(r"^[^-/:\s][^/:\s]*:", word):
            return True
        if re.match(r"^(--rsh|--del(ete[^\s]*)?($|=)|--remove-source-files)", word):
            return True
    return any("e" in cluster for cluster in short_clusters(call.args))


def _output_files(call, long_option, letter, value_letters):
    """The files a download writes: `long_option`'s values and the value of short `letter`, in its own word or the
    rest of a cluster (`-fsSLo.zshrc`)."""
    values = values_of_options(call.args, (long_option,))
    args = call.args
    for index, word in enumerate(args):
        if not word.startswith("-") or word.startswith("--"):
            continue
        _flags, found, value = split_cluster(word, value_letters)
        if found == letter:
            values.append(value or (args[index + 1] if index + 1 < len(args) else ""))
    return values


def curl_output(call):
    return _output_files(call, "--output", "o", CURL_VALUE_LETTERS)


def wget_output(call):
    return _output_files(call, "--output-document", "O", WGET_VALUE_LETTERS)


def request_urls(call):
    """The URLs a curl or wget call sends its request to."""
    args = call.args
    return [
        word
        for index, word in enumerate(args)
        if re.match(r"^[a-z][a-z0-9+.-]*://", word, re.IGNORECASE)
        and not (index and NON_DESTINATION_OPTION.match(args[index - 1]))
    ]


def only_local(call):
    destinations = request_urls(call)
    return bool(destinations) and all(LOCAL_URL.search(url + " ") for url in destinations)


def download_then_execute(_call, reading):
    downloads = any(
        (call.name == "curl" and curl_output(call)) or (call.name == "wget" and wget_output(call))
        for call in reading.calls
    )
    if not downloads:
        return False
    return any(call.name in SHELL_INTERPRETERS and call.args for call in reading.calls)


def curl_upload(call, _reading):
    if call.name != "curl":
        return False
    upload = any(
        re.match(r"^(--data|--upload-file|--form|--json|-d|-F|-T)", word) or re.match(r"^-[a-zA-Z]*[dFT]$", word)
        for word in call.args
    )
    return upload and not only_local(call)


def wget_post(call, _reading):
    if call.name != "wget":
        return False
    post = any(re.match(r"^--post-(data|file)", word) for word in call.args)
    return post and not only_local(call)


def raw_network_tools_nc(call, _reading):
    if call.name not in ("nc", "ncat"):
        return False
    return not any("z" in cluster for cluster in short_clusters(call.args))


def dns_exfiltration(call, _reading):
    if call.name not in ("dig", "nslookup", "host"):
        return False
    return any("$(" in word or "`" in word for word in call.raw[1:])


def curl_download_write(call, _reading):
    return call.name == "curl" and any(PROTECTED_DOWNLOAD.search(path) for path in curl_output(call))


def wget_download_write(call, _reading):
    return call.name == "wget" and any(PROTECTED_DOWNLOAD.search(path) for path in wget_output(call))
