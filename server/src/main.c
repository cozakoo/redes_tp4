#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../include/portable_socket.h"
#include "../include/protocol.h"
#include "../include/client_mgr.h"
#include "../include/transfer_mgr.h"

#define MAX_PENDING_CONNECTIONS 10
#define RECV_TEMP_BUF_SIZE 8192

// Utilidad portable para 64-bit Network Byte Order
uint64_t hton64(uint64_t val) {
    // Determinar endianness de manera simple
    uint32_t num = 1;
    char *p = (char*)&num;
    if (*p == 1) { // Little Endian
        return (((val & 0xFF00000000000000ULL) >> 56) |
                ((val & 0x00FF000000000000ULL) >> 40) |
                ((val & 0x0000FF0000000000ULL) >> 24) |
                ((val & 0x000000FF00000000ULL) >> 8)  |
                ((val & 0x00000000FF000000ULL) << 8)  |
                ((val & 0x0000000000FF0000ULL) << 24) |
                ((val & 0x000000000000FF00ULL) << 40) |
                ((val & 0x00000000000000FFULL) << 56));
    }
    return val; // Big Endian
}
#define ntoh64 hton64

// Auxiliares de lectura y escritura completa
int recv_all(socket_t sock, void *buf, size_t len) {
    char *p = (char *)buf;
    size_t total = 0;
    while (total < len) {
        ssize_t n = recv(sock, p + total, (int)(len - total), 0);
        if (n <= 0) return n; // Desconexión o error
        total += n;
    }
    return 1;
}

int send_all(socket_t sock, const void *buf, size_t len) {
    const char *p = (const char *)buf;
    size_t total = 0;
    while (total < len) {
        ssize_t n = send(sock, p + total, (int)(len - total), 0);
        if (n <= 0) return n; // Error
        total += n;
    }
    return 1;
}

int send_packet(socket_t sock, uint8_t type, const void* payload, uint32_t length) {
    struct cftp_header header;
    header.type = type;
    header.length = htonl(length);
    
    if (send_all(sock, &header, sizeof(header)) <= 0) {
        return 0;
    }
    if (length > 0 && payload != NULL) {
        if (send_all(sock, payload, length) <= 0) {
            return 0;
        }
    }
    return 1;
}

// Callback al abortar transferencias por desconexión
void on_transfer_aborted(socket_t other_sock, uint32_t id, const char* reason) {
    char payload[4 + 256];
    uint32_t net_id = htonl(id);
    memcpy(payload, &net_id, 4);
    strncpy(payload + 4, reason, sizeof(payload) - 5);
    payload[sizeof(payload) - 1] = '\0';
    
    send_packet(other_sock, TYPE_FILE_ABORT, payload, 4 + (uint32_t)strlen(reason));
}

// Envía un mensaje del sistema a un cliente específico
void send_system_message(socket_t sock, const char* message) {
    char payload[MAX_NICKNAME + 1 + MAX_MESSAGE];
    memset(payload, 0, MAX_NICKNAME);
    strncpy(payload, "[SYSTEM]", MAX_NICKNAME - 1);
    payload[MAX_NICKNAME] = 1; // is_private = 1
    
    strncpy(payload + MAX_NICKNAME + 1, message, MAX_MESSAGE - 1);
    payload[MAX_NICKNAME + 1 + MAX_MESSAGE - 1] = '\0';
    
    send_packet(sock, TYPE_MSG_RECV, payload, MAX_NICKNAME + 1 + (uint32_t)strlen(message));
}

