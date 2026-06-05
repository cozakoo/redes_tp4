"""
Protocolo CFTP - Funciones de red y manejo de paquetes

Este modulo maneja toda la comunicacion a nivel de transporte.
Se puede reutilizar en otros clientes sin ningun problema.
"""

import struct
import socket

# Configuracion por defecto
PUERTO_POR_DEFECTO = 8888
IP_POR_DEFECTO = "127.0.0.1"

# Codigos de tipo de mensaje (segun especificacion CFTP)
TIPO_JOIN = 0x01
TIPO_JOIN_ACK = 0x02
TIPO_LISTA = 0x03
TIPO_LISTA_RES = 0x04
TIPO_MSG = 0x05
TIPO_MSG_RECV = 0x06
TIPO_ARCHIVO_REQ = 0x07
TIPO_ARCHIVO_REQ_RECV = 0x08
TIPO_ARCHIVO_RESP = 0x09
TIPO_ARCHIVO_RESP_RECV = 0x0A
TIPO_ARCHIVO_DATA = 0x0B
TIPO_ARCHIVO_ABORT = 0x0C
TIPO_PING = 0x0D
TIPO_PONG = 0x0E

# Constantes del protocolo
MAX_USUARIO = 32
MAX_MENSAJE = 1024
TAMANIO_CHUNK = 4096


def enviar_paquete(socket_conexion, tipo_msg, datos=b""):
    """
    Envia un paquete CFTP completo al servidor.

    Estructura: cabecera (5 bytes) + payload (variable)

    Args:
        socket_conexion: Socket TCP conectado
        tipo_msg: Tipo de mensaje (int)
        datos: Payload a enviar (bytes)

    Returns:
        True si se envio ok, False si fallo
    """
    try:
        longitud = len(datos)
        cabecera = struct.pack("!BI", tipo_msg, longitud)
        socket_conexion.sendall(cabecera + datos)
        return True
    except Exception:
        return False


def recibir_exacto(socket_conexion, cantidad):
    """
    Recibe exactamente 'cantidad' bytes del socket.

    El socket TCP no garantiza recibir todos los datos de una,
    asi que hay que hacer un bucle hasta tener todo.

    Args:
        socket_conexion: Socket TCP
        cantidad: Bytes a recibir

    Returns:
        bytes si exitoso, None si error o desconexion
    """
    datos = b""
    while len(datos) < cantidad:
        try:
            paquete = socket_conexion.recv(cantidad - len(datos))
            if not paquete:
                # Socket cerrado del otro lado
                return None
            datos += paquete
        except Exception:
            return None
    return datos


def recibir_paquete_completo(socket_conexion):
    """
    Recibe un paquete CFTP completo (cabecera + payload).

    Returns:
        Tupla (tipo_msg, payload) o (None, None) si error
    """
    # Primero leer cabecera de 5 bytes
    cabecera_datos = recibir_exacto(socket_conexion, 5)
    if not cabecera_datos:
        return None, None

    # Desempaquetar: tipo (1 byte) + longitud (4 bytes, Big Endian)
    tipo_msg, longitud = struct.unpack("!BI", cabecera_datos)

    # Luego leer el payload si hay
    payload = b""
    if longitud > 0:
        payload = recibir_exacto(socket_conexion, longitud)
        if not payload:
            return None, None

    return tipo_msg, payload


def conectar_servidor(ip, puerto):
    """
    Se conecta al servidor CFTP.

    Args:
        ip: Direccion IP del servidor
        puerto: Puerto donde escucha

    Returns:
        Socket conectado o None si falla
    """
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.connect((ip, puerto))
        return sock
    except Exception:
        return None


# Funciones helper para enviar cada tipo de mensaje
# (para no andar escribiendo la estructura del payload cada vez)

def enviar_join(socket_conexion, nombre_usuario):
    """Envia paquete JOIN con el nombre de usuario"""
    payload = nombre_usuario.encode("utf-8") + b"\x00"
    return enviar_paquete(socket_conexion, TIPO_JOIN, payload)


def enviar_solicitud_lista(socket_conexion):
    """Envia paquete LISTA (pedir usuarios conectados)"""
    return enviar_paquete(socket_conexion, TIPO_LISTA)


def enviar_mensaje(socket_conexion, usuario_destino, texto):
    """
    Envia un mensaje (privado si especifica usuario, publico si no).

    Args:
        usuario_destino: Nombre del usuario destino (vacio para broadcast)
        texto: Contenido del mensaje
    """
    payload = usuario_destino.encode("utf-8").ljust(32, b"\x00") + texto.encode("utf-8")
    return enviar_paquete(socket_conexion, TIPO_MSG, payload)


def enviar_solicitud_archivo(socket_conexion, usuario_destino, nombre_archivo, tamanio):
    """Envia paquete ARCHIVO_REQ (solicitar envio de archivo)"""
    payload = (
        usuario_destino.encode("utf-8").ljust(32, b"\x00") +
        struct.pack("!Q", tamanio) +
        nombre_archivo.encode("utf-8")
    )
    return enviar_paquete(socket_conexion, TIPO_ARCHIVO_REQ, payload)


def enviar_respuesta_archivo(socket_conexion, id_transferencia, aceptado):
    """Envia paquete ARCHIVO_RESP (aceptar o rechazar descarga)"""
    payload = struct.pack("!I", id_transferencia) + bytes([aceptado])
    return enviar_paquete(socket_conexion, TIPO_ARCHIVO_RESP, payload)


def enviar_datos_archivo(socket_conexion, id_transferencia, fragmento):
    """Envia paquete ARCHIVO_DATA (fragmento de archivo)"""
    payload = struct.pack("!I", id_transferencia) + fragmento
    return enviar_paquete(socket_conexion, TIPO_ARCHIVO_DATA, payload)


def enviar_abortar_archivo(socket_conexion, id_transferencia, razon):
    """Envia paquete ARCHIVO_ABORT (cancelar transferencia)"""
    payload = struct.pack("!I", id_transferencia) + razon.encode("utf-8")
    return enviar_paquete(socket_conexion, TIPO_ARCHIVO_ABORT, payload)


def enviar_ping(socket_conexion):
    """Envia paquete PING (para mantener conexion viva)"""
    return enviar_paquete(socket_conexion, TIPO_PING)
