"""
blockchain.py - Core blockchain implementation for P2P file sharing.
"""

import hashlib
import json
import time
from typing import List, Optional


class Block:
    def __init__(self, index, timestamp, data, previous_hash, nonce=0):
        self.index = index
        self.timestamp = timestamp
        self.data = data
        self.previous_hash = previous_hash
        self.nonce = nonce
        self.hash = self.calculate_hash()

    def calculate_hash(self):
        s = json.dumps({"index": self.index, "timestamp": self.timestamp,
                        "data": self.data, "previous_hash": self.previous_hash,
                        "nonce": self.nonce}, sort_keys=True)
        return hashlib.sha256(s.encode()).hexdigest()

    def to_dict(self):
        return {"index": self.index, "timestamp": self.timestamp,
                "data": self.data, "previous_hash": self.previous_hash,
                "nonce": self.nonce, "hash": self.hash}

    @classmethod
    def from_dict(cls, d):
        block = cls(d["index"], d["timestamp"], d["data"],
                    d["previous_hash"], d["nonce"])
        block.hash = d["hash"]
        return block


class Blockchain:
    DIFFICULTY = 3

    def __init__(self):
        self.chain = []
        self.pending_files = []
        genesis = Block(0, 0, {"message": "Genesis Block"}, "0")
        genesis.hash = genesis.calculate_hash()
        self.chain.append(genesis)

    @property
    def latest_block(self):
        return self.chain[-1]

    def add_file_record(self, meta):
        self.pending_files.append(meta)

    def mine_pending(self, miner_id="node"):
        if not self.pending_files:
            return None
        b = Block(len(self.chain), time.time(),
                  {"miner": miner_id, "files": list(self.pending_files)},
                  self.latest_block.hash)
        target = "0" * self.DIFFICULTY
        while not b.hash.startswith(target):
            b.nonce += 1
            b.hash = b.calculate_hash()
        self.chain.append(b)
        self.pending_files = []
        return b

    def is_chain_valid(self):
        for i in range(1, len(self.chain)):
            c, p = self.chain[i], self.chain[i - 1]
            if c.hash != c.calculate_hash():
                return False
            if c.previous_hash != p.hash:
                return False
            if not c.hash.startswith("0" * self.DIFFICULTY):
                return False
        return True

    def get_all_files(self):
        files = []
        for block in self.chain[1:]:
            for f in block.data.get("files", []):
                # Return a copy so we don't mutate the block's data
                entry = dict(f)
                entry["block_index"] = block.index
                entry["block_hash"] = block.hash
                files.append(entry)
        return files

    def search_files(self, query):
        return [f for f in self.get_all_files()
                if query.lower() in f.get("filename", "").lower()]

    def to_dict(self):
        return {"chain": [b.to_dict() for b in self.chain],
                "pending_files": self.pending_files}

    @classmethod
    def from_dict(cls, d):
        bc = cls.__new__(cls)
        bc.chain = [Block.from_dict(b) for b in d["chain"]]
        bc.pending_files = d.get("pending_files", [])
        return bc

    def __len__(self):
        return len(self.chain)

    def __repr__(self):
        return f"<Blockchain blocks={len(self.chain)} pending={len(self.pending_files)} valid={self.is_chain_valid()}>"
