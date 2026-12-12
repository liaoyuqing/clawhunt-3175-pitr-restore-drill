#!/usr/bin/env python3
"""Zero-dependency end-to-end run of the cloud CLI restore chain.

RESTORE_CLOUD_UNDERLYING=sqlite makes the default `pitr_restore.sh --env test`
cloud path restore into a real (SQLite) temporary instance using nothing but the
Python standard library and the in-repo rlib.  This script drives the same CLI
entry points an operator would: make_demo_data -> snapshot_source ->
pitr_restore (cloud) -> verify PASS -> drill_break -> verify FAIL ->
delete_instance.  It is orchestration evidence for any machine; physical WAL
replay still needs PostgreSQL 16 (83/26/24 logs).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'ops' / 'restore'))
from rlib import fsutil  # noqa: E402

BASTION = '10.20.5.0/24'


def beijing(moment: datetime) -> str:
    return moment.astimezone(timezone(timedelta(hours=8))).strftime('%Y-%m-%dT%H:%M:%S+08:00')


class Chain:
    def __init__(self, env):
        self.env = env
        self.steps = []

    def run(self, label, argv, expect=0):
        started = time.time()
        proc = subprocess.run([sys.executable] + argv, cwd=str(ROOT),
                              capture_output=True, text=True, encoding='utf-8',
                              errors='replace', env=self.env)
        output = ((proc.stdout or '') + (proc.stderr or '')).rstrip('\n')
        self.steps.append({'label': label, 'exit': proc.returncode,
                           'elapsed': round(time.time() - started, 3), 'output': output})
        if proc.returncode != expect:
            raise SystemExit('step ' + label + ' exited ' + str(proc.returncode)
                             + ' (expected ' + str(expect) + ')\n' + output)
        return output


def field(output: str, name: str) -> str:
    match = re.search(r'^' + re.escape(name) + r'[:=]\s*(.+)$', output, re.M)
    return match.group(1).strip() if match else ''


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='offline cloud CLI chain on SQLite')
    parser.add_argument('--work', default='var/drill/offline-cloud')
    parser.add_argument('--keep', action='store_true', help='keep the work directory')
    args = parser.parse_args(argv)
    work = (ROOT / args.work).resolve()
    if work.exists():
        fsutil.remove_tree(work)
    work.mkdir(parents=True, exist_ok=True)
    state = work / 'state'
    backups = work / 'backups'
    env = dict(os.environ)
    env['RESTORE_CLOUD_UNDERLYING'] = 'sqlite'
    started = datetime.now(timezone.utc).replace(microsecond=0)
    name = 'offline-' + started.strftime('%H%M%S')
    chain = Chain(env)
    print('CLOUD_UNDERLYING_MODE: sqlite')
    try:
        display_work = str(work.relative_to(ROOT))
    except ValueError:
        display_work = str(work)
    print('WORK: ' + display_work)

    chain.run('make-demo-data', [
        'ops/restore/make_demo_data.py', '--env', 'test', '--backend', 'sqlite',
        '--state-dir', str(state), '--backup-dir', str(backups), '--reset',
    ])
    chain.run('snapshot-source', [
        'ops/restore/snapshot_source.py', '--instance', 'source', '--backend', 'sqlite',
        '--out', str(work / 'snapshot.json'), '--state-dir', str(state),
        '--backup-dir', str(backups),
    ])
    create_out = chain.run('pitr-restore-cloud', [
        'ops/restore/pitr_restore.py', '--env', 'test', '--backend', 'cloud',
        '--allow-simulated', '--target-time', beijing(started),
        '--new-instance-name', name, '--bastion-cidr', BASTION,
        '--json', str(work / 'pitr.json'), '--state-dir', str(state),
        '--backup-dir', str(backups),
    ])
    verify_out = chain.run('verify-pass', [
        'ops/restore/verify_restore.py', '--snapshot', str(work / 'snapshot.json'),
        '--instance', name, '--backend', 'cloud',
        '--out-json', str(work / 'verify-pass.json'), '--state-dir', str(state),
        '--backup-dir', str(backups),
    ])
    chain.run('break-one-row', [
        'ops/restore/drill_break.py', '--instance', name, '--backend', 'cloud',
        '--table', 'audit_events', '--mode', 'delete-row',
        '--state-dir', str(state), '--backup-dir', str(backups),
    ])
    fail_out = chain.run('verify-fail', [
        'ops/restore/verify_restore.py', '--snapshot', str(work / 'snapshot.json'),
        '--instance', name, '--backend', 'cloud',
        '--out-json', str(work / 'verify-fail.json'), '--state-dir', str(state),
        '--backup-dir', str(backups),
    ], expect=1)
    delete_out = chain.run('delete-instance', [
        'ops/restore/delete_instance.py', '--instance', name, '--backend', 'cloud',
        '--state-dir', str(state), '--backup-dir', str(backups),
    ])

    record_path = state / 'cloud' / (name + '.json')
    if record_path.exists():
        raise SystemExit('cloud API record still exists after delete: ' + str(record_path))
    print('')
    print('CLOUD_API_REQUEST db_instance_identifier=' + name + ' bastion_cidr=' + BASTION
          + ' restore_to_time=' + beijing(started))
    print('CLOUD_UNDERLYING: sqlite-offline')
    print('VERDICT_PASS: ' + (field(verify_out, 'VERDICT') or 'MISSING'))
    print('VERDICT: ' + (field(verify_out, 'VERDICT') or 'MISSING'))
    print('FAILED_TABLES: ' + (field(fail_out, 'FAILED_TABLES') or 'MISSING'))
    print('CLOUD_CREATE_EXIT=0')
    print('CLOUD_VERIFY_FAIL_EXIT=1')
    print('CLOUD_DELETE_EXIT=0')
    if 'deleted' not in delete_out:
        raise SystemExit('delete_instance did not report status=deleted')
    if field(fail_out, 'FAILED_TABLES') != 'audit_events':
        raise SystemExit('verify-fail did not name audit_events')
    if not args.keep:
        fsutil.remove_tree(work)
    print('ELAPSED_SECONDS=' + str(round(sum(s['elapsed'] for s in chain.steps), 3)))
    print('EXIT=0')
    return 0


if __name__ == '__main__':
    sys.exit(main())
