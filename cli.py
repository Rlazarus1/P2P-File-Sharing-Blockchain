"""
cli.py - Command-line interface for the P2P Blockchain File Sharing system.

Talks to a running node via its JSON API.

Usage:
    python cli.py status                          # Show node status
    python cli.py upload myfile.txt                # Upload a file
    python cli.py files                            # List all shared files
    python cli.py download <hash> <filename>       # Download a file
    python cli.py search <query>                   # Search files by name
    python cli.py chain                            # View the full blockchain
    python cli.py peers                            # List connected peers
    python cli.py connect http://127.0.0.1:5001    # Connect to a peer
"""

import argparse
import json
import sys
import requests

DEFAULT_NODE = "http://127.0.0.1:5000"


def api(node: str, endpoint: str, method="GET", **kwargs):
    """Make an API call to the node."""
    url = f"{node.rstrip('/')}{endpoint}"
    try:
        if method == "GET":
            r = requests.get(url, timeout=10, **kwargs)
        else:
            r = requests.post(url, timeout=30, **kwargs)
        r.raise_for_status()
        return r
    except requests.ConnectionError:
        print(f"\n  [!] Cannot connect to node at {node}")
        print(f"      Make sure the node is running:  python app.py --port {node.split(':')[-1]}\n")
        sys.exit(1)
    except requests.HTTPError as e:
        print(f"\n  [!] API error: {e}\n")
        sys.exit(1)


# ── Commands ──────────────────────────────────────────────────────────

def cmd_status(args):
    r = api(args.node, "/api/status")
    s = r.json()
    print(f"""
  ╔══════════════════════════════════════════╗
  ║   P2P Blockchain Node Status             ║
  ╠══════════════════════════════════════════╣
  ║  Node:        {s['node']:<27}║
  ║  URL:         {s['url']:<27}║
  ║  Blocks:      {s['chain_length']:<27}║
  ║  Files:       {s['files']:<27}║
  ║  Peers:       {s['peers']:<27}║
  ║  Chain Valid:  {str(s['chain_valid']):<26}║
  ╚══════════════════════════════════════════╝
""")


def cmd_upload(args):
    filepath = args.file
    print(f"\n  Uploading '{filepath}'...")
    with open(filepath, "rb") as f:
        r = api(args.node, "/api/files/upload", method="POST",
                files={"file": (filepath.split("/")[-1].split("\\")[-1], f)})
    data = r.json()
    meta = data.get("file", {})
    block = data.get("block", {})
    print(f"  [OK] File uploaded and mined!")
    print(f"       Name:    {meta.get('filename')}")
    print(f"       Hash:    {meta.get('file_hash', 'N/A')[:32]}...")
    print(f"       Size:    {meta.get('size_bytes', 0):,} bytes")
    if block:
        print(f"       Block:   #{block.get('index')}")
    print()


def cmd_files(args):
    r = api(args.node, "/api/files")
    files = r.json().get("files", [])
    if not files:
        print("\n  No files shared on the network yet.\n")
        return

    print(f"\n  {'Filename':<30} {'Size':>10}   {'SHA-256 Hash':<40} {'Block':>5}")
    print(f"  {'─'*30} {'─'*10}   {'─'*40} {'─'*5}")
    for f in files:
        size = f"{f['size_bytes']:,} B"
        print(f"  {f['filename']:<30} {size:>10}   {f['file_hash'][:40]} #{f.get('block_index','?'):>4}")
    print()


def cmd_download(args):
    print(f"\n  Downloading '{args.filename}'...")
    r = api(args.node, "/api/files/download",
            params={"file_hash": args.hash, "filename": args.filename})

    out_path = args.output or args.filename
    with open(out_path, "wb") as f:
        f.write(r.content)
    print(f"  [OK] Saved to '{out_path}' ({len(r.content):,} bytes)\n")


def cmd_search(args):
    r = api(args.node, "/api/files")
    files = r.json().get("files", [])
    query = args.query.lower()
    matches = [f for f in files if query in f.get("filename", "").lower()]

    if not matches:
        print(f"\n  No files matching '{args.query}'.\n")
        return

    print(f"\n  Search results for '{args.query}':")
    for f in matches:
        print(f"    - {f['filename']}  ({f['size_bytes']:,} B)  hash={f['file_hash'][:24]}...")
    print()


def cmd_chain(args):
    r = api(args.node, "/api/chain")
    chain = r.json().get("chain", [])

    print(f"\n  Blockchain ({len(chain)} blocks):")
    print(f"  {'─'*70}")
    for b in chain:
        files = b["data"].get("files", [])
        file_str = ", ".join(f["filename"] for f in files) if files else "(genesis)" if b["index"] == 0 else "(no files)"
        print(f"  Block #{b['index']:<4}  nonce={b['nonce']:<8}  hash={b['hash'][:28]}...")
        print(f"             prev={b['previous_hash'][:28]}...")
        print(f"             files: {file_str}")
        print(f"  {'─'*70}")
    print()


def cmd_peers(args):
    r = api(args.node, "/api/peers")
    peers = r.json().get("peers", [])
    if not peers:
        print("\n  No peers connected.\n")
        return
    print(f"\n  Connected peers:")
    for p in peers:
        print(f"    - {p}")
    print()


def cmd_connect(args):
    print(f"\n  Connecting to {args.peer_url}...")
    r = api(args.node, "/api/peers/register", method="POST",
            json={"peer_url": args.peer_url})
    print(f"  [OK] Peer registered.\n")


# ── Main ──────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="P2P Blockchain File Sharing — CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python cli.py status
  python cli.py upload myfile.txt
  python cli.py files
  python cli.py download abc123... myfile.txt
  python cli.py chain
  python cli.py peers
  python cli.py connect http://127.0.0.1:5001
        """,
    )
    parser.add_argument("--node", default=DEFAULT_NODE, help=f"Node URL (default: {DEFAULT_NODE})")

    sub = parser.add_subparsers(dest="command", help="Command to run")

    sub.add_parser("status", help="Show node status")

    p_upload = sub.add_parser("upload", help="Upload a file")
    p_upload.add_argument("file", help="Path to the file to upload")

    sub.add_parser("files", help="List all shared files")

    p_dl = sub.add_parser("download", help="Download a file")
    p_dl.add_argument("hash", help="SHA-256 hash of the file")
    p_dl.add_argument("filename", help="Original filename")
    p_dl.add_argument("-o", "--output", help="Output path (default: original filename)")

    p_search = sub.add_parser("search", help="Search files by name")
    p_search.add_argument("query", help="Search query")

    sub.add_parser("chain", help="View the blockchain")
    sub.add_parser("peers", help="List connected peers")

    p_conn = sub.add_parser("connect", help="Connect to a peer")
    p_conn.add_argument("peer_url", help="Peer URL (e.g. http://127.0.0.1:5001)")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(0)

    commands = {
        "status": cmd_status,
        "upload": cmd_upload,
        "files": cmd_files,
        "download": cmd_download,
        "search": cmd_search,
        "chain": cmd_chain,
        "peers": cmd_peers,
        "connect": cmd_connect,
    }
    commands[args.command](args)


if __name__ == "__main__":
    main()
