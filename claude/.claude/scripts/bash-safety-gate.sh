#!/bin/sh
# The hook path Claude, pi and agy register; the gate itself is bash_safety_gate.py.
exec sh "${0%/*}/tools/hook-python" "${0%/*}/gates/bash_safety_gate.py"
