"""
Cliente CFTP - Chat & File Transfer Protocol

Aplicacion cliente para el protocolo CFTP.
Permite chat privado/publico y transferencia de archivos binarios.
"""

import sys
import threading
import time
import os
import struct

from cftp_protocolo import (
    conectar_servidor,
    enviar_join,
    enviar_solicitud_lista,
    enviar_mensaje,
    enviar_solicitud_archivo,
    enviar_respuesta_archivo,
    enviar_abortar_archivo,
    recibir_paquete_completo,
    IP_POR_DEFECTO,
    PUERTO_POR_DEFECTO,
    TIPO_JOIN_ACK,
    TIPO_MSG_RECV,
    TIPO_LISTA_RES,
    TIPO_ARCHIVO_REQ_RECV,
    TIPO_ARCHIVO_RESP_RECV,
    TIPO_ARCHIVO_DATA,
    TIPO_ARCHIVO_ABORT,
)
from cftp_interfaz import Interfaz, formatear_tamanio, generar_barra_progreso
from cftp_transferencias import (
    GestorTransferencias,
    tarea_subida,
    procesar_fragmento_descarga,
    abortar_transferencia,
)


def hilo_receptor(socket_conexion, interfaz, gestor_trans, estado):
    """
    Hilo que escucha continuamente los datos que envia el servidor.
    """
    while True:
        tipo_mensaje, payload = recibir_paquete_completo(socket_conexion)

        if tipo_mensaje is None:
            interfaz.mostrar_error("Conexion perdida con el servidor")
            break

        if tipo_mensaje == TIPO_JOIN_ACK:
            _manejar_join_ack(payload, interfaz, estado)

        elif tipo_mensaje == TIPO_MSG_RECV:
            _manejar_mensaje_recibido(payload, interfaz)

        elif tipo_mensaje == TIPO_LISTA_RES:
            _manejar_respuesta_lista(payload, interfaz)

        elif tipo_mensaje == TIPO_ARCHIVO_REQ_RECV:
            _manejar_solicitud_archivo(payload, interfaz, gestor_trans)

        elif tipo_mensaje == TIPO_ARCHIVO_RESP_RECV:
            _manejar_respuesta_archivo(payload, socket_conexion, interfaz, gestor_trans)

        elif tipo_mensaje == TIPO_ARCHIVO_DATA:
            _manejar_datos_archivo(payload, interfaz, gestor_trans)

        elif tipo_mensaje == TIPO_ARCHIVO_ABORT:
            _manejar_abortar_archivo(payload, interfaz, gestor_trans)


def _manejar_join_ack(payload, interfaz, estado):
    """Procesa la respuesta de registro (JOIN_ACK)"""
    codigo_estado = payload[0]
    mensaje = payload[1:].decode("utf-8", errors="ignore")

    if codigo_estado == 0:
        estado["registrado"] = True
        interfaz.establecer_registrado(True)
        interfaz.mostrar_chat(f"Registro exitoso como '{estado['usuario']}'")
        interfaz.mostrar_sistema("Escribe tu mensaje o usa /help para ver comandos")
    else:
        interfaz.mostrar_error(f"Registro rechazado (Codigo {codigo_estado}): {mensaje}")
        estado["usuario"] = ""
        estado["registrado"] = False


def _manejar_mensaje_recibido(payload, interfaz):
    """Procesa un mensaje recibido (MSG_RECV)"""
    usuario_origen = payload[0:32].decode("utf-8").strip("\x00")
    es_privado = payload[32]
    texto_mensaje = payload[33:].decode("utf-8", errors="ignore")

    if usuario_origen == "[SISTEMA]":
        interfaz.mostrar_sistema(texto_mensaje)
    else:
        if es_privado:
            interfaz.mostrar_privado(f"[{usuario_origen} -> Ti] {texto_mensaje}")
        else:
            interfaz.mostrar_chat(f"[{usuario_origen}] {texto_mensaje}")


def _manejar_respuesta_lista(payload, interfaz):
    """Procesa la lista de usuarios (LISTA_RES)"""
    cantidad_usuarios = struct.unpack("!I", payload[0:4])[0]
    usuarios = []

    for i in range(cantidad_usuarios):
        usuario = payload[4 + (i * 32) : 4 + ((i + 1) * 32)].decode("utf-8").strip("\x00")
        usuarios.append(usuario)

    interfaz.mostrar_sistema(f"Usuarios conectados ({cantidad_usuarios}): {', '.join(usuarios)}")


