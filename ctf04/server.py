"""Local stand-in for the (dead) ECW challenge server.

Listens on a TCP port and, for every connection, spawns a fresh
address_book.exe whose stdin/stdout are bridged to the socket. This lets
the solve script's --local mode exercise the exact same network code path it
would use against the remote server.

Usage:
    python server.py                # 127.0.0.1:1234, serves until Ctrl+C
    python server.py --port 4444
    python server.py --once         # handle a single connection then exit

Then, in another terminal:
    python solve_nosso.py --local
"""

import argparse
import os
import socket
import subprocess
import sys
import threading

BASE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(BASE, "address_book.exe")


def socket_to_proc(sock, proc):
    """Forward bytes received from the client into the child's stdin."""
    try:
        while True:
            data = sock.recv(4096)
            if not data:
                break
            proc.stdin.write(data)
            proc.stdin.flush()
    except (OSError, ValueError):
        pass
    finally:
        try:
            proc.stdin.close()
        except OSError:
            pass


def proc_to_socket(proc, sock):
    """Forward the child's stdout into the client socket."""
    try:
        fd = proc.stdout.fileno()
        while True:
            data = os.read(fd, 4096)
            if not data:
                break
            sock.sendall(data)
    except OSError:
        pass
    finally:
        try:
            sock.shutdown(socket.SHUT_WR)
        except OSError:
            pass


def handle(conn, addr):
    print("[server] connection from %s:%d" % addr, flush=True)
    proc = subprocess.Popen(
        [BIN],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        cwd=BASE,
        bufsize=0,
    )

    t_in = threading.Thread(target=socket_to_proc, args=(conn, proc), daemon=True)
    t_out = threading.Thread(target=proc_to_socket, args=(proc, conn), daemon=True)
    t_in.start()
    t_out.start()

    # Wait for the target to finish/close stdout, then clean up.
    t_out.join()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()

    try:
        conn.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    conn.close()
    print("[server] connection closed (target exit code %s)" % proc.returncode, flush=True)


def main():
    ap = argparse.ArgumentParser(description="Local TCP server for address_book.exe")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=1234)
    ap.add_argument("--once", action="store_true", help="serve a single connection")
    args = ap.parse_args()

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((args.host, args.port))
    srv.listen(1)
    print("[server] listening on %s:%d" % (args.host, args.port), flush=True)

    try:
        while True:
            conn, addr = srv.accept()
            handle(conn, addr)
            if args.once:
                break
    except KeyboardInterrupt:
        pass
    finally:
        srv.close()
        print("[server] stopped", flush=True)


if __name__ == "__main__":
    main()
