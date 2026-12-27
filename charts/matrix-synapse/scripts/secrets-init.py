#!/usr/bin/env python3
"""Create or complete the Secret that holds Synapse's generated secrets.

Runs as a pre-install/pre-upgrade hook (Argo CD: PreSync), so it finishes
before the Synapse Deployment changes. For each secret in SECRET_KEYS that
the Secret does not hold yet:

- If the Synapse Deployment does not exist, this is a new installation and a
  value is generated.
- If the Deployment passes the value as a plain environment variable (chart
  1.3.0 and earlier), that exact value is copied.
- Otherwise the Job fails without writing, unless ALLOW_GENERATE_ON_UPGRADE
  is true. It never replaces a value the Secret already holds.

Writes are a create (409 when another Job was first) or a patch carrying the
Secret's resourceVersion (409 when the Secret changed), so retries and
concurrent Jobs cannot overwrite each other. No value is ever printed.
"""

import base64
import json
import os
import secrets
import ssl
import sys
import time
import urllib.error
import urllib.request

SA_DIR = "/var/run/secrets/kubernetes.io/serviceaccount"
# Environment variables that chart 1.3.0 and earlier used for each secret.
LEGACY_ENV = {
    "registration_shared_secret": "SYNAPSE_REGISTRATION_SHARED_SECRET",
    "macaroon_secret_key": "SYNAPSE_MACAROON_SECRET_KEY",
}
MAX_CONFLICTS = 5


class Conflict(Exception):
    """The Secret was created or changed by someone else in the meantime."""


def fail(message):
    sys.exit(f"ERROR: {message}")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read().strip()


class Api:
    def __init__(self):
        host = os.environ["KUBERNETES_SERVICE_HOST"]
        port = os.environ.get("KUBERNETES_SERVICE_PORT", "443")
        if ":" in host:  # IPv6 address
            host = f"[{host}]"
        self.namespace = read(f"{SA_DIR}/namespace")
        self.base = f"https://{host}:{port}"
        self.token = read(f"{SA_DIR}/token")
        self.context = ssl.create_default_context(cafile=f"{SA_DIR}/ca.crt")

    def call(self, method, path, what, body=None, content_type="application/json"):
        request = urllib.request.Request(self.base + path, method=method,
                                         data=None if body is None else json.dumps(body).encode())
        request.add_header("Authorization", f"Bearer {self.token}")
        request.add_header("Accept", "application/json")
        if body is not None:
            request.add_header("Content-Type", content_type)
        try:
            with urllib.request.urlopen(request, context=self.context, timeout=30) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code == 409:
                raise Conflict() from error
            if error.code == 404 and method == "GET":
                return None
            # The API server's error message names the object, never its data.
            reason = json.loads(error.read() or b"{}").get("message", "")
            fail(f"{method} {what}: HTTP {error.code}: {reason}")
        except urllib.error.URLError as error:
            fail(f"{method} {what}: {error.reason}")

    def secret_path(self, name=""):
        return f"/api/v1/namespaces/{self.namespace}/secrets" + (f"/{name}" if name else "")

    def deployment(self, name):
        return self.call("GET", f"/apis/apps/v1/namespaces/{self.namespace}/deployments/{name}",
                         f"deployment/{name}")


def legacy_value(deployment, container_name, key):
    """Return (value, reason). value is None when it cannot be copied."""
    containers = deployment["spec"]["template"]["spec"].get("containers", [])
    container = next((c for c in containers if c.get("name") == container_name), None)
    if container is None:
        return None, f"container {container_name} not found in the Deployment"
    for env in container.get("env") or []:
        if env.get("name") == LEGACY_ENV[key]:
            if env.get("value"):
                return env["value"], "copied from the Deployment"
            if "valueFrom" in env:
                return None, "the Deployment reads it from another Secret"
            return None, "the Deployment sets it to an empty value"
    return None, "the Deployment does not pass it"


def reconcile(api, name, keys, deployment_name, container_name, allow_generate):
    secret = api.call("GET", api.secret_path(name), f"secret/{name}")
    data = (secret or {}).get("data") or {}
    missing = [k for k in keys if not data.get(k)]
    if not missing:
        print(f"secret/{name} already holds {', '.join(keys)}; nothing to do.")
        return

    deployment = api.deployment(deployment_name)
    new_data, report = {}, []
    for key in missing:
        if deployment is None:
            value, how = secrets.token_urlsafe(32), "generated for a new installation"
        else:
            value, how = legacy_value(deployment, container_name, key)
            if value is None:
                if not allow_generate:
                    fail(f"cannot fill {key} in secret/{name}: {how}. Nothing was written. "
                         "Copy the current value into the Secret, or set "
                         "secretsJob.allowGenerateOnUpgrade=true to accept a new value.")
                value, how = secrets.token_urlsafe(32), f"generated ({how}; allowed by option)"
        new_data[key] = base64.b64encode(value.encode("utf-8")).decode("ascii")
        report.append(f"{key}: {how}")

    if secret is None:
        body = {"apiVersion": "v1", "kind": "Secret", "type": "Opaque",
                "metadata": {"name": name, "labels": json.loads(os.environ["SECRET_LABELS"])},
                "data": new_data}
        api.call("POST", api.secret_path(), f"secret/{name}", body)
    else:
        body = {"metadata": {"resourceVersion": secret["metadata"]["resourceVersion"]},
                "data": new_data}
        api.call("PATCH", api.secret_path(name), f"secret/{name}", body,
                 "application/merge-patch+json")
    for line in report:
        print(f"secret/{name}: {line}")


def main():
    api = Api()
    name = os.environ["SECRET_NAME"]
    keys = [k for k in os.environ["SECRET_KEYS"].split(",") if k]
    unknown = [k for k in keys if k not in LEGACY_ENV]
    if unknown:
        fail(f"unknown secret keys: {', '.join(unknown)}")
    for _ in range(MAX_CONFLICTS):
        try:
            reconcile(api, name, keys, os.environ["DEPLOYMENT_NAME"],
                      os.environ["CONTAINER_NAME"],
                      os.environ.get("ALLOW_GENERATE_ON_UPGRADE") == "true")
            return
        except Conflict:
            print(f"secret/{name} was changed by someone else; reading it again.")
            time.sleep(1)
    fail(f"secret/{name} kept changing; giving up after {MAX_CONFLICTS} attempts.")


if __name__ == "__main__":
    main()
