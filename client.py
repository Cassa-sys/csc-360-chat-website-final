import argparse
import socket

HOST = "127.0.0.1"
PORT = 65432


def send_and_receive(client_socket, message):
    client_socket.sendall(message.encode("utf-8"))
    print(f"[SENT] {message}")
    data = client_socket.recv(1024)
    if not data:
        print("[DISCONNECTED] Server closed the connection.")
        return False
    print(f"[REPLIED] From server: {data.decode('utf-8', errors='replace')}")
    return True


def main():
    parser = argparse.ArgumentParser(description="TCP Client for Threaded Server")
    parser.add_argument("--host", default=HOST, help="Server host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=PORT, help="Server port (default: 65432)")
    parser.add_argument("--message", "-m", help="Send a single message instead of interactive mode")
    args = parser.parse_args()

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client_socket:
        client_socket.connect((args.host, args.port))
        print(f"[CONNECTED] Connected to server at {args.host}:{args.port}")

        if args.message is not None:
            send_and_receive(client_socket, args.message)
            return

        print("Type messages to send to the server (type 'quit' or 'exit' to disconnect).")
        while True:
            try:
                message = input("> ")
            except (EOFError, KeyboardInterrupt):
                print("\n[CLOSING] Disconnecting...")
                break

            if message.strip().lower() in {"quit", "exit"}:
                print("[CLOSING] Disconnecting...")
                break

            if not message.strip():
                continue

            if not send_and_receive(client_socket, message):
                break


if __name__ == "__main__":
    main()
