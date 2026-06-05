#include "../include/transfer_mgr.h"
#include <string.h>
#include <stdio.h>

static cftp_transfer_t transfers[MAX_TRANSFERS];
static uint32_t next_transfer_id = 1;

void transfer_mgr_init(void) {
    for (int i = 0; i < MAX_TRANSFERS; i++) {
        transfers[i].state = STATE_FREE;
        transfers[i].id = 0;
        transfers[i].sender = INVALID_SOCKET_VAL;
        transfers[i].receiver = INVALID_SOCKET_VAL;
        transfers[i].filesize = 0;
        transfers[i].bytes_transferred = 0;
    }
}

uint32_t transfer_mgr_create(socket_t sender, socket_t receiver, uint64_t filesize) {
    for (int i = 0; i < MAX_TRANSFERS; i++) {
        if (transfers[i].state == STATE_FREE) {
            uint32_t id = next_transfer_id++;
            if (id == 0) id = next_transfer_id++; // Evitar ID = 0
            
            transfers[i].id = id;
            transfers[i].sender = sender;
            transfers[i].receiver = receiver;
            transfers[i].filesize = filesize;
            transfers[i].bytes_transferred = 0;
            transfers[i].state = STATE_PENDING;
            return id;
        }
    }
    return 0; // No hay ranuras libres de transferencia
}

cftp_transfer_t* transfer_mgr_get(uint32_t id) {
    if (id == 0) return NULL;
    for (int i = 0; i < MAX_TRANSFERS; i++) {
        if (transfers[i].state != STATE_FREE && transfers[i].id == id) {
            return &transfers[i];
        }
    }
    return NULL;
}

int transfer_mgr_activate(uint32_t id) {
    cftp_transfer_t* t = transfer_mgr_get(id);
    if (t && t->state == STATE_PENDING) {
        t->state = STATE_ACTIVE;
        return 1;
    }
    return 0;
}

void transfer_mgr_remove(uint32_t id) {
    for (int i = 0; i < MAX_TRANSFERS; i++) {
        if (transfers[i].state != STATE_FREE && transfers[i].id == id) {
            transfers[i].state = STATE_FREE;
            transfers[i].id = 0;
            transfers[i].sender = INVALID_SOCKET_VAL;
            transfers[i].receiver = INVALID_SOCKET_VAL;
            transfers[i].filesize = 0;
            transfers[i].bytes_transferred = 0;
            break;
        }
    }
}

void transfer_mgr_abort_by_socket(socket_t sock, 
                                  void (*notify_abort)(socket_t other_sock, uint32_t id, const char* reason)) {
    for (int i = 0; i < MAX_TRANSFERS; i++) {
        if (transfers[i].state != STATE_FREE) {
            if (transfers[i].sender == sock) {
                // El emisor se desconectó
                socket_t rec = transfers[i].receiver;
                uint32_t id = transfers[i].id;
                transfers[i].state = STATE_FREE; // Liberar primero
                if (notify_abort && rec != INVALID_SOCKET_VAL) {
                    notify_abort(rec, id, "El emisor del archivo se ha desconectado.");
                }
            } 
            else if (transfers[i].receiver == sock) {
                // El receptor se desconectó
                socket_t snd = transfers[i].sender;
                uint32_t id = transfers[i].id;
                transfers[i].state = STATE_FREE; // Liberar primero
                if (notify_abort && snd != INVALID_SOCKET_VAL) {
                    notify_abort(snd, id, "El receptor del archivo se ha desconectado.");
                }
            }
        }
    }
}
