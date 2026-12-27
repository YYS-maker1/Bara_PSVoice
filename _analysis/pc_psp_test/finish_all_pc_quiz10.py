# -*- coding: utf-8 -*-
"""Monitor/resume the all_pc_quiz10 482-scene run, then compare and restore.

This runs as a background job.  It waits for the existing pc_runner, resumes it
if it exits/stalls with the same checkpoint, and when the checkpoint reaches 482
scenes it runs the quiz10/quiz9 comparisons, builds the full report, closes the
game and restores JPVoice.ini to verbose=0 / writable.
"""
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8')
ROOT = r'D:\Cyc Rose\Bara_re'
BASE = os.path.join(ROOT, '_analysis', 'pc_psp_test')
RUN = 'all_pc_quiz10'
GROUPS = '1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16'
CHECKPOINT = os.path.join(BASE, 'state', 'pc_checkpoint_%s.json' % RUN)
RUNNER = os.path.join(BASE, 'pc_runner.py')
LOG = os.path.join(BASE, 'runs', '%s_watcher.log' % RUN)
DONE_MARK = os.path.join(BASE, 'runs', '%s_FINISHED.txt' % RUN)
PY = sys.executable


def log(msg):
    line = '[%s] %s' % (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), msg)
    print(line, flush=True)
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(line + '\n')


def done_count():
    try:
        d = json.load(open(CHECKPOINT, encoding='utf-8'))
        return len(d.get('done', {}))
    except Exception:
        return 0


def ps_ints(cmd):
    try:
        out = subprocess.check_output(
            ['powershell', '-NoProfile', '-Command', cmd],
            text=True, timeout=60, stderr=subprocess.DEVNULL)
    except Exception:
        return []
    return [int(x) for x in re.findall(r'\d+', out)]


def runner_pids():
    # only pc_runner for this run; the watcher's own command line differs
    cmd = ("(Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
           "Where-Object { $_.CommandLine -match 'pc_runner.py' -and "
           "$_.CommandLine -match '%s' }).ProcessId" % RUN)
    return ps_ints(cmd)


def game_pids():
    return ps_ints("(Get-Process Bara_re -ErrorAction SilentlyContinue).Id")


def kill_game():
    for pid in game_pids():
        subprocess.run(['taskkill', '/F', '/PID', str(pid)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(['taskkill', '/F', '/IM', 'StartJP.exe'],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def kill_runners(pids):
    for pid in pids:
        subprocess.run(['taskkill', '/F', '/PID', str(pid)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def start_runner(tag):
    fn = os.path.join(BASE, 'runs', '%s_watcher_runner_%s.log' % (RUN, tag))
    f = open(fn, 'a', encoding='utf-8')
    p = subprocess.Popen(
        [PY, '-X', 'utf8', RUNNER, '--run', RUN, '--groups', GROUPS,
         '--interval-ms', '180'],
        cwd=ROOT, stdout=f, stderr=subprocess.STDOUT)
    log('launched runner pid=%s log=%s' % (p.pid, fn))
    return p


def run_compare():
    for args in [
        [PY, os.path.join(BASE, 'compare_voice_quiz10.py'), '--run', RUN,
         '--tag', '_quiz10'],
        [PY, os.path.join(BASE, 'compare_voice.py'), '--run', RUN,
         '--tag', '_quiz9'],
        [PY, os.path.join(BASE, 'summarize_quiz10_full.py')],
    ]:
        log('run ' + ' '.join(args))
        r = subprocess.run(args, cwd=ROOT)
        log('exit %s' % r.returncode)


def restore_env():
    kill_game()
    ini = os.path.join(ROOT, 'JPVoice.ini')
    subprocess.run(['powershell', '-NoProfile', '-Command',
                    "Set-ItemProperty -Path '%s' -Name IsReadOnly -Value $false" % ini],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        s = open(ini, encoding='utf-8').read()
        s = re.sub(r'(?m)^verbose\s*=\s*\d+', 'verbose=0', s)
        open(ini, 'w', encoding='utf-8', newline='').write(s)
        log('restored JPVoice.ini verbose=0 writable')
    except Exception as e:
        log('INI restore failed: %s' % e)


def main():
    log('watcher start; done=%d' % done_count())
    last_done = -1
    last_change = time.time()
    restarts = 0
    while True:
        done = done_count()
        if done >= 482:
            log('checkpoint complete: 482/482')
            break
        if done != last_done:
            last_done = done
            last_change = time.time()
            log('progress %d/482' % done)
        pids = runner_pids()
        if not pids:
            # runner exited early (navigation failure or interrupted); resume
            if restarts >= 20:
                log('too many runner exits; stopping (done=%d)' % done)
                return 2
            log('no live runner at done=%d; restarting' % done)
            kill_game()
            time.sleep(5)
            start_runner('r%02d' % (restarts + 1))
            restarts += 1
            time.sleep(30)
            last_change = time.time()
            continue
        if time.time() - last_change > 1200:
            log('no progress 20min at done=%d; killing runner/game and restarting' % done)
            kill_runners(pids)
            kill_game()
            time.sleep(5)
            if restarts >= 20:
                log('too many restarts; stopping')
                return 2
            start_runner('s%02d' % (restarts + 1))
            restarts += 1
            time.sleep(30)
            last_change = time.time()
            continue
        time.sleep(60)
    # complete
    log('running full comparisons')
    run_compare()
    restore_env()
    with open(DONE_MARK, 'w', encoding='utf-8') as f:
        f.write('completed %s\ndone=482\n' % datetime.now().isoformat())
    log('done marker %s' % DONE_MARK)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
