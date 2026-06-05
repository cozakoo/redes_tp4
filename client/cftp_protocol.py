"""
CFTP Protocol - Definiciones y funciones de red

Modulo para manejar el protocolo CFTP a nivel de transporte.
Puede ser reutilizado en otros clientes/servidores.
"""

import struct
import socket

# Definiciones del protocolo CFTP
PORT_DEFAULT = 8888
IP_DEFAULT = "127.0.0.1"

# Tipos de mensaje
TYPE_JOIN = 0x01
TYPE_JOIN_ACK = 0x02
TYPE_LIST = 0x03
TYPE_LIST_RES = 0x04
TYPE_MSG = 0x05
TYPE_MSG_RECV = 0x06
TYPE_FILE_REQ = 0x07
TYPE_FILE_REQ_RECV = 0x08
TYPE_FILE_RESP = 0x09
TYPE_FILE_RESP_RECV = 0x0A
TYPE_FILE_DATA = 0x0B
TYPE_FILE_ABORT = 0x0C
TYPE_PING = 0x0D
TYPE_PONG = 0x0E

# Tamaños
MAX_NICKNAME = 32
MAX_MESSAGE = 1024
FILE_CHUNK_SIZE = 4096


def send_packet(sock, type_code, payload=b""):
    """
    Enviar un paquete CFTP completo.

    Args:
        sock: Socket TCP
        type_code: Tipo de mensaje (uint8)
        payload: Datos a enviar (bytes)

    Returns:
        True si envio exitoso, False en caso contrario
    """
    try:
        length = len(payload)
        header = struct.pack("!BI", type_code, length)
        sock.sendall(header + payload)
        return True
    except Exception:
        return False


def recv_exact(sock, length):
    """
    Recibir exactamente 'length' bytes del socket.

    Args:
        sock: Socket TCP
        length: Cantidad de bytes a recibir

    Returns:
        bytes si exitoso, None si error o desconexion
    """
    data = b""
    while len(data) < length:
        try:
            packet = sock.recv(length - len(data))
            if not packet:
                return None
            data += packet
        except Exception:
            return None
    return data


def recv_packet(sock):
    """
    Recibir un paquete CFTP completo (cabecera + payload).

    Returns:
        Tupla (type_code, payload) o (None, None) si error
    """
    header_data = recv_exact(sock, 5)
    if not header_data:
        return None, None

    type_code, length = struct.unpack("!BI", header_data)

    payload = b""
    if length > 0:
        payload = recv_exact(sock, length)
        if not payload:
            return None, None

    return type_code, payload


def connect_server(ip, port):
    """
    Conectar a servidor CFTP.

    Args:
        ip: Direccion IP del servidor
        port: Puerto del servidor

    Returns:
        Socket conectado o None si falla
    """
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.connect((ip, port))
        return sock
    except Exception:
        return None


def send_join(sock, username):
    """Enviar paquete JOIN con userName"""
    payload = username.encode("utf-8") + b"\x00"
    return send_packet(sock, TYPE_JOIN, payload)


def send_list_request(sock):
    """Enviar paquete LIST"""
    return send_packet(sock, TYPE_LIST)


def send_message(sock, dest_username, text):
    """Enviar paquete MSG (privado o broadcast)"""
    payload = dest_username.encode("utf-8").ljust(32, b"\x00") + text.encode("utf-8")
    return send_packet(sock, TYPE_MSG, payload)


def send_file_request(sock, dest_username, filename, filesize):
    """Enviar paquete FILE_REQ"""
    payload = (
        dest_username.encode("utf-8").ljust(32, b"\x00") +
        struct.pack("!Q", filesize) +
        filename.encode("utf-8")
    )
    return send_packet(sock, TYPE_FILE_REQ, payload)


def send_file_response(sock, transfer_id, accepted):
    """Enviar paquete FILE_RESP (aceptar/rechazar)"""
    payload = struct.pack("!I", transfer_id) + bytes([accepted])
    return send_packet(sock, TYPE_FILE_RESP, payload)


def send_file_data(sock, transfer_id, chunk):
    """Enviar paquete FILE_DATA"""
    payload = struct.pack("!I", transfer_id) + chunk
    return send_packet(sock, TYPE_FILE_DATA, payload)


def send_file_abort(sock, transfer_id, reason):
    """Enviar paquete FILE_ABORT"""
    payload = struct.pack("!I", transfer_id) + reason.encode("utf-8")
    return send_packet(sock, TYPE_FILE_ABORT, payload)


def send_ping(sock):
    """Enviar paquete PING"""
    return send_packet(sock, TYPE_PING)
