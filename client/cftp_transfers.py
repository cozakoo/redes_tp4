"""
CFTP Transfers - Gestion de transferencias de archivos

Modulo para manejar upload/download de archivos.
Puede ser reutilizado en otros clientes.
"""

import os
import struct
import threading
import time
from cftp_protocol import send_packet, TYPE_FILE_DATA, TYPE_FILE_ABORT, FILE_CHUNK_SIZE


class TransferManager:
    """Gestor de transferencias de archivo"""

    def __init__(self, download_dir="download"):
        self.download_dir = download_dir
        self.active_transfers = {}
        self.lock = threading.Lock()

        # Crear directorio de descargas
        os.makedirs(download_dir, exist_ok=True)

    def add_transfer(self, transfer_id, transfer_type, filename, filesize, peer=None, filepath=None, file_obj=None):
        """
        Registrar una transferencia activa.

        Args:
            transfer_id: ID de transferencia asignado por servidor
            transfer_type: "upload" o "download"
            filename: Nombre del archivo
            filesize: Tamaño total en bytes
            peer: Nombre del usuario remoto
            filepath: Ruta del archivo (para uploads)
            file_obj: Objeto de archivo abierto (para downloads)
        """
        with self.lock:
            self.active_transfers[transfer_id] = {
                "type": transfer_type,
                "name": filename,
                "size": filesize,
                "transferred": 0,
                "peer": peer,
                "filepath": filepath,
                "file": file_obj,
            }

    def get_transfer(self, transfer_id):
        """Obtener informacion de una transferencia"""
        with self.lock:
            return self.active_transfers.get(transfer_id)

    def update_progress(self, transfer_id, bytes_transferred):
        """Actualizar bytes transferidos"""
        with self.lock:
            if transfer_id in self.active_transfers:
                self.active_transfers[transfer_id]["transferred"] = bytes_transferred

    def remove_transfer(self, transfer_id):
        """Remover transferencia del registro"""
        with self.lock:
            return self.active_transfers.pop(transfer_id, None)

    def list_active(self):
        """Listar todas las transferencias activas"""
        with self.lock:
            return list(self.active_transfers.values())

    def get_unique_filename(self, filename):
        """
        Generar nombre unico si el archivo ya existe.

        Ejemplos:
            documento.pdf -> documento_1.pdf -> documento_2.pdf
        """
        full_path = os.path.join(self.download_dir, filename)

        if not os.path.exists(full_path):
            return full_path

        base, ext = os.path.splitext(filename)
        counter = 1

        while True:
            new_name = f"{base}_{counter}{ext}"
            full_path = os.path.join(self.download_dir, new_name)
            if not os.path.exists(full_path):
                return full_path
            counter += 1


def upload_worker(sock, transfer_id, filepath, transfer_mgr, on_error_callback):
    """
    Hilo encargado de leer archivo local y enviarlo por fragmentos.

    Args:
        sock: Socket conectado al servidor
        transfer_id: ID de transferencia
        filepath: Ruta local del archivo
        transfer_mgr: Instancia de TransferManager
        on_error_callback: Funcion a llamar si hay error
    """
    try:
        filesize = os.path.getsize(filepath)
        filename = os.path.basename(filepath)

        sent_bytes = 0
        with open(filepath, "rb") as f:
            while True:
                chunk = f.read(FILE_CHUNK_SIZE)
                if not chunk:
                    break

                # Verificar si fue abortada
                if transfer_mgr.get_transfer(transfer_id) is None:
                    return

                payload = struct.pack("!I", transfer_id) + chunk

                if not send_packet(sock, TYPE_FILE_DATA, payload):
                    break

                sent_bytes += len(chunk)
                transfer_mgr.update_progress(transfer_id, sent_bytes)

                # Pequeno retardo para no saturar red
                time.sleep(0.001)

        transfer_mgr.remove_transfer(transfer_id)

    except Exception as e:
        on_error_callback(transfer_id, f"Error de lectura: {e}")
        transfer_mgr.remove_transfer(transfer_id)


def download_worker(sock, transfer_id, transfer_info, transfer_mgr, on_error_callback):
    """
    Hilo encargado de recibir fragmentos y escribir archivo.

    Args:
        sock: Socket conectado al servidor
        transfer_id: ID de transferencia
        transfer_info: Informacion de la transferencia
        transfer_mgr: Instancia de TransferManager
        on_error_callback: Funcion a llamar si hay error
    """
    try:
        filename = transfer_info["name"]
        filesize = transfer_info["size"]

        # Generar nombre unico
        filepath = transfer_mgr.get_unique_filename(filename)

        # Abrir archivo para escritura
        file_obj = open(filepath, "wb")
        transfer_info["file"] = file_obj
        transfer_info["path"] = filepath

        # Mantener esperando datos... (manejado en receiver_thread)
        # Este worker simplemente inicializa el archivo

    except Exception as e:
        on_error_callback(transfer_id, f"Error al crear archivo: {e}")
        transfer_mgr.remove_transfer(transfer_id)


def handle_file_data_chunk(transfer_id, chunk, transfer_mgr, on_error_callback):
    """
    Procesar un fragmento recibido FILE_DATA.

    Args:
        transfer_id: ID de transferencia
        chunk: Datos del fragmento
        transfer_mgr: Instancia de TransferManager
        on_error_callback: Funcion a llamar si hay error

    Returns:
        True si completado, False si en progreso
    """
    transfer_info = transfer_mgr.get_transfer(transfer_id)

    if not transfer_info or transfer_info["type"] != "download":
        return False

    try:
        if transfer_info["file"] is None:
            filepath = transfer_mgr.get_unique_filename(transfer_info["name"])
            transfer_info["file"] = open(filepath, "wb")
            transfer_info["path"] = filepath

        transfer_info["file"].write(chunk)
        transferred = transfer_info["transferred"] + len(chunk)
        transfer_mgr.update_progress(transfer_id, transferred)

        # Verificar si completado
        if transferred >= transfer_info["size"]:
            transfer_info["file"].close()
            return True  # Completado

        return False  # En progreso

    except Exception as e:
        if transfer_info["file"]:
            transfer_info["file"].close()
        on_error_callback(transfer_id, f"Error al escribir: {e}")
        transfer_mgr.remove_transfer(transfer_id)
        return False


def abort_transfer(transfer_id, transfer_mgr):
    """
    Abortar una transferencia activa.

    Args:
        transfer_id: ID de transferencia
        transfer_mgr: Instancia de TransferManager

    Returns:
        Informacion de transferencia abortada, o None si no existe
    """
    transfer_info = transfer_mgr.remove_transfer(transfer_id)

    if transfer_info and transfer_info["file"]:
        transfer_info["file"].close()

        # Eliminar archivo parcial si es descarga
        if transfer_info["type"] == "download" and "path" in transfer_info:
            try:
                os.remove(transfer_info["path"])
            except:
                pass

    return transfer_info
