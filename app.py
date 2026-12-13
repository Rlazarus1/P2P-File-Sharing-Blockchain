"""
app.py - Flask web server providing both a browser UI and JSON API.

Run multiple instances on different ports to simulate a P2P network:
    python app.py --port 5000
    python app.py --port 5001 --connect http://127.0.0.1:5000
"""

import os
import time
import tempfile
from flask import (
    Flask, request, jsonify, render_template_string,
    send_file, redirect, url_for, flash
)
from blockchain import Blockchain, Block
from file_manager import FileManager
from peer import PeerNetwork

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-only-change-me")

# ── Globals (initialised in main) ─────────────────────────────────────
blockchain: Blockchain = None
file_mgr: FileManager = None
peer_net: PeerNetwork = None
NODE_NAME: str = "Node"


# ═══════════════════════════════════════════════════════════════════════
#  HTML TEMPLATE  (single-page dashboard)
# ═══════════════════════════════════════════════════════════════════════
HTML_TEMPLATE = r"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{{ node_name }} — P2P Blockchain File Sharing</title>
<style>
  :root {
    --bg: #0f1117; --card: #1a1d27; --accent: #6c63ff;
    --accent2: #00d2ff; --text: #e4e4e7; --muted: #71717a;
    --border: #27272a; --success: #22c55e; --danger: #ef4444;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.6;
  }
  .container { max-width: 1100px; margin: 0 auto; padding: 1.5rem; }

  /* Header */
  header {
    background: linear-gradient(135deg, var(--accent), var(--accent2));
    padding: 2rem 0; text-align: center; margin-bottom: 2rem;
  }
  header h1 { font-size: 2rem; font-weight: 700; color: #fff; }
  header p { color: rgba(255,255,255,.8); margin-top: .3rem; }
  .badge {
    display: inline-block; background: rgba(255,255,255,.2);
    padding: .2rem .7rem; border-radius: 999px; font-size: .8rem;
    margin-top: .5rem; color: #fff;
  }

  /* Stats bar */
  .stats {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(160px,1fr));
    gap: 1rem; margin-bottom: 2rem;
  }
  .stat-card {
    background: var(--card); border: 1px solid var(--border);
    border-radius: 12px; padding: 1.2rem; text-align: center;
  }
  .stat-card .num { font-size: 2rem; font-weight: 700; color: var(--accent); }
  .stat-card .label { font-size: .85rem; color: var(--muted); }

  /* Sections */
  .section {
    background: var(--card); border: 1px solid var(--border);
    border-radius: 12px; padding: 1.5rem; margin-bottom: 1.5rem;
  }
  .section h2 {
    font-size: 1.2rem; margin-bottom: 1rem;
    padding-bottom: .5rem; border-bottom: 1px solid var(--border);
  }

  /* Tables */
  table { width: 100%; border-collapse: collapse; }
  th, td { padding: .7rem .8rem; text-align: left; font-size: .9rem; }
  th { color: var(--muted); font-weight: 600; border-bottom: 1px solid var(--border); }
  tr:hover { background: rgba(108,99,255,.06); }
  td { border-bottom: 1px solid var(--border); }

  /* Buttons & forms */
  .btn {
    padding: .5rem 1.2rem; border: none; border-radius: 8px;
    cursor: pointer; font-size: .85rem; font-weight: 600;
    transition: .2s;
  }
  .btn-primary { background: var(--accent); color: #fff; }
  .btn-primary:hover { background: #5a52e0; }
  .btn-success { background: var(--success); color: #fff; }
  .btn-danger { background: var(--danger); color: #fff; }
  .btn-sm { padding: .35rem .8rem; font-size: .8rem; }
  input[type="text"], input[type="file"] {
    background: var(--bg); border: 1px solid var(--border);
    color: var(--text); padding: .5rem .8rem; border-radius: 8px;
    font-size: .9rem;
  }
  .form-row { display: flex; gap: .8rem; align-items: center; flex-wrap: wrap; }

  /* Flash messages */
  .flash {
    padding: .8rem 1rem; border-radius: 8px; margin-bottom: 1rem;
    font-size: .9rem;
  }
  .flash-success { background: rgba(34,197,94,.15); border: 1px solid var(--success); }
  .flash-error { background: rgba(239,68,68,.15); border: 1px solid var(--danger); }

  /* Block visualisation */
  .block-chain { display: flex; gap: .5rem; overflow-x: auto; padding: .5rem 0; }
  .block-box {
    min-width: 180px; background: var(--bg); border: 1px solid var(--border);
    border-radius: 10px; padding: .8rem; font-size: .78rem; flex-shrink: 0;
  }
  .block-box .idx { color: var(--accent); font-weight: 700; font-size: 1rem; }
  .block-box .hash { color: var(--muted); word-break: break-all; }
  .arrow { color: var(--accent); font-size: 1.5rem; display: flex; align-items: center; }

  /* Responsive */
  @media (max-width: 640px) {
    .stats { grid-template-columns: 1fr 1fr; }
    .form-row { flex-direction: column; }
  }
</style>
</head>
<body>

<header>
  <div class="container">
    <h1>&#x26d3; P2P Blockchain File Sharing</h1>
    <p>Decentralised. Verified. Immutable.</p>
    <span class="badge">{{ node_name }} &mdash; {{ node_url }}</span>
  </div>
</header>

<div class="container">

  <!-- Flash messages -->
  {% with messages = get_flashed_messages(with_categories=true) %}
  {% if messages %}
    {% for cat, msg in messages %}
    <div class="flash flash-{{ cat }}">{{ msg }}</div>
    {% endfor %}
  {% endif %}
  {% endwith %}

  <!-- Stats -->
  <div class="stats">
    <div class="stat-card">
      <div class="num">{{ chain_length }}</div>
      <div class="label">Blocks Mined</div>
    </div>
    <div class="stat-card">
      <div class="num">{{ total_files }}</div>
      <div class="label">Files Shared</div>
    </div>
    <div class="stat-card">
      <div class="num">{{ peer_count }}</div>
      <div class="label">Connected Peers</div>
    </div>
    <div class="stat-card">
      <div class="num">{{ "Valid" if chain_valid else "INVALID" }}</div>
      <div class="label">Chain Status</div>
    </div>
  </div>

  <!-- Upload -->
  <div class="section">
    <h2>&#128228; Upload &amp; Share a File</h2>
    <form method="POST" action="/upload" enctype="multipart/form-data">
      <div class="form-row">
        <input type="file" name="file" required>
        <button type="submit" class="btn btn-primary">Upload &amp; Mine</button>
      </div>
    </form>
  </div>

  <!-- Shared files -->
  <div class="section">
    <h2>&#128193; Shared Files on Chain</h2>
    {% if files %}
    <table>
      <tr><th>File</th><th>Size</th><th>SHA-256</th><th>Block</th><th></th></tr>
      {% for f in files %}
      <tr>
        <td>{{ f.filename }}</td>
        <td>{{ "%.1f KB"|format(f.size_bytes / 1024) }}</td>
        <td style="font-family:monospace;font-size:.75rem;color:var(--muted)">{{ f.file_hash[:16] }}...</td>
        <td>#{{ f.block_index }}</td>
        <td>
          <a href="/download?file_hash={{ f.file_hash }}&filename={{ f.filename }}" class="btn btn-sm btn-success">Download</a>
        </td>
      </tr>
      {% endfor %}
    </table>
    {% else %}
    <p style="color:var(--muted)">No files shared yet. Upload one above!</p>
    {% endif %}
  </div>

  <!-- Peers -->
  <div class="section">
    <h2>&#127760; Connected Peers</h2>
    <div style="display:flex;gap:.8rem;margin-bottom:1rem;flex-wrap:wrap;">
      <form method="POST" action="/connect_peer" style="flex:1;">
        <div class="form-row">
          <input type="text" name="peer_url" placeholder="http://127.0.0.1:5001" style="flex:1;">
          <button type="submit" class="btn btn-primary">Connect</button>
        </div>
      </form>
      <form method="POST" action="/sync">
        <button type="submit" class="btn btn-success">Sync Chain from Peers</button>
      </form>
    </div>
    {% if peers %}
    <table>
      <tr><th>Peer URL</th><th>Status</th><th>Last Seen</th></tr>
      {% for p in peers %}
      <tr>
        <td style="font-family:monospace">{{ p.url }}</td>
        <td>{{ p.status }}</td>
        <td>{{ p.last_seen }}</td>
      </tr>
      {% endfor %}
    </table>
    {% else %}
    <p style="color:var(--muted)">No peers connected. Enter a peer URL above to join a network.</p>
    {% endif %}
  </div>

  <!-- Blockchain visualisation -->
  <div class="section">
    <h2>&#x1f9f1; Blockchain</h2>
    <div class="block-chain">
      {% for b in chain %}
      {% if not loop.first %}<div class="arrow">&rarr;</div>{% endif %}
      <div class="block-box">
        <div class="idx">Block #{{ b.index }}</div>
        <div><strong>Nonce:</strong> {{ b.nonce }}</div>
        <div class="hash">{{ b.hash[:24] }}...</div>
        {% if b.data.files %}
        <div style="margin-top:.3rem;color:var(--accent2)">{{ b.data.files|length }} file(s)</div>
        {% endif %}
      </div>
      {% endfor %}
    </div>
  </div>

</div>
</body>
</html>
"""


# ═══════════════════════════════════════════════════════════════════════
#  WEB UI ROUTES
# ═══════════════════════════════════════════════════════════════════════

@app.route("/")
def index():
    files = blockchain.get_all_files()
    peers_list = [
        {
            "url": v["url"],
            "status": v["status"],
            "last_seen": time.strftime("%H:%M:%S", time.localtime(v["last_seen"])),
        }
        for v in peer_net.peers.values()
    ]
    return render_template_string(
        HTML_TEMPLATE,
        node_name=NODE_NAME,
        node_url=peer_net.node_url,
        chain_length=len(blockchain),
        total_files=len(files),
        peer_count=len(peer_net.get_active_peers()),
        chain_valid=blockchain.is_chain_valid(),
        files=files,
        peers=peers_list,
        chain=[b.to_dict() for b in blockchain.chain],
    )


@app.route("/upload", methods=["POST"])
def upload():
    if "file" not in request.files or request.files["file"].filename == "":
        flash("No file selected.", "error")
        return redirect(url_for("index"))

    f = request.files["file"]
    # Save to temp, then store
    tmp = os.path.join(tempfile.gettempdir(), f.filename)
    f.save(tmp)
    try:
        meta = file_mgr.store_file(tmp)
        meta["uploader"] = NODE_NAME
        meta["timestamp"] = time.time()

        blockchain.add_file_record(meta)
        block = blockchain.mine_pending(miner_id=NODE_NAME)

        # Broadcast to peers
        if block:
            peer_net.broadcast_block(block.to_dict())

        flash(f"'{meta['filename']}' uploaded and mined into Block #{block.index}!", "success")
    finally:
        os.remove(tmp)

    return redirect(url_for("index"))


@app.route("/download")
def download():
    file_hash = request.args.get("file_hash")
    filename = request.args.get("filename")
    if not file_hash or not filename:
        flash("Missing file parameters.", "error")
        return redirect(url_for("index"))

    path = file_mgr.get_file_path(file_hash, filename)
    if path:
        return send_file(str(path), as_attachment=True, download_name=filename)

    # Try to fetch from peers
    holders = peer_net.search_network(file_hash, filename)
    for peer_url in holders:
        data = peer_net.request_file(peer_url, file_hash, filename)
        if data:
            file_mgr.store_bytes(filename, data)
            path = file_mgr.get_file_path(file_hash, filename)
            if path:
                flash(f"Downloaded '{filename}' from peer {peer_url}.", "success")
                return send_file(str(path), as_attachment=True, download_name=filename)

    flash("File not found locally or on any connected peer.", "error")
    return redirect(url_for("index"))


@app.route("/connect_peer", methods=["POST"])
def connect_peer():
    peer_url = request.form.get("peer_url", "").strip().rstrip("/")
    if not peer_url:
        flash("Enter a peer URL.", "error")
        return redirect(url_for("index"))

    peer_net.register_peer(peer_url)
    ok = peer_net.announce_to_peer(peer_url)
    if ok:
        peer_net.discover_peers(peer_url)
        # Sync chain from peer if theirs is longer
        synced = _try_sync_chain(peer_url)
        msg = f"Connected to {peer_url}!"
        if synced:
            msg += f" Synced chain ({len(blockchain)} blocks)."
        flash(msg, "success")
    else:
        flash(f"Registered {peer_url} but couldn't reach it yet.", "error")

    return redirect(url_for("index"))


def _try_sync_chain(peer_url: str) -> bool:
    """Replace our chain with a peer's if theirs is longer and valid."""
    global blockchain
    chain_data = peer_net.sync_chain(peer_url)
    if chain_data:
        candidate = Blockchain.from_dict(chain_data)
        if candidate.is_chain_valid() and len(candidate) > len(blockchain):
            blockchain = candidate
            return True
    return False


@app.route("/sync", methods=["POST"])
def sync():
    """Manually sync chain from all connected peers."""
    synced_from = None
    for peer_url in peer_net.get_active_peers():
        if _try_sync_chain(peer_url):
            synced_from = peer_url
    if synced_from:
        flash(f"Chain synced! Now at {len(blockchain)} blocks.", "success")
    else:
        flash("Already up to date with all peers.", "success")
    return redirect(url_for("index"))


# ═══════════════════════════════════════════════════════════════════════
#  JSON API  (used by peers and the CLI)
# ═══════════════════════════════════════════════════════════════════════

@app.route("/api/chain")
def api_chain():
    return jsonify(blockchain.to_dict())


@app.route("/api/chain/receive_block", methods=["POST"])
def api_receive_block():
    block_data = request.get_json()
    if not block_data:
        return jsonify({"error": "No block data"}), 400

    block = Block.from_dict(block_data)
    # Simple validation: does it link to our latest block?
    if block.previous_hash == blockchain.latest_block.hash:
        blockchain.chain.append(block)
        return jsonify({"status": "accepted", "index": block.index})
    return jsonify({"status": "rejected", "reason": "doesn't link to our chain"}), 409


@app.route("/api/files")
def api_files():
    return jsonify({"files": blockchain.get_all_files()})


@app.route("/api/files/check")
def api_file_check():
    file_hash = request.args.get("file_hash")
    filename = request.args.get("filename")
    path = file_mgr.get_file_path(file_hash, filename)
    return jsonify({"available": path is not None})


@app.route("/api/files/download")
def api_file_download():
    file_hash = request.args.get("file_hash")
    filename = request.args.get("filename")
    path = file_mgr.get_file_path(file_hash, filename)
    if path:
        return send_file(str(path), as_attachment=True, download_name=filename)
    return jsonify({"error": "File not found"}), 404


@app.route("/api/files/upload", methods=["POST"])
def api_file_upload():
    """API endpoint for CLI uploads."""
    if "file" not in request.files:
        return jsonify({"error": "No file in request"}), 400
    f = request.files["file"]
    tmp = os.path.join(tempfile.gettempdir(), f.filename)
    f.save(tmp)
    try:
        meta = file_mgr.store_file(tmp)
        meta["uploader"] = NODE_NAME
        meta["timestamp"] = time.time()
        blockchain.add_file_record(meta)
        block = blockchain.mine_pending(miner_id=NODE_NAME)
        if block:
            peer_net.broadcast_block(block.to_dict())
        return jsonify({"status": "ok", "file": meta, "block": block.to_dict() if block else None})
    finally:
        os.remove(tmp)


@app.route("/api/peers")
def api_peers():
    return jsonify({"peers": peer_net.get_active_peers()})


@app.route("/api/peers/register", methods=["POST"])
def api_register_peer():
    data = request.get_json()
    peer_url = data.get("peer_url", "").rstrip("/")
    if peer_url:
        peer_net.register_peer(peer_url)
        # Auto-sync: if the new peer has a longer chain, adopt it
        _try_sync_chain(peer_url)
        return jsonify({"status": "registered"})
    return jsonify({"error": "No peer_url"}), 400


@app.route("/api/status")
def api_status():
    return jsonify({
        "node": NODE_NAME,
        "url": peer_net.node_url,
        "chain_length": len(blockchain),
        "chain_valid": blockchain.is_chain_valid(),
        "files": len(blockchain.get_all_files()),
        "peers": len(peer_net.get_active_peers()),
    })


# ═══════════════════════════════════════════════════════════════════════
#  MAIN
# ═══════════════════════════════════════════════════════════════════════

def create_node(host="127.0.0.1", port=5000, name=None, connect_to=None):
    """Initialise and return the configured Flask app."""
    global blockchain, file_mgr, peer_net, NODE_NAME

    NODE_NAME = name or f"Node-{port}"
    blockchain = Blockchain()
    file_mgr = FileManager(storage_dir=f"shared_files_{port}")
    peer_net = PeerNetwork(host=host, port=port)

    if connect_to:
        peer_net.register_peer(connect_to)
        peer_net.announce_to_peer(connect_to)
        peer_net.discover_peers(connect_to)
        # Sync blockchain from seed
        chain_data = peer_net.sync_chain(connect_to)
        if chain_data:
            synced = Blockchain.from_dict(chain_data)
            if synced.is_chain_valid() and len(synced) > len(blockchain):
                blockchain = synced
                print(f"[*] Synced chain from {connect_to} ({len(blockchain)} blocks)")

    return app


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="P2P Blockchain File Sharing Node")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--name", default=None, help="Node display name")
    parser.add_argument("--connect", default=None, help="Seed peer URL to connect to")
    args = parser.parse_args()

    create_node(host=args.host, port=args.port, name=args.name, connect_to=args.connect)
    print(f"\n  ⛓  {NODE_NAME} starting on http://{args.host}:{args.port}")
    print(f"  📂  Files stored in: shared_files_{args.port}/")
    if args.connect:
        print(f"  🔗  Connected to seed peer: {args.connect}")
    print()

    app.run(host=args.host, port=args.port, debug=False)
