from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from openclaw_center.backend.server import BackendServer


def request(base: str, path: str, payload: dict | None = None):
    if payload is None:
        with urlopen(f'{base}{path}') as response:
            return json.load(response)
    data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    req = Request(f'{base}{path}', data=data, headers={'Content-Type': 'application/json'}, method='POST')
    with urlopen(req) as response:
        return json.load(response)


def main() -> None:
    parser = argparse.ArgumentParser(description='Live-check the OpenClaw Command Center against a real openclaw installation.')
    parser.add_argument('--message', default='请汇报当前 OpenClaw 运行状态。')
    parser.add_argument('--stop-after', type=float, default=0.0, help='Stop streaming after N seconds to prove stop-generation.')
    parser.add_argument('--toggle-plugin', default='', help='Plugin id to enable then disable for proof.')
    parser.add_argument('--restart-gateway', action='store_true')
    parser.add_argument('--switch-model', default='', help='Model id to activate for proof.')
    parser.add_argument('--log-query', default='error')
    parser.add_argument('--output', default='reports/sandbox-validation-round1.json', help='JSON file to save the verification transcript.')
    args = parser.parse_args()

    report = {
        'execution_status': 'running',
        'validated_on_real_machine': False,
        'environment': {
            'transport': 'local-backend + openclaw CLI bridge',
            'requires': ['openclaw binary on PATH', 'real machine or workstation environment'],
        },
        'steps': [],
        'final_conclusion': '',
    }

    def record(name: str, success: bool, output, failure_reason: str | None = None, constraints: list[str] | None = None):
        report['steps'].append({
            'name': name,
            'success': success,
            'output': output,
            'failure_reason': failure_reason,
            'constraints': constraints or [],
        })

    server = BackendServer(port=3888)
    server.start()
    base = 'http://127.0.0.1:3888'
    try:
        dashboard = request(base, '/api/dashboard')
        dashboard_view = {
            'bridge': dashboard['bridge'],
            'gateway': dashboard['gateway'],
            'currentModel': dashboard['currentModel'],
            'currentAgent': dashboard['currentAgent'],
            'services': dashboard['services'],
            'plugins': dashboard['plugins'][:5],
        }
        print('=== dashboard ===')
        print(json.dumps(dashboard_view, ensure_ascii=False, indent=2))
        bridge_ok = bool(dashboard['bridge']['available'])
        record(
            'service-status',
            bridge_ok,
            dashboard_view,
            None if bridge_ok else 'openclaw binary not found on PATH',
            [] if bridge_ok else ['openclaw missing in current environment'],
        )

        session = request(base, '/api/sessions', {'title': 'live-check'})
        stream = request(base, '/api/chat/start', {'session_id': session['id'], 'message': args.message})
        stream_id = stream['stream_id']
        started_at = time.time()
        stream_events = []
        stopped = False
        print('\n=== stream ===')
        while True:
            payload = request(base, f'/api/chat/streams/{stream_id}')
            for event in payload.get('events', []):
                print(event)
                stream_events.append(event)
            if args.stop_after and time.time() - started_at >= args.stop_after and not stopped:
                stop_result = request(base, '/api/chat/stop', {'stream_id': stream_id})
                print('\n=== stop-generation ===')
                print(stop_result)
                stopped = True
                record('stop-generation', bool(stop_result.get('stopped')), stop_result, None if stop_result.get('stopped') else 'stream was not running')
                break
            if payload.get('done'):
                break
            time.sleep(0.25)
        stream_error = next((e.get('data') for e in stream_events if e.get('type') == 'error'), None)
        stream_success = bool(stream_events) and stream_error is None
        record('send-message', stream_success, stream_events, stream_error, [] if stream_success else ['openclaw missing or agent execution failed'])
        record('stream-response', stream_success, stream_events, stream_error, [] if stream_success else ['openclaw missing or no stream output'])

        if args.switch_model:
            switch_result = request(base, '/api/models/activate', {'model_id': args.switch_model})
            print('\n=== switch-model ===')
            print(switch_result)
            record('switch-model', bool(switch_result.get('ok')), switch_result, switch_result.get('stderr') or switch_result.get('stdout') or None)

        log_result = request(base, f'/api/logs?query={args.log_query}')[:5]
        print('\n=== search-logs ===')
        print(log_result)
        record('search-logs', len(log_result) > 0, log_result, None if log_result else 'no log results returned')

        if args.toggle_plugin:
            enable_result = request(base, '/api/plugins/action', {'plugin_id': args.toggle_plugin, 'enabled': True})
            disable_result = request(base, '/api/plugins/action', {'plugin_id': args.toggle_plugin, 'enabled': False})
            print('\n=== enable-plugin ===')
            print(enable_result)
            print('\n=== disable-plugin ===')
            print(disable_result)
            plugin_success = bool(enable_result.get('ok')) and bool(disable_result.get('ok'))
            record('plugin-enable-disable', plugin_success, {'enable': enable_result, 'disable': disable_result}, None if plugin_success else 'plugin command failed')

        if args.restart_gateway:
            restart_result = request(base, '/api/services/action', {'action': 'restart'})
            print('\n=== restart-gateway ===')
            print(restart_result)
            record('restart-gateway', bool(restart_result.get('ok')), restart_result, restart_result.get('stderr') or restart_result.get('stdout') or None)

        report['validated_on_real_machine'] = bridge_ok
        report['execution_status'] = 'completed'
        failed = [step for step in report['steps'] if not step['success']]
        if failed:
            report['final_conclusion'] = f"Validation completed with {len(failed)} failed step(s)."
        else:
            report['final_conclusion'] = 'Validation completed successfully.'
    finally:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f'\nSaved report to {output_path}')
        server.stop()


if __name__ == '__main__':
    main()