// Procesa una trama CFTP completa
void process_packet(socket_t sock, uint8_t type, const char* payload, uint32_t length) {
    cftp_client_t* client = client_mgr_get_by_socket(sock);
    if (!client) return;

    // Si el cliente no está registrado, solo se le permite el mensaje JOIN
    if (!client->registered && type != TYPE_JOIN) {
        send_system_message(sock, "Error: Debe registrarse primero usando JOIN.");
        return;
    }

    switch (type) {
        case TYPE_JOIN: {
            char nick[MAX_NICKNAME];
            uint32_t copy_len = length < (MAX_NICKNAME - 1) ? length : (MAX_NICKNAME - 1);
            memcpy(nick, payload, copy_len);
            nick[copy_len] = '\0';

            char err_msg[256];
            int status = client_mgr_register(sock, nick, err_msg, sizeof(err_msg));
            
            char resp_payload[257];
            resp_payload[0] = (char)status;
            strncpy(resp_payload + 1, err_msg, sizeof(resp_payload) - 2);
            resp_payload[sizeof(resp_payload) - 1] = '\0';
            
            send_packet(sock, TYPE_JOIN_ACK, resp_payload, 1 + (uint32_t)strlen(err_msg));
            
            if (status == JOIN_SUCCESS) {
                printf("[INFO] Cliente registrado exitosamente: %s (Socket %d)\n", nick, (int)sock);
                // Notificar broadcast de unión
                char join_notice[128];
                snprintf(join_notice, sizeof(join_notice), "--> %s se ha unido al chat.", nick);
                
                // Broadcast
                cftp_client_t* list[MAX_CLIENTS];
                int count = client_mgr_get_registered(list, MAX_CLIENTS);
                for (int i = 0; i < count; i++) {
                    if (list[i]->socket != sock) {
                        send_system_message(list[i]->socket, join_notice);
                    }
                }
            }
            break;
        }

        case TYPE_LIST: {
            cftp_client_t* list[MAX_CLIENTS];
            int count = client_mgr_get_registered(list, MAX_CLIENTS);
            
            uint32_t payload_len = 4 + (32 * count);
            char* list_payload = malloc(payload_len);
            if (!list_payload) {
                send_system_message(sock, "Error interno del servidor (out of memory).");
                break;
            }
            
            uint32_t net_count = htonl(count);
            memcpy(list_payload, &net_count, 4);
            
            for (int i = 0; i < count; i++) {
                memset(list_payload + 4 + (i * 32), 0, 32);
                strncpy(list_payload + 4 + (i * 32), list[i]->nickname, 31);
            }
            
            send_packet(sock, TYPE_LIST_RES, list_payload, payload_len);
            free(list_payload);
            break;
        }

        case TYPE_MSG: {
            if (length < 32) {
                send_system_message(sock, "Error: Trama de mensaje mal formada.");
                break;
            }
            
            char dest_nick[32];
            memcpy(dest_nick, payload, 32);
            
            // Determinar si es broadcast
            int is_broadcast = 1;
            for (int i = 0; i < 32; i++) {
                if (dest_nick[i] != '\0') {
                    is_broadcast = 0;
                    break;
                }
            }
            
            uint32_t text_len = length - 32;
            char* text = malloc(text_len + 1);
            if (!text) break;
            memcpy(text, payload + 32, text_len);
            text[text_len] = '\0';
            
            // Construir payload de reenvío
            uint32_t recv_payload_len = 32 + 1 + text_len;
            char* recv_payload = malloc(recv_payload_len);
            if (!recv_payload) {
                free(text);
                break;
            }
            
            // src_nickname (32 bytes)
            memset(recv_payload, 0, 32);
            strncpy(recv_payload, client->nickname, 31);
            
            if (is_broadcast) {
                // is_private = 0
                recv_payload[32] = 0;
                memcpy(recv_payload + 33, text, text_len);
                
                cftp_client_t* list[MAX_CLIENTS];
                int count = client_mgr_get_registered(list, MAX_CLIENTS);
                for (int i = 0; i < count; i++) {
                    if (list[i]->socket != sock) {
                        send_packet(list[i]->socket, TYPE_MSG_RECV, recv_payload, recv_payload_len);
                    }
                }
            } else {
                // Mensaje privado
                // is_private = 1
                recv_payload[32] = 1;
                memcpy(recv_payload + 33, text, text_len);
                
                cftp_client_t* dest_client = client_mgr_get_by_nickname(dest_nick);
                if (dest_client) {
                    send_packet(dest_client->socket, TYPE_MSG_RECV, recv_payload, recv_payload_len);
                } else {
                    char err_msg[128];
                    snprintf(err_msg, sizeof(err_msg), "Error: El usuario '%s' no está conectado.", dest_nick);
                    send_system_message(sock, err_msg);
                }
            }
            
            free(text);
            free(recv_payload);
            break;
        }

        case TYPE_FILE_REQ: {
            if (length < 40) {
                send_system_message(sock, "Error: Solicitud de archivo mal formada.");
                break;
            }
            
            char dest_nick[32];
            memcpy(dest_nick, payload, 32);
            
            uint64_t size_net;
            memcpy(&size_net, payload + 32, 8);
            uint64_t filesize = ntoh64(size_net);
            
            uint32_t filename_len = length - 40;
            char* filename = malloc(filename_len + 1);
            if (!filename) break;
            memcpy(filename, payload + 40, filename_len);
            filename[filename_len] = '\0';
            
            cftp_client_t* dest_client = client_mgr_get_by_nickname(dest_nick);
            if (!dest_client) {
                char err_msg[128];
                snprintf(err_msg, sizeof(err_msg), "Error: El destinatario '%s' no existe.", dest_nick);
                send_system_message(sock, err_msg);
                free(filename);
                break;
            }
            
            if (dest_client->socket == sock) {
                send_system_message(sock, "Error: No puedes enviarte un archivo a ti mismo.");
                free(filename);
                break;
            }
            
            uint32_t tf_id = transfer_mgr_create(sock, dest_client->socket, filesize);
            if (tf_id == 0) {
                send_system_message(sock, "Error: El servidor no puede procesar más transferencias simultáneas.");
                free(filename);
                break;
            }
            
            printf("[FILE] Solicitud de transferencia creada. ID: %u, De: %s, Para: %s, Archivo: %s (%llu bytes)\n", 
                   tf_id, client->nickname, dest_client->nickname, filename, (unsigned long long)filesize);
            
            // Enviar FILE_REQ_RECV al destinatario
            // Payload: transfer_id (4) + src_nickname (32) + filesize (8) + filename (var)
            uint32_t req_recv_len = 4 + 32 + 8 + filename_len;
            char* req_recv_payload = malloc(req_recv_len);
            if (req_recv_payload) {
                uint32_t net_tf_id = htonl(tf_id);
                memcpy(req_recv_payload, &net_tf_id, 4);
                
                memset(req_recv_payload + 4, 0, 32);
                strncpy(req_recv_payload + 4, client->nickname, 31);
                
                memcpy(req_recv_payload + 36, &size_net, 8);
                memcpy(req_recv_payload + 44, filename, filename_len);
                
                send_packet(dest_client->socket, TYPE_FILE_REQ_RECV, req_recv_payload, req_recv_len);
                free(req_recv_payload);
            }
            
            free(filename);
            break;
        }

        case TYPE_FILE_RESP: {
            if (length < 5) break;
            
            uint32_t tf_id;
            memcpy(&tf_id, payload, 4);
            tf_id = ntohl(tf_id);
            
            uint8_t accepted = (uint8_t)payload[4];
            
            cftp_transfer_t* t = transfer_mgr_get(tf_id);
            if (!t || t->receiver != sock) {
                send_system_message(sock, "Error: Transferencia inválida o expirada.");
                break;
            }
            
            if (accepted) {
                transfer_mgr_activate(tf_id);
                printf("[FILE] Transferencia ID %u ACEPTADA por receptor.\n", tf_id);
            } else {
                printf("[FILE] Transferencia ID %u RECHAZADA por receptor.\n", tf_id);
            }
            
            // Notificar al emisor: transfer_id (4) + accepted (1)
            char resp_payload[5];
            uint32_t net_tf_id = htonl(tf_id);
            memcpy(resp_payload, &net_tf_id, 4);
            resp_payload[4] = accepted;
            
            send_packet(t->sender, TYPE_FILE_RESP_RECV, resp_payload, 5);
            
            if (!accepted) {
                transfer_mgr_remove(tf_id);
            }
            break;
        }

        case TYPE_FILE_DATA: {
            if (length < 4) break;
            
            uint32_t tf_id;
            memcpy(&tf_id, payload, 4);
            tf_id = ntohl(tf_id);
            
            cftp_transfer_t* t = transfer_mgr_get(tf_id);
            if (!t || t->sender != sock || t->state != STATE_ACTIVE) {
                // Enviar aborto si es inválido
                on_transfer_aborted(sock, tf_id, "ID de transferencia inválido o inactivo.");
                break;
            }
            
            uint32_t chunk_len = length - 4;
            
            // Reenviar la trama FILE_DATA tal cual al receptor
            if (send_packet(t->receiver, TYPE_FILE_DATA, payload, length) <= 0) {
                on_transfer_aborted(sock, tf_id, "Error al escribir datos en el receptor.");
                transfer_mgr_remove(tf_id);
                break;
            }
            
            t->bytes_transferred += chunk_len;
            
            // Verificar finalización
            if (t->bytes_transferred >= t->filesize) {
                printf("[FILE] Transferencia ID %u completada con éxito. %llu bytes transferidos.\n", 
                       tf_id, (unsigned long long)t->filesize);
                transfer_mgr_remove(tf_id);
            }
            break;
        }

        case TYPE_FILE_ABORT: {
            if (length < 4) break;
            
            uint32_t tf_id;
            memcpy(&tf_id, payload, 4);
            tf_id = ntohl(tf_id);
            
            cftp_transfer_t* t = transfer_mgr_get(tf_id);
            if (!t) break;
            
            char reason[256];
            uint32_t reason_len = length - 4 < 255 ? length - 4 : 255;
            memcpy(reason, payload + 4, reason_len);
            reason[reason_len] = '\0';
            
            socket_t peer = INVALID_SOCKET_VAL;
            if (t->sender == sock) peer = t->receiver;
            else if (t->receiver == sock) peer = t->sender;
            
            printf("[FILE] Transferencia ID %u cancelada por %s. Motivo: %s\n", 
                   tf_id, client->nickname, reason);
            
            if (peer != INVALID_SOCKET_VAL) {
                on_transfer_aborted(peer, tf_id, reason);
            }
            
            transfer_mgr_remove(tf_id);
            break;
        }

        case TYPE_PING:
            send_packet(sock, TYPE_PONG, NULL, 0);
            break;

        default:
            printf("[WARN] Mensaje con tipo desconocido recibido: 0x%02X\n", type);
            break;
    }
}

