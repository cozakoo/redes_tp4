"""
Cliente CFTP - Chat & File Transfer Protocol

Aplicacion cliente para protocolo CFTP.
Soporta chat privado/publico y transferencia de archivos.

Estructura modular:
- cftp_protocol.py - Manejo de red y protocolo
- cftp_ui.py - Interface de usuario
- cftp_transfers.py - Gestion de transferencias
- cftp_commands.py - Procesamiento de comandos
"""

import sys
import threading
import time

# Importar modulos
from cftp_protocol import (
    connect_server,
    send_join,
    recv_packet,
    PORT_DEFAULT,
    IP_DEFAULT,
    TYPE_JOIN_ACK,
    TYPE_MSG_RECV,
    TYPE_LIST_RES,
    TYPE_FILE_REQ_RECV,
    TYPE_FILE_RESP_RECV,
    TYPE_FILE_DATA,
    TYPE_FILE_ABORT,
    TYPE_PONG,
)
from cftp_ui import UIHandler, format_size, format_progress_bar
from cftp_transfers import TransferManager, upload_worker, handle_file_data_chunk, abort_transfer
from cftp_commands import CommandHandler


def receiver_thread(sock, ui, transfer_mgr, state):
    """
    Thread receptor: escucha datos del servidor continuamente.

    Args:
        sock: Socket conectado
        ui: UIHandler para mostrar mensajes
        transfer_mgr: TransferManager para gestionar descargas
        state: Dict con estado compartido {registered, username}
    """
    while True:
        type_code, payload = recv_packet(sock)

        if type_code is None:
            ui.print_error("Conexion perdida con el servidor")
            break

        # Procesar diferentes tipos de mensajes
        if type_code == TYPE_JOIN_ACK:
            _handle_join_ack(payload, ui, state)

        elif type_code == TYPE_MSG_RECV:
            _handle_message_recv(payload, ui)

        elif type_code == TYPE_LIST_RES:
            _handle_list_response(payload, ui)

        elif type_code == TYPE_FILE_REQ_RECV:
            _handle_file_request_recv(payload, ui, transfer_mgr, state)

        elif type_code == TYPE_FILE_RESP_RECV:
            _handle_file_response_recv(payload, sock, ui, transfer_mgr, state)

        elif type_code == TYPE_FILE_DATA:
            _handle_file_data(payload, ui, transfer_mgr, state)

        elif type_code == TYPE_FILE_ABORT:
            _handle_file_abort(payload, ui, transfer_mgr)

        elif type_code == TYPE_PONG:
            pass  # Keep-alive, no hacer nada


def _handle_join_ack(payload, ui, state):
    """Procesar respuesta de registro JOIN_ACK"""
    status = payload[0]
    msg = payload[1:].decode("utf-8", errors="ignore")

    if status == 0:
        state["registered"] = True
        ui.set_registered(True)
        ui.print_chat(f"Registro exitoso como '{state['username']}'")
        ui.print_system("Escribe tu mensaje o usa /help para comandos")
    else:
        ui.print_error(f"Registro rechazado (Codigo {status}): {msg}")
        state["username"] = ""
        state["registered"] = False


def _handle_message_recv(payload, ui):
    """Procesar mensaje recibido MSG_RECV"""
    src_nick = payload[0:32].decode("utf-8").strip("\x00")
    is_private = payload[32]
    text = payload[33:].decode("utf-8", errors="ignore")

    if src_nick == "[SYSTEM]":
        ui.print_system(text)
    else:
        if is_private:
            ui.print_private(f"[{src_nick} -> Ti] {text}")
        else:
            ui.print_chat(f"[{src_nick}] {text}")


def _handle_list_response(payload, ui):
    """Procesar listado de usuarios LIST_RES"""
    import struct

    num_users = struct.unpack("!I", payload[0:4])[0]
    users = []

    for i in range(num_users):
        u = payload[4 + (i * 32) : 4 + ((i + 1) * 32)].decode("utf-8").strip("\x00")
        users.append(u)

    ui.print_system(f"Usuarios conectados ({num_users}): {', '.join(users)}")


def _handle_file_request_recv(payload, ui, transfer_mgr, state):
    """Procesar solicitud de archivo FILE_REQ_RECV"""
    import struct

    transfer_id = struct.unpack("!I", payload[0:4])[0]
    src_nick = payload[4:36].decode("utf-8").strip("\x00")
    filesize = struct.unpack("!Q", payload[36:44])[0]
    filename = payload[44:].decode("utf-8", errors="ignore")

    # Registrar como descarga pendiente
    transfer_mgr.add_transfer(
        transfer_id,
        "download",
        filename,
        filesize,
        peer=src_nick,
    )

    ui.print_file(
        f"'{src_nick}' quiere enviarte '{filename}' ({format_size(filesize)})"
    )
    ui.print_file(f"Para ACEPTAR: /yes {transfer_id}")
    ui.print_file(f"Para RECHAZAR: /no {transfer_id}")


