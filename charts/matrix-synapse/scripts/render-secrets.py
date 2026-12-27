#!/usr/bin/env python3
"""Write Synapse's secrets configuration with values from the environment.

Reads the template from the chart's config Secret and replaces each
@@@NAME@@@ placeholder with the value of the environment variable that
SYNAPSE_PLACEHOLDERS maps it to. Every value is written as a JSON string,
which is also a valid YAML double-quoted scalar, so quotes, colons, slashes,
ampersands, backslashes, '#' and whitespace reach Synapse unchanged.
Values are never printed.
"""

import json
import os
import re
import sys

TEMPLATE = "/synapse/secrets/config.yaml"
OUTPUT = "/synapse/config/conf.d/secrets.yaml"
# A placeholder written in quotes in the template ("@@@NAME@@@"), or bare.
PLACEHOLDER = re.compile(r'"@@@([A-Z0-9_]+)@@@"|@@@([A-Z0-9_]+)@@@')


def main():
    mapping = json.loads(os.environ.get("SYNAPSE_PLACEHOLDERS", "{}"))
    with open(TEMPLATE, encoding="utf-8") as f:
        template = f.read()
    missing = set()

    def substitute(match):
        name = match.group(1) or match.group(2)
        variable = mapping.get(name)
        if variable is None:
            missing.add(name)
            return match.group(0)
        value = os.environ.get(variable, "")
        # Keep a bare number bare, so a port stays an integer as before.
        if match.group(2) and value.isdigit():
            return value
        return json.dumps(value)

    rendered = PLACEHOLDER.sub(substitute, template)
    if missing:
        sys.exit("ERROR: no value for placeholder(s): " + ", ".join(sorted(missing)))
    with open(OUTPUT, "w", encoding="utf-8") as f:
        f.write(rendered)
        f.write("\n")


if __name__ == "__main__":
    main()
