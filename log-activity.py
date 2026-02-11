#!/usr/bin/env python3
"""Log activity to Mission Control.

Usage (positional): log-activity.py type description [status] [priority] [metadata_json]
Usage (flags):      log-activity.py --type X --description Y [--status S] [--priority P] [--metadata '{}']
"""
import sys, json, urllib.request, base64, argparse

def log(type, description, status="success", metadata=None, priority="routine"):
    data = json.dumps({"type": type, "description": description, "status": status,
                        "metadata": metadata or {}, "priority": priority}).encode()
    auth = base64.b64encode(b"jeka:sparkLife2026").decode()
    req = urllib.request.Request("http://localhost:8081/api/activity", data=data,
        headers={"Content-Type": "application/json", "Authorization": f"Basic {auth}"})
    try:
        resp = urllib.request.urlopen(req)
        print(resp.read().decode())
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    # Detect flag-style vs positional
    if any(a.startswith('--') for a in sys.argv[1:]):
        parser = argparse.ArgumentParser()
        parser.add_argument('--type', required=True)
        parser.add_argument('--description', required=True)
        parser.add_argument('--status', default='success')
        parser.add_argument('--priority', default='routine')
        parser.add_argument('--metadata', default='{}')
        args = parser.parse_args()
        log(args.type, args.description, args.status, json.loads(args.metadata), args.priority)
    else:
        args = sys.argv[1:]
        if len(args) < 2:
            print("Usage: log-activity.py type description [status] [priority] [metadata_json]")
            sys.exit(1)
        status = args[2] if len(args) > 2 else "success"
        priority = args[3] if len(args) > 3 else "routine"
        meta = json.loads(args[4]) if len(args) > 4 else {}
        log(args[0], args[1], status, meta, priority)
