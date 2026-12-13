# P2P File Sharing with Blockchain

A peer-to-peer file sharing system where every shared file is recorded on a blockchain. Each node runs its own Flask server, stores files locally, and keeps a hash-linked chain of file records (name, SHA-256 hash, size, uploader) secured with proof-of-work. Nodes connect to each other, sync their chains and download files from peers, and file hashes are checked so you can tell if a file was tampered with.

## Features

- Run several nodes on different ports to simulate a P2P network
- Upload a file: it's stored locally, hashed with SHA-256 and recorded in a new mined block
- Proof-of-work mining (difficulty 3) and full chain validation
- Connect to peers, register with them and sync the chain (broadcasts new blocks)
- Search and download files across the network
- Web dashboard per node, plus a JSON API and a command-line client

## Tech

Python, Flask, Requests, hashlib (SHA-256)

## Project structure

```
app.py           Flask node: web UI + JSON API
blockchain.py    Block and Blockchain (proof-of-work, validation, file search)
file_manager.py  local file store, hashing and integrity checks
peer.py          peer list, registration, broadcasting
cli.py           command-line client for a running node
```

## Running it

```bash
pip install -r requirements.txt

# terminal 1
python app.py --port 5000

# terminal 2, a second node that joins the first
python app.py --port 5001 --connect http://127.0.0.1:5000
```

Open http://127.0.0.1:5000 and http://127.0.0.1:5001 in your browser. Each node keeps its files in `shared_files_<port>/`.

Optional: set `FLASK_SECRET_KEY` (see `.env.example`).

### CLI

```bash
python cli.py --help
python cli.py connect http://127.0.0.1:5001
```

## API

| Method | Route | What it does |
| --- | --- | --- |
| GET | `/api/status` | Node info |
| GET | `/api/chain` | Full blockchain |
| POST | `/api/chain/receive_block` | Receive a block from a peer |
| GET | `/api/files` | All file records on the chain |
| GET | `/api/files/check` | Check if this node has a file |
| GET | `/api/files/download` | Download a file |
| POST | `/api/files/upload` | Upload a file |
| GET | `/api/peers` | Known peers |
| POST | `/api/peers/register` | Register a peer |

## License

MIT, see [LICENSE](LICENSE).
