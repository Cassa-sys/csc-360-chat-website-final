from datetime import datetime
import socket
import threading
from flask import Flask, jsonify, render_template, request

TCP_HOST = "127.0.0.1"
TCP_PORT = 65432
WEB_HOST = "127.0.0.1"
WEB_PORT = 5000

app = Flask(__name__)

state_lock = threading.Lock()
clients = {}
messages = []
client_counter = 0
message_counter = 0
clear_generation = 0


def _now_str():
    return datetime.now().strftime("%H:%M:%S")


def handle_clients(conn, addr, client_id):
    address_str = f"{addr[0]}:{addr[1]}"
    client_label = f"Client {client_id}"
    print(f"[NEW CONNECTION] {client_label} connected from {address_str}")

    with state_lock:
        clients[client_id] = {
            "id": client_id,
            "label": client_label,
            "address": address_str,
            "status": "connected",
            "connected_at": _now_str(),
            "disconnected_at": None,
            "message_count": 0,
        }

    try:
        with conn:
            while True:
                data = conn.recv(1024)
                if not data:
                    break

                text = data.decode("utf-8", errors="replace").rstrip("\r\n")
                if not text:
                    continue

                print(f"[RECEIVED] From {client_label} ({address_str}): {text}")

                with state_lock:
                    global message_counter
                    message_counter += 1
                    messages.append(
                        {
                            "id": message_counter,
                            "client_id": client_id,
                            "client_label": client_label,
                            "address": address_str,
                            "text": text,
                            "timestamp": _now_str(),
                        }
                    )
                    if client_id in clients:
                        clients[client_id]["message_count"] += 1

                # Echo the data back to the client
                conn.sendall(data)
    except (ConnectionResetError, BrokenPipeError, OSError) as exc:
        print(f"[CONNECTION ERROR] {client_label} ({address_str}): {exc}")
    finally:
        with state_lock:
            if client_id in clients:
                clients[client_id]["status"] = "disconnected"
                clients[client_id]["disconnected_at"] = _now_str()
        print(f"[DISCONNECTED] {client_label} ({address_str}) closed connection.")


def start_tcp_server(host=TCP_HOST, port=TCP_PORT, ready_event=None):
    global client_counter
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server_socket:
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind((host, port))
        server_socket.listen(10)
        print(f"[LISTENING] TCP Server listening on {host}:{port}")

        if ready_event is not None:
            ready_event.set()

        while True:
            try:
                conn, addr = server_socket.accept()
            except OSError:
                break

            with state_lock:
                client_counter += 1
                client_id = client_counter

            thread = threading.Thread(
                target=handle_clients,
                args=(conn, addr, client_id),
                daemon=True,
            )
            thread.start()


@app.route("/")
def index():
    return render_template("index.html", tcp_host=TCP_HOST, tcp_port=TCP_PORT)


@app.route("/api/state")
def get_state():
    since_id = request.args.get("since_id", default=0, type=int)
    with state_lock:
        client_list = sorted(clients.values(), key=lambda c: c["id"])
        filtered_messages = [m for m in messages if m["id"] > since_id]
        active_count = sum(1 for c in client_list if c["status"] == "connected")
        return jsonify(
            {
                "clients": client_list,
                "messages": filtered_messages,
                "active_clients": active_count,
                "total_clients": len(client_list),
                "total_messages": len(messages),
                "last_message_id": messages[-1]["id"] if messages else 0,
                "generation": clear_generation,
            }
        )


@app.route("/api/clear", methods=["POST"])
def clear_messages():
    global clear_generation
    with state_lock:
        messages.clear()
        clear_generation += 1
        for client in clients.values():
            client["message_count"] = 0
    return jsonify({"ok": True})


if __name__ == "__main__":
    tcp_ready = threading.Event()
    tcp_thread = threading.Thread(
        target=start_tcp_server,
        args=(TCP_HOST, TCP_PORT, tcp_ready),
        daemon=True,
    )
    tcp_thread.start()
    tcp_ready.wait(timeout=5)

    print(f"[WEB] Flask frontend available at http://{WEB_HOST}:{WEB_PORT}")
    app.run(host=WEB_HOST, port=WEB_PORT, debug=False, use_reloader=False, threaded=True)