int main(int argc, char *argv[]) {
    // Desactivar el búfer de salida estándar para logs inmediatos (útil en Docker/WSL)
    setvbuf(stdout, NULL, _IONBF, 0);
    
    int port = PORT_DEFAULT;
    
    if (argc > 1) {
        port = atoi(argv[1]);
        if (port <= 0 || port > 65535) {
            fprintf(stderr, "Error: Puerto inválido.\n");
            return EXIT_FAILURE;
        }
    }

    // 1. Inicializar Sockets (específico de la plataforma)
    if (!init_sockets()) {
        fprintf(stderr, "Error: No se pudo inicializar la librería de sockets.\n");
        return EXIT_FAILURE;
    }

    // 2. Crear Socket de Escucha TCP
    socket_t listen_fd = socket(AF_INET, SOCK_STREAM, 0);
    if (listen_fd == INVALID_SOCKET_VAL) {
        perror("Error al crear socket de escucha");
        cleanup_sockets();
        return EXIT_FAILURE;
    }

    // 3. Permitir reutilización de dirección
    int optval = 1;
    if (setsockopt(listen_fd, SOL_SOCKET, SO_REUSEADDR, (const char*)&optval, sizeof(optval)) == SOCKET_ERR_VAL) {
        perror("Error en setsockopt SO_REUSEADDR");
    }

    // 4. Bind (vincular IP y Puerto)
    struct sockaddr_in server_addr;
    memset(&server_addr, 0, sizeof(server_addr));
    server_addr.sin_family = AF_INET;
    server_addr.sin_addr.s_addr = INADDR_ANY; // Escuchar en todas las interfaces
    server_addr.sin_port = htons((uint16_t)port);

    if (bind(listen_fd, (struct sockaddr*)&server_addr, sizeof(server_addr)) == SOCKET_ERR_VAL) {
        perror("Error en bind");
        CLOSE_SOCKET(listen_fd);
        cleanup_sockets();
        return EXIT_FAILURE;
    }

    // 5. Listen
    if (listen(listen_fd, MAX_PENDING_CONNECTIONS) == SOCKET_ERR_VAL) {
        perror("Error en listen");
        CLOSE_SOCKET(listen_fd);
        cleanup_sockets();
        return EXIT_FAILURE;
    }

    printf("[INFO] Servidor CFTP corriendo en el puerto %d (TCP)...\n", port);
    printf("[INFO] Esperando conexiones de clientes...\n");

    // Inicializar gestores
    client_mgr_init();
    transfer_mgr_init();

    // 6. Bucle de Multiplexación select()
    fd_set master_set, read_set;
    FD_ZERO(&master_set);
    FD_SET(listen_fd, &master_set);
    
    socket_t max_fd = listen_fd;

    while (1) {
        read_set = master_set;
        
        // select bloquea hasta recibir actividad.
        // En Windows, el primer parámetro es ignorado pero en Linux es el socket FD máximo + 1.
        int activity = select((int)(max_fd + 1), &read_set, NULL, NULL, NULL);
        if (activity == SOCKET_ERR_VAL) {
            perror("Error en select");
            break;
        }

        // Iterar sobre los posibles descriptores
        for (socket_t i = 0; i <= max_fd; i++) {
            if (FD_ISSET(i, &read_set)) {
                
                if (i == listen_fd) {
                    // Nueva conexión entrante
                    struct sockaddr_in client_addr;
                    socklen_t client_len = sizeof(client_addr);
                    socket_t client_fd = accept(listen_fd, (struct sockaddr*)&client_addr, &client_len);
                    
                    if (client_fd == INVALID_SOCKET_VAL) {
                        perror("Error en accept");
                    } else {
                        // Agregar al gestor de clientes
                        if (client_mgr_add(client_fd, client_addr)) {
                            FD_SET(client_fd, &master_set);
                            if (client_fd > max_fd) {
                                max_fd = client_fd;
                            }
                            printf("[CONN] Nueva conexión aceptada desde %s:%d (Socket %d)\n", 
                                   inet_ntoa(client_addr.sin_addr), ntohs(client_addr.sin_port), (int)client_fd);
                        } else {
                            printf("[CONN] Rechazada conexión desde %s:%d. Servidor lleno.\n",
                                   inet_ntoa(client_addr.sin_addr), ntohs(client_addr.sin_port));
                            CLOSE_SOCKET(client_fd);
                        }
                    }
                } 
                else {
                    // Actividad de lectura en un socket de cliente existente
                    struct cftp_header header;
                    int n = recv_all(i, &header, sizeof(header));
                    
                    if (n <= 0) {
                        // Cliente desconectado o error
                        cftp_client_t* cl = client_mgr_get_by_socket(i);
                        if (cl) {
                            printf("[CONN] Cliente desconectado: %s (Socket %d)\n", 
                                   cl->registered ? cl->nickname : "No Registrado", (int)i);
                            
                            // Broadcast de salida a los registrados
                            if (cl->registered) {
                                char leave_notice[128];
                                snprintf(leave_notice, sizeof(leave_notice), "<-- %s ha salido del chat.", cl->nickname);
                                
                                cftp_client_t* list[MAX_CLIENTS];
                                int count = client_mgr_get_registered(list, MAX_CLIENTS);
                                for (int k = 0; k < count; k++) {
                                    if (list[k]->socket != i) {
                                        send_system_message(list[k]->socket, leave_notice);
                                    }
                                }
                            }
                        } else {
                            printf("[CONN] Conexión cerrada sin registrar (Socket %d)\n", (int)i);
                        }
                        
                        // Abortar transferencias activas vinculadas
                        transfer_mgr_abort_by_socket(i, on_transfer_aborted);
                        
                        // Remover del gestor y cerrar socket
                        client_mgr_remove(i);
                        CLOSE_SOCKET(i);
                        FD_CLR(i, &master_set);
                    } 
                    else {
                        // Leer el payload asociado
                        uint32_t payload_len = ntohl(header.length);
                        char* payload_buf = NULL;
                        
                        if (payload_len > 0) {
                            // Validar límite para evitar ataques de denegación de servicio de memoria
                            if (payload_len > 5 * 1024 * 1024) { // Límite de 5MB
                                send_system_message(i, "Error: Payload excede el límite máximo.");
                                // Cerrar socket por mal comportamiento
                                transfer_mgr_abort_by_socket(i, on_transfer_aborted);
                                client_mgr_remove(i);
                                CLOSE_SOCKET(i);
                                FD_CLR(i, &master_set);
                                continue;
                            }
                            
                            payload_buf = malloc(payload_len);
                            if (!payload_buf) {
                                send_system_message(i, "Error interno del servidor (out of memory).");
                                continue;
                            }
                            
                            int read_status = recv_all(i, payload_buf, payload_len);
                            if (read_status <= 0) {
                                // Error en lectura de payload
                                free(payload_buf);
                                transfer_mgr_abort_by_socket(i, on_transfer_aborted);
                                client_mgr_remove(i);
                                CLOSE_SOCKET(i);
                                FD_CLR(i, &master_set);
                                continue;
                            }
                        }
                        
                        // Procesar el paquete
                        process_packet(i, header.type, payload_buf, payload_len);
                        
                        if (payload_buf) {
                            free(payload_buf);
                        }
                    }
                }
            }
        }
    }

    CLOSE_SOCKET(listen_fd);
    cleanup_sockets();
    return EXIT_SUCCESS;
}
