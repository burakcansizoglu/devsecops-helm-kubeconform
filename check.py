"""Reproduce the offline Helm and Kubeconform checks in a temporary directory."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
TARGET = '1.35.0'
SNAPSHOT = 'd1c4696e4196b30341bd6831f1eaead0585ce936'
SCHEMA_NAME = f'v{TARGET}-standalone-strict/deployment-apps-v1.json'
SCHEMA = f'https://raw.githubusercontent.com/yannh/kubernetes-json-schema/{SNAPSHOT}/{SCHEMA_NAME}'
SHA256 = '46dc7cc4bec2c9a62400491e2b8057635afbfa6838999c518f7bea5c621a989b'


def run(command, expected, cwd=ROOT):
    print('$', subprocess.list2cmdline([str(arg) for arg in command]), flush=True)
    result = subprocess.run(command, cwd=cwd, capture_output=True, check=False)
    output = result.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')
    error = result.stderr.decode('utf-8', 'replace').replace('\r\n', '\n')
    print(output, end='')
    print(error, end='')
    print(f'Exit {result.returncode}\n')
    if result.returncode != expected:
        raise SystemExit(f'Expected exit {expected}, received {result.returncode}')
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--helm', default='helm')
    parser.add_argument('--kubeconform', default='kubeconform')
    parser.add_argument('--schema', type=Path, help='Use a previously downloaded copy of the exact pinned schema')
    args = parser.parse_args()
    kubeconform = shutil.which(args.kubeconform)
    if not kubeconform:
        raise SystemExit('Install Kubeconform or set --kubeconform to its binary path')
    if args.schema:
        schema = args.schema.read_bytes()
    else:
        with urlopen(SCHEMA, timeout=20) as response:
            schema = response.read()
    if hashlib.sha256(schema).hexdigest() != SHA256:
        raise SystemExit('Pinned schema checksum does not match')
    run([args.helm, 'version', '--short'], 0)
    run([kubeconform, '-v'], 0)
    with tempfile.TemporaryDirectory(prefix='helm-schema-lab-') as name:
        directory = Path(name)
        schema_file = directory / 'schema' / SCHEMA_NAME
        schema_file.parent.mkdir(parents=True)
        schema_file.write_bytes(schema)
        empty_schema = directory / 'empty-schema'
        empty_schema.mkdir()
        typo, fixed = directory / 'typo.yaml', directory / 'fixed.yaml'
        bad_chart = directory / 'typo-chart'
        shutil.copytree(ROOT / 'chart', bad_chart)
        template = bad_chart / 'templates' / 'deployment.yaml'
        source = template.read_text(encoding='utf-8')
        field = '  replicas: {{ .Values.replicas }}'
        if source.count(field) != 1:
            raise SystemExit('Expected exactly one replicas field in the source chart')
        template.write_text(source.replace(field, field.replace('replicas:', 'repilcas:', 1)), encoding='utf-8')
        run([args.helm, 'lint', str(bad_chart), '--strict', '--kube-version', TARGET], 0)
        render = [args.helm, 'template', 'checkout']
        typo.write_text(run([*render, str(bad_chart), '--kube-version', TARGET], 0), encoding='utf-8')
        fixed.write_text(run([*render, 'chart', '--kube-version', TARGET], 0), encoding='utf-8')
        check = [kubeconform, '-strict', '-summary', '-output', 'json', '-kubernetes-version', TARGET]

        def verify(schema_root, rendered, expected, totals, options=()):
            location = (schema_root.relative_to(directory) / '{{ .NormalizedKubernetesVersion }}-standalone{{ .StrictSuffix }}'
                        / '{{ .ResourceKind }}{{ .KindSuffix }}.json')
            output = json.loads(run([*check, '-schema-location', location.as_posix(), *options, rendered.name], expected, directory))
            names = ('valid', 'invalid', 'errors', 'skipped')
            actual = tuple(output['summary'][key] for key in names)
            if actual != totals:
                raise SystemExit(f'Expected {dict(zip(names, totals))}, received {dict(zip(names, actual))}')
            return output

        typo_result = verify(schema_file.parents[1], typo, 1, (0, 1, 0, 0))
        if 'repilcas' not in typo_result['resources'][0]['msg']:
            raise SystemExit('Expected the Deployment error to identify repilcas')
        verify(schema_file.parents[1], fixed, 0, (1, 0, 0, 0))
        verify(empty_schema, fixed, 1, (0, 0, 1, 0))
        verify(empty_schema, fixed, 0, (0, 0, 0, 1), ('-ignore-missing-schemas',))
    print('Checks passed and temporary lab files were removed. No cluster was contacted.')


if __name__ == '__main__':
    main()
