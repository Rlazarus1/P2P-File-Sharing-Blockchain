"""
peer.py - P2P networking layer for node discovery and file transfer.

Each node runs an HTTP server (Flask) that other peers can talk to.
Peers register with each other, announce files, and transfer data.
"""

import requests
import time
from typing import Dict, List, Set


class PeerNetwork:
    """Manages connections to other peer nodes on the network."""

    def __init__(self, host: str = "127.0.0.1", port: int = 5000):
        self.host = host
        self.port = port
        self.node_id = f"{host}:{port}"
        self.peers: Dict[str, dict] = {}  # node_id -> {url, last_seen, ...}

    @property
    def node_url(self) -> str:
        return f"http://{self.host}:{self.port}"

    # ── Peer management ───────────────────────────────────────────────

    def register_peer(self, peer_url: str) -> bool:
        """Add a peer to our known peers list."""
        peer_url = peer_url.rstrip("/")
        if peer_url == self.node_url:
            return False  # don't register ourselves

        self.peers[peer_url] = {
            "url": peer_url,
            "last_seen": time.time(),
            "status": "active",
        }
        return True

    def remove_peer(self, peer_url: str):
        peer_url = peer_url.rstrip("/")
        self.peers.pop(peer_url, None)

    def get_active_peers(self) -> List[str]:
        return [p["url"] for p in self.peers.values() if p["status"] == "active"]

    # ── Network operations ────────────────────────────────────────────

    def announce_to_peer(self, peer_url: str) -> bool:
        """Tell a remote peer about ourselves so they add us."""
        try:
            resp = requests.post(
                f"{peer_url}/api/peers/register",
                json={"peer_url": self.node_url},
                timeout=5,
            )
            return resp.status_code == 200
        except requests.RequestException:
            return False

    def discover_peers(self, seed_url: str) -> List[str]:
        """Ask a seed peer for its peer list (bootstrap discovery)."""
        try:
            resp = requests.get(f"{seed_url}/api/peers", timeout=5)
            if resp.status_code == 200:
                remote_peers = resp.json().get("peers", [])
                for p in remote_peers:
                    self.register_peer(p)
                return remote_peers
        except requests.RequestException:
            pass
        return []

    def broadcast_block(self, block_dict: dict) -> int:
        """Send a newly mined block to all known peers. Returns success count."""
        success = 0
        for peer_url in self.get_active_peers():
            try:
                resp = requests.post(
                    f"{peer_url}/api/chain/receive_block",
                    json=block_dict,
                    timeout=5,
                )
                if resp.status_code == 200:
                    success += 1
            except requests.RequestException:
                self.peers[peer_url]["status"] = "unreachable"
        return success

    def request_file(self, peer_url: str, file_hash: str, filename: str) -> bytes | None:
        """Download a file from a specific peer."""
        try:
            resp = requests.get(
                f"{peer_url}/api/files/download",
                params={"file_hash": file_hash, "filename": filename},
                timeout=30,
            )
            if resp.status_code == 200:
                return resp.content
        except requests.RequestException:
            pass
        return None

    def search_network(self, file_hash: str, filename: str) -> List[str]:
        """Ask all peers if they have a file. Returns list of peer URLs that do."""
        holders = []
        for peer_url in self.get_active_peers():
            try:
                resp = requests.get(
                    f"{peer_url}/api/files/check",
                    params={"file_hash": file_hash, "filename": filename},
                    timeout=5,
                )
                if resp.status_code == 200 and resp.json().get("available"):
                    holders.append(peer_url)
            except requests.RequestException:
                pass
        return holders

    def sync_chain(self, peer_url: str) -> dict | None:
        """Fetch the full chain from a peer (for initial sync)."""
        try:
            resp = requests.get(f"{peer_url}/api/chain", timeout=10)
            if resp.status_code == 200:
                return resp.json()
        except requests.RequestException:
            pass
        return None

    def __repr__(self):
        active = len(self.get_active_peers())
        return f"<PeerNetwork node={self.node_id} peers={active}>"
