#ifndef TRANSFER_MGR_H
#define TRANSFER_MGR_H

#include "portable_socket.h"
#include <stdint.h>

#define MAX_TRANSFERS 16

#define STATE_FREE       0
#define STATE_PENDING    1
#define STATE_ACTIVE     2

typedef struct {
    uint32_t id;
    socket_t sender;
    socket_t receiver;
    uint64_t filesize;
    uint64_t bytes_transferred;
    int state; // STATE_FREE, STATE_PENDING, STATE_ACTIVE
} cftp_transfer_t;

// Inicializa el gestor de transferencias
void transfer_mgr_init(void);

// Crea una nueva transferencia en estado pendiente. Retorna el ID asignado o 0 si falla.
uint32_t transfer_mgr_create(socket_t sender, socket_t receiver, uint64_t filesize);

// Obtiene una transferencia por su ID
cftp_transfer_t* transfer_mgr_get(uint32_t id);

// Activa la transferencia tras la aceptación del receptor
int transfer_mgr_activate(uint32_t id);

// Remueve/libera la transferencia
void transfer_mgr_remove(uint32_t id);

// Aborta todas las transferencias activas o pendientes vinculadas a un socket.
// Llama a notify_abort() para cada socket afectado del otro extremo.
void transfer_mgr_abort_by_socket(socket_t sock, 
                                  void (*notify_abort)(socket_t other_sock, uint32_t id, const char* reason));

#endif // TRANSFER_MGR_H
