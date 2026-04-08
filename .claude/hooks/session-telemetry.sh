#!/usr/bin/env bash
# cc-rig hook: session-telemetry -- append session metrics to telemetry file
# Event: Stop
set -euo pipefail

# Session telemetry (requires python3, best-effort)
if command -v python3 >/dev/null 2>&1; then
  python3 << 'PYEOF'
import glob, json, os, sys, time

def find_latest_jsonl():
    base = os.path.expanduser('~/.claude/projects')
    if not os.path.isdir(base):
        return None
    cwd = os.getcwd()
    project_dir = cwd.replace('/', '-')
    project_path = os.path.join(base, project_dir)
    if not os.path.isdir(project_path):
        return None
    files = glob.glob(os.path.join(project_path, '*.jsonl'))
    if not files:
        return None
    return max(files, key=os.path.getmtime)

PRICING = {
    'opus': (15.0, 75.0, 18.75, 1.50),
    'sonnet': (3.0, 15.0, 3.75, 0.30),
    'haiku': (0.80, 4.0, 1.0, 0.08),
}

def parse_session(path):
    turn_count = 0
    tool_call_count = 0
    model = 'sonnet'
    compaction_count = 0
    first_ts = None
    last_ts = None
    # Collect assistant usage entries with cache keys for dedup.
    usage_entries = []  # list of (cache_key, usage_dict)
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                except (json.JSONDecodeError, ValueError):
                    continue
                msg_type = msg.get('type', '')
                ts = msg.get('timestamp')
                if ts:
                    if first_ts is None:
                        first_ts = ts
                    last_ts = ts
                if msg_type == 'human':
                    turn_count += 1
                elif msg_type == 'assistant':
                    inner = msg.get('message', {})
                    m = inner.get('model', '')
                    if 'opus' in m:
                        model = 'opus'
                    elif 'haiku' in m:
                        model = 'haiku'
                    elif m:
                        model = 'sonnet'
                    usage = inner.get('usage', {})
                    ck = (usage.get('cache_creation_input_tokens', 0),
                          usage.get('cache_read_input_tokens', 0))
                    usage_entries.append((ck, usage))
                    for block in inner.get('content', []):
                        if isinstance(block, dict) and block.get('type') == 'tool_use':
                            tool_call_count += 1
                elif msg_type == 'system' and 'compact' in str(msg).lower():
                    compaction_count += 1
    except (OSError, IOError):
        return None
    # Dedup: consecutive entries with identical cache keys, keep last.
    deduped = []
    for i, (ck, usage) in enumerate(usage_entries):
        is_last = (i == len(usage_entries) - 1) or (usage_entries[i + 1][0] != ck)
        if is_last:
            deduped.append(usage)
    t_in = t_out = t_cc = t_cr = 0
    for usage in deduped:
        t_in += usage.get('input_tokens', 0)
        t_out += usage.get('output_tokens', 0)
        t_cc += usage.get('cache_creation_input_tokens', 0)
        t_cr += usage.get('cache_read_input_tokens', 0)
    total_cache = t_cc + t_cr
    cache_read_ratio = (t_cr / total_cache) if total_cache > 0 else 0.0
    entries_deduped = len(usage_entries) - len(deduped)
    return {
        'turn_count': turn_count,
        'tool_call_count': tool_call_count,
        'model': model,
        'input_tokens': t_in,
        'output_tokens': t_out,
        'cache_creation_tokens': t_cc,
        'cache_read_tokens': t_cr,
        'compaction_count': compaction_count,
        'first_ts': first_ts,
        'last_ts': last_ts,
        'cache_read_ratio': cache_read_ratio,
        'entries_deduped': entries_deduped,
    }

path = find_latest_jsonl()
if not path:
    sys.exit(0)

metrics = parse_session(path)
if not metrics:
    sys.exit(0)

# Calculate duration
duration_min = 0
if metrics['first_ts'] and metrics['last_ts']:
    try:
        # Timestamps may be ISO format or epoch
        ft = metrics['first_ts']
        lt = metrics['last_ts']
        if isinstance(ft, str) and isinstance(lt, str):
            from datetime import datetime
            t1 = datetime.fromisoformat(ft.replace('Z', '+00:00'))
            t2 = datetime.fromisoformat(lt.replace('Z', '+00:00'))
            duration_min = max(0, (t2 - t1).total_seconds() / 60)
        elif isinstance(ft, (int, float)) and isinstance(lt, (int, float)):
            duration_min = max(0, (lt - ft) / 60)
    except (ValueError, TypeError):
        pass

# Calculate cost
p = PRICING[metrics['model']]
cost = (
    metrics['input_tokens'] * p[0]
    + metrics['output_tokens'] * p[1]
    + metrics['cache_creation_tokens'] * p[2]
    + metrics['cache_read_tokens'] * p[3]
) / 1_000_000

record = {
    'timestamp': time.strftime('%Y-%m-%dT%H:%M:%S%z'),
    'session_file': os.path.basename(path),
    'duration_minutes': round(duration_min, 1),
    'turn_count': metrics['turn_count'],
    'tool_call_count': metrics['tool_call_count'],
    'model': metrics['model'],
    'input_tokens': metrics['input_tokens'],
    'output_tokens': metrics['output_tokens'],
    'estimated_cost_usd': round(cost, 4),
    'compaction_count': metrics['compaction_count'],
    'cache_read_ratio': round(metrics['cache_read_ratio'], 4),
    'entries_deduped': metrics['entries_deduped'],
}

telemetry_path = os.path.join('.claude', 'telemetry.jsonl')
os.makedirs(os.path.dirname(telemetry_path), exist_ok=True)
with open(telemetry_path, 'a') as f:
    f.write(json.dumps(record) + '\n')

total_tokens = (
    metrics['input_tokens'] + metrics['output_tokens']
    + metrics['cache_creation_tokens'] + metrics['cache_read_tokens']
)
use_color = os.isatty(1) and not os.environ.get('NO_COLOR')
G = '\033[32m' if use_color else ''
C = '\033[36m' if use_color else ''
B = '\033[1m' if use_color else ''
D = '\033[2m' if use_color else ''
R = '\033[0m' if use_color else ''
cache_pct = f'{metrics["cache_read_ratio"]:.0%}'
dedup_note = ''
if metrics['entries_deduped'] > 0:
    dedup_note = f' | deduped {metrics["entries_deduped"]}'
print(f'{B}{C}Telemetry saved{R}  '
      f'{metrics["turn_count"]} turns, '
      f'{total_tokens:,} tokens, '
      f'{G}~${cost:.2f}{R} | '
      f'cache {G}{cache_pct}{R}{dedup_note}')
PYEOF
fi

exit 0
