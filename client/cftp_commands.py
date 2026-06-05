"""
CFTP Commands - Procesamiento de comandos del usuario

Modulo para parsear y ejecutar comandos de la aplicacion.
"""

import os
from cftp_protocol import (
    send_list_request,
    send_message,
    send_file_request,
    send_file_response,
    send_file_abort,
    TYPE_FILE_DATA,
)
from cftp_transfers import upload_worker
import threading
import struct


class CommandHandler:
    """Manejador de comandos del usuario"""

    def __init__(self, sock, username, ui, transfer_mgr):
        self.sock = sock
        self.username = username
        self.ui = ui
        self.transfer_mgr = transfer_mgr

    def process_command(self, input_str):
        """
        Procesar entrada del usuario.

        Args:
            input_str: String ingresado por el usuario

        Returns:
            True para continuar, False para salir
        """
        if not input_str.strip():
            return True

        if input_str.startswith("/"):
            return self._handle_command(input_str)
        else:
            # Mensaje publico
            return self._send_public_message(input_str)

    def _handle_command(self, cmd_str):
        """Procesar comando que comienza con /"""
        parts = cmd_str.split(" ", 2)
        cmd = parts[0].lower()

        if cmd == "/help":
            self._show_help()
            return True

        elif cmd == "/quit":
            return False

        elif cmd == "/list":
            return self._list_users()

        elif cmd == "/msg":
            if len(parts) < 3:
                self.ui.print_warn("Uso: /msg <userName> <mensaje>")
                return True
            return self._send_private_message(parts[1], parts[2])

        elif cmd == "/send":
            if len(parts) < 3:
                self.ui.print_warn("Uso: /send <userName> <ruta_archivo>")
                return True
            return self._send_file(parts[1], parts[2])

        elif cmd == "/yes":
            if len(parts) < 2:
                self.ui.print_warn("Uso: /yes <id_transferencia>")
                return True
            return self._accept_download(parts[1])

        elif cmd == "/no":
            if len(parts) < 2:
                self.ui.print_warn("Uso: /no <id_transferencia>")
                return True
            return self._reject_download(parts[1])

        elif cmd == "/abort":
            if len(parts) < 2:
                self.ui.print_warn("Uso: /abort <id_transferencia>")
                return True
            return self._abort_transfer(parts[1])

        elif cmd == "/status":
            return self._show_transfers()

        else:
            self.ui.print_warn(f"Comando desconocido: {cmd}. Usa /help para ayuda.")
            return True

    def _show_help(self):
        """Mostrar lista de comandos disponibles"""
        self.ui.print_system("=== Comandos Disponibles ===")
        self.ui.print_system("/list - Ver usuarios conectados")
        self.ui.print_system("/msg <user> <msg> - Mensaje privado")
        self.ui.print_system("/send <user> <archivo> - Enviar archivo")
        self.ui.print_system("/yes <id> - Aceptar descarga")
        self.ui.print_system("/no <id> - Rechazar descarga")
        self.ui.print_system("/abort <id> - Cancelar transferencia")
        self.ui.print_system("/status - Ver transferencias activas")
        self.ui.print_system("/help - Mostrar esta ayuda")
        self.ui.print_system("/quit - Salir")

    def _send_public_message(self, text):
        """Enviar mensaje publico (broadcast)"""
        if send_message(self.sock, "", text):
            return True
        else:
            self.ui.print_error("Error al enviar mensaje")
            return True

    def _send_private_message(self, dest_user, text):
        """Enviar mensaje privado"""
        if dest_user == self.username:
            self.ui.print_warn("No puedes enviarte un mensaje a ti mismo")
            return True

        if send_message(self.sock, dest_user, text):
            return True
        else:
            self.ui.print_error("Error al enviar mensaje privado")
            return True

    def _list_users(self):
        """Solicitar listado de usuarios"""
        if send_list_request(self.sock):
            return True
        else:
            self.ui.print_error("Error al solicitar listado")
            return True

    def _send_file(self, dest_user, filepath):
        """Solicitar envio de archivo"""
        filepath = filepath.strip("\"'")

        if dest_user == self.username:
            self.ui.print_warn("No puedes enviarte un archivo a ti mismo")
            return True

        if not os.path.exists(filepath) or not os.path.isfile(filepath):
            self.ui.print_error(f"El archivo '{filepath}' no existe")
            return True

        try:
            filesize = os.path.getsize(filepath)
            filename = os.path.basename(filepath)
        except Exception as e:
            self.ui.print_error(f"Error al leer archivo: {e}")
            return True

        # Registrar transferencia temporal
        temp_id = f"temp_{dest_user}_{filename}"
        self.transfer_mgr.add_transfer(
            temp_id,
            "upload",
            filename,
            filesize,
            peer=dest_user,
            filepath=filepath,
        )

        self.ui.print_file(
            f"Solicitando enviar '{filename}' a '{dest_user}'..."
        )

        if send_file_request(self.sock, dest_user, filename, filesize):
            return True
        else:
            self.transfer_mgr.remove_transfer(temp_id)
            self.ui.print_error("Error al solicitar transferencia")
            return True

    def _accept_download(self, transfer_id_str):
        """Aceptar descarga de archivo"""
        try:
            transfer_id = int(transfer_id_str)
        except ValueError:
            self.ui.print_warn("ID de transferencia invalido")
            return True

        transfer_info = self.transfer_mgr.get_transfer(transfer_id)

        if not transfer_info or transfer_info["type"] != "download":
            self.ui.print_error(f"No hay descarga pendiente con ID {transfer_id}")
            return True

        if not send_file_response(self.sock, transfer_id, 1):
            self.ui.print_error("Error al enviar respuesta")
            return True

        self.ui.print_file("Descarga aceptada, iniciando...")
        return True

    def _reject_download(self, transfer_id_str):
        """Rechazar descarga de archivo"""
        try:
            transfer_id = int(transfer_id_str)
        except ValueError:
            self.ui.print_warn("ID de transferencia invalido")
            return True

        transfer_info = self.transfer_mgr.get_transfer(transfer_id)

        if not transfer_info or transfer_info["type"] != "download":
            self.ui.print_error(f"No hay descarga pendiente con ID {transfer_id}")
            return True

        if not send_file_response(self.sock, transfer_id, 0):
            self.ui.print_error("Error al enviar respuesta")
            return True

        self.transfer_mgr.remove_transfer(transfer_id)
        self.ui.print_warn("Descarga rechazada")
        return True

    def _abort_transfer(self, transfer_id_str):
        """Cancelar transferencia activa"""
        try:
            transfer_id = int(transfer_id_str)
        except ValueError:
            self.ui.print_warn("ID de transferencia invalido")
            return True

        transfer_info = self.transfer_mgr.remove_transfer(transfer_id)

        if not transfer_info:
            self.ui.print_error(f"No hay transferencias activas con ID {transfer_id}")
            return True

        if transfer_info["file"]:
            transfer_info["file"].close()
            if transfer_info["type"] == "download" and "path" in transfer_info:
                try:
                    os.remove(transfer_info["path"])
                except:
                    pass

        reason = "Cancelado por el usuario"
        send_file_abort(self.sock, transfer_id, reason)

        self.ui.print_system(f"Transferencia {transfer_id} cancelada")
        return True

    def _show_transfers(self):
        """Mostrar estado de transferencias activas"""
        transfers = self.transfer_mgr.list_active()

        if not transfers:
            self.ui.print_system("No hay transferencias activas")
            return True

        self.ui.print_system("=== Transferencias Activas ===")

        from cftp_ui import format_size, format_progress_bar

        for t in transfers:
            if t["size"] > 0:
                bar, percent = format_progress_bar(t["transferred"], t["size"])
                status = "Subiendo a" if t["type"] == "upload" else "Descargando de"
                msg = (
                    f"ID {t.get('transfer_id')}: {t['name']} | "
                    f"{status} {t['peer']} | "
                    f"{format_size(t['transferred'])} / {format_size(t['size'])} "
                    f"{bar} {percent:.1f}%"
                )
                self.ui.print_file(msg)

        return True