def _manejar_solicitud_archivo(payload, interfaz, gestor_trans):
    """Procesa una solicitud de archivo (ARCHIVO_REQ_RECV)"""
    id_transferencia = struct.unpack("!I", payload[0:4])[0]
    usuario_origen = payload[4:36].decode("utf-8").strip("\x00")
    tamanio_archivo = struct.unpack("!Q", payload[36:44])[0]
    nombre_archivo = payload[44:].decode("utf-8", errors="ignore")

    gestor_trans.agregar_transferencia(
        id_transferencia,
        "descarga",
        nombre_archivo,
        tamanio_archivo,
        usuario_remoto=usuario_origen,
    )

    interfaz.mostrar_archivo(
        f"'{usuario_origen}' quiere enviarte '{nombre_archivo}' ({formatear_tamanio(tamanio_archivo)})"
    )
    interfaz.mostrar_archivo(f"Para ACEPTAR: /yes {id_transferencia}")
    interfaz.mostrar_archivo(f"Para RECHAZAR: /no {id_transferencia}")


def _manejar_respuesta_archivo(payload, socket_conexion, interfaz, gestor_trans):
    """Procesa la respuesta a una solicitud de archivo (ARCHIVO_RESP_RECV)"""
    id_transferencia = struct.unpack("!I", payload[0:4])[0]
    aceptada = payload[4]

    info_trans = gestor_trans.obtener_transferencia(id_transferencia)

    if not info_trans:
        return

    if aceptada == 1:
        ruta_archivo = info_trans.get("ruta")
        if ruta_archivo:
            t = threading.Thread(
                target=tarea_subida,
                args=(
                    socket_conexion,
                    id_transferencia,
                    ruta_archivo,
                    gestor_trans,
                    lambda tid, msg: interfaz.mostrar_error(msg),
                ),
                daemon=True,
            )
            t.start()
    else:
        interfaz.mostrar_archivo(
            f"'{info_trans['usuario']}' rechazó el envío de '{info_trans['nombre']}'"
        )
        gestor_trans.remover_transferencia(id_transferencia)


def _manejar_datos_archivo(payload, interfaz, gestor_trans):
    """Procesa fragmentos de archivo (ARCHIVO_DATA)"""
    id_transferencia = struct.unpack("!I", payload[0:4])[0]
    fragmento = payload[4:]

    completada = procesar_fragmento_descarga(
        id_transferencia,
        fragmento,
        gestor_trans,
        lambda tid, msg: interfaz.mostrar_error(msg),
    )

    if completada:
        info_trans = gestor_trans.obtener_transferencia(id_transferencia)
        if info_trans:
            interfaz.mostrar_archivo(
                f"Descarga completada: '{info_trans['nombre']}' guardado en 'descargas/'"
            )
            gestor_trans.remover_transferencia(id_transferencia)


def _manejar_abortar_archivo(payload, interfaz, gestor_trans):
    """Procesa cancelacion de archivo (ARCHIVO_ABORT)"""
    id_transferencia = struct.unpack("!I", payload[0:4])[0]
    razon = payload[4:].decode("utf-8", errors="ignore")

    info_trans = abortar_transferencia(id_transferencia, gestor_trans)

    if info_trans:
        interfaz.mostrar_archivo(
            f"Transferencia de '{info_trans['nombre']}' cancelada. Motivo: {razon}"
        )


