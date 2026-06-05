# Cliente CFTP - Python

Cliente interactivo para el protocolo CFTP.

---

## Requisitos

- Python 3.6 o superior
- Sin dependencias externas (usa solo modulos estándar)

---

## Ejecucion

Conectarse al servidor:

```bash
python cliente.py [IP] [PUERTO]
```

Ejemplos:

```bash
python cliente.py localhost 8888              # Local
python cliente.py 192.168.1.100 8888         # Red local
```

Por defecto: localhost:8888

Al iniciar, ingresar un userName:
```
Ingresa tu usuario para unirte al chat: ariel
```

---

## Arquitectura

El cliente se divide en modulos reutilizables:

1. **cftp_protocolo.py** - Comunicacion TCP y protocolo CFTP
   - Funciones para enviar/recibir paquetes
   - Helpers para cada tipo de mensaje

2. **cftp_interfaz.py** - Interface de usuario
   - Clase Interfaz para mostrar mensajes con colores
   - Funciones de formato (tamanio, barra de progreso)

3. **cftp_transferencias.py** - Gestion de archivos
   - Clase GestorTransferencias para registrar descargas/subidas
   - Funciones worker para threads de transferencia

4. **cliente.py** - Punto de entrada
   - Orquestacion principal
   - Threads de entrada/salida

Esta estructura permite que tu compañero reutilice cualquier modulo sin
cargar con todo el cliente.

---

## Descargas

Los archivos descargados se guardan automaticamente en la carpeta `descargas/`
dentro del directorio actual.

Si el archivo ya existe, se añade un sufijo numerico automaticamente:
```
documento.pdf
documento_1.pdf
documento_2.pdf
```

---

## Colores en Terminal

El cliente usa colores ANSI para diferenciar tipos de mensajes:

- Cyan - Mensajes del sistema (notificaciones)
- Verde - Mensajes publicos
- Magenta - Mensajes privados
- Rojo - Errores
- Amarillo - Transferencias de archivos

En Windows 10+, la consola soporta colores ANSI nativamente.
Para mejor compatibilidad visual, se recomienda usar Windows Terminal.

---

## Notas de Seguridad

- Sin encriptacion TLS - No usar para datos sensibles
- Sin autenticacion adicional - Solo usernames
- Transferencias sin validacion de integridad - Verificar archivos recibidos
- No apto para internet publico - Usar solo en redes de confianza
- Passwords no soportados - Cualquiera puede usar cualquier username

---

## Detalles de Implementacion

Protocolo: CFTP (Chat & File Transfer Protocol)
- Frames de cabecera 5 bytes + payload variable
- Network Byte Order: Big Endian para conversion entre hosts
- Chunk size: 4096 bytes por fragmento de archivo
- IDs de transferencia: Asignados por servidor, unicos por sesion

Validaciones en cliente:
- Username: Maximo 31 caracteres, sin espacios ni caracteres especiales
- Mensajes: Hasta 1024 caracteres
- Archivos: Transferencias de tamanio variable, fragmentadas automaticamente

---

## Modulos Reutilizables

Ver documentacion completa en: MODULOS_INFO.md

Resumen rapido:

```python
# Tu compañero puede usar solo el protocolo
from cftp_protocolo import conectar_servidor, enviar_join

# O solo la interfaz
from cftp_interfaz import Interfaz, formatear_tamanio

# O solo transferencias
from cftp_transferencias import GestorTransferencias

# O todo junto importando cliente.py
```

---

## Referencia

Ver SETUP.md para instrucciones de ejecucion.
Ver README.md para detalles del protocolo CFTP.
Ver doc/protocolo.md para especificacion tecnica completa.