def _handle_file_response_recv(payload, sock, ui, transfer_mgr, state):
    """Procesar respuesta de archivo FILE_RESP_RECV"""
    import struct

    transfer_id = struct.unpack("!I", payload[0:4])[0]
    accepted = payload[4]

    # Buscar transferencia temporal
    transfers = transfer_mgr.list_active()
    transfer_info = None
    temp_key = None

    for t in transfers:
        if isinstance(transfer_id, str) and transfer_id.startswith("temp_"):
            # Mapear temporal a ID real
            temp_key = transfer_id
            transfer_info = t
            break

    if not transfer_info:
        for t in transfers:
            if t.get("transfer_id") == transfer_id:
                transfer_info = t
                break

    if not transfer_info:
        return

    if accepted == 1:
        # Receptor acepto, iniciar upload
        filepath = transfer_info.get("filepath")
        if filepath:
            t = threading.Thread(
                target=upload_worker,
                args=(
                    sock,
                    transfer_id,
                    filepath,
                    transfer_mgr,
                    lambda tid, msg: ui.print_error(msg),
                ),
                daemon=True,
            )
            t.start()
    else:
        ui.print_file(
            f"'{transfer_info['peer']}' rechazó el envío de '{transfer_info['name']}'"
        )
        transfer_mgr.remove_transfer(transfer_id)


def _handle_file_data(payload, ui, transfer_mgr, state):
    """Procesar fragmento de archivo FILE_DATA"""
    import struct

    transfer_id = struct.unpack("!I", payload[0:4])[0]
    chunk = payload[4:]

    completed = handle_file_data_chunk(
        transfer_id,
        chunk,
        transfer_mgr,
        lambda tid, msg: ui.print_error(msg),
    )

    if completed:
        transfer_info = transfer_mgr.get_transfer(transfer_id)
        if transfer_info:
            ui.print_file(
                f"Descarga de '{transfer_info['name']}' completada. "
                f"Guardado en 'download/{transfer_info['name']}'"
            )


def _handle_file_abort(payload, ui, transfer_mgr):
    """Procesar cancelacion de archivo FILE_ABORT"""
    import struct

    transfer_id = struct.unpack("!I", payload[0:4])[0]
    reason = payload[4:].decode("utf-8", errors="ignore")

    transfer_info = abort_transfer(transfer_id, transfer_mgr)

    if transfer_info:
        ui.print_file(
            f"Transferencia de '{transfer_info['name']}' cancelada. Motivo: {reason}"
        )


def main():
    """Punto de entrada de la aplicacion"""
    # Parsear argumentos
    server_ip = IP_DEFAULT
    server_port = PORT_DEFAULT

    if len(sys.argv) > 1:
        server_ip = sys.argv[1]
    if len(sys.argv) > 2:
        try:
            server_port = int(sys.argv[2])
        except ValueError:
            print(f"Puerto invalido. Usando {PORT_DEFAULT}")
            server_port = PORT_DEFAULT

    # Conectar al servidor
    sock = connect_server(server_ip, server_port)
    if not sock:
        print(f"Error: No se pudo conectar a {server_ip}:{server_port}")
        return

    print(f"Conectado al servidor en {server_ip}:{server_port}")

    # Inicializar componentes
    ui = UIHandler()
    transfer_mgr = TransferManager()

    # Estado compartido entre threads
    state = {"registered": False, "username": ""}

    # Iniciar thread receptor
    receiver = threading.Thread(
        target=receiver_thread,
        args=(sock, ui, transfer_mgr, state),
        daemon=True,
    )
    receiver.start()

    # Solicitar userName
    while not state["registered"]:
        try:
            username = input("Ingresa tu userName para unirte al chat: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("Saliendo...")
            sock.close()
            return

        if not username:
            print("El userName no puede estar vacio")
            continue
        if len(username) >= 32:
            print("El userName debe tener menos de 32 caracteres")
            continue

        state["username"] = username
        ui.set_username(username)
        send_join(sock, username)

        # Esperar respuesta de registro
        time.sleep(0.5)

    # Configurar manejador de comandos
    cmd_handler = CommandHandler(sock, state["username"], ui, transfer_mgr)
    ui._print_prompt()

    # Bucle principal de comandos
    while True:
        try:
            user_input = ui.read_input()
        except KeyboardInterrupt:
            user_input = "/quit"

        if user_input is None:
            user_input = "/quit"

        if not cmd_handler.process_command(user_input):
            print("Saliendo...")
            break

    sock.close()


if __name__ == "__main__":
    # Soporte de colores ANSI en Windows
    if sys.platform == "win32":
        import os
        os.system("")

    main()