class ProcesadorComandos:
    """Procesa comandos del usuario"""

    def __init__(self, socket_conexion, usuario, interfaz, gestor_trans):
        self.socket = socket_conexion
        self.usuario = usuario
        self.interfaz = interfaz
        self.gestor = gestor_trans

    def procesar(self, entrada):
        """
        Procesa entrada del usuario (comando o mensaje).

        Returns:
            True para continuar, False para salir
        """
        if not entrada.strip():
            return True

        if entrada.startswith("/"):
            return self._procesar_comando(entrada)
        else:
            # Mensaje publico
            return self._enviar_mensaje_publico(entrada)

    def _procesar_comando(self, cmd_str):
        """Procesa comando que comienza con /"""
        partes = cmd_str.split(" ", 2)
        cmd = partes[0].lower()

        if cmd == "/help":
            self._mostrar_ayuda()
            return True

        elif cmd == "/quit":
            return False

        elif cmd == "/list":
            enviar_solicitud_lista(self.socket)
            return True

        elif cmd == "/msg":
            if len(partes) < 3:
                self.interfaz.mostrar_advertencia("Uso: /msg <usuario> <mensaje>")
                return True
            return self._enviar_mensaje_privado(partes[1], partes[2])

        elif cmd == "/send":
            if len(partes) < 3:
                self.interfaz.mostrar_advertencia("Uso: /send <usuario> <ruta_archivo>")
                return True
            return self._enviar_archivo(partes[1], partes[2])

        elif cmd == "/yes":
            if len(partes) < 2:
                self.interfaz.mostrar_advertencia("Uso: /yes <id_transferencia>")
                return True
            return self._aceptar_descarga(partes[1])

        elif cmd == "/no":
            if len(partes) < 2:
                self.interfaz.mostrar_advertencia("Uso: /no <id_transferencia>")
                return True
            return self._rechazar_descarga(partes[1])

        elif cmd == "/abort":
            if len(partes) < 2:
                self.interfaz.mostrar_advertencia("Uso: /abort <id_transferencia>")
                return True
            return self._abortar_transferencia(partes[1])

        elif cmd == "/status":
            return self._mostrar_transferencias()

        else:
            self.interfaz.mostrar_advertencia(f"Comando desconocido: {cmd}. Usa /help")
            return True

    def _mostrar_ayuda(self):
        """Muestra lista de comandos"""
        self.interfaz.mostrar_sistema("=== Comandos Disponibles ===")
        self.interfaz.mostrar_sistema("/list - Ver usuarios conectados")
        self.interfaz.mostrar_sistema("/msg <user> <msg> - Mensaje privado")
        self.interfaz.mostrar_sistema("/send <user> <archivo> - Enviar archivo")
        self.interfaz.mostrar_sistema("/yes <id> - Aceptar descarga")
        self.interfaz.mostrar_sistema("/no <id> - Rechazar descarga")
        self.interfaz.mostrar_sistema("/abort <id> - Cancelar transferencia")
        self.interfaz.mostrar_sistema("/status - Ver transferencias activas")
        self.interfaz.mostrar_sistema("/help - Mostrar esta ayuda")
        self.interfaz.mostrar_sistema("/quit - Salir")

    def _enviar_mensaje_publico(self, texto):
        """Enviar mensaje publico (broadcast)"""
        if enviar_mensaje(self.socket, "", texto):
            return True
        else:
            self.interfaz.mostrar_error("Error al enviar mensaje")
            return True

    def _enviar_mensaje_privado(self, usuario_dest, texto):
        """Enviar mensaje privado"""
        if usuario_dest == self.usuario:
            self.interfaz.mostrar_advertencia("No puedes enviarte un mensaje a ti mismo")
            return True

        if enviar_mensaje(self.socket, usuario_dest, texto):
            return True
        else:
            self.interfaz.mostrar_error("Error al enviar mensaje privado")
            return True

    def _enviar_archivo(self, usuario_dest, ruta_archivo):
        """Solicitar envio de archivo"""
        ruta_archivo = ruta_archivo.strip("\"'")

        if usuario_dest == self.usuario:
            self.interfaz.mostrar_advertencia("No puedes enviarte un archivo a ti mismo")
            return True

        if not os.path.exists(ruta_archivo) or not os.path.isfile(ruta_archivo):
            self.interfaz.mostrar_error(f"El archivo '{ruta_archivo}' no existe")
            return True

        try:
            tamanio = os.path.getsize(ruta_archivo)
            nombre = os.path.basename(ruta_archivo)
        except Exception as e:
            self.interfaz.mostrar_error(f"Error al leer archivo: {e}")
            return True

        # Registrar como subida temporal
        temp_id = f"temp_{usuario_dest}_{nombre}"
        self.gestor.agregar_transferencia(
            temp_id,
            "subida",
            nombre,
            tamanio,
            usuario_remoto=usuario_dest,
            ruta=ruta_archivo,
        )

        self.interfaz.mostrar_archivo(
            f"Solicitando enviar '{nombre}' ({formatear_tamanio(tamanio)}) a '{usuario_dest}'..."
        )

        if enviar_solicitud_archivo(self.socket, usuario_dest, nombre, tamanio):
            return True
        else:
            self.gestor.remover_transferencia(temp_id)
            self.interfaz.mostrar_error("Error al solicitar transferencia")
            return True

    def _aceptar_descarga(self, id_str):
        """Aceptar descarga de archivo"""
        try:
            id_trans = int(id_str)
        except ValueError:
            self.interfaz.mostrar_advertencia("ID de transferencia invalido")
            return True

        info = self.gestor.obtener_transferencia(id_trans)

        if not info or info["tipo"] != "descarga":
            self.interfaz.mostrar_error(f"No hay descarga pendiente con ID {id_trans}")
            return True

        if not enviar_respuesta_archivo(self.socket, id_trans, 1):
            self.interfaz.mostrar_error("Error al enviar respuesta")
            return True

        self.interfaz.mostrar_archivo("Descarga aceptada, iniciando...")
        return True

    def _rechazar_descarga(self, id_str):
        """Rechazar descarga de archivo"""
        try:
            id_trans = int(id_str)
        except ValueError:
            self.interfaz.mostrar_advertencia("ID de transferencia invalido")
            return True

        info = self.gestor.obtener_transferencia(id_trans)

        if not info or info["tipo"] != "descarga":
            self.interfaz.mostrar_error(f"No hay descarga pendiente con ID {id_trans}")
            return True

        if not enviar_respuesta_archivo(self.socket, id_trans, 0):
            self.interfaz.mostrar_error("Error al enviar respuesta")
            return True

        self.gestor.remover_transferencia(id_trans)
        self.interfaz.mostrar_advertencia("Descarga rechazada")
        return True

    def _abortar_transferencia(self, id_str):
        """Cancelar transferencia activa"""
        try:
            id_trans = int(id_str)
        except ValueError:
            self.interfaz.mostrar_advertencia("ID de transferencia invalido")
            return True

        info = self.gestor.remover_transferencia(id_trans)

        if not info:
            self.interfaz.mostrar_error(f"No hay transferencias activas con ID {id_trans}")
            return True

        if info["archivo"]:
            info["archivo"].close()
            if info["tipo"] == "descarga" and "ruta" in info:
                try:
                    os.remove(info["ruta"])
                except:
                    pass

        enviar_abortar_archivo(self.socket, id_trans, "Cancelado por el usuario")
        self.interfaz.mostrar_sistema(f"Transferencia {id_trans} cancelada")
        return True

    def _mostrar_transferencias(self):
        """Mostrar estado de transferencias activas"""
        transferencias = self.gestor.listar_activas()

        if not transferencias:
            self.interfaz.mostrar_sistema("No hay transferencias activas")
            return True

        self.interfaz.mostrar_sistema("=== Transferencias Activas ===")

        for trans in transferencias:
            if trans["tamanio"] > 0:
                barra, porcentaje = generar_barra_progreso(
                    trans["transferido"], trans["tamanio"]
                )
                rol = "Subiendo a" if trans["tipo"] == "subida" else "Descargando de"
                msg = (
                    f"  ID {id}: {trans['nombre']} | "
                    f"{rol} {trans['usuario']} | "
                    f"{formatear_tamanio(trans['transferido'])} / "
                    f"{formatear_tamanio(trans['tamanio'])} "
                    f"{barra} {porcentaje:.1f}%"
                )
                self.interfaz.mostrar_archivo(msg)

        return True


