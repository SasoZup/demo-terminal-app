#!/usr/bin/env bash
# cc-rig hook: budget-reminder — display budget status on stop
# Event: Stop
set -euo pipefail

# Color support
if [ -t 1 ] && [ -z "${NO_COLOR:-}" ]; then
  _B="\033[1m"; _C="\033[36m"; _R="\033[0m"
else
  _B=""; _C=""; _R=""
fi

# Read budget from harness config if available
BUDGET="unlimited"

echo ""
printf "${_B}${_C}── Budget Reminder ──${_R}\n"
  echo "Budget: unlimited"

# Session cost tracking (requires python3, best-effort)
if command -v python3 >/dev/null 2>&1; then
  COST_OUTPUT=$(python3 << 'PYEOF'
import glob, json, os, sys

def find_latest_jsonl():
    base = os.path.expanduser('~/.claude/projects')
    if not os.path.isdir(base):
        return None
    # Scope to current project: /path/to/proj -> -path-to-proj
    cwd = os.getcwd()
    project_dir = cwd.replace('/', '-')
    project_path = os.path.join(base, project_dir)
    if not os.path.isdir(project_path):
        return None
    files = glob.glob(os.path.join(project_path, '*.jsonl'))
    if not files:
        return None
    return max(files, key=os.path.getmtime)

# Per-million pricing by model family
PRICING = {
    'opus': (15.0, 75.0, 18.75, 1.50),
    'sonnet': (3.0, 15.0, 3.75, 0.30),
    'haiku': (0.80, 4.0, 1.0, 0.08),
}

def detect_model(path):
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
                if msg.get('type') != 'assistant':
                    continue
                model = msg.get('message', {}).get('model', '')
                if 'opus' in model:
                    return 'opus'
                if 'haiku' in model:
                    return 'haiku'
                if model:
                    return 'sonnet'
    except (OSError, IOError):
        pass
    return 'sonnet'

def parse_session_tokens(path):
    # Collect assistant entries with cache keys for dedup.
    entries = []  # list of (cache_key, usage_dict)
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
                if msg.get('type') != 'assistant':
                    continue
                usage = msg.get('message', {}).get('usage', {})
                ck = (usage.get('cache_creation_input_tokens', 0),
                      usage.get('cache_read_input_tokens', 0))
                entries.append((ck, usage))
    except (OSError, IOError):
        return None
    # Dedup: consecutive entries with identical cache keys, keep last.
    deduped = []
    for i, (ck, usage) in enumerate(entries):
        is_last = (i == len(entries) - 1) or (entries[i + 1][0] != ck)
        if is_last:
            deduped.append(usage)
    t_in = t_out = t_cc = t_cr = 0
    for usage in deduped:
        t_in += usage.get('input_tokens', 0)
        t_out += usage.get('output_tokens', 0)
        t_cc += usage.get('cache_creation_input_tokens', 0)
        t_cr += usage.get('cache_read_input_tokens', 0)
    entries_deduped = len(entries) - len(deduped)
    return t_in, t_out, t_cc, t_cr, entries_deduped, len(entries)

path = find_latest_jsonl()
if not path:
    print('Session tokens: unavailable')
    print('Est. cost: unavailable')
    sys.exit(0)

result = parse_session_tokens(path)
if not result:
    print('Session tokens: unavailable')
    print('Est. cost: unavailable')
    sys.exit(0)

t_in, t_out, t_cc, t_cr, n_deduped, n_raw = result
model = detect_model(path)
p_in, p_out, p_cc, p_cr = PRICING[model]
cost = (t_in * p_in + t_out * p_out + t_cc * p_cc + t_cr * p_cr) / 1_000_000
total_tokens = t_in + t_out + t_cc + t_cr
total_cache = t_cc + t_cr
cache_ratio = (t_cr / total_cache * 100) if total_cache > 0 else 0
label = model.capitalize()
# Color support
use_color = os.isatty(1) and not os.environ.get('NO_COLOR')
G = '\033[32m' if use_color else ''
Y = '\033[33m' if use_color else ''
C = '\033[36m' if use_color else ''
D = '\033[2m' if use_color else ''
B = '\033[1m' if use_color else ''
R = '\033[0m' if use_color else ''
print(f'{B}Tokens{R}  {C}{total_tokens:,}{R}')
print(f'  input        {t_in:,}')
print(f'  output       {t_out:,}')
print(f'  cache create {t_cc:,}')
print(f'  cache read   {G}{t_cr:,}{R}')
print(f'{B}Cache ratio{R}  {G}{cache_ratio:.0f}%{R}')
print(f'{B}Est. cost{R}    {G}{label}: ~${cost:.2f}{R}')
if n_deduped > 0:
    print(f'{B}JSONL dedup{R}  {Y}{n_deduped} PRELIM skipped{R} {D}({n_raw} raw){R}')
PYEOF
  ) 2>/dev/null || COST_OUTPUT='Session tokens: unavailable\nEst. cost: unavailable'
  echo "$COST_OUTPUT"
fi

printf "${_C}─────────────────────${_R}\n"
echo ""

exit 0
