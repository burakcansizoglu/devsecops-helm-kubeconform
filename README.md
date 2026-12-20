# Validate a rendered Helm chart with Kubeconform

This example checks a disposable Deployment against a pinned Kubernetes 1.35.0 schema. It does not create Kubernetes resources or require a kubeconfig.

## Run

Install Python 3, Helm and Kubeconform on your path. Tested with Helm v4.1.4 and Kubeconform v0.8.0. Use the [Helm documentation](https://helm.sh/docs/intro/install/) and [Kubeconform release files](https://github.com/yannh/kubeconform/releases/tag/v0.8.0).

```bash
python3 check.py
```

Windows users can run `python check.py`. Pass `--kubeconform /path/to/kubeconform` if the binary is outside `PATH`. The script downloads one deployment schema from a pinned repository commit and verifies its SHA-256. Pass `--schema /path/to/deployment-apps-v1.json` to run entirely from a known local copy. The schema URL and checksum are in `check.py`.

The script makes a temporary copy of the chart, changes `spec.replicas` to `spec.repilcas` in that copy, and demonstrates that `helm lint --strict` can accept the typo. It renders and validates both the modified and original charts. It then deliberately omits the schema to show the difference between a failed check and a successful command that skipped its only resource. The script asserts the exit code and summary on every run. Temporary charts, schemas and YAML are deleted at exit. Keep rendered files only when your diagnostic process needs them.

Run the same check in CI with the release's actual values, target version, and schema bundle. This is a schema gate. Use the target API server and the right identity for admission checks, and use rollout checks for runtime behavior. The [Nextrazen article](https://www.nextrazen.com/blog/validate-rendered-helm-yaml-kubeconform) shows how those checks fit together.