def main():
    """Punto de entrada principal"""
    ip_servidor = IP_POR_DEFECTO
    puerto_servidor = PUERTO_POR_DEFECTO

    if len(sys.argv) > 1:
        ip_servidor = sys.argv[1]
    if len(sys.argv) > 2:
        try:
            puerto_servidor = int(sys.argv[2])
        except ValueError:
            print(f"Puerto invalido. Usando {PUERTO_POR_DEFECTO}")
            puerto_servidor = PUERTO_POR_DEFECTO

    # Conectar
    socket_conexion = conectar_servidor(ip_servidor, puerto_servidor)
    if not socket_conexion:
        print(f"Error: No se pudo conectar a {ip_servidor}:{puerto_servidor}")
        return

    print(f"Conectado al servidor en {ip_servidor}:{puerto_servidor}")

    # Inicializar
    interfaz = Interfaz()
    gestor_trans = GestorTransferencias()
    estado = {"registrado": False, "usuario": ""}

    # Thread receptor
    receptor = threading.Thread(
        target=hilo_receptor,
        args=(socket_conexion, interfaz, gestor_trans, estado),
        daemon=True,
    )
    receptor.start()

    # Pedir usuario
    while not estado["registrado"]:
        try:
            usuario = input("Ingresa tu usuario para unirte al chat: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("Saliendo...")
            socket_conexion.close()
            return

        if not usuario:
            print("El usuario no puede estar vacio")
            continue
        if len(usuario) >= 32:
            print("El usuario debe tener menos de 32 caracteres")
            continue

        estado["usuario"] = usuario
        interfaz.establecer_usuario(usuario)
        enviar_join(socket_conexion, usuario)

        time.sleep(0.5)

    # Iniciar comando
    procesador = ProcesadorComandos(socket_conexion, estado["usuario"], interfaz, gestor_trans)
    interfaz._mostrar_prompt()

    # Bucle principal
    while True:
        try:
            entrada = interfaz.leer_entrada()
        except KeyboardInterrupt:
            entrada = "/quit"

        if entrada is None:
            entrada = "/quit"

        if not procesador.procesar(entrada):
            print("Saliendo...")
            break

    socket_conexion.close()


if __name__ == "__main__":
    if sys.platform == "win32":
        import os
        os.system("")

    main()
