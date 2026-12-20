#!/usr/bin/env python3
"""Store a generated Synapse signing key in the chart's Secret.

Runs in the Synapse image, so the Job needs no separate kubectl image. It uses
only the Python standard library and the Pod's service account to call the
Kubernetes API. If the Secret already holds a key, it is left unchanged.
"""

import base64
import json
import os
import ssl
import sys
import urllib.error
import urllib.request

SA_DIR = "/var/run/secrets/kubernetes.io/serviceaccount"
KEY_FILE = "/synapse/keys/signing.key"
SECRET_KEY = "signing.key"


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read().strip()


def main():
    name = os.environ["SECRET_NAME"]
    namespace = read(f"{SA_DIR}/namespace")
    token = read(f"{SA_DIR}/token")
    host = os.environ["KUBERNETES_SERVICE_HOST"]
    port = os.environ.get("KUBERNETES_SERVICE_PORT", "443")
    if ":" in host:  # IPv6 address
        host = f"[{host}]"
    url = f"https://{host}:{port}/api/v1/namespaces/{namespace}/secrets/{name}"
    context = ssl.create_default_context(cafile=f"{SA_DIR}/ca.crt")

    def call(method, body=None, content_type=None):
        request = urllib.request.Request(url, data=body, method=method)
        request.add_header("Authorization", f"Bearer {token}")
        request.add_header("Accept", "application/json")
        if content_type:
            request.add_header("Content-Type", content_type)
        try:
            with urllib.request.urlopen(request, context=context, timeout=30) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            sys.exit(f"{method} secret/{name} failed: HTTP {error.code}: {detail}")
        except urllib.error.URLError as error:
            sys.exit(f"{method} secret/{name} failed: {error.reason}")

    print(f"Checking secret/{name} for an existing signing key...")
    secret = call("GET")
    if (secret.get("data") or {}).get(SECRET_KEY):
        print("Key already in place, exiting.")
        return

    with open(KEY_FILE, "rb") as f:
        encoded = base64.b64encode(f.read()).decode("ascii")
    if not encoded:
        sys.exit(f"{KEY_FILE} is empty; the key was not generated.")

    print(f"Storing signing key in secret/{name}...")
    patch = json.dumps({"data": {SECRET_KEY: encoded}}).encode("utf-8")
    call("PATCH", patch, "application/merge-patch+json")
    print("Signing key stored.")


if __name__ == "__main__":
    main()
